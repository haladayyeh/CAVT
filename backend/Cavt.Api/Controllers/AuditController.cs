using Cavt.Api.Data;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

[ApiController]
[Authorize(Roles = "admin")]
[Route("api/audit")]
public class AuditController(AppDbContext db) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] int take = 100) =>
        Ok(await db.AuditLog.OrderByDescending(a => a.At).Take(Math.Clamp(take, 1, 500)).ToListAsync());
}
