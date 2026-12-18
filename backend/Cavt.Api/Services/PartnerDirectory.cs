using System.Text.Json;

namespace Cavt.Api.Services;

// Groups DIWAN correspondents into partners: the same external party can be written in Arabic and in English
// ("Partner X" / "الشريك X"). Internal addressees (all staff, the director general...) are not partners.
public class PartnerDirectory
{
    record AliasFile(List<string[]> Partners, string[] Internal);

    readonly Dictionary<string, string> canonical = new(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<string, string[]> aliases = new(StringComparer.OrdinalIgnoreCase);
    readonly HashSet<string> internalNames;

    public PartnerDirectory(IWebHostEnvironment env)
    {
        var path = Path.Combine(env.ContentRootPath, "Data", "partner-aliases.json");
        var file = JsonSerializer.Deserialize<AliasFile>(File.ReadAllText(path), JsonSerializerOptions.Web)!;
        foreach (var group in file.Partners)
            foreach (var name in group)
            {
                canonical[name] = group[0];
                aliases[group[0]] = group;
            }
        internalNames = new HashSet<string>(file.Internal, StringComparer.OrdinalIgnoreCase);
    }

    public bool IsInternal(string correspondent) => internalNames.Contains(correspondent.Trim());
    public string Canonical(string correspondent) => canonical.GetValueOrDefault(correspondent.Trim(), correspondent.Trim());
    public string[] Aliases(string name) => aliases.GetValueOrDefault(Canonical(name), [Canonical(name)]);
}
