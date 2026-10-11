using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

// =============================================================================
// S5  --  data/s5/s5_reduction.json
// =============================================================================

/// <summary>
/// The state S4 handed forward, flattened for the reduction stage.
/// <para>
/// Note the deliberate type difference from <see cref="S4Reconciliation"/>: here
/// <c>satellite_attribution</c> is a human-readable label ("supported (spatial +
/// 0.1 deg wind alignment)") describing the attribution, whereas in S4 the field of
/// the same name is the numeric emission slot and is null. Same JSON key, two
/// different meanings, two different types. Conflating them would let a text
/// attribution be read as a measurement.
/// </para>
/// </summary>
public sealed class CanonicalStateInherited
{
    [JsonPropertyName("satellite_plume_detected")] public bool SatellitePlumeDetected { get; init; }
    [JsonPropertyName("satellite_attribution")] public string SatelliteAttribution { get; init; } = "";

    /// <summary>False, and no later stage may make it true.</summary>
    [JsonPropertyName("satellite_emission_quantified")] public bool SatelliteEmissionQuantified { get; init; }

    [JsonPropertyName("ground_estimate_kg_per_h")] public double GroundEstimateKgPerH { get; init; }
    [JsonPropertyName("ground_estimate_sigma_kg_per_h")] public double GroundEstimateSigmaKgPerH { get; init; }
    [JsonPropertyName("reconciliation")] public string Reconciliation { get; init; } = "";
    [JsonPropertyName("confidence")] public double Confidence { get; init; }
    [JsonPropertyName("confidence_label")] public string ConfidenceLabel { get; init; } = "";
}

/// <summary>
/// The inputs to the reconciliation decision, including the null satellite slot.
/// </summary>
public sealed class DecisionInputs
{
    [JsonPropertyName("bottom_up_kg_per_h")] public double BottomUpKgPerH { get; init; }
    [JsonPropertyName("bottom_up_sigma")] public double BottomUpSigma { get; init; }

    /// <summary>Null. The satellite contributed a bound, never a value.</summary>
    [JsonPropertyName("satellite_value_kg_per_h")] public double? SatelliteValueKgPerH { get; init; }

    [JsonPropertyName("satellite_plume_detected")] public bool SatellitePlumeDetected { get; init; }
    [JsonPropertyName("satellite_emission_quantified")] public bool SatelliteEmissionQuantified { get; init; }
    [JsonPropertyName("satellite_upper_bound_95_kg_per_h")] public double SatelliteUpperBound95KgPerH { get; init; }
    [JsonPropertyName("independent_sources")] public int IndependentSources { get; init; }
    [JsonPropertyName("evidence_slots_total")] public int EvidenceSlotsTotal { get; init; }
}

/// <summary>
/// The decision record. <c>AutoExecutionPermitted</c> is permanently false and
/// <c>HumanReview</c> permanently true in this PoC; both are asserted by guardrail
/// G10 and by the mirrored acceptance test, because a reconciliation that cannot
/// reach agreement must never be allowed to act on its own.
/// </summary>
public sealed class S5Decision
{
    [JsonPropertyName("decision_id")] public string DecisionId { get; init; } = "";
    [JsonPropertyName("type")] public string Type { get; init; } = "";
    [JsonPropertyName("inputs")] public DecisionInputs? Inputs { get; init; }

    /// <summary>"insufficient_evidence".</summary>
    [JsonPropertyName("outcome")] public string Outcome { get; init; } = "";
    [JsonPropertyName("reason")] public string Reason { get; init; } = "";
    [JsonPropertyName("action")] public string Action { get; init; } = "";
    [JsonPropertyName("human_review")] public bool HumanReview { get; init; }
    [JsonPropertyName("auto_execution_permitted")] public bool AutoExecutionPermitted { get; init; }
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();
}

/// <summary>One candidate reduction action and whether its precondition can be met.</summary>
public sealed class ReductionAction
{
    [JsonPropertyName("action_id")] public string ActionId { get; init; } = "";
    [JsonPropertyName("category")] public string Category { get; init; } = "";
    [JsonPropertyName("label")] public string Label { get; init; } = "";
    [JsonPropertyName("mechanism")] public string Mechanism { get; init; } = "";
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("precondition")] public string Precondition { get; init; } = "";
    [JsonPropertyName("precondition_satisfied")] public bool PreconditionSatisfied { get; init; }
    [JsonPropertyName("blocked_reason")] public string? BlockedReason { get; init; }
    [JsonPropertyName("unblocked_by")] public string? UnblockedBy { get; init; }
    [JsonPropertyName("reduction_tco2e_yr")] public double ReductionTco2eYr { get; init; }

    /// <summary>False for every blocked action. Guardrail G09 checks this.</summary>
    [JsonPropertyName("counts_toward_residual")] public bool CountsTowardResidual { get; init; }

    [JsonPropertyName("assumption_id")] public string? AssumptionId { get; init; }
    [JsonPropertyName("evidence")] public EvidenceBlock? Evidence { get; init; }
}

