namespace Cavt.Api.Models;

// Tables are created by db/init.sql. These classes only map to them (no EF migrations).

public class User
{
    public int Id { get; set; }
    public string Username { get; set; } = "";
    public string DisplayName { get; set; } = "";
    public string PasswordHash { get; set; } = "";
    public string Role { get; set; } = "";
    public string? Department { get; set; }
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
    public string Classification { get; set; } = "internal";
    public string[] AllowedRoles { get; set; } = [];
    public string? Correspondent { get; set; }
    public string? Direction { get; set; }
    public string? ReplyStatus { get; set; }
    public DateOnly? DueDate { get; set; }
    public string? FilePath { get; set; }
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
