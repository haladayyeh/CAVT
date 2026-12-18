using Cavt.Api.Data;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

// Agreements (use case 02, "what was agreed with Partner X"): every external partner and the trail of letters
// and minutes exchanged with them. Partners, counts and documents come only from documents this user can read,
// so a partner known only through restricted correspondence does not appear at all.
// The page shows the evidence; the assistant writes the cited summary. Nothing here is generated.
[ApiController]
[Authorize]
[Route("api/partners")]
public class PartnersController(AppDbContext db, DocumentIndex index, PartnerDirectory partners, AuditService audit) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> List()
    {
        var rows = await db.Documents.Where(AccessPolicy.CanRead(User))
            .Where(d => d.Correspondent != null && d.DocType != "circular")
            .Select(d => new { d.Correspondent, d.DocType, d.DocDate, d.Direction, d.ReplyStatus })
            .ToListAsync();

        var list = rows.Where(r => !partners.IsInternal(r.Correspondent!))
            .GroupBy(r => partners.Canonical(r.Correspondent!))
            .Select(g => new
            {
                name = g.Key,
                aliases = g.Select(r => r.Correspondent!.Trim()).Distinct().ToArray(),
                documents = g.Count(),
                letters = g.Count(r => r.DocType == "letter"),
                minutes = g.Count(r => r.DocType == "minutes"),
                awaitingReply = g.Count(r => r.ReplyStatus == "pending"),
                lastDate = g.Max(r => r.DocDate),
            })
            .OrderByDescending(p => p.minutes).ThenByDescending(p => p.documents).ThenBy(p => p.name)
            .ToList();
        return Ok(list);
    }

    // The trail with one partner, oldest first. Unknown and not-visible partners get the same empty 404.
    [HttpGet("trail")]
    public async Task<IActionResult> Trail([FromQuery] string name)
    {
        if (string.IsNullOrWhiteSpace(name) || name.Length > 200) return NotFound();
        var names = partners.Aliases(name);
        if (partners.IsInternal(name)) return NotFound();

        var docs = await db.Documents.Where(AccessPolicy.CanRead(User))
            .Where(d => d.Correspondent != null && names.Contains(d.Correspondent.Trim()) && d.DocType != "circular")
            .OrderBy(d => d.DocDate).ThenBy(d => d.ExternalRef)
            .ToListAsync();
        if (docs.Count == 0) return NotFound();

        var excerpts = await index.ExcerptsAsync(docs.Select(d => d.Id).ToArray(), 320);
        await audit.LogAsync(User.Name(), "open_partner", new { partner = partners.Canonical(name), documents = docs.Count });
        return Ok(new
        {
            name = partners.Canonical(name),
            aliases = docs.Select(d => d.Correspondent!.Trim()).Distinct().ToArray(),
            documents = docs.Select(d => new
            {
                d.Id, d.Title, d.Source, d.DocType, d.Direction, d.ReplyStatus, d.Status, d.DocDate, d.DueDate,
                d.ExternalRef, d.Department, d.ClassificationLevel, d.VersionLabel, d.Lang, d.OcrConfidence,
                excerpt = excerpts.GetValueOrDefault(d.Id),
            }),
        });
    }
}
