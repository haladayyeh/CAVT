using System.IO.Compression;
using System.Text;
using System.Xml.Linq;
using UglyToad.PdfPig;

namespace Cavt.Api.Services;

// Text from an uploaded file, page by page. Word (.docx), text PDF and plain text.
// A scanned PDF has no text layer: it comes back empty with NeedsOcr = true, and the
// filing suggestion then relies on the title and file name only (flagged low confidence).
public static class TextExtractor
{
    public static readonly string[] Allowed = [".docx", ".pdf", ".txt", ".md"];

    public record Result(List<(int Page, string Text)> Pages, bool NeedsOcr)
    {
        public string All => string.Join("\n", Pages.Select(p => p.Text));
    }

    public static Result Extract(string path, string extension) => extension.ToLowerInvariant() switch
    {
        ".docx" => new([(1, Docx(path))], false),
        ".pdf" => Pdf(path),
        _ => new([(1, File.ReadAllText(path, Encoding.UTF8))], false),
    };

    static string Docx(string path)
    {
        using var zip = ZipFile.OpenRead(path);
        var entry = zip.GetEntry("word/document.xml") ?? throw new InvalidDataException("Not a Word document");
        using var stream = entry.Open();
        XNamespace w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
        var doc = XDocument.Load(stream);
        // One line per paragraph (tables included: their cells are paragraphs too).
        return string.Join("\n", doc.Descendants(w + "p")
            .Select(p => string.Concat(p.Descendants(w + "t").Select(t => t.Value)))
            .Where(t => !string.IsNullOrWhiteSpace(t)));
    }

    static Result Pdf(string path)
    {
        using var pdf = PdfDocument.Open(path);
        var pages = pdf.GetPages()
            .Select(p => (p.Number, Text: string.Join(" ", p.GetWords().Select(x => x.Text)).Normalize(NormalizationForm.FormKC)))
            .ToList();
        var needsOcr = pages.Sum(p => p.Text.Trim().Length) < 30 * Math.Max(1, pages.Count);
        return new(needsOcr ? [] : pages, needsOcr);
    }

    // ~1000 characters per chunk, cut at a line or sentence end when possible (same size as ingest.py).
    public static IEnumerable<string> Chunk(string text, int size = 1000, int overlap = 150)
    {
        text = text.Trim();
        var i = 0;
        while (i < text.Length)
        {
            var end = Math.Min(text.Length, i + size);
            if (end < text.Length)
            {
                var cut = text.LastIndexOfAny(['\n', '.', '؟', '?', '!', '،'], end - 1, end - i);
                if (cut > i + size / 2) end = cut + 1;
            }
            yield return text[i..end].Trim();
            if (end >= text.Length) break;
            i = Math.Max(end - overlap, i + 1);
        }
    }
}
