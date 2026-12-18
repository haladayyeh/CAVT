using System.Text.Json;
using Cavt.Api.Data;
using Cavt.Api.Models;

namespace Cavt.Api.Services;

public class AuditService(AppDbContext db)
{
    public async Task LogAsync(string username, string action, object? details = null)
    {
        db.AuditLog.Add(new AuditEntry
        {
            Username = username,
            Action = action,
            Details = details is null ? null : JsonSerializer.Serialize(details, Json.Options),
        });
        await db.SaveChangesAsync();
    }
}