/// <summary>
/// One way of stating the residual. Three exist; only <c>partial</c> is the
/// computational basis, and every one of them carries <c>is_net = false</c>.
/// </summary>
public sealed class ResidualVariant
{
    [JsonPropertyName("residual_tco2e_yr")] public double ResidualTco2eYr { get; init; }
    [JsonPropertyName("definition")] public string Definition { get; init; } = "";
    [JsonPropertyName("is_basis")] public bool IsBasis { get; init; }

    /// <summary>Always false. Net is BLOCKED on M1-M4 and cannot be produced here.</summary>
    [JsonPropertyName("is_net")] public bool IsNet { get; init; }

    [JsonPropertyName("evidence")] public EvidenceBlock? Evidence { get; init; }
}

public sealed class ResidualBlock
{
    [JsonPropertyName("basis_variant")] public string BasisVariant { get; init; } = "";
    [JsonPropertyName("basis_variant_reason")] public string BasisVariantReason { get; init; } = "";
    [JsonPropertyName("impact_tco2e_yr")] public double ImpactTco2eYr { get; init; }
    [JsonPropertyName("impact_basis")] public string ImpactBasis { get; init; } = "";

    /// <summary>True. Gross generation, never net.</summary>
    [JsonPropertyName("impact_is_gross")] public bool ImpactIsGross { get; init; }

    [JsonPropertyName("reduction_applicable_tco2e_yr")] public double ReductionApplicableTco2eYr { get; init; }
    [JsonPropertyName("reduction_full_scenario_tco2e_yr")] public double ReductionFullScenarioTco2eYr { get; init; }
    [JsonPropertyName("variants")] public IReadOnlyDictionary<string, ResidualVariant> Variants { get; init; }
        = new Dictionary<string, ResidualVariant>();

    /// <summary>"BLOCKED". Never anything else in this PoC.</summary>
    [JsonPropertyName("net_status")] public string NetStatus { get; init; } = "";
    [JsonPropertyName("net_blocked_on")] public IReadOnlyList<string> NetBlockedOn { get; init; } = [];
    [JsonPropertyName("net_blocked_reason")] public string NetBlockedReason { get; init; } = "";
    [JsonPropertyName("residual_is_partial_by_construction")] public bool ResidualIsPartialByConstruction { get; init; }
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("confidence_is_low")] public bool ConfidenceIsLow { get; init; }
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();

    /// <summary>The residual actually used downstream. Null if the basis key is absent.</summary>
    [JsonIgnore]
    public ResidualVariant? Basis =>
        Variants.TryGetValue(BasisVariant, out var v) ? v : null;
}

/// <summary>An assumption as recorded in a stage ledger. No numeric operands live here.</summary>
public sealed class LedgerEntry
{
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("statement")] public string Statement { get; init; } = "";
    [JsonPropertyName("basis")] public string Basis { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
}

public sealed class S5Reduction
{
    [JsonPropertyName("module")] public string Module { get; init; } = "";
    [JsonPropertyName("spec_stage")] public string SpecStage { get; init; } = "";
    [JsonPropertyName("plan_stage")] public string PlanStage { get; init; } = "";
    [JsonPropertyName("generated_by")] public string GeneratedBy { get; init; } = "";
    [JsonPropertyName("canonical_state_inherited")] public CanonicalStateInherited? Inherited { get; init; }
    [JsonPropertyName("decision")] public S5Decision? Decision { get; init; }
    [JsonPropertyName("actions")] public IReadOnlyList<ReductionAction> Actions { get; init; } = [];
    [JsonPropertyName("action_catalogue_size")] public int ActionCatalogueSize { get; init; }
    [JsonPropertyName("actions_applicable")] public int ActionsApplicable { get; init; }
    [JsonPropertyName("actions_blocked")] public int ActionsBlocked { get; init; }
    [JsonPropertyName("assumption_ledger")] public IReadOnlyDictionary<string, LedgerEntry> AssumptionLedger { get; init; }
        = new Dictionary<string, LedgerEntry>();
    [JsonPropertyName("residual")] public ResidualBlock? Residual { get; init; }
    [JsonPropertyName("refusals")] public IReadOnlyList<Refusal> Refusals { get; init; } = [];
}