using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

// Administration: users, roles, departments and system health. Admin only.
// A role or department change takes effect at once: every request re-checks the token against the users table
// (Program.cs, OnTokenValidated), so an old token cannot keep rights that were taken away.
[ApiController]
[Authorize(Roles = "admin")]
[Route("api/admin")]
public class AdminController(AppDbContext db, DocumentIndex index, AiClient ai, AuditService audit) : ControllerBase
{
    public static readonly string[] Departments =
        ["Procurement", "HR", "Finance", "Programs", "Training", "StudentAffairs", "QualityAssurance", "IT", "DirectorGeneralOffice"];

    public record UserRequest(string? Username, string? DisplayName, string? Role, string? Department, string? Password);

    [HttpGet("users")]
    public async Task<IActionResult> Users()
    {
        var users = await db.Users.OrderBy(u => u.Id)
            .Select(u => new { u.Id, u.Username, u.DisplayName, u.Role, u.Department }).ToListAsync();
        var lastLogin = await db.AuditLog.Where(a => a.Action == "login")
            .GroupBy(a => a.Username).Select(g => new { username = g.Key, at = g.Max(a => a.At) }).ToListAsync();
        return Ok(new
        {
            departments = Departments,
            roles = AccessPolicy.Roles,
            users = users.Select(u => new
            {
                u.Id, u.Username, u.DisplayName, u.Role, u.Department,
                lastLogin = lastLogin.FirstOrDefault(l => l.username == u.Username)?.at,
            }),
        });
    }

    [HttpPost("users")]
    public async Task<IActionResult> Create(UserRequest req)
    {
        var username = req.Username?.Trim().ToLowerInvariant() ?? "";
        if (!System.Text.RegularExpressions.Regex.IsMatch(username, "^[a-z][a-z0-9._-]{1,31}$"))
            return BadRequest(new { error = "Username: 2 to 32 characters, lower-case letters, digits, dot, dash or underscore" });
        if (await db.Users.AnyAsync(u => u.Username == username)) return Conflict(new { error = "This username is taken" });
        if (Validate(req.Role, req.Department, req.DisplayName) is { } error) return BadRequest(new { error });
        if (req.Password is null || req.Password.Length < 8 || req.Password.Length > 128)
            return BadRequest(new { error = "Password: 8 to 128 characters" });

        var user = new User { Username = username, DisplayName = req.DisplayName!.Trim(), Role = req.Role!, Department = Dept(req) };
        user.PasswordHash = new PasswordHasher<User>().HashPassword(user, req.Password);
        db.Users.Add(user);
        await db.SaveChangesAsync();
        await audit.LogAsync(User.Name(), "user_created", new { user.Username, user.Role, user.Department });
        return Ok(new { user.Id, user.Username, user.DisplayName, user.Role, user.Department });
    }

    // Change display name, role, department, and optionally set a new password.
    [HttpPut("users/{id:int}")]
    public async Task<IActionResult> Update(int id, UserRequest req)
    {
        var user = await db.Users.FindAsync(id);
        if (user is null) return NotFound();
        if (Validate(req.Role, req.Department, req.DisplayName) is { } error) return BadRequest(new { error });

        var isSelf = user.Username == User.Name();
        if (isSelf && req.Role != "admin")
            return BadRequest(new { error = "You cannot remove your own admin role" });
        if (user.Role == "admin" && req.Role != "admin" && await db.Users.CountAsync(u => u.Role == "admin") == 1)
            return BadRequest(new { error = "At least one admin must remain" });
        if (req.Password is { Length: > 0 } && (req.Password.Length < 8 || req.Password.Length > 128))
            return BadRequest(new { error = "Password: 8 to 128 characters" });

        var before = new { user.Role, user.Department, user.DisplayName };
        user.DisplayName = req.DisplayName!.Trim();
        user.Role = req.Role!;
        user.Department = Dept(req);
        var passwordReset = req.Password is { Length: > 0 };
        if (passwordReset) user.PasswordHash = new PasswordHasher<User>().HashPassword(user, req.Password!);
        await db.SaveChangesAsync();

        // The audit row records what changed, never the password.
        await audit.LogAsync(User.Name(), "user_updated", new
        {
            user.Username, before, after = new { user.Role, user.Department, user.DisplayName }, passwordReset,
        });
        return Ok(new { user.Id, user.Username, user.DisplayName, user.Role, user.Department });
    }

    [HttpGet("system")]
    public async Task<IActionResult> SystemStatus()
    {
        var (aiUp, aiMs) = await ai.HealthAsync();
        var (chunks, embedded) = await index.ChunkStatsAsync();
        var since = DateTime.UtcNow.AddHours(-24);
        return Ok(new
        {
            ai = new { up = aiUp, ms = aiMs },
            documents = await db.Documents.CountAsync(),
            unclassified = await db.Documents.CountAsync(d => d.ClassificationLevel == null || d.Department == null),
            chunks,
            embedded,
            users = await db.Users.CountAsync(),
            pendingActions = await db.PendingActions.CountAsync(a => a.Status == "pending"),
            last24h = new
            {
                logins = await db.AuditLog.CountAsync(a => a.At >= since && a.Action == "login"),
                failedLogins = await db.AuditLog.CountAsync(a => a.At >= since && a.Action == "login_failed"),
                questions = await db.AuditLog.CountAsync(a => a.At >= since && a.Action == "chat"),
            },
        });
    }

    static string? Validate(string? role, string? department, string? displayName)
    {
        if (string.IsNullOrWhiteSpace(displayName) || displayName.Trim().Length > 80) return "Display name: 1 to 80 characters";
        if (role is null || !AccessPolicy.Roles.Contains(role)) return "Unknown role";
        if (role is "manager" or "employee" && (department is null || !Departments.Contains(department)))
            return "Managers and employees need a department";
        if (department is not null && !Departments.Contains(department)) return "Unknown department";
        return null;
    }

    // Admins and students have no department in the dataset's rules.
    static string? Dept(UserRequest req) => req.Role is "manager" or "employee" ? req.Department : null;
}
