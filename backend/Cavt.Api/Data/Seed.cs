using Cavt.Api.Models;
using Cavt.Api.Security;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Data;

// The 8 test users of the CAVT dataset (CAVT_Dummy_Dataset/users.csv, U1..U8). Every password is "demo123".
// Departments use the English keys of manifest.csv (department_en), the same values as documents.department.
public static class Seed
{
    public static readonly (string Username, string DisplayName, string Role, string? Dept, string DatasetId)[] Users =
    [
        ("sara",  "سارة · Sara",  "employee", "HR",          "U1"),
        ("ahmad", "أحمد · Ahmad", "manager",  "HR",          "U2"),
        ("laith", "ليث · Laith",  "employee", "Finance",     "U3"),
        ("hala",  "هالة · Hala",  "manager",  "Procurement", "U4"),
        ("omar",  "عمر · Omar",   "student",  null,          "U5"),
        ("dima",  "ديما · Dima",  "admin",    null,          "U6"),
        ("rana",  "رنا · Rana",   "employee", "Training",    "U7"),
        ("noor",  "نور · Noor",   "employee", "Programs",    "U8"),
    ];

    public static async Task RunAsync(IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();

        // A database seeded with the old demo roles (procurement, hr, ...) is reset to the dataset's users.
        var old = await db.Users.Where(u => !AccessPolicy.Roles.Contains(u.Role)).ToListAsync();
        db.Users.RemoveRange(old);

        var hasher = new PasswordHasher<User>();
        var existing = await db.Users.Select(u => u.Username).ToListAsync();
        foreach (var (username, name, role, dept, _) in Users.Where(u => !existing.Contains(u.Username)))
        {
            var u = new User { Username = username, DisplayName = name, Role = role, Department = dept };
            u.PasswordHash = hasher.HashPassword(u, "demo123");
            db.Users.Add(u);
        }
        await db.SaveChangesAsync();
    }
}
