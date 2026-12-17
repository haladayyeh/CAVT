using Cavt.Api.Models;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Data;

// Demo users (synthetic). Every password is "demo123".
public static class Seed
{
    public static async Task RunAsync(IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        if (await db.Users.AnyAsync()) return;

        var hasher = new PasswordHasher<User>();
        (string user, string name, string role, string? dept)[] demo =
        [
            ("admin",       "System Admin",       "admin",           null),
            ("records",     "Records Officer",    "records_officer", "Documentation"),
            ("procurement", "Procurement Staff",  "procurement",     "Procurement"),
            ("hr",          "HR Staff",           "hr",              "Human Resources"),
            ("training",    "Training Staff",     "training",        "Training"),
            ("staff",       "General Staff",      "staff",           null),
        ];
        foreach (var (user, name, role, dept) in demo)
        {
            var u = new User { Username = user, DisplayName = name, Role = role, Department = dept };
            u.PasswordHash = hasher.HashPassword(u, "demo123");
            db.Users.Add(u);
        }
        await db.SaveChangesAsync();
    }
}
