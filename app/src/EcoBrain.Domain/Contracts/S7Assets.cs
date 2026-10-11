using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

// =============================================================================
// S7  --  data/s7/sentinel2_verification.json, data/s7/asset_registry.json
// =============================================================================

/// <summary>
/// The pre-registered screening thresholds. Fixed before any NDVI value was
/// computed and never adjusted afterwards; they are carried into the UI so a
/// reviewer can see the rule that produced the verdict rather than only the verdict.
/// </summary>
public sealed class S2Screening
{
    [JsonPropertyName("max_cloud_pct")] public double MaxCloudPct { get; init; }
    [JsonPropertyName("min_clear_fraction")] public double MinClearFraction { get; init; }
    [JsonPropertyName("min_scenes")] public int MinScenes { get; init; }
    [JsonPropertyName("max_scenes")] public int MaxScenes { get; init; }
    [JsonPropertyName("scenes_opened_per_composite")] public int? ScenesOpenedPerComposite { get; init; }

    /// <summary>
    /// The NDVI clip, as the pair the artifact actually stores.
    /// <para>
    /// An earlier version of this DTO declared <c>ndvi_clip_min</c> and
    /// <c>ndvi_clip_max</c> as separate scalars. The artifact has a single
    /// <c>ndvi_clip</c> array, so both scalars silently defaulted to 0 and the
    /// pre-registered clip bounds read as 0.0 - 0.0. Nothing failed: a JSON key
    /// that does not exist simply leaves a property at its default, and a
    /// <c>double</c> defaults to zero. That is the whole failure mode this project
    /// exists to prevent, reproduced inside the contract verifier itself, which is
    /// why <c>SourceScanTests</c> now asserts these bounds are actually populated
    /// rather than merely typed.
    /// </para>
    /// </summary>
    [JsonPropertyName("ndvi_clip")] public IReadOnlyList<double> NdviClip { get; init; } = [];

    [JsonPropertyName("effect_min_ndvi")] public double EffectMinNdvi { get; init; }
    [JsonPropertyName("alpha")] public double Alpha { get; init; }

    [JsonPropertyName("tile_policy")] public string TilePolicy { get; init; } = "";

    /// <summary>True: these constants were fixed before any NDVI value existed.</summary>
    [JsonPropertyName("thresholds_pre_registered")] public bool ThresholdsPreRegistered { get; init; }

    /// <summary>True: they were not adjusted afterwards to obtain an outcome.</summary>
    [JsonPropertyName("thresholds_unchanged_since_run1")] public bool ThresholdsUnchangedSinceRun1 { get; init; }

    /// <summary>The artifact's own statement of why they were left alone.</summary>
    [JsonPropertyName("why_unchanged")] public string WhyUnchanged { get; init; } = "";
}

/// <summary>One composited period. Null NDVI means not computable, not zero.</summary>
public sealed class S2Composite
{
    [JsonPropertyName("status")] public string Status { get; init; } = "";
    [JsonPropertyName("ndvi_mean")] public double? NdviMean { get; init; }
    [JsonPropertyName("n_scenes_used")] public int? NSenesUsed { get; init; }
    [JsonPropertyName("n_scenes_available")] public int? NSenesAvailable { get; init; }
    [JsonPropertyName("tile_used")] public string? TileUsed { get; init; }
    [JsonPropertyName("reason")] public string? Reason { get; init; }
}

/// <summary>The control chosen by nearest before-period NDVI, with the rule recorded.</summary>
public sealed class S2ControlSelected
{
    [JsonPropertyName("name")] public string Name { get; init; } = "";
    [JsonPropertyName("bbox")] public IReadOnlyList<double> Bbox { get; init; } = [];
    [JsonPropertyName("match_abs_ndvi")] public double MatchAbsNdvi { get; init; }
    [JsonPropertyName("selection_rule")] public string SelectionRule { get; init; } = "";
    [JsonPropertyName("tile")] public string? Tile { get; init; }
    [JsonPropertyName("before_status")] public string? BeforeStatus { get; init; }
    [JsonPropertyName("before_ndvi")] public double? BeforeNdvi { get; init; }
    [JsonPropertyName("after_status")] public string? AfterStatus { get; init; }
    [JsonPropertyName("after_ndvi")] public double? AfterNdvi { get; init; }
}

