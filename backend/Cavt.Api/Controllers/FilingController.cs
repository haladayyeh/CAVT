using System.Text.Json;
using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

// Use case 03: "where should this training report be filed?"
// A staff member uploads a file (or the admin picks an unclassified document already in the index),
// the guide-based suggestion becomes a PENDING action, and nothing changes until a reviewer approves it.
// Uploaded files are stored in the AI layer's own staging area, never in DIWAN or the shared folders.
[ApiController]
[Authorize]
[Route("api/filing")]
public class FilingController(AppDbContext db, DocumentIndex index, FilingService filing, AuditService audit,
                              IConfiguration cfg) : ControllerBase
{
    const long MaxBytes = 10 * 1024 * 1024;

    public record UploadForm(IFormFile File, string? Title);

    [HttpPost("upload")]
    [EnableRateLimiting("ai")]
    [RequestSizeLimit(MaxBytes + 64 * 1024)]
    public async Task<IActionResult> Upload([FromForm] UploadForm form)
    {
        if (User.Role() == "student") return Forbid();
        var file = form.File;
        var ext = Path.GetExtension(file.FileName).ToLowerInvariant();
        if (file.Length == 0 || file.Length > MaxBytes) return BadRequest(new { error = "File must be between 1 byte and 10 MB" });
        if (!TextExtractor.Allowed.Contains(ext)) return BadRequest(new { error = $"Allowed: {string.Join(", ", TextExtractor.Allowed)}" });

        var id = Guid.NewGuid();
        var dir = cfg["Uploads:Path"] ?? Path.Combine(Path.GetTempPath(), "cavt-uploads");
        Directory.CreateDirectory(dir);
        var stored = Path.Combine(dir, id + ext);                       // never trust the client's file name as a path
        await using (var fs = System.IO.File.Create(stored)) await file.CopyToAsync(fs);

        TextExtractor.Result text;
        try { text = TextExtractor.Extract(stored, ext); }
        catch (Exception e) when (e is InvalidDataException or IOException or InvalidOperationException
                                       or System.Xml.XmlException or ArgumentException)
        {
            System.IO.File.Delete(stored);
            return BadRequest(new { error = "Could not read this file" });
        }

        var title = string.IsNullOrWhiteSpace(form.Title) ? Path.GetFileNameWithoutExtension(file.FileName) : form.Title.Trim();
        if (title.Length > 300) title = title[..300];
        var doc = new Document
        {
            Id = id, Source = "upload", Title = title, ExternalRef = Path.GetFileName(file.FileName),
            Lang = LooksArabic(title + text.All) ? "ar" : "en", FolderPath = "/SharedFolders/_PendingReview",
            DocType = "report", Status = "unknown", ClassificationLevel = null, Department = null,   // admin-only until filed
            FilePath = stored, UploadedBy = User.Name(), DocDate = DateOnly.FromDateTime(DateTime.UtcNow),
            CreatedAt = DateTime.UtcNow,
        };
        db.Documents.Add(doc);
        await db.SaveChangesAsync();
        var chunks = await index.AddChunksAsync(id, text.Pages, doc.Lang);

        var (action, suggestion) = await ProposeAsync(doc, text.All, text.NeedsOcr);
        await audit.LogAsync(User.Name(), "upload", new { id, file = doc.ExternalRef, chunks, needsOcr = text.NeedsOcr, actionId = action.Id });
        return Ok(new { documentId = id, title, chunks, needsOcr = text.NeedsOcr, actionId = action.Id, suggestion });
    }

    // Admin view: documents in the index that nobody but the admin can see yet, because they have no level/department.
    [HttpGet("unclassified")]
    public async Task<IActionResult> Unclassified()
    {
        if (!AccessPolicy.IsAdmin(User)) return Forbid();
        var pendingDocs = await db.PendingActions.Where(a => a.Status == "pending" && a.Type == "file_document")
            .Select(a => a.DocumentId).ToListAsync();
        var docs = await db.Documents.Where(d => d.ClassificationLevel == null || d.Department == null)
            .OrderBy(d => d.Title).ToListAsync();
        return Ok(docs.Select(d => new { d.Id, d.Title, d.Source, d.FolderPath, d.UploadedBy, d.Lang, d.CreatedAt,
                                         hasPendingProposal = pendingDocs.Contains(d.Id) }));
    }

    // Admin: ask for a suggestion for a document that is already in the index (e.g. the _PendingReview folder).
    [HttpPost("{id:guid}/suggest")]
    public async Task<IActionResult> Suggest(Guid id)
    {
        if (!AccessPolicy.IsAdmin(User)) return Forbid();
        var doc = await db.Documents.FindAsync(id);
        if (doc is null) return NotFound();
        var (action, suggestion) = await ProposeAsync(doc, await index.TextAsync(id), doc.OcrConfidence is < 0.6f);
        return Ok(new { documentId = id, actionId = action.Id, suggestion });
    }

    // Options for the reviewer's override form.
    [HttpGet("rules")]
    public IActionResult Rules() => Ok(filing.Rules.Select(r => new { r.Id, r.Folder, r.Department, r.Owner, r.Level, r.Tags, r.GuideLine }));

    async Task<(PendingAction, FilingService.Suggestion)> ProposeAsync(Document doc, string text, bool needsOcr)
    {
        var s = filing.Suggest(doc.Title, text, needsOcr);
        var payload = JsonSerializer.Serialize(new
        {
            title = doc.Title,
            currentFolder = doc.FolderPath,
            suggestedFolder = s.SuggestedFolder,
            department = s.Department,
            owner = s.Owner,
            level = s.Level,
            tags = s.Tags,
            reason = s.Reason,
            guideLine = s.GuideLine,
            guide = s.Guide,
            confidence = s.Confidence,
            matchedKeywords = s.MatchedKeywords,
            alternatives = s.Alternatives,
            needsOcr = s.NeedsOcr,
        }, Json.Options);
        var action = new PendingAction { Type = "file_document", DocumentId = doc.Id, Payload = payload, ProposedBy = User.Name() };
        db.PendingActions.Add(action);
        await db.SaveChangesAsync();
        await audit.LogAsync(User.Name(), "action_proposed", new { actionId = action.Id, action.Type, documentId = doc.Id, s.SuggestedFolder, s.Confidence });
        return (action, s);
    }

    static bool LooksArabic(string s)
    {
        var letters = s.Where(char.IsLetter).Take(2000).ToList();
        return letters.Count > 0 && letters.Count(c => c is >= '\u0600' and <= '\u06FF') > letters.Count * 0.3;
    }
}
