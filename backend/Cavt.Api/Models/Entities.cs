using System.Text.Json.Serialization;

namespace Cavt.Api.Models;

// Tables are created by db/init.sql. These classes only map to them (no EF migrations).

public class User
{
    public int Id { get; set; }
    public string Username { get; set; } = "";
    public string DisplayName { get; set; } = "";
    public string PasswordHash { get; set; } = "";
    public string Role { get; set; } = "";               // admin | manager | employee | student
    public string? Department { get; set; }              // English key, e.g. "Procurement"
}

public class Document
{
    public Guid Id { get; set; }
    public string Source { get; set; } = "";
    public string? ExternalRef { get; set; }
    public string Title { get; set; } = "";
    public string? Lang { get; set; }
    public string? Department { get; set; }
    public string? FolderPath { get; set; }
    public string? DocType { get; set; }
    public string Status { get; set; } = "unknown";
    public string? VersionGroup { get; set; }
    public string? VersionLabel { get; set; }
    public Guid? SupersedesId { get; set; }
    public DateOnly? DocDate { get; set; }
    public short? ClassificationLevel { get; set; }      // 0 public, 1 internal, 2 confidential, 3 restricted, null = not classified
    public string Classification { get; set; } = "internal";   // display label only
    public string[] AllowedRoles { get; set; } = [];           // legacy, not used for access
    public string? Owner { get; set; }
    public string[] Tags { get; set; } = [];
    public string? UploadedBy { get; set; }
    public string? Correspondent { get; set; }
    public string? Direction { get; set; }
    public string? ReplyStatus { get; set; }
    public DateOnly? DueDate { get; set; }
    [JsonIgnore] public string? FilePath { get; set; }       // server path: never sent to clients
    public float? OcrConfidence { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class PendingAction
{
    public long Id { get; set; }
    public string Type { get; set; } = "";
    public Guid? DocumentId { get; set; }
    public string Payload { get; set; } = "{}";
    public string? FinalPayload { get; set; }
    public string ProposedBy { get; set; } = "";
    public string Status { get; set; } = "pending";
    public string? Reviewer { get; set; }
    public string? ReviewNote { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ReviewedAt { get; set; }
}

public class AuditEntry
{
    public long Id { get; set; }
    public DateTime At { get; set; } = DateTime.UtcNow;
    public string Username { get; set; } = "";
    public string Action { get; set; } = "";
    public string? Details { get; set; }
}
