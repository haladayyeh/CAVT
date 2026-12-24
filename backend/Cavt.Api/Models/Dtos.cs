namespace Cavt.Api.Models;

// ---- Public API (React UI) ----
public record LoginRequest(string Username, string Password);
public record LoginResponse(string Token, string Username, string DisplayName, string Role, string? Department);

public record ChatTurn(string Role, string Content);                 // role: user | assistant
public record ChatRequest(string Message, List<ChatTurn>? History);

public record Citation(Guid DocumentId, string Title, long? ChunkId, int? Page, string? Snippet, string? Status);
public record ChatResponse(
    string Answer,
    List<Citation> Citations,
    List<string> Flags,              // e.g. "no_evidence", "conflict", "low_ocr_confidence", "superseded_source"
    List<long> ProposedActionIds);   // simulated writes waiting for human approval

public record ReviewRequest(string? Note, System.Text.Json.JsonElement? OverridePayload);

// ---- Internal API (Python AI service) ----
public record SearchRequest(string Query, float[]? Embedding, int TopK = 8, string? Source = null, string? Status = null);
public record SearchHit(
    long ChunkId, Guid DocumentId, string Title, string Source, string Status,
    string Classification, DateOnly? DocDate, string? Department, int? Page, string Text, float? OcrConfidence, double Score);

public record ProposeActionRequest(string Type, Guid? DocumentId, System.Text.Json.JsonElement Payload);

public record FilingSuggestRequest(string? Title, string? Text);

// Reviewer's final decision for a filing proposal (approve as is, or override any field).
public record FilingDecision(string? SuggestedFolder, string? Department, string? Owner, int? Level, string[]? Tags);
