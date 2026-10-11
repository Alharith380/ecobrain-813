using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

// =============================================================================
// S6  --  data/s6/restoration_plan.json, data/s6/tree_registry.json
// =============================================================================

public sealed class Company
{
    [JsonPropertyName("company_id")] public string CompanyId { get; init; } = "";
    [JsonPropertyName("display_name")] public string DisplayName { get; init; } = "";
    [JsonPropertyName("is_anonymised")] public bool IsAnonymised { get; init; }
    [JsonPropertyName("why_anonymised")] public string WhyAnonymised { get; init; } = "";

    /// <summary>
    /// The measured facility footprint, [west, south, east, north] in WGS84 degrees.
    /// <para>
    /// This is the authoritative copy. It was previously absent from the DTO, which
    /// left the API with no artifact-backed facility geometry and pushed a writer to
    /// type the coordinates into the composer instead. A coordinate that lives in
    /// application code can drift from the artifact without anything noticing; the
    /// map now reads this field and nothing else.
    /// </para>
    /// </summary>
    [JsonPropertyName("facility_bbox_wgs84")] public IReadOnlyList<double> FacilityBboxWgs84 { get; init; } = [];
}

public sealed class GeoLocation
{
    /// <summary>[west, south, east, north] in WGS84 degrees.</summary>
    [JsonPropertyName("bbox_wgs84")] public IReadOnlyList<double> BboxWgs84 { get; init; } = [];
    [JsonPropertyName("area_m2")] public double? AreaM2 { get; init; }
    [JsonPropertyName("land_state")] public string? LandState { get; init; }
    [JsonPropertyName("role")] public string? Role { get; init; }
}

public sealed class Species
{
    [JsonPropertyName("name")] public string Name { get; init; } = "";
    [JsonPropertyName("scientific")] public string Scientific { get; init; } = "";
    [JsonPropertyName("type")] public string Type { get; init; } = "";
    [JsonPropertyName("narrative_appropriate")] public bool NarrativeAppropriate { get; init; }
}

/// <summary>
/// The four operands behind <c>required_trees</c>. Every one is read from
/// <c>assumption_ledger.json</c>; none is written in C#. This record exists so the
/// UI can show a viewer exactly which human choices produced the headline tree
/// count, and so a test can prove the numbers came from the ledger.
/// </summary>
public sealed class RequiredTreesInputs
{
    [JsonPropertyName("residual_tco2e_yr")] public double ResidualTco2eYr { get; init; }
    [JsonPropertyName("sequestration_tco2e_per_tree_yr")] public double SequestrationTco2ePerTreeYr { get; init; }
    [JsonPropertyName("assumed_service_years")] public double AssumedServiceYears { get; init; }
    [JsonPropertyName("survival_rate_at_reporting")] public double SurvivalRateAtReporting { get; init; }
    [JsonPropertyName("denominator_tco2e_per_tree")] public double DenominatorTco2ePerTree { get; init; }
}

public sealed class Sensitivity
{
    [JsonPropertyName("low")] public double Low { get; init; }
    [JsonPropertyName("central")] public double Central { get; init; }
    [JsonPropertyName("high")] public double High { get; init; }
}

/// <summary>
/// The tree-count scenario. <see cref="IsCarbonAccounting"/> is false by design:
/// this is a scenario output a user can edit in the ledger, not a claim that a
/// number of trees removes a quantity of carbon.
/// </summary>
public sealed class RequiredTrees
{
    [JsonPropertyName("formula")] public string Formula { get; init; } = "";
    [JsonPropertyName("is_carbon_accounting")] public bool IsCarbonAccounting { get; init; }
    [JsonPropertyName("is_adjustable_scenario_output")] public bool IsAdjustableScenarioOutput { get; init; }
    [JsonPropertyName("inputs")] public RequiredTreesInputs? Inputs { get; init; }
    [JsonPropertyName("trees_to_deliver_removal")] public int TreesToDeliverRemoval { get; init; }
    [JsonPropertyName("trees_to_plant")] public int TreesToPlant { get; init; }
    [JsonPropertyName("mortality_allowance_trees")] public int MortalityAllowanceTrees { get; init; }
    [JsonPropertyName("sensitivity")] public Sensitivity? Sensitivity { get; init; }
    [JsonPropertyName("sensitivity_note")] public string SensitivityNote { get; init; } = "";
    [JsonPropertyName("canopy_area_m2_at_maturity")] public double CanopyAreaM2AtMaturity { get; init; }
    [JsonPropertyName("land_required_m2_at_full_survival")] public double LandRequiredM2AtFullSurvival { get; init; }
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();
    [JsonPropertyName("caveat")] public string Caveat { get; init; } = "";
}

