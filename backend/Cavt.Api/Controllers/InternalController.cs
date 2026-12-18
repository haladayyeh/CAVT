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
public class InternalController(AppDbContext db, SearchService search, DocumentIndex index, FilingService filing, AuditService audit) : ControllerBase
{

    [HttpPost("search")]
    public async Task<ActionResult<List<SearchHit>>> Search(SearchRequest req)
    {
        var hits = await search.SearchAsync(req, User.Role(), User.Department());
        await audit.LogAsync(User.Name(), "agent_search", new { req.Query, req.Source, req.Status, docs = hits.Select(h => h.DocumentId).Distinct() });
        return hits;
    }

    [HttpGet("documents/{id:guid}")]
    public async Task<IActionResult> GetDocument(Guid id)
    {
        var doc = await db.Documents.Where(AccessPolicy.CanRead(User)).FirstOrDefaultAsync(d => d.Id == id);
        return doc is null ? NotFound() : Ok(doc);
    }

    // All versions of a document (same version_group), newest first. Use case 01.
    [HttpGet("documents/{id:guid}/versions")]
    public async Task<IActionResult> Versions(Guid id)
    {
        var doc = await db.Documents.Where(AccessPolicy.CanRead(User)).FirstOrDefaultAsync(d => d.Id == id);
        if (doc is null) return NotFound();
        if (doc.VersionGroup is null) return Ok(new[] { doc });

        return Ok(await db.Documents.Where(AccessPolicy.CanRead(User))
            .Where(d => d.VersionGroup == doc.VersionGroup)
            .OrderByDescending(d => d.DocDate)
            .ToListAsync());
    }

    // DIWAN correspondence that may need follow-up. Use case 04.
    // "confirmed_pending" = clear evidence; reply_status NULL = uncertain, the agent must flag it.
    [HttpGet("followups")]
    public async Task<IActionResult> Followups([FromQuery] string? correspondent = null) =>
        Ok(await index.FollowupsAsync(User.Role(), User.Department(), correspondent));

    // Filing suggestion from the classification guide (use case 03). Read-only: to file, the agent then
    // calls POST /internal/actions with type "file_document", which waits for a reviewer.
    [HttpPost("filing/suggest")]
    public IActionResult SuggestFiling(FilingSuggestRequest req) =>
        Ok(filing.Suggest(req.Title ?? "", req.Text ?? ""));

    // Agent proposes a simulated write. It only goes into the approval queue. Use case 03.
    [HttpPost("actions")]
    public async Task<IActionResult> Propose(ProposeActionRequest req)
    {
        if (req.DocumentId is Guid docId &&
            !await db.Documents.Where(AccessPolicy.CanRead(User)).AnyAsync(d => d.Id == docId))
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