/// <summary>
/// The difference-in-differences result.
/// <para>
/// The governing subtlety is <see cref="PValue"/>: it can be astronomically small
/// while <see cref="DeltaNdviDid"/> is far below the meaningful threshold, because
/// tens of thousands of 10 m pixels resolve a meaningless drift in bare sand with
/// overwhelming precision. Statistical significance and operational significance are
/// different questions, and the pre-registered rule requires both to pass. A
/// p-value-only rule would have announced vegetation change on a sand landfill.
/// </para>
/// </summary>
public sealed class S2Result
{
    [JsonPropertyName("status")] public string Status { get; init; } = "";

    [JsonPropertyName("ndvi_before")] public double? NdviBefore { get; init; }
    [JsonPropertyName("ndvi_after")] public double? NdviAfter { get; init; }
    [JsonPropertyName("control_before")] public double? ControlBefore { get; init; }
    [JsonPropertyName("control_after")] public double? ControlAfter { get; init; }

    [JsonPropertyName("delta_treatment")] public double? DeltaTreatment { get; init; }
    [JsonPropertyName("delta_control")] public double? DeltaControl { get; init; }
    [JsonPropertyName("delta_ndvi_did")] public double? DeltaNdviDid { get; init; }
    [JsonPropertyName("raw_composite_mean_delta_treatment")] public double? RawCompositeMeanDeltaTreatment { get; init; }

    [JsonPropertyName("effect_size_cohen_d")] public double? EffectSizeCohenD { get; init; }
    [JsonPropertyName("t_stat")] public double? TStat { get; init; }

    /// <summary>Tiny because the sample is large, not because the effect is large.</summary>
    [JsonPropertyName("p_value")] public double? PValue { get; init; }

    [JsonPropertyName("n_px_treatment")] public int? NPxTreatment { get; init; }
    [JsonPropertyName("n_px_control")] public int? NPxControl { get; init; }

    /// <summary>
    /// The pre-registered magnitude floor the effect failed to clear. Nullable
    /// because defaulting it to a plausible-looking 0.01 would fabricate a
    /// threshold that this PoC never set.
    /// </summary>
    [JsonPropertyName("min_effect_ndvi")] public double? MinEffectNdvi { get; init; }

    /// <summary>Also nullable, for the same reason. See <see cref="MinEffectNdvi"/>.</summary>
    [JsonPropertyName("alpha")] public double? Alpha { get; init; }

    /// <summary>False: significance present, magnitude absent.</summary>
    [JsonPropertyName("effect_detected")] public bool EffectDetected { get; init; }

    [JsonPropertyName("claim")] public string Claim { get; init; } = "";
    [JsonPropertyName("NOT_claimed")] public IReadOnlyList<string> NotClaimed { get; init; } = [];
    [JsonPropertyName("caveat")] public string Caveat { get; init; } = "";
    [JsonPropertyName("delta_definition_note")] public string? DeltaDefinitionNote { get; init; }
    [JsonPropertyName("effect_size_interpretation")] public string? EffectSizeInterpretation { get; init; }
    [JsonPropertyName("reason")] public string? Reason { get; init; }
}

public sealed class S2Verification
{
    [JsonPropertyName("verification_id")] public string? VerificationId { get; init; }
    [JsonPropertyName("question")] public string? Question { get; init; }

    /// <summary>Human label for what was verified, as the artifact words it.</summary>
    [JsonPropertyName("target")] public string? Target { get; init; }

    /// <summary>
    /// Whether the verification site is a declared demonstration location rather
    /// than a real project. Carried through so a map cannot present an illustrative
    /// parcel in the same voice as the measured facility.
    /// </summary>
    [JsonPropertyName("is_illustrative")] public bool? IsIllustrative { get; init; }

    [JsonPropertyName("data_source")] public string? DataSource { get; init; }
    [JsonPropertyName("bbox_wgs84")] public IReadOnlyList<double> BboxWgs84 { get; init; } = [];
    [JsonPropertyName("treatment")] public S2Arm? Treatment { get; init; }
    [JsonPropertyName("control")] public S2Arm? Control { get; init; }
    [JsonPropertyName("control_selected")] public S2ControlSelected? ControlSelected { get; init; }
    [JsonPropertyName("controls_tested")] public IReadOnlyList<S2Arm> ControlsTested { get; init; } = [];
    [JsonPropertyName("result")] public S2Result? Result { get; init; }
    [JsonPropertyName("warning")] public string? Warning { get; init; }
}

