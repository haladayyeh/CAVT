using System.Text;
using System.Threading.RateLimiting;
using Microsoft.AspNetCore.RateLimiting;
using Cavt.Api.Data;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;

var builder = WebApplication.CreateBuilder(args);
var cfg = builder.Configuration;

// Refuse to start outside Development with a missing, short or sample secret.
foreach (var (name, minLength) in new[] { ("Jwt:Key", 32), ("Internal:Key", 16) })
{
    var value = cfg[name] ?? "";
    var weak = value.Length < minLength || value.Contains("change-me") || value.StartsWith("dev-");
    if (weak && !builder.Environment.IsDevelopment())
        throw new InvalidOperationException($"{name} is missing, shorter than {minLength} characters or a sample value. Set it in .env.");
}

builder.Services.AddDbContext<AppDbContext>(o => o.UseNpgsql(cfg.GetConnectionString("Db")));
builder.Services.AddSingleton<JwtService>();
builder.Services.AddScoped<AuditService>();
builder.Services.AddScoped<SearchService>();
builder.Services.AddScoped<DocumentIndex>();
builder.Services.AddSingleton<PartnerDirectory>();
builder.Services.AddSingleton<FilingService>();
builder.Services.AddHttpClient<AiClient>(c =>
{
    c.BaseAddress = new Uri(cfg["Ai:BaseUrl"]!);
    c.Timeout = TimeSpan.FromSeconds(90);
});

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(o =>
    {
        o.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = false,
            ValidateAudience = false,
            ValidateLifetime = true,
            ClockSkew = TimeSpan.FromMinutes(1),
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(cfg["Jwt:Key"]!)),
        };
        // A token is only as good as the user's current row: if an admin changed the role or department,
        // or removed the user, the old token stops working at once instead of at expiry.
        o.Events = new JwtBearerEvents
        {
            OnTokenValidated = async ctx =>
            {
                var p = ctx.Principal!;
                var db = ctx.HttpContext.RequestServices.GetRequiredService<AppDbContext>();
                var name = p.Name();
                var user = await db.Users.AsNoTracking().Where(u => u.Username == name)
                    .Select(u => new { u.Role, u.Department }).FirstOrDefaultAsync();
                if (user is null || user.Role != p.Role() || user.Department != p.Department())
                    ctx.Fail("user changed");
            },
        };
    });
builder.Services.AddAuthorization();
// Plain empty 404/403 bodies: a ProblemDetails body carries a per-request traceId, so the answer for a
// restricted document would differ from the answer for a missing one. Identical answers hide existence.
builder.Services.AddControllers().ConfigureApiBehaviorOptions(o => o.SuppressMapClientErrors = true);
builder.Services.AddOpenApi();
builder.Services.AddProblemDetails();

// Rate limits: login per client address (brute force), chat and uploads per user (protects the local LLM).
builder.Services.AddRateLimiter(o =>
{
    o.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    o.AddPolicy("login", ctx => RateLimitPartition.GetFixedWindowLimiter(
        ctx.Connection.RemoteIpAddress?.ToString() ?? "unknown",
        _ => new FixedWindowRateLimiterOptions { PermitLimit = cfg.GetValue("RateLimits:LoginPerMinute", 10), Window = TimeSpan.FromMinutes(1) }));
    o.AddPolicy("ai", ctx => RateLimitPartition.GetFixedWindowLimiter(
        ctx.User.Identity?.Name ?? ctx.Connection.RemoteIpAddress?.ToString() ?? "unknown",
        _ => new FixedWindowRateLimiterOptions { PermitLimit = cfg.GetValue("RateLimits:AiPerMinute", 30), Window = TimeSpan.FromMinutes(1) }));
});
builder.Services.AddCors(o => o.AddDefaultPolicy(p =>
    p.WithOrigins(cfg["Cors:Origin"] ?? "http://localhost:5173").AllowAnyHeader().AllowAnyMethod()
     .WithExposedHeaders("X-Response-Time-Ms")));

var app = builder.Build();

// Unhandled errors: logged with details on the server, a plain 500 to the client (no stack trace outside Development).
if (!app.Environment.IsDevelopment()) app.UseExceptionHandler();
app.Use(async (ctx, next) =>
{
    ctx.Response.Headers["X-Content-Type-Options"] = "nosniff";
    ctx.Response.Headers["Referrer-Policy"] = "no-referrer";
    ctx.Response.Headers["X-Frame-Options"] = "DENY";
    await next();
});

app.MapOpenApi();                 // contract for the AI team: GET /openapi/v1.json
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.UseRateLimiter();
app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

await Seed.RunAsync(app.Services);
app.Run();
