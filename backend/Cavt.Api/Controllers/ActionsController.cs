using System.Text.Json;
using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

// Human-in-the-loop for every simulated write (e.g. "file this report in folder X").
// Approving only records the decision. Nothing in the source repositories is ever changed.
[ApiController]
[Authorize]
[Route("api/actions")]
public class ActionsController(AppDbContext db, AuditService audit) : ControllerBase
{
    bool IsReviewer => AccessPolicy.ReviewerRoles.Contains(User.Role());

    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string status = "pending")
    {
        var q = db.PendingActions.Where(a => a.Status == status);
        if (!IsReviewer) q = q.Where(a => a.ProposedBy == User.Name());   // users see only their own
        return Ok(await q.OrderByDescending(a => a.CreatedAt).ToListAsync());
    }

    [HttpPost("{id:long}/approve")]
    public Task<IActionResult> Approve(long id, ReviewRequest req) => Review(id, req, approve: true);

    [HttpPost("{id:long}/reject")]
    public Task<IActionResult> Reject(long id, ReviewRequest req) => Review(id, req, approve: false);

    async Task<IActionResult> Review(long id, ReviewRequest req, bool approve)
    {
        if (!IsReviewer) return Forbid();
        var action = await db.PendingActions.FindAsync(id);
        if (action is null) return NotFound();
        if (action.Status != "pending") return Conflict(new { error = $"Already {action.Status}" });

        var overridden = approve && req.OverridePayload is not null;
        action.Status = !approve ? "rejected" : overridden ? "overridden" : "approved";
        action.FinalPayload = !approve ? null : overridden ? req.OverridePayload!.Value.GetRawText() : action.Payload;
        action.Reviewer = User.Name();
        action.ReviewNote = req.Note;
        action.ReviewedAt = DateTime.UtcNow;
        await db.SaveChangesAsync();

        await audit.LogAsync(User.Name(), $"action_{action.Status}", new
        {
            id,
            action.Type,
            proposed = JsonDocument.Parse(action.Payload).RootElement,
            final = action.FinalPayload is null ? (JsonElement?)null : JsonDocument.Parse(action.FinalPayload).RootElement,
            req.Note,
        });
        return Ok(action);
    }
}