public sealed class S2Arm
{
    [JsonPropertyName("name")] public string? Name { get; init; }
    [JsonPropertyName("bbox")] public IReadOnlyList<double> Bbox { get; init; } = [];
    [JsonPropertyName("before")] public S2Composite? Before { get; init; }
    [JsonPropertyName("after")] public S2Composite? After { get; init; }
    [JsonPropertyName("before_ndvi")] public double? BeforeNdvi { get; init; }
    [JsonPropertyName("after_ndvi")] public double? AfterNdvi { get; init; }
    [JsonPropertyName("before_status")] public string? BeforeStatus { get; init; }
}

public sealed class Sentinel2Verification
{
    [JsonPropertyName("module")] public string? Module { get; init; }
    [JsonPropertyName("generated_by")] public string? GeneratedBy { get; init; }
    [JsonPropertyName("screening")] public S2Screening? Screening { get; init; }
    [JsonPropertyName("ver_facility")] public S2Verification? VerFacility { get; init; }
    [JsonPropertyName("ver_project")] public S2Verification? VerProject { get; init; }
}

// -----------------------------------------------------------------------------

/// <summary>
/// The two independent axes of an asset, plus the state that is undefined rather
/// than merely unset. <c>banned_state</c> is carried through from the artifact so
/// the reason travels with the rule.
/// </summary>
public sealed class TwoAxes
{
    [JsonPropertyName("readiness")] public IReadOnlyList<string> Readiness { get; init; } = [];
    [JsonPropertyName("lifecycle")] public IReadOnlyList<string> Lifecycle { get; init; } = [];
    [JsonPropertyName("orthogonality_note")] public string OrthogonalityNote { get; init; } = "";
    [JsonPropertyName("banned_state")] public string BannedState { get; init; } = "";
    [JsonPropertyName("banned_state_reason")] public string BannedStateReason { get; init; } = "";
}

public sealed class VerificationResultSeen
{
    [JsonPropertyName("status")] public string? Status { get; init; }
    [JsonPropertyName("effect_detected")] public bool? EffectDetected { get; init; }
    [JsonPropertyName("claim")] public string? Claim { get; init; }
    [JsonPropertyName("reason")] public string? Reason { get; init; }
}

public sealed class ReadinessGate
{
    [JsonPropertyName("rule")] public string Rule { get; init; } = "";
    [JsonPropertyName("self_report_can_advance_readiness")] public bool SelfReportCanAdvanceReadiness { get; init; }
    [JsonPropertyName("verification_result_seen")] public VerificationResultSeen? VerificationResultSeen { get; init; }
}

/// <summary>
/// One environmental asset.
/// <para>
/// <see cref="Readiness"/> and <see cref="State"/> are independent: readiness asks
/// whether the evidence supports the claim, lifecycle asks where the record sits
/// administratively. Neither implies the other, and collapsing them would let a
/// draft be mistaken for a substantiated one.
/// </para>
/// </summary>
public sealed class AssetRecord
{
    [JsonPropertyName("asset_id")] public string AssetId { get; init; } = "";
    [JsonPropertyName("project_id")] public string ProjectId { get; init; } = "";
    [JsonPropertyName("site_id")] public string? SiteId { get; init; }
    [JsonPropertyName("owner_id")] public string? OwnerId { get; init; }
    [JsonPropertyName("ngo_id")] public string? NgoId { get; init; }
    [JsonPropertyName("location")] public GeoLocation? Location { get; init; }

    [JsonPropertyName("readiness")] public string Readiness { get; init; } = "";
    [JsonPropertyName("readiness_reason")] public string ReadinessReason { get; init; } = "";
    [JsonPropertyName("state")] public string State { get; init; } = "";
    [JsonPropertyName("state_reason")] public string StateReason { get; init; } = "";

    /// <summary>Derived display string, e.g. "estimated / draft". Never authoritative.</summary>
    [JsonPropertyName("status")] public string Status { get; init; } = "";

