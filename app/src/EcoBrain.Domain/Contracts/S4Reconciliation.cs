using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

// =============================================================================
// S4  --  data/recon/s4_reconciliation.json
// =============================================================================

/// <summary>
/// What the satellite actually contributed: a bound, not a value.
/// <para>
/// This is the single most important shape in the system. A plume was detected and
/// attributed, but no emission magnitude was ever derived, so the contribution is
/// a one-sided 95% upper bound and nothing more. A bound that happens to contain
/// the ground estimate is not corroboration -- an upper bound wide enough to
/// contain anything is the expected behaviour of an uninformative observation.
/// </para>
/// </summary>
public sealed class E4Constraint
{
    [JsonPropertyName("type")] public string Type { get; init; } = "";
    [JsonPropertyName("value_kg_per_h")] public double ValueKgPerH { get; init; }
    [JsonPropertyName("basis")] public string Basis { get; init; } = "";
    [JsonPropertyName("contains_E1_central")] public bool ContainsE1Central { get; init; }
    [JsonPropertyName("contains_E1_high_tonnage_case")] public bool ContainsE1HighTonnageCase { get; init; }
    [JsonPropertyName("note")] public string Note { get; init; } = "";
}

/// <summary>
/// The confidence decomposition. Every term is shown rather than collapsed into
/// the headline number, because the headline is low for identifiable reasons and a
/// viewer deserves to see which one.
/// </summary>
public sealed class S4Confidence
{
    [JsonPropertyName("C_agreement")] public double Agreement { get; init; }
    [JsonPropertyName("C_agreement_basis")] public string AgreementBasis { get; init; } = "";
    [JsonPropertyName("C_completeness")] public double Completeness { get; init; }
    [JsonPropertyName("C_completeness_basis")] public string CompletenessBasis { get; init; } = "";
    [JsonPropertyName("C_independence")] public double Independence { get; init; }
    [JsonPropertyName("C_independence_basis")] public string IndependenceBasis { get; init; } = "";
    [JsonPropertyName("confidence_raw")] public double Raw { get; init; }
    [JsonPropertyName("confidence_raw_if_agreement_assumed_perfect")]
    public double RawIfAgreementAssumedPerfect { get; init; }
    [JsonPropertyName("binding_cap")] public double BindingCap { get; init; }
    [JsonPropertyName("binding_cap_reasons")] public IReadOnlyList<string> BindingCapReasons { get; init; } = [];
    [JsonPropertyName("confidence_final")] public double Final { get; init; }
    [JsonPropertyName("cap_is_binding")] public bool CapIsBinding { get; init; }
    [JsonPropertyName("robust_to_agreement_floor")] public bool RobustToAgreementFloor { get; init; }
    [JsonPropertyName("caps_applied")] public IReadOnlyList<ConfidenceCap> CapsApplied { get; init; } = [];
}

public sealed record ConfidenceCap(
    [property: JsonPropertyName("reason")] string Reason,
    [property: JsonPropertyName("cap")] double Cap);

/// <summary>
/// The canonical scientific state produced by S4 and inherited by every later stage.
/// <para>
/// <see cref="SatelliteAttribution"/> is <c>double?</c> and is currently null. That
/// nullability is the contract: it means "a plume was seen, no magnitude was
/// derived". Making it a non-nullable <c>double</c> would let it default to 0.0,
/// and a zero would read as "satellite measured no emission", which is a different
/// and false claim. The type makes the confusion uncodable.
/// </para>
/// </summary>
public sealed class S4Reconciliation
{
    [JsonPropertyName("stage")] public string Stage { get; init; } = "";
    [JsonPropertyName("generated_by")] public string GeneratedBy { get; init; } = "";
    [JsonPropertyName("spec_reference")] public string SpecReference { get; init; } = "";

    /// <summary>Satellite emission value in kg CH4/h. Null: never quantified.</summary>
    [JsonPropertyName("satellite_attribution")] public double? SatelliteAttribution { get; init; }

    [JsonPropertyName("satellite_attribution_status")] public string SatelliteAttributionStatus { get; init; } = "";

