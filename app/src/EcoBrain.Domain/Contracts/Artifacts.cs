using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

/// <summary>
/// One entry of the machine-checked contract between the Python producer and this
/// consumer, as declared in <c>contracts/artifact_contracts.json</c>.
/// </summary>
public sealed class ArtifactContract
{
    [JsonPropertyName("producer")] public string Producer { get; init; } = "";
    [JsonPropertyName("stage")] public string Stage { get; init; } = "";
    [JsonPropertyName("role")] public string Role { get; init; } = "";
    [JsonPropertyName("media_type")] public string MediaType { get; init; } = "";
    [JsonPropertyName("top_level_keys")] public IReadOnlyList<string> TopLevelKeys { get; init; } = [];
    [JsonPropertyName("key_types")] public IReadOnlyDictionary<string, string> KeyTypes { get; init; }
        = new Dictionary<string, string>();
    [JsonPropertyName("columns")] public IReadOnlyList<string> Columns { get; init; } = [];

    /// <summary>
    /// Leaf NAMES pinned as honest nulls at some earlier run, whether or not they hold
    /// a value now. Used for type-drift tolerance: quietly nulling one of these is
    /// worth reporting. <c>p_value</c> appears here even though the S7 verifications
    /// now carry real p-values, because they were null when the raster read window
    /// was broken.
    /// </summary>
    [JsonPropertyName("nullable_keys")] public IReadOnlyList<string> NullableKeys { get; init; } = [];

    /// <summary>
    /// Leaves whose value is null at the moment the manifest was generated.
    /// <para>
    /// This is the frozen promise, and it is what <c>VerifyStillNull</c> enforces:
    /// populating one of these means a stage began manufacturing a number, so it
    /// requires a deliberate regeneration with the evidence recorded.
    /// </para>
    /// <para>
    /// Distinct from <see cref="NullableKeys"/> on purpose. Conflating the two made
    /// the null-slot guard report drift on every pinned name that had legitimately
    /// acquired a value.
    /// </para>
    /// </summary>
    [JsonPropertyName("null_leaves")] public IReadOnlyList<string> NullLeaves { get; init; } = [];

    [JsonPropertyName("bytes")] public long Bytes { get; init; }
    [JsonPropertyName("sha256")] public string Sha256 { get; init; } = "";
}

public sealed class ContractManifest
{
    [JsonPropertyName("contract_version")] public string ContractVersion { get; init; } = "";
    [JsonPropertyName("target_framework")] public string TargetFramework { get; init; } = "";
    [JsonPropertyName("generated_by")] public string GeneratedBy { get; init; } = "";
    [JsonPropertyName("artifact_count")] public int ArtifactCount { get; init; }
    [JsonPropertyName("artifacts")] public IReadOnlyDictionary<string, ArtifactContract> Artifacts { get; init; }
        = new Dictionary<string, ArtifactContract>();
}

// =============================================================================

/// <summary>
/// REST-001, the only place a sequestration rate may live.
/// <para>
/// These operands exist in C# purely to be displayed. They are read from the
/// ledger and never used in a calculation performed here: the tree count arrives
/// from Python already computed. A test asserts that no numeric constant in this
/// codebase equals any of these values, so the display copy cannot quietly become
/// the source.
/// </para>
/// </summary>
public sealed class Rest001
{
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("statement")] public string Statement { get; init; } = "";
    [JsonPropertyName("sequestration_tco2e_per_tree_yr")] public double SequestrationTco2ePerTreeYr { get; init; }
    [JsonPropertyName("assumed_service_years")] public double AssumedServiceYears { get; init; }
    [JsonPropertyName("survival_rate_at_reporting")] public double SurvivalRateAtReporting { get; init; }
    [JsonPropertyName("canopy_area_m2_at_maturity")] public double CanopyAreaM2AtMaturity { get; init; }
    [JsonPropertyName("sensitivity")] public Sensitivity? Sensitivity { get; init; }
    [JsonPropertyName("basis")] public string Basis { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("sensitivity_basis")] public string? SensitivityBasis { get; init; }
}

/// <summary>Every human-chosen number behind the restoration scenario.</summary>
public sealed class AssumptionLedger
{
    [JsonPropertyName("REST-001")] public Rest001? Rest001 { get; init; }
    [JsonPropertyName("SITE-001")] public LedgerEntry? Site001 { get; init; }
    [JsonPropertyName("RED-006")] public LedgerEntry? Red006 { get; init; }
    [JsonPropertyName("COMP-A")] public LedgerEntry? CompA { get; init; }

    /// <summary>Anything the ledger grows later, so a new assumption is never dropped silently.</summary>
    [JsonPropertyName("extra")] public IReadOnlyDictionary<string, LedgerEntry> Extra { get; init; }
        = new Dictionary<string, LedgerEntry>();
}

// =============================================================================

/// <summary>One AT-01..AT-12 verdict, surfaced so the demo can show its own tests.</summary>
public sealed class AcceptanceTest
{
    [JsonPropertyName("id")] public string Id { get; init; } = "";
    [JsonPropertyName("title")] public string Title { get; init; } = "";
    [JsonPropertyName("verdict")] public string Verdict { get; init; } = "";
    [JsonPropertyName("detail")] public string? Detail { get; init; }
}

public sealed class AcceptanceResults
{
    [JsonPropertyName("suite")] public string Suite { get; init; } = "";
    [JsonPropertyName("n")] public int N { get; init; }
    [JsonPropertyName("n_pass")] public int NPass { get; init; }
    [JsonPropertyName("n_fail")] public int NFail { get; init; }
    [JsonPropertyName("results")] public IReadOnlyList<AcceptanceTest> Results { get; init; } = [];
    [JsonPropertyName("policy")] public string Policy { get; init; } = "";
}