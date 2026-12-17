using System.Net.Http.Headers;
using Cavt.Api.Models;

namespace Cavt.Api.Services;

// Calls the Python AI service. The user's JWT is forwarded so the AI service
// can call back into /internal/* and get ONLY what this user is allowed to see.
public class AiClient(HttpClient http)
{
    public async Task<ChatResponse> ChatAsync(ChatRequest req, string userJwt, string username, string role)
    {
        using var msg = new HttpRequestMessage(HttpMethod.Post, "/chat")
        {
            Content = JsonContent.Create(new { message = req.Message, history = req.History ?? [], username, role }),
        };
        msg.Headers.Authorization = new AuthenticationHeaderValue("Bearer", userJwt);

        var res = await http.SendAsync(msg);
        res.EnsureSuccessStatusCode();
        return await res.Content.ReadFromJsonAsync<ChatResponse>()
               ?? new ChatResponse("", [], ["ai_service_error"], []);
    }
}
