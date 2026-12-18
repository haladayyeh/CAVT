using System.Linq.Expressions;
using System.Security.Claims;
using Cavt.Api.Models;

namespace Cavt.Api.Security;

// THE single place that decides who can see a document. Rules (CAVT dataset README, section 3):
//   admin                         -> everything
//   not classified (no level or no department) -> admin only
//   draft                         -> owning department + admin only (on top of the level rule)
//   level 0 public                -> everyone, students included
//   level 1 internal              -> all staff (employees and managers), not students
//   level 2 confidential          -> staff of the owning department
//   level 3 restricted            -> manager of the owning department
// Keep the SQL version and the LINQ version identical. tests/security/check_access.py checks both
// against CAVT_*/_answer_key/expected_access.csv for every user and every document.
public static class AccessPolicy
{
    public static readonly string[] Roles = ["admin", "manager", "employee", "student"];
    public static readonly string[] StaffRoles = ["manager", "employee"];

    // Used in raw SQL. Expects table alias "d" and text parameters @role and @dept (dept may be NULL).
    public const string SqlFilter = """
        (@role = 'admin' OR (
            d.classification_level IS NOT NULL AND d.department IS NOT NULL
            AND (d.status <> 'draft' OR (@dept::text IS NOT NULL AND d.department = @dept::text))
            AND (d.classification_level = 0
                 OR (d.classification_level = 1 AND @role IN ('manager', 'employee'))
                 OR (d.classification_level = 2 AND @role IN ('manager', 'employee')
                     AND @dept::text IS NOT NULL AND d.department = @dept::text)
                 OR (d.classification_level = 3 AND @role = 'manager'
                     AND @dept::text IS NOT NULL AND d.department = @dept::text))))
        """;

    // Used with EF Core queries.
    public static Expression<Func<Document, bool>> CanRead(string role, string? dept)
    {
        var staff = role is "manager" or "employee";
        var manager = role == "manager";
        var hasDept = dept != null;
        return d => role == "admin" || (
            d.ClassificationLevel != null && d.Department != null
            && (d.Status != "draft" || (hasDept && d.Department == dept))
            && (d.ClassificationLevel == 0
                || (d.ClassificationLevel == 1 && staff)
                || (d.ClassificationLevel == 2 && staff && hasDept && d.Department == dept)
                || (d.ClassificationLevel == 3 && manager && hasDept && d.Department == dept)));
    }

    public static Expression<Func<Document, bool>> CanRead(ClaimsPrincipal u) => CanRead(u.Role(), u.Department());

    // Who may approve a filing proposal: admin always; a manager only for proposals into their own department
    // (the classification guide: "nothing is filed or moved without the named owner's approval").
    public static bool CanReview(ClaimsPrincipal u, string? targetDepartment) =>
        u.Role() == "admin" || (u.Role() == "manager" && u.Department() is { } d && d == targetDepartment);

    public static bool IsAdmin(ClaimsPrincipal u) => u.Role() == "admin";
}

public static class ClaimsExtensions
{
    public static string Name(this ClaimsPrincipal u) => u.FindFirstValue(ClaimTypes.Name) ?? "unknown";
    public static string Role(this ClaimsPrincipal u) => u.FindFirstValue(ClaimTypes.Role) ?? "none";
    public static string? Department(this ClaimsPrincipal u) => u.FindFirstValue("department");
}
