using Cavt.Api.Data;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

[ApiController]
[Authorize]
[Route("api")]
public class DocumentsController(AppDbContext db, DocumentIndex index, AuditService audit) : ControllerBase
{
    // One document for the citation panel: metadata, its readable text and its version timeline.
    // Returns 404 (not 403) with an empty body for restricted documents, so even the existence/title is not revealed.
    [HttpGet("documents/{id:guid}")]
    public async Task<IActionResult> Get(Guid id)
    {
        var doc = await db.Documents.Where(AccessPolicy.CanRead(User)).FirstOrDefaultAsync(d => d.Id == id);
        await audit.LogAsync(User.Name(), "open_document", new { id, found = doc is not null });
        if (doc is null) return NotFound();

        var versions = doc.VersionGroup is null ? [doc] : await db.Documents.Where(AccessPolicy.CanRead(User))
            .Where(d => d.VersionGroup == doc.VersionGroup)
            .OrderByDescending(d => d.DocDate).ThenByDescending(d => d.VersionLabel)
            .ToListAsync();
        var chunks = await index.ChunksAsync(id);
        return Ok(new
        {
            document = doc,
            versions = versions.Select(v => new { v.Id, v.Title, v.Status, v.VersionLabel, v.DocDate, v.SupersedesId, current = v.Id == id }),
            chunks,
        });
    }

    // Follow-up radar (use case 04): letters that may need a reply, with certainty and deadline.
    [HttpGet("followups")]
    public async Task<IActionResult> Followups([FromQuery] string? correspondent = null)
    {
        var items = await index.FollowupsAsync(User.Role(), User.Department(), correspondent);
        await audit.LogAsync(User.Name(), "followups", new { correspondent, count = items.Count });
        return Ok(items);
    }
}
