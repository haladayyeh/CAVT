using System.Text;
using Cavt.Api.Data;
using Cavt.Api.Security;
using Cavt.Api.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;

var builder = WebApplication.CreateBuilder(args);
var cfg = builder.Configuration;

builder.Services.AddDbContext<AppDbContext>(o => o.UseNpgsql(cfg.GetConnectionString("Db")));
builder.Services.AddSingleton<JwtService>();
builder.Services.AddScoped<AuditService>();
builder.Services.AddScoped<SearchService>();
builder.Services.AddScoped<DocumentIndex>();
builder.Services.AddSingleton<FilingService>();
builder.Services.AddHttpClient<AiClient>(c =>
{
    c.BaseAddress = new Uri(cfg["Ai:BaseUrl"]!);
    c.Timeout = TimeSpan.FromSeconds(90);
});

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(o => o.TokenValidationParameters = new TokenValidationParameters
    {
        ValidateIssuer = false,
        ValidateAudience = false,
        ValidateLifetime = true,
        IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(cfg["Jwt:Key"]!)),
    });
builder.Services.AddAuthorization();
// Plain empty 404/403 bodies: a ProblemDetails body carries a per-request traceId, so the answer for a
// restricted document would differ from the answer for a missing one. Identical answers hide existence.
builder.Services.AddControllers().ConfigureApiBehaviorOptions(o => o.SuppressMapClientErrors = true);
builder.Services.AddOpenApi();
builder.Services.AddCors(o => o.AddDefaultPolicy(p =>
    p.WithOrigins(cfg["Cors:Origin"] ?? "http://localhost:5173").AllowAnyHeader().AllowAnyMethod()
     .WithExposedHeaders("X-Response-Time-Ms")));

var app = builder.Build();

app.MapOpenApi();                 // contract for the AI team: GET /openapi/v1.json
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

await Seed.RunAsync(app.Services);
app.Run();
