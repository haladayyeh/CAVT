using System.Globalization;
using Cavt.Api.Data;
using Cavt.Api.Models;
using Cavt.Api.Security;
using Microsoft.EntityFrameworkCore;
using Npgsql;
using NpgsqlTypes;

namespace Cavt.Api.Services;

// Hybrid search = keyword (Postgres full text on normalized Arabic/English) + vector (pgvector),
// Keyword part matches ANY word of the question (OR), ranked by how many and how often words match,
// so a dialect word or a typo in one word does not make the whole query miss.
// merged with Reciprocal Rank Fusion. The permission filter is inside the SQL,
// so restricted chunks never leave the database for an unauthorized user.
public class SearchService(AppDbContext db)
{
    const string Select = """
        SELECT c.id, c.document_id, d.title, d.source, d.status, d.classification,
               d.doc_date, d.department, c.page, c.text, c.ocr_confidence
        FROM chunks c JOIN documents d ON d.id = c.document_id
        """;

    const string Filters = $"""
        {AccessPolicy.SqlFilter}
          AND (@source::text IS NULL OR d.source = @source)
          AND (@status::text IS NULL OR d.status = @status)
        """;

    public async Task<List<SearchHit>> SearchAsync(SearchRequest req, string role, string? dept)
    {
        var k = Math.Clamp(req.TopK, 1, 50);
        var keyword = await RunAsync($"""
            {Select}, CAST(replace(plainto_tsquery('simple', ar_normalize(@q))::text, ' & ', ' | ') AS tsquery) query
            WHERE c.tsv @@ query AND {Filters}
            ORDER BY ts_rank(c.tsv, query) DESC LIMIT @k
            """, req, role, dept, k * 2);

        var vector = new List<SearchHit>();
        if (req.Embedding is { Length: > 0 })
            vector = await RunAsync($"""
                {Select}
                WHERE c.embedding IS NOT NULL AND {Filters}
                ORDER BY c.embedding <=> @emb::vector LIMIT @k
                """, req, role, dept, k * 2);

        // Reciprocal Rank Fusion
        var scores = new Dictionary<long, (SearchHit Hit, double Score)>();
        foreach (var list in new[] { keyword, vector })
            for (var i = 0; i < list.Count; i++)
            {
                var h = list[i];
                var add = 1.0 / (60 + i + 1);
                scores[h.ChunkId] = scores.TryGetValue(h.ChunkId, out var cur) ? (cur.Hit, cur.Score + add) : (h, add);
            }

        return scores.Values.OrderByDescending(x => x.Score).Take(k)
            .Select(x => x.Hit with { Score = Math.Round(x.Score, 5) }).ToList();
    }

    async Task<List<SearchHit>> RunAsync(string sql, SearchRequest req, string role, string? dept, int k)
    {
        var conn = (NpgsqlConnection)db.Database.GetDbConnection();
        if (conn.State != System.Data.ConnectionState.Open) await conn.OpenAsync();

        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("q", req.Query);
        cmd.Parameters.AddWithValue("role", role);
        cmd.Parameters.Add(new NpgsqlParameter("dept", NpgsqlDbType.Text) { Value = (object?)dept ?? DBNull.Value });
        cmd.Parameters.AddWithValue("k", k);
        cmd.Parameters.Add(new NpgsqlParameter("source", NpgsqlDbType.Text) { Value = (object?)req.Source ?? DBNull.Value });
        cmd.Parameters.Add(new NpgsqlParameter("status", NpgsqlDbType.Text) { Value = (object?)req.Status ?? DBNull.Value });
        if (req.Embedding is { Length: > 0 })
            cmd.Parameters.AddWithValue("emb",
                "[" + string.Join(",", req.Embedding.Select(f => f.ToString(CultureInfo.InvariantCulture))) + "]");

        var hits = new List<SearchHit>();
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync())
            hits.Add(new SearchHit(
                r.GetInt64(0), r.GetGuid(1), r.GetString(2), r.GetString(3), r.GetString(4), r.GetString(5),
                r.IsDBNull(6) ? null : r.GetFieldValue<DateOnly>(6),
                r.IsDBNull(7) ? null : r.GetString(7),
                r.IsDBNull(8) ? null : r.GetInt32(8),
                r.GetString(9),
                r.IsDBNull(10) ? null : r.GetFloat(10),
                0));
        return hits;
    }
}
