using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

// Dashboard and Document Explorer. Every count, list and facet is computed AFTER the access policy,
// so a user never learns how many restricted documents exist, let alone their titles.
[ApiController]
[Authorize]
[Route("api")]
public class ExplorerController(AppDbContext db, DocumentIndex index, AuditService audit) : ControllerBase
{
    public record DocumentRow(Guid Id, string Title, string Source, string? Department, string Status, short? ClassificationLevel,
        string? VersionLabel, DateOnly? DocDate, string? DocType, string? Lang, string? ExternalRef, string? Correspondent,
        float? OcrConfidence, bool HasVersions);

    [HttpGet("documents")]
    public async Task<IActionResult> List(
        [FromQuery] string? q, [FromQuery] string? source, [FromQuery] string? department, [FromQuery] string? status,
        [FromQuery] short? level, [FromQuery] string? docType, [FromQuery] string? lang,
        [FromQuery] string sort = "date", [FromQuery] int page = 1, [FromQuery] int pageSize = 25)
    {
        pageSize = Math.Clamp(pageSize, 5, 100);
        page = Math.Max(1, page);
        var docs = db.Documents.Where(AccessPolicy.CanRead(User));

        if (!string.IsNullOrWhiteSpace(q))
        {
            var term = q.Trim();
            if (term.Length > 200) term = term[..200];
            docs = docs.Where(d => AppDbContext.ArNormalize(d.Title).Contains(AppDbContext.ArNormalize(term))
                                   || (d.ExternalRef != null && d.ExternalRef.Contains(term))
                                   || (d.Correspondent != null && AppDbContext.ArNormalize(d.Correspondent).Contains(AppDbContext.ArNormalize(term))));
        }
        if (!string.IsNullOrEmpty(source)) docs = docs.Where(d => d.Source == source);
        if (!string.IsNullOrEmpty(department)) docs = docs.Where(d => d.Department == department);
        if (!string.IsNullOrEmpty(status)) docs = docs.Where(d => d.Status == status);
        if (level is not null) docs = docs.Where(d => d.ClassificationLevel == level);
        if (!string.IsNullOrEmpty(docType)) docs = docs.Where(d => d.DocType == docType);
        if (!string.IsNullOrEmpty(lang)) docs = docs.Where(d => d.Lang == lang);

        var total = await docs.CountAsync();
        docs = sort switch
        {
            "title" => docs.OrderBy(d => d.Title),
            "status" => docs.OrderBy(d => d.Status).ThenByDescending(d => d.DocDate),
            _ => docs.OrderByDescending(d => d.DocDate).ThenBy(d => d.Title),
        };
        var rows = await docs.Skip((page - 1) * pageSize).Take(pageSize)
            .Select(d => new DocumentRow(d.Id, d.Title, d.Source, d.Department, d.Status, d.ClassificationLevel, d.VersionLabel,
                d.DocDate, d.DocType, d.Lang, d.ExternalRef, d.Correspondent, d.OcrConfidence, d.VersionGroup != null))
            .ToListAsync();

        await audit.LogAsync(User.Name(), "browse", new { q, source, department, status, level, page, total });
        return Ok(new { total, page, pageSize, rows });
    }

    // Values for the explorer's filters, counted over what this user can see.
    [HttpGet("documents/facets")]
    public async Task<IActionResult> Facets()
    {
        var docs = db.Documents.Where(AccessPolicy.CanRead(User));
        return Ok(new
        {
            sources = await Count(docs, d => d.Source),
            departments = await Count(docs.Where(d => d.Department != null), d => d.Department!),
            statuses = await Count(docs, d => d.Status),
            docTypes = await Count(docs.Where(d => d.DocType != null), d => d.DocType!),
            languages = await Count(docs.Where(d => d.Lang != null), d => d.Lang!),
            levels = (await docs.GroupBy(d => d.ClassificationLevel).Select(g => new { key = g.Key, count = g.Count() }).ToListAsync())
                .OrderBy(x => x.key ?? 9).ToList(),
        });
    }

    [HttpGet("dashboard")]
    public async Task<IActionResult> Dashboard()
    {
        var docs = db.Documents.Where(AccessPolicy.CanRead(User));
        var followups = await index.FollowupsAsync(User.Role(), User.Department(), null);

        var pending = await db.PendingActions.Where(a => a.Status == "pending").ToListAsync();
        var reviewable = pending.Count(a => AccessPolicy.CanReview(User, FilingDepartment(a)));
        var mine = pending.Count(a => a.ProposedBy == User.Name());

        // Activity: the admin sees everyone's, others only their own.
        var activity = db.AuditLog.AsQueryable();
        if (!AccessPolicy.IsAdmin(User)) activity = activity.Where(a => a.Username == User.Name());
        var recentActivity = await activity.Where(a => a.Action != "browse" && a.Action != "open_document")
            .OrderByDescending(a => a.At).Take(8).Select(a => new { a.At, a.Username, a.Action }).ToListAsync();

        return Ok(new
        {
            totals = new
            {
                documents = await docs.CountAsync(),
                diwan = await docs.CountAsync(d => d.Source == "diwan"),
                folders = await docs.CountAsync(d => d.Source == "folder"),
                uploads = await docs.CountAsync(d => d.Source == "upload"),
                approved = await docs.CountAsync(d => d.Status == "approved"),
                drafts = await docs.CountAsync(d => d.Status == "draft"),
                superseded = await docs.CountAsync(d => d.Status == "superseded"),
                unconfirmed = await docs.CountAsync(d => d.Status == "unknown"),
                lowOcr = await docs.CountAsync(d => d.OcrConfidence != null && d.OcrConfidence < 0.6f),
            },
            byDepartment = await Count(docs.Where(d => d.Department != null), d => d.Department!),
            followups = new
            {
                total = followups.Count,
                confirmed = followups.Count(f => f.Certainty == "confirmed_pending"),
                overdue = followups.Count(f => f.Overdue),
            },
            approvals = new { toReview = reviewable, mine },
            recentDocuments = await docs.OrderByDescending(d => d.DocDate).ThenBy(d => d.Title).Take(6)
                .Select(d => new { d.Id, d.Title, d.Source, d.Department, d.Status, d.DocDate, d.VersionLabel }).ToListAsync(),
            recentActivity,
        });
    }

    static async Task<List<KeyCount>> Count(IQueryable<Document> docs, System.Linq.Expressions.Expression<Func<Document, string>> key) =>
        (await docs.GroupBy(key).Select(g => new KeyCount(g.Key, g.Count())).ToListAsync()).OrderByDescending(x => x.Count).ToList();

    public record KeyCount(string Key, int Count);

    static string? FilingDepartment(PendingAction a)
    {
        if (a.Type != "file_document") return null;
        try { return System.Text.Json.JsonDocument.Parse(a.Payload).RootElement.TryGetProperty("department", out var d) && d.ValueKind == System.Text.Json.JsonValueKind.String ? d.GetString() : null; }
        catch (System.Text.Json.JsonException) { return null; }
    }
}
