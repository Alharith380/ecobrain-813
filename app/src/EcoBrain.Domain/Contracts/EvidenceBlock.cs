using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

/// <summary>
/// The mandatory provenance wrapper. Every figure this system publishes carries
/// one of these, and that is the mechanism by which a viewer can tell a measured
/// number from an assumed one without reading the methodology.
/// <para>
/// Mirrors <c>s5_core.Evidence</c>. The field set is closed: tier, rung,
/// rung_label, confidence, provenance, caveats. If a new kind of number is ever
/// published it must arrive inside one of these, which is what stops an
/// unlabelled figure from appearing by accident.
/// </para>
/// </summary>
public sealed class EvidenceBlock
{
    [JsonPropertyName("tier")] public string Tier { get; init; } = "";
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("value")] public double? Value { get; init; }
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("provenance")] public string Provenance { get; init; } = "";
    [JsonPropertyName("caveats")] public IReadOnlyList<string> Caveats { get; init; } = [];

    /// <summary>True when the figure rests on a human choice rather than on data.</summary>
    [JsonIgnore]
    public bool IsAssumptionOrWorse =>
        Tier is "assumed" or "illustrative" or "not_computable" or "missing";

    /// <summary>True when this figure could not be computed and was not invented.</summary>
    [JsonIgnore]
    public bool IsNotComputable => Tier == "not_computable";
}

/// <summary>
/// Where a figure came from, as a set of named references to artifacts.
/// Serialised as an object; the Python side emits either a flat string map or a
/// nested provenance object, so this stays permissive by design.
/// </summary>
public sealed class ProvenanceMap : Dictionary<string, object?>
{
    /// <summary>Flatten to strings for display, discarding structure we do not model.</summary>
    public IEnumerable<KeyValuePair<string, string>> AsPairs()
    {
        foreach (var (k, v) in this)
        {
            yield return new(k, v switch
            {
                null => "",
                string s => s,
                System.Collections.IEnumerable e and not string =>
                    string.Join(", ", e.Cast<object?>().Select(x => x?.ToString() ?? "")),
                _ => v.ToString() ?? "",
            });
        }
    }
}