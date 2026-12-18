using System.Globalization;
using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Microsoft.EntityFrameworkCore;
using Npgsql;
using NpgsqlTypes;

namespace Cavt.Api.Services;

// Reads and writes OUR index only (documents + chunks tables). The official sources
// (DIWAN, shared folders) are never written: they stay the system of record.
public class DocumentIndex(AppDbContext db, AiClient ai)
{
    public record ChunkView(long Id, int? Page, string Text, float? OcrConfidence);

    public async Task<List<ChunkView>> ChunksAsync(Guid documentId, int take = 20)
    {
        var conn = await OpenAsync();
        await using var cmd = new NpgsqlCommand(
            "SELECT id, page, text, ocr_confidence FROM chunks WHERE document_id = @id ORDER BY chunk_index LIMIT @take", conn);
        cmd.Parameters.AddWithValue("id", documentId);
        cmd.Parameters.AddWithValue("take", take);
        var list = new List<ChunkView>();
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync())
            list.Add(new(r.GetInt64(0), r.IsDBNull(1) ? null : r.GetInt32(1), r.GetString(2), r.IsDBNull(3) ? null : r.GetFloat(3)));
        return list;
    }

    // The opening text of each document (its first chunk), cut to maxChars. Callers pass only ids they may read.
    public async Task<Dictionary<Guid, string>> ExcerptsAsync(Guid[] ids, int maxChars)
    {
        var result = new Dictionary<Guid, string>();
        if (ids.Length == 0) return result;
        var conn = await OpenAsync();
        await using var cmd = new NpgsqlCommand("""
            SELECT DISTINCT ON (document_id) document_id, text FROM chunks
            WHERE document_id = ANY(@ids) ORDER BY document_id, chunk_index
            """, conn);
        cmd.Parameters.AddWithValue("ids", ids);
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync())
        {
            var text = System.Text.RegularExpressions.Regex.Replace(CutFooter(Body(r.GetString(1))), @"\s+", " ").Trim();
            result[r.GetGuid(0)] = text.Length > maxChars ? text[..maxChars].TrimEnd() + "…" : text;
        }
        return result;
    }

    // Letters open with a letterhead and a subject line; the excerpt starts with what the letter says.
    static string Body(string text)
    {
        foreach (var marker in new[] { "الموضوع:", "Subject:" })
        {
            var i = text.IndexOf(marker, StringComparison.OrdinalIgnoreCase);
            if (i < 0) continue;
            var eol = text.IndexOf('\n', i);
            if (eol > 0 && eol + 1 < text.Length) return text[(eol + 1)..];
        }
        return text;
    }

    // Where the letter body ends: the signature footer and the reference table that follows it.
    static string CutFooter(string text)
    {
        foreach (var marker in new[] { "— وثيقة مصطنعة", "— Synthetic", "(توقيع)", "(Signature" })
        {
            var i = text.IndexOf(marker, StringComparison.OrdinalIgnoreCase);
            if (i > 40) text = text[..i];
        }
        return text;
    }

    // Index health for the admin page.
    public async Task<(long Chunks, long Embedded)> ChunkStatsAsync()
    {
        var conn = await OpenAsync();
        await using var cmd = new NpgsqlCommand("SELECT count(*), count(embedding) FROM chunks", conn);
        await using var r = await cmd.ExecuteReaderAsync();
        await r.ReadAsync();
        return (r.GetInt64(0), r.GetInt64(1));
    }

    public async Task<string> TextAsync(Guid documentId) =>
        string.Join("\n", (await ChunksAsync(documentId, 50)).Select(c => c.Text));

    // Chunks for an uploaded file. Embeddings come from the AI service when it is up (keyword search works without them).
    public async Task<int> AddChunksAsync(Guid documentId, List<(int Page, string Text)> pages, string? lang)
    {
        var pieces = pages.SelectMany(p => TextExtractor.Chunk(p.Text).Select(t => (p.Page, Text: t)))
            .Where(p => p.Text.Length > 0).ToList();
        if (pieces.Count == 0) return 0;
        var vectors = await ai.EmbedAsync(pieces.Select(p => p.Text).ToList());

        var conn = await OpenAsync();
        for (var i = 0; i < pieces.Count; i++)
        {
            await using var cmd = new NpgsqlCommand("""
                INSERT INTO chunks (document_id, chunk_index, page, text, lang, embedding)
                VALUES (@doc, @idx, @page, @text, @lang, @emb::vector)
                """, conn);
            cmd.Parameters.AddWithValue("doc", documentId);
            cmd.Parameters.AddWithValue("idx", i);
            cmd.Parameters.AddWithValue("page", pieces[i].Page);
            cmd.Parameters.AddWithValue("text", pieces[i].Text);
            cmd.Parameters.Add(new NpgsqlParameter("lang", NpgsqlDbType.Text) { Value = (object?)lang ?? DBNull.Value });
            var v = vectors is { } vs && vs.Count == pieces.Count && vs[i].Length == 1024
                ? "[" + string.Join(",", vs[i].Select(f => f.ToString(CultureInfo.InvariantCulture))) + "]" : null;
            cmd.Parameters.Add(new NpgsqlParameter("emb", NpgsqlDbType.Text) { Value = (object?)v ?? DBNull.Value });
            await cmd.ExecuteNonQueryAsync();
        }
        return pieces.Count;
    }

    // Follow-up radar (use case 04), already filtered for the user.
    // Incoming letters with no recorded reply, plus outgoing requests marked as waiting for an answer.
    // reply_status NULL = we cannot tell from the data: the item is shown as "uncertain", never as a fact.
    public record Followup(Document Document, string Certainty, bool LowOcr, bool Overdue, int? DaysLeft);

    public async Task<List<Followup>> FollowupsAsync(string role, string? dept, string? correspondent)
    {
        var q = db.Documents.Where(AccessPolicy.CanRead(role, dept))
            .Where(d => d.Source == "diwan" &&
                        ((d.Direction == "incoming" && (d.ReplyStatus == "pending" || d.ReplyStatus == null)) ||
                         (d.Direction == "outgoing" && d.ReplyStatus == "pending")));
        if (!string.IsNullOrWhiteSpace(correspondent))
            q = q.Where(d => d.Correspondent != null && d.Correspondent.Contains(correspondent));

        var today = DateOnly.FromDateTime(DateTime.UtcNow);
        var items = await q.OrderBy(d => d.DueDate == null).ThenBy(d => d.DueDate).ThenBy(d => d.DocDate).ToListAsync();
        return items.Select(d => new Followup(
            d,
            d.ReplyStatus == "pending" ? "confirmed_pending" : "uncertain_status",
            d.OcrConfidence is < 0.6f,
            d.DueDate is not null && d.DueDate < today,
            d.DueDate is { } due ? due.DayNumber - today.DayNumber : null)).ToList();
    }

    async Task<NpgsqlConnection> OpenAsync()
    {
        var conn = (NpgsqlConnection)db.Database.GetDbConnection();
        if (conn.State != System.Data.ConnectionState.Open) await conn.OpenAsync();
        return conn;
    }
}
