using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

// Tools for the AI agent. Called ONLY by the Python AI service, which must send
// X-Internal-Key and the user's JWT. Every result is filtered for that user's role.
[ApiController]
[Authorize]
[InternalOnly]
[Route("internal")]
public class InternalController(AppDbContext db, SearchService search, AuditService audit) : ControllerBase
{
    string Role => User.Role();

    [HttpPost("search")]
    public async Task<ActionResult<List<SearchHit>>> Search(SearchRequest req)
    {
        var hits = await search.SearchAsync(req, Role);
        await audit.LogAsync(User.Name(), "agent_search", new { req.Query, req.Source, req.Status, docs = hits.Select(h => h.DocumentId).Distinct() });
        return hits;
    }

    [HttpGet("documents/{id:guid}")]
    public async Task<IActionResult> GetDocument(Guid id)
    {
        var doc = await db.Documents.Where(AccessPolicy.CanRead(Role)).FirstOrDefaultAsync(d => d.Id == id);
        return doc is null ? NotFound() : Ok(doc);
    }

    // All versions of a document (same version_group), newest first. Use case 01.
    [HttpGet("documents/{id:guid}/versions")]
    public async Task<IActionResult> Versions(Guid id)
    {
        var doc = await db.Documents.Where(AccessPolicy.CanRead(Role)).FirstOrDefaultAsync(d => d.Id == id);
        if (doc is null) return NotFound();
        if (doc.VersionGroup is null) return Ok(new[] { doc });

        return Ok(await db.Documents.Where(AccessPolicy.CanRead(Role))
            .Where(d => d.VersionGroup == doc.VersionGroup)
            .OrderByDescending(d => d.DocDate)
            .ToListAsync());
    }

    // DIWAN correspondence that may need follow-up. Use case 04.
    // "pending" = clear evidence; reply_status NULL = uncertain, the agent must flag it.
    [HttpGet("followups")]
    public async Task<IActionResult> Followups([FromQuery] string? correspondent = null)
    {
        var q = db.Documents.Where(AccessPolicy.CanRead(Role))
            .Where(d => d.Source == "diwan" && d.Direction == "incoming"
                        && (d.ReplyStatus == "pending" || d.ReplyStatus == null));
        if (correspondent is not null) q = q.Where(d => d.Correspondent != null && d.Correspondent.Contains(correspondent));

        var items = await q.OrderBy(d => d.DueDate).ToListAsync();
        return Ok(items.Select(d => new
        {
            document = d,
            certainty = d.ReplyStatus == "pending" ? "confirmed_pending" : "uncertain_status",
            overdue = d.DueDate is not null && d.DueDate < DateOnly.FromDateTime(DateTime.UtcNow),
        }));
    }

    // Agent proposes a simulated write. It only goes into the approval queue. Use case 03.
    [HttpPost("actions")]
    public async Task<IActionResult> Propose(ProposeActionRequest req)
    {
        if (req.DocumentId is Guid docId &&
            !await db.Documents.Where(AccessPolicy.CanRead(Role)).AnyAsync(d => d.Id == docId))
            return NotFound();

        var action = new PendingAction
        {
            Type = req.Type,
            DocumentId = req.DocumentId,
            Payload = req.Payload.GetRawText(),
            ProposedBy = User.Name(),
        };
        db.PendingActions.Add(action);
        await db.SaveChangesAsync();
        await audit.LogAsync(User.Name(), "action_proposed", new { action.Id, req.Type, req.DocumentId });
        return Ok(new { action.Id, action.Status });
    }
}
