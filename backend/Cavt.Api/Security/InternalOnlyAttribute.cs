using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace Cavt.Api.Security;

// Endpoints under /internal are only for the Python AI service.
// It must send X-Internal-Key AND forward the user's JWT, so every call is still scoped to that user.
[AttributeUsage(AttributeTargets.Class | AttributeTargets.Method)]
public class InternalOnlyAttribute : Attribute, IAuthorizationFilter
{
    public void OnAuthorization(AuthorizationFilterContext ctx)
    {
        var expected = ctx.HttpContext.RequestServices.GetRequiredService<IConfiguration>()["Internal:Key"];
        var sent = ctx.HttpContext.Request.Headers["X-Internal-Key"].ToString();
        if (string.IsNullOrEmpty(expected) || sent != expected)
            ctx.Result = new NotFoundResult();
    }
}
