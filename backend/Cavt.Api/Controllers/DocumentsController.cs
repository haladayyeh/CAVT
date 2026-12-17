using Cavt.Api.Data;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

[ApiController]
[Authorize]
[Route("api/documents")]
public class DocumentsController(AppDbContext db, AuditService audit) : ControllerBase
{
    // Returns 404 (not 403) for restricted documents, so even the existence/title is not revealed.
    [HttpGet("{id:guid}")]
    public async Task<IActionResult> Get(Guid id)
    {
        var doc = await db.Documents.Where(AccessPolicy.CanRead(User.Role()))
            .FirstOrDefaultAsync(d => d.Id == id);
        await audit.LogAsync(User.Name(), "open_document", new { id, found = doc is not null });
        return doc is null ? NotFound() : Ok(doc);
    }
}