public sealed class Scenario
{
    [JsonPropertyName("scenario_id")] public string ScenarioId { get; init; } = "";
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("statement")] public string Statement { get; init; } = "";
    [JsonPropertyName("species")] public IReadOnlyList<Species> Species { get; init; } = [];
    [JsonPropertyName("adjustable")] public bool Adjustable { get; init; }
    [JsonPropertyName("edit_to_change")] public string EditToChange { get; init; } = "";
}

public sealed class ResidualIn
{
    [JsonPropertyName("basis_variant")] public string BasisVariant { get; init; } = "";
    [JsonPropertyName("residual_tco2e_yr")] public double ResidualTco2eYr { get; init; }
    [JsonPropertyName("is_net")] public bool IsNet { get; init; }
    [JsonPropertyName("net_status")] public string NetStatus { get; init; } = "";
    [JsonPropertyName("net_blocked_on")] public IReadOnlyList<string> NetBlockedOn { get; init; } = [];
    [JsonPropertyName("note")] public string Note { get; init; } = "";
}

public sealed class Site
{
    [JsonPropertyName("site_id")] public string SiteId { get; init; } = "";
    [JsonPropertyName("name")] public string Name { get; init; } = "";
    [JsonPropertyName("bbox_wgs84")] public IReadOnlyList<double> BboxWgs84 { get; init; } = [];
    [JsonPropertyName("control_bbox_wgs84")] public IReadOnlyList<double> ControlBboxWgs84 { get; init; } = [];
    [JsonPropertyName("area_m2")] public double? AreaM2 { get; init; }
    [JsonPropertyName("land_state")] public string? LandState { get; init; }
}

/// <summary>The verification handle a project carries, mirroring the S7 result.</summary>
public sealed class ProjectVerification
{
    [JsonPropertyName("verification_id")] public string VerificationId { get; init; } = "";
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("claim")] public string Claim { get; init; } = "";
    [JsonPropertyName("effect_detected")] public bool EffectDetected { get; init; }
    [JsonPropertyName("data_source")] public string DataSource { get; init; } = "";
    [JsonPropertyName("resolution_m")] public double? ResolutionM { get; init; }
}

public sealed class RestorationProject
{
    [JsonPropertyName("project_id")] public string ProjectId { get; init; } = "";
    [JsonPropertyName("site_id")] public string SiteId { get; init; } = "";
    [JsonPropertyName("site_name")] public string SiteName { get; init; } = "";
    [JsonPropertyName("company_id")] public string? CompanyId { get; init; }
    [JsonPropertyName("ngo_id")] public string? NgoId { get; init; }
    [JsonPropertyName("location")] public GeoLocation? Location { get; init; }
    [JsonPropertyName("control_location")] public GeoLocation? ControlLocation { get; init; }
    [JsonPropertyName("scenario_id")] public string ScenarioId { get; init; } = "";
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("trees_required")] public int TreesRequired { get; init; }
    [JsonPropertyName("allocation_rule")] public string AllocationRule { get; init; } = "";
    [JsonPropertyName("species")] public IReadOnlyList<Species> Species { get; init; } = [];
    [JsonPropertyName("planting_date")] public string? PlantingDate { get; init; }
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("status_reason")] public string StatusReason { get; init; } = "";
    [JsonPropertyName("verification")] public ProjectVerification? Verification { get; init; }
    [JsonPropertyName("verification_evidence")] public IReadOnlyList<string> VerificationEvidence { get; init; } = [];
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
}

public sealed class RestorationPlan
{
    [JsonPropertyName("module")] public string Module { get; init; } = "";
    [JsonPropertyName("spec_stage")] public string SpecStage { get; init; } = "";
    [JsonPropertyName("plan_stage")] public string PlanStage { get; init; } = "";
    [JsonPropertyName("company")] public Company? Company { get; init; }
    [JsonPropertyName("residual_in")] public ResidualIn? ResidualIn { get; init; }
    [JsonPropertyName("scenario")] public Scenario? Scenario { get; init; }
    [JsonPropertyName("required_trees")] public RequiredTrees? RequiredTrees { get; init; }
    [JsonPropertyName("sites")] public IReadOnlyList<Site> Sites { get; init; } = [];
    [JsonPropertyName("projects")] public IReadOnlyList<RestorationProject> Projects { get; init; } = [];
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("confidence_reason")] public string ConfidenceReason { get; init; } = "";
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();
}

// -----------------------------------------------------------------------------

/// <summary>
/// The registry's obligation arithmetic. Named <c>Gap</c> rather than
/// <c>Surplus</c> on purpose: it is work still to be done, not stock.
/// </summary>
public sealed class ObligationGap
{
    [JsonPropertyName("gap_trees")] public int GapTrees { get; init; }
    [JsonPropertyName("overplanted_trees")] public int OverplantedTrees { get; init; }
    [JsonPropertyName("definition")] public string Definition { get; init; } = "";
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("caveat")] public string Caveat { get; init; } = "";
}

/// <summary>One registry row: a party-reported claim plus its independent check.</summary>
public sealed class TreeRegistryRow
{
    [JsonPropertyName("registry_id")] public string RegistryId { get; init; } = "";
    [JsonPropertyName("project_id")] public string ProjectId { get; init; } = "";
    [JsonPropertyName("company_id")] public string? CompanyId { get; init; }
    [JsonPropertyName("site_id")] public string? SiteId { get; init; }
    [JsonPropertyName("location")] public GeoLocation? Location { get; init; }
    [JsonPropertyName("scenario_id")] public string ScenarioId { get; init; } = "";
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("trees_required")] public int TreesRequired { get; init; }

    /// <summary>RUNG-1 self-report. A claim, not an observation.</summary>
    [JsonPropertyName("trees_registered_planted")] public int TreesRegisteredPlanted { get; init; }

    [JsonPropertyName("trees_registered_planted_evidence")] public EvidenceBlock? ClaimEvidence { get; init; }

    /// <summary>
    /// Permanently null. Nullable so that a future attempt to assign it is a
    /// visible, greppable act rather than a silent default; enforced by guardrail G03.
    /// </summary>
    [JsonPropertyName("trees_observed")] public int? TreesObserved { get; init; }

    [JsonPropertyName("trees_observed_reason")] public string TreesObservedReason { get; init; } = "";

    /// <summary>"no_change_detected" for the verified site, "NOT_RUN" for the other.</summary>
    [JsonPropertyName("verification_status")] public string VerificationStatus { get; init; } = "";
    [JsonPropertyName("verification_detail")] public string VerificationDetail { get; init; } = "";
    [JsonPropertyName("obligation_gap")] public ObligationGap? ObligationGap { get; init; }
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();
}

public sealed class RegistryTotals
{
    [JsonPropertyName("trees_required")] public int TreesRequired { get; init; }
    [JsonPropertyName("trees_registered_planted")] public int TreesRegisteredPlanted { get; init; }

    /// <summary>Null. Always.</summary>
    [JsonPropertyName("trees_observed")] public int? TreesObserved { get; init; }

    [JsonPropertyName("gap_trees")] public int GapTrees { get; init; }
}

public sealed class TreeRegistry
{
    [JsonPropertyName("module")] public string Module { get; init; } = "";
    [JsonPropertyName("spec_stage")] public string SpecStage { get; init; } = "";
    [JsonPropertyName("plan_stage")] public string PlanStage { get; init; } = "";
    [JsonPropertyName("registry_kind")] public string RegistryKind { get; init; } = "";
    [JsonPropertyName("hard_rule")] public string HardRule { get; init; } = "";
    [JsonPropertyName("projects")] public IReadOnlyList<RestorationProject> Projects { get; init; } = [];
    [JsonPropertyName("rows")] public IReadOnlyList<TreeRegistryRow> Rows { get; init; } = [];
    [JsonPropertyName("totals")] public RegistryTotals? Totals { get; init; }
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();
}