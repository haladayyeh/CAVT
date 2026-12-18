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
// Who reviews: the admin, or the manager of the department the document would be filed in.
// Approving a filing updates only OUR index (department, level, folder, tags), which is the "simulated copy".
// The file in DIWAN / the shared folders is never moved or changed.
[ApiController]
[Authorize]
[Route("api/actions")]
public class ActionsController(AppDbContext db, AuditService audit) : ControllerBase
{
    static readonly string[] Departments =
        ["Procurement", "HR", "Finance", "Programs", "Training", "StudentAffairs", "QualityAssurance", "IT", "DirectorGeneralOffice"];

    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string status = "pending")
    {
        var all = await db.PendingActions.Where(a => status == "all" || a.Status == status)
            .OrderByDescending(a => a.CreatedAt).Take(200).ToListAsync();
        var visible = all.Where(a => a.ProposedBy == User.Name() || AccessPolicy.CanReview(User, TargetDepartment(a)));
        return Ok(visible.Select(a => new
        {
            a.Id, a.Type, a.DocumentId, a.Payload, a.FinalPayload, a.ProposedBy, a.Status, a.Reviewer, a.ReviewNote,
            a.CreatedAt, a.ReviewedAt, canReview = a.Status == "pending" && AccessPolicy.CanReview(User, TargetDepartment(a)),
        }));
    }

    [HttpPost("{id:long}/approve")]
    public Task<IActionResult> Approve(long id, ReviewRequest req) => Review(id, req, approve: true);

    [HttpPost("{id:long}/reject")]
    public Task<IActionResult> Reject(long id, ReviewRequest req) => Review(id, req, approve: false);

    async Task<IActionResult> Review(long id, ReviewRequest req, bool approve)
    {
        var action = await db.PendingActions.FindAsync(id);
        if (action is null) return NotFound();
        if (!AccessPolicy.CanReview(User, TargetDepartment(action))) return Forbid();
        if (action.Status != "pending") return Conflict(new { error = $"Already {action.Status}" });

        // An override may move the document to another department: the reviewer must be allowed there too.
        FilingDecision? decision = null;
        if (approve && action.Type == "file_document")
        {
            var proposed = Parse(action.Payload);
            var over = req.OverridePayload is { ValueKind: JsonValueKind.Object } o ? o.Deserialize<FilingDecision>(JsonSerializerOptions.Web) : null;
            decision = new FilingDecision(
                over?.SuggestedFolder ?? proposed.SuggestedFolder, over is null ? proposed.Department : over.Department,
                over?.Owner ?? proposed.Owner, over is null ? proposed.Level : over.Level, over?.Tags ?? proposed.Tags);
            if (decision.Department is not null && !Departments.Contains(decision.Department))
                return BadRequest(new { error = "Unknown department" });
            if (decision.Level is < 0 or > 3) return BadRequest(new { error = "Level must be 0 to 3" });
            if (decision.Department is not null && !AccessPolicy.CanReview(User, decision.Department)) return Forbid();
        }

        var overridden = approve && req.OverridePayload is { ValueKind: JsonValueKind.Object };
        action.Status = !approve ? "rejected" : overridden ? "overridden" : "approved";
        action.FinalPayload = !approve ? null
            : decision is not null ? JsonSerializer.Serialize(decision, Json.Options)
            : overridden ? req.OverridePayload!.Value.GetRawText() : action.Payload;
        action.Reviewer = User.Name();
        action.ReviewNote = req.Note;
        action.ReviewedAt = DateTime.UtcNow;

        object? applied = null;
        if (decision is { Department: not null, Level: not null } && action.DocumentId is Guid docId
            && await db.Documents.FindAsync(docId) is { } doc)
        {
            var before = new { doc.Department, doc.ClassificationLevel, doc.FolderPath, doc.Status };
            doc.Department = decision.Department;
            doc.ClassificationLevel = (short)decision.Level.Value;
            doc.Classification = decision.Level == 0 ? "public" : decision.Level == 1 ? "internal" : "restricted";
            doc.FolderPath = "/" + (decision.SuggestedFolder ?? "").TrimStart('/');
            doc.Owner = decision.Owner;
            doc.Tags = decision.Tags ?? [];
            if (doc.Source == "upload" && doc.Status == "unknown") doc.Status = "approved";
            applied = new { before, after = new { doc.Department, doc.ClassificationLevel, doc.FolderPath, doc.Status } };
        }
        await db.SaveChangesAsync();

        await audit.LogAsync(User.Name(), $"action_{action.Status}", new
        {
            id,
            action.Type,
            proposed = JsonDocument.Parse(action.Payload).RootElement,
            final = action.FinalPayload is null ? (JsonElement?)null : JsonDocument.Parse(action.FinalPayload).RootElement,
            appliedToIndex = applied,
            req.Note,
        });
        return Ok(action);
    }

    static string? TargetDepartment(PendingAction a) => a.Type == "file_document" ? Parse(a.Payload).Department : null;

    static FilingDecision Parse(string json)
    {
        try { return JsonSerializer.Deserialize<FilingDecision>(json, JsonSerializerOptions.Web) ?? NoDecision; }
        catch (JsonException) { return NoDecision; }
    }

    static readonly FilingDecision NoDecision = new(null, null, null, null, null);
}
