using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

[ApiController]
[Authorize]
[Route("api/chat")]
public class ChatController(AiClient ai, AppDbContext db, AuditService audit) : ControllerBase
{
    [HttpPost]
    [EnableRateLimiting("ai")]
    public async Task<ActionResult<ChatResponse>> Ask(ChatRequest req)
    {
        var started = DateTime.UtcNow;
        var jwt = Request.Headers.Authorization.ToString().Replace("Bearer ", "");
        var role = User.Role();
        if (string.IsNullOrWhiteSpace(req.Message) || req.Message.Length > 2000)
            return BadRequest(new { error = "Message must be 1 to 2000 characters" });

        ChatResponse res;
        try { res = await ai.ChatAsync(req, jwt, User.Name(), role, User.Department()); }
        catch (HttpRequestException) { return StatusCode(502, new { error = "AI service unavailable" }); }
        catch (TaskCanceledException) { return StatusCode(504, new { error = "AI service timed out" }); }

        // Defense in depth: even if the AI cites something it should not, drop it here.
        var citedIds = res.Citations.Select(c => c.DocumentId).Distinct().ToList();
        var allowed = await db.Documents.Where(AccessPolicy.CanRead(User))
            .Where(d => citedIds.Contains(d.Id)).Select(d => d.Id).ToListAsync();
        var safeCitations = res.Citations.Where(c => allowed.Contains(c.DocumentId)).ToList();
        var flags = res.Flags.ToList();
        if (safeCitations.Count < res.Citations.Count) flags.Add("citation_removed_by_access_policy");

        var ms = (DateTime.UtcNow - started).TotalMilliseconds;
        await audit.LogAsync(User.Name(), "chat", new
        {
            question = req.Message,
            citations = safeCitations.Select(c => c.DocumentId),
            flags,
            responseMs = (int)ms,
        });

        Response.Headers["X-Response-Time-Ms"] = ((int)ms).ToString();
        return res with { Citations = safeCitations, Flags = flags };
    }
}