    [JsonPropertyName("e4_constraint")] public E4Constraint? E4Constraint { get; init; }
    [JsonPropertyName("ground_estimate_kg_per_h")] public double GroundEstimateKgPerH { get; init; }
    [JsonPropertyName("ground_estimate_sigma_kg_per_h")] public double GroundEstimateSigmaKgPerH { get; init; }
    [JsonPropertyName("ground_estimate_basis")] public string GroundEstimateBasis { get; init; } = "";

    [JsonPropertyName("y_hat_kg_per_h")] public double YHatKgPerH { get; init; }
    [JsonPropertyName("sigma_y_kg_per_h")] public double SigmaYKgPerH { get; init; }
    [JsonPropertyName("sigma_relative")] public double SigmaRelative { get; init; }

    /// <summary>True because only one independent source contributed a value.</summary>
    [JsonPropertyName("chi2_is_degenerate")] public bool Chi2IsDegenerate { get; init; }
    [JsonPropertyName("covariance_rank")] public int CovarianceRank { get; init; }

    [JsonPropertyName("independent_sources")] public int IndependentSources { get; init; }

    /// <summary>"unresolved". The headline verdict of the whole reconciliation.</summary>
    [JsonPropertyName("reconciliation")] public string Reconciliation { get; init; } = "";
    [JsonPropertyName("reconciliation_reason")] public string ReconciliationReason { get; init; } = "";

    [JsonPropertyName("confidence")] public S4Confidence? Confidence { get; init; }

    /// <summary>The reliability index. 0.02235 -- very low, and shown as such.</summary>
    [JsonPropertyName("R4")] public double R4 { get; init; }
    [JsonPropertyName("R4_factors")] public IReadOnlyDictionary<string, R4Factor> R4Factors { get; init; }
        = new Dictionary<string, R4Factor>();

    [JsonPropertyName("sources")] public IReadOnlyList<S4Source> Sources { get; init; } = [];
    [JsonPropertyName("e4_components_examined")] public int E4ComponentsExamined { get; init; }
    [JsonPropertyName("e4_components_passing_and_in_aoi")] public int E4ComponentsPassingAndInAoi { get; init; }

    [JsonPropertyName("experiment_c")] public NotComputableBlock? ExperimentC { get; init; }
    [JsonPropertyName("ranking_stability")] public NotComputableBlock? RankingStability { get; init; }
    [JsonPropertyName("refusals")] public IReadOnlyList<Refusal> Refusals { get; init; } = [];

    /// <summary>Label S5 and later use. Note this is a string, unlike the numeric slot above.</summary>
    [JsonPropertyName("ctxv_status")] public CtxvStatus? CtxvStatus { get; init; }
}

public sealed record R4Factor(
    [property: JsonPropertyName("value")] double Value,
    [property: JsonPropertyName("basis")] string Basis);

public sealed class S4Source
{
    [JsonPropertyName("id")] public string Id { get; init; } = "";
    [JsonPropertyName("available")] public bool Available { get; init; }
    [JsonPropertyName("value")] public double? Value { get; init; }
    [JsonPropertyName("sigma")] public double? Sigma { get; init; }
}

/// <summary>
/// A question that could not be answered. Modelled explicitly so the API can
/// return it as a first-class object instead of omitting the field, which would
/// let a client render an empty cell that looks like a missing value rather than
/// a deliberate non-answer.
/// </summary>
public sealed class NotComputableBlock
{
    [JsonPropertyName("computable")] public bool Computable { get; init; }
    [JsonPropertyName("reason")] public string? Reason { get; init; }
}

public sealed class CtxvStatus
{
    [JsonPropertyName("target")] public string Target { get; init; } = "";
    [JsonPropertyName("cmr_discovery")] public string CmrDiscovery { get; init; } = "";
    [JsonPropertyName("download")] public string Download { get; init; } = "";
    [JsonPropertyName("metrics_computed")] public bool MetricsComputed { get; init; }
    [JsonPropertyName("note")] public string Note { get; init; } = "";
}

/// <summary>
/// Something the system declined to do, with the reason. These are surfaced in the
/// UI: a refusal is evidence about the system, and hiding them would make the
/// pipeline look more capable than it is.
/// </summary>
public sealed record Refusal(
    [property: JsonPropertyName("refused")] string Refused,
    [property: JsonPropertyName("because")] string Because,
    [property: JsonPropertyName("evidence")] string Evidence);