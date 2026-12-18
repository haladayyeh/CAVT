using System.Net.Http.Headers;
using Cavt.Api.Models;

namespace Cavt.Api.Services;

// Calls the Python AI service. The user's JWT is forwarded so the AI service
// can call back into /internal/* and get ONLY what this user is allowed to see.
public class AiClient(HttpClient http)
{
    public async Task<ChatResponse> ChatAsync(ChatRequest req, string userJwt, string username, string role, string? department)
    {
        using var msg = new HttpRequestMessage(HttpMethod.Post, "/chat")
        {
            Content = JsonContent.Create(new { message = req.Message, history = req.History ?? [], username, role, department }),
        };
        msg.Headers.Authorization = new AuthenticationHeaderValue("Bearer", userJwt);

        var res = await http.SendAsync(msg);
        res.EnsureSuccessStatusCode();
        return await res.Content.ReadFromJsonAsync<ChatResponse>()
               ?? new ChatResponse("", [], ["ai_service_error"], []);
    }

    // Best effort: vectors for newly uploaded text, so it is found by meaning as well as by keyword.
    public async Task<List<float[]>?> EmbedAsync(List<string> texts)
    {
        try
        {
            var res = await http.PostAsJsonAsync("/embed", new { texts });
            if (!res.IsSuccessStatusCode) return null;
            var body = await res.Content.ReadFromJsonAsync<EmbedResponse>();
            return body?.Vectors;
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { return null; }
    }

    // For the admin page: is the AI service reachable, and how long did it take to answer.
    public async Task<(bool Up, long Ms)> HealthAsync()
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(3));
            var res = await http.GetAsync("/health", cts.Token);
            return (res.IsSuccessStatusCode, sw.ElapsedMilliseconds);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { return (false, sw.ElapsedMilliseconds); }
    }

    record EmbedResponse(List<float[]> Vectors);
}
