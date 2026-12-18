using System.Text.Json;
using Cavt.Api.Data;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

[ApiController]
[Authorize(Roles = "admin")]
[Route("api")]
public class AuditController(AppDbContext db) : ControllerBase
{
    [HttpGet("audit")]
    public async Task<IActionResult> List([FromQuery] int take = 100, [FromQuery] string? user = null, [FromQuery] string? action = null)
    {
        var q = db.AuditLog.AsQueryable();
        if (!string.IsNullOrWhiteSpace(user)) q = q.Where(a => a.Username == user);
        if (!string.IsNullOrWhiteSpace(action)) q = q.Where(a => a.Action.StartsWith(action));
        return Ok(await q.OrderByDescending(a => a.At).Take(Math.Clamp(take, 1, 500)).ToListAsync());
    }

    // Live metrics for the demo and the capacity sheet (T6): response times of the last chat answers.
    [HttpGet("metrics")]
    public async Task<IActionResult> Metrics([FromQuery] int last = 200)
    {
        var rows = await db.AuditLog.Where(a => a.Action == "chat").OrderByDescending(a => a.At)
            .Take(Math.Clamp(last, 1, 2000)).Select(a => new { a.At, a.Username, a.Details }).ToListAsync();
        var ms = rows.Select(r => r.Details is null ? (int?)null
                : JsonDocument.Parse(r.Details).RootElement.TryGetProperty("responseMs", out var v) ? v.GetInt32() : null)
            .Where(x => x is not null).Select(x => x!.Value).OrderBy(x => x).ToList();
        int? P(double p) => ms.Count == 0 ? null : ms[Math.Clamp((int)Math.Ceiling(p * ms.Count) - 1, 0, ms.Count - 1)];
        return Ok(new
        {
            answers = ms.Count,
            p50Ms = P(0.50),
            p95Ms = P(0.95),
            maxMs = ms.Count == 0 ? (int?)null : ms[^1],
            users = rows.Select(r => r.Username).Distinct().Count(),
            since = rows.Count == 0 ? (DateTime?)null : rows[^1].At,
        });
    }
}