    [JsonPropertyName("trees_target")] public int TreesTarget { get; init; }
    [JsonPropertyName("trees_claimed")] public int TreesClaimed { get; init; }

    /// <summary>Always null. Guardrail G03.</summary>
    [JsonPropertyName("trees_observed")] public int? TreesObserved { get; init; }
    [JsonPropertyName("trees_observed_reason")] public string TreesObservedReason { get; init; } = "";

    [JsonPropertyName("verification_status")] public string VerificationStatus { get; init; } = "";
    [JsonPropertyName("verification_detail")] public string VerificationDetail { get; init; } = "";

    /// <summary>Obligation gap. Named "surplus" upstream; treated as a gap here.</summary>
    [JsonPropertyName("surplus_trees")] public int SurplusTrees { get; init; }
    [JsonPropertyName("surplus_meaning")] public string SurplusMeaning { get; init; } = "";

    [JsonPropertyName("tradable")] public bool Tradable { get; init; }
    [JsonPropertyName("tradable_reason")] public string TradableReason { get; init; } = "";

    /// <summary>Always null. Guardrail G04.</summary>
    [JsonPropertyName("price")] public double? Price { get; init; }

    /// <summary>Always null. Guardrail G04.</summary>
    [JsonPropertyName("price_currency")] public string? PriceCurrency { get; init; }
    [JsonPropertyName("monetary_fields")] public string MonetaryFields { get; init; } = "";
    [JsonPropertyName("no_certification")] public bool NoCertification { get; init; }

    [JsonPropertyName("tier")] public string Tier { get; init; } = "";
    [JsonPropertyName("rung")] public int Rung { get; init; }
    [JsonPropertyName("rung_label")] public string RungLabel { get; init; } = "";
    [JsonPropertyName("confidence")] public double? Confidence { get; init; }
    [JsonPropertyName("confidence_reason")] public string ConfidenceReason { get; init; } = "";
    [JsonPropertyName("assumption_id")] public string AssumptionId { get; init; } = "";
    [JsonPropertyName("provenance")] public ProvenanceMap? Provenance { get; init; } = new();

    // The string properties shadow the enum type names inside this class, so the
    // types are fully qualified here. Defaulting to the weaker state on an
    // unrecognised label is deliberate: an unknown readiness must never resolve
    // upward to Verified.
    [JsonIgnore] public Domain.Readiness ReadinessEnum =>
        Enum.TryParse<Domain.Readiness>(Readiness, ignoreCase: true, out var r)
            ? r : Domain.Readiness.Estimated;

    [JsonIgnore] public Domain.Lifecycle StateEnum =>
        Enum.TryParse<Domain.Lifecycle>(State, ignoreCase: true, out var s)
            ? s : Domain.Lifecycle.Draft;
}

public sealed class AssetRegistry
{
    [JsonPropertyName("module")] public string Module { get; init; } = "";
    [JsonPropertyName("spec_stage")] public string SpecStage { get; init; } = "";
    [JsonPropertyName("plan_stage")] public string PlanStage { get; init; } = "";
    [JsonPropertyName("two_axes")] public TwoAxes? TwoAxes { get; init; }
    [JsonPropertyName("readiness_gate")] public ReadinessGate? ReadinessGate { get; init; }
    [JsonPropertyName("assets")] public IReadOnlyList<AssetRecord> Assets { get; init; } = [];
    [JsonPropertyName("n_assets")] public int NAssets { get; init; }
    [JsonPropertyName("lifecycle_events")] public IReadOnlyList<ProvenanceMap> LifecycleEvents { get; init; } = [];
    [JsonPropertyName("refusals")] public IReadOnlyList<Refusal> Refusals { get; init; } = [];
    [JsonPropertyName("lifecycle_transitions_declared")]
    public IReadOnlyList<LifecycleTransition> LifecycleTransitionsDeclared { get; init; } = [];
}

public sealed record LifecycleTransition(
    [property: JsonPropertyName("from")] string From,
    [property: JsonPropertyName("to")] string To,
    [property: JsonPropertyName("precondition")] string Precondition,
    [property: JsonPropertyName("executed")] bool Executed);