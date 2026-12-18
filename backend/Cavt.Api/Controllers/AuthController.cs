using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Controllers;

[ApiController]
[Route("api/auth")]
public class AuthController(AppDbContext db, JwtService jwt, AuditService audit) : ControllerBase
{
    [HttpPost("login")]
    [EnableRateLimiting("login")]
    public async Task<ActionResult<LoginResponse>> Login(LoginRequest req)
    {
        if (string.IsNullOrWhiteSpace(req.Username) || string.IsNullOrEmpty(req.Password) || req.Username.Length > 64 || req.Password.Length > 128)
            return BadRequest(new { error = "Username and password are required" });
        var username = req.Username.Trim().ToLowerInvariant();
        var user = await db.Users.FirstOrDefaultAsync(u => u.Username == username);
        if (user is null ||
            new PasswordHasher<User>().VerifyHashedPassword(user, user.PasswordHash, req.Password) == PasswordVerificationResult.Failed)
        {
            await audit.LogAsync(username, "login_failed");                 // same answer whether the user exists or not
            return Unauthorized(new { error = "Wrong username or password" });
        }

        await audit.LogAsync(user.Username, "login");
        return new LoginResponse(jwt.CreateToken(user), user.Username, user.DisplayName, user.Role, user.Department);
    }

    // Demo only: lets the UI show a "switch user" list so judges can test permissions quickly.
    [HttpGet("demo-users")]
    public async Task<IActionResult> DemoUsers() =>
        Ok(await db.Users.OrderBy(u => u.Id).Select(u => new { u.Username, u.DisplayName, u.Role, u.Department }).ToListAsync());

    [Authorize]
    [HttpPost("logout")]
    public async Task<IActionResult> Logout()
    {
        await audit.LogAsync(User.Name(), "logout");
        return NoContent();
    }

    [Authorize]
    [HttpGet("me")]
    public IActionResult Me() => Ok(new { username = User.Name(), role = User.Role(), department = User.Department() });
}
