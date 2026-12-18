using System.Text.Encodings.Web;
using System.Text.Json;

namespace Cavt.Api.Services;

// camelCase + Arabic stored as readable text (not \u escapes) in jsonb columns and the audit log.
public static class Json
{
    public static readonly JsonSerializerOptions Options = new(JsonSerializerOptions.Web)
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };
}
