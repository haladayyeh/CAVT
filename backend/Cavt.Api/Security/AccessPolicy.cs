using System.Linq.Expressions;
using System.Security.Claims;
using Cavt.Api.Models;

namespace Cavt.Api.Security;

// THE single place that decides who can see a document.
// Keep the SQL version and the LINQ version identical.
public static class AccessPolicy
{
    public static readonly string[] ReviewerRoles = ["admin", "records_officer"];

    // Used in raw SQL. Expects table alias "d" and a parameter @role.
    public const string SqlFilter =
        "(@role = 'admin' OR d.classification = 'public' OR @role = ANY(d.allowed_roles))";

    // Used with EF Core queries.
    public static Expression<Func<Document, bool>> CanRead(string role) =>
        d => role == "admin" || d.Classification == "public" || d.AllowedRoles.Contains(role);
}

public static class ClaimsExtensions
{
    public static string Name(this ClaimsPrincipal u) => u.FindFirstValue(ClaimTypes.Name) ?? "unknown";
    public static string Role(this ClaimsPrincipal u) => u.FindFirstValue(ClaimTypes.Role) ?? "none";
    public static string? Department(this ClaimsPrincipal u) => u.FindFirstValue("department");
}
