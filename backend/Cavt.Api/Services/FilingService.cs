using System.Text.Json;
using System.Text.RegularExpressions;

namespace Cavt.Api.Services;

// Filing suggestion (use case 03) from the documentation classification guide (D77).
// Deterministic and explainable: it quotes the guide line it used and the words that matched,
// so the reviewer can see why, and override it before approving. Nothing is moved by this class.
public partial class FilingService
{
    public record Rule(string Id, string GuideLine, string Folder, string? Department, string Owner,
                       int? Level, string[] Tags, string[] Keywords, string[]? Requires);
    record RuleFile(string Guide, string GeneralRule, List<Rule> Rules);

    public record Suggestion(
        string? RuleId, string SuggestedFolder, string? Department, string? Owner, int? Level, string[] Tags,
        string Reason, string? GuideLine, string Guide, string[] MatchedKeywords, double Confidence,
        List<Alternative> Alternatives, bool NeedsOcr);
    public record Alternative(string RuleId, string Folder, string? Department, double Score);

    readonly RuleFile rules;

    public FilingService(IWebHostEnvironment env)
    {
        var path = Path.Combine(env.ContentRootPath, "Data", "filing-rules.json");
        rules = JsonSerializer.Deserialize<RuleFile>(File.ReadAllText(path), JsonSerializerOptions.Web)!;
    }

    public IReadOnlyList<Rule> Rules => rules.Rules;

    public Suggestion Suggest(string title, string text, bool needsOcr = false)
    {
        var t = " " + Normalize(title) + " ";
        var body = " " + Normalize(text.Length > 20000 ? text[..20000] : text) + " ";

        var scored = rules.Rules.Select(r =>
        {
            var matched = new List<string>();
            double score = 0;
            foreach (var k in r.Keywords.Select(Normalize).Distinct())
            {
                var inTitle = Contains(t, k);
                var inBody = Contains(body, k);
                if (!inTitle && !inBody) continue;
                matched.Add(k);
                score += (inTitle ? 3 : 0) + (inBody ? 1 : 0);
            }
            if (r.Requires is { Length: > 0 } && !r.Requires.Select(Normalize).Any(k => Contains(t, k) || Contains(body, k)))
                score /= 2;
            return (Rule: r, Score: score, Matched: matched);
        }).OrderByDescending(x => x.Score).ToList();

        var best = scored[0];
        var second = scored.Count > 1 ? scored[1].Score : 0;
        var alternatives = scored.Skip(1).Where(x => x.Score > 0).Take(2)
            .Select(x => new Alternative(x.Rule.Id, x.Rule.Folder, x.Rule.Department, Math.Round(x.Score, 1))).ToList();

        if (best.Score == 0)
            return new(null, "SharedFolders/_PendingReview", null, null, null, [],
                "No rule of the classification guide matches this document. A reviewer must classify it by hand.",
                null, rules.Guide, [], 0, alternatives, needsOcr);

        var confidence = best.Score / (best.Score + second) * Math.Min(1.0, best.Score / 6.0);
        if (needsOcr) confidence *= 0.6;       // only the title was readable
        var r = best.Rule;
        return new(r.Id, r.Folder, r.Department, r.Owner, r.Level, r.Tags,
            $"Classification guide: «{r.GuideLine}» Matched: {string.Join(", ", best.Matched)}. {rules.GeneralRule}",
            r.GuideLine, rules.Guide, best.Matched.ToArray(), Math.Round(Math.Min(confidence, 0.97), 2), alternatives, needsOcr);
    }

    static bool Contains(string haystack, string keyword) =>
        haystack.Contains(" " + keyword + " ") || haystack.Contains(" " + keyword)   // word start (Arabic prefixes stay attached at the end)
        || haystack.Contains(" ال" + keyword) || haystack.Contains(" و" + keyword) || haystack.Contains(" ب" + keyword);

    // Same normalization as db/init.sql ar_normalize() and ai-service/app/normalize.py.
    public static string Normalize(string s)
    {
        s = (s ?? "").Normalize(System.Text.NormalizationForm.FormKC).ToLowerInvariant();
        s = Marks().Replace(s, "");
        var map = new Dictionary<char, char>
        {
            ['أ'] = 'ا', ['إ'] = 'ا', ['آ'] = 'ا', ['ٱ'] = 'ا', ['ى'] = 'ي', ['ة'] = 'ه', ['ؤ'] = 'و', ['ئ'] = 'ي',
        };
        var chars = s.Select(c => map.TryGetValue(c, out var m) ? m
            : c is >= '٠' and <= '٩' ? (char)('0' + (c - '٠'))
            : c is >= '۰' and <= '۹' ? (char)('0' + (c - '۰')) : c).ToArray();
        s = new string(chars).Replace("ء", "").Replace("وو", "و");
        s = NonWord().Replace(s, " ");
        return Spaces().Replace(s, " ").Trim();
    }

    [GeneratedRegex("[\u064B-\u065F\u0670\u0640\u200E\u200F\u202A-\u202E\u2066-\u2069]")] private static partial Regex Marks();
    [GeneratedRegex(@"[^\p{L}\p{N}]+")] private static partial Regex NonWord();
    [GeneratedRegex(@"\s+")] private static partial Regex Spaces();
}
