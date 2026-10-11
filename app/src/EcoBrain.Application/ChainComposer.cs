using EcoBrain.Domain;

namespace EcoBrain.Application;

/// <summary>
/// Composes the S9 single-screen payload: seven sections, one request.
/// <para>
/// The sections are returned together on purpose. The finding this system exists to
/// demonstrate only appears when MEASURE, VERIFY and RECONCILE are read next to
/// each other: a detected plume, an unquantified flux, and an unresolved
/// reconciliation. Split across separate pages those three facts can each look
/// benign. Keeping them in one payload keeps them in one reading.
/// </para>
/// </summary>
public sealed class ChainComposer(IArtifactStore store)
{
    public ChainView Compose()
    {
        var s4 = store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var s5 = store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var plan = store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var registry = store.Read<TreeRegistry>("data/s6/tree_registry.json");
        var s2 = store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
        var assets = store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var s3 = store.Read<S3Reconciliation>("data/recon/s3_reconciliation.json");
        var dp = store.Read<E4DiscriminatingPower>("data/recon/s4_e4_discriminating_power.json");

        RunGlobalChecks(s4, s5, plan, registry, s2, assets);

        var residual = s5.Residual!;
        var basis = residual.Basis!;
        var confidence = s4.Confidence?.Final;

        // S5's own sentence about the site geometry. Read rather than typed: the
        // figure inside it is recorded in the artifact, and restating it in C# would
        // make this file a second source for a number that already has one.
        var red004Basis = s5.AssumptionLedger.GetValueOrDefault("RED-004")?.Basis
                          ?? "S5's assumption ledger holds no RED-004 record of the site geometry.";

        return new ChainView(
            Facility: new FacilityBlock(
                // The contracted identity string, including the OSM feature id. This
                // was a hand-truncated "Al Qusais Landfill", which read correctly and
                // was checkable against nothing.
                FacilityName: s3.Facility,
                IsAnonymisedOperator: true,
                // Read from the artifact, never typed here. This was a literal in an
                // earlier revision: a coordinate held in application code can drift
                // from the pipeline that produced it with nothing detecting the drift.
                BboxWgs84: FacilityBbox(),
                // No stage emits a facility footprint area as a number. S5 records one
                // only as prose, and this layer neither parses figures out of sentences
                // nor computes geodesy, so the numeric field stays null. The recorded
                // sentence travels in AreaKm2Reason so the reader gets the documented
                // statement instead of a silent gap.
                AreaKm2: null,
                AreaKm2Reason:
                    "No stage emits a facility area as a number, so there is none to read. "
                    + "S5 records it only as prose, in its own assumption ledger: \"" + red004Basis
                    + "\". This layer does not parse figures out of sentences and does not "
                    + "compute geometry, so the field is null rather than carrying a value "
                    + "no stage produced as one.",
                // The met point as S4 recorded it, split into components so the client
                // formats rather than parses a coordinate out of a sentence.
                MetPointLat: MetPointPart(dp, 0),
                MetPointLon: MetPointPart(dp, 1)),

            Measure: new MeasureSection(
                BottomUpKgPerH: s4.YHatKgPerH,
                BottomUpSigmaKgPerH: s4.SigmaYKgPerH,
                RelativeSigma: s4.SigmaRelative,
                GrossTco2eYr: residual.ImpactTco2eYr,
                IsGross: residual.ImpactIsGross,
                IsNet: false,
                NetStatus: residual.NetStatus,
                NetBlockedOn: residual.NetBlockedOn,
                NetBlockedReason: residual.NetBlockedReason,
                Basis: residual.ImpactBasis,
                R4: s4.R4,
                Confidence: confidence,
                // S5 already decided and recorded this label. It used to be recomputed
                // here as `Final < 50 ? "LOW" : "MODERATE"` -- which put a scientific
                // threshold in the display layer, invented in C#, present in no artifact
                // and in no threshold register. It happened to agree with the artifact
                // for this run, which is exactly why it survived: a hard-coded rule
                // that is accidentally right looks identical to a sourced one until the
                // artifact moves. The label is now read, so it cannot.
                ConfidenceLabel: s5.Inherited?.ConfidenceLabel ?? "",
                ConfidenceTerms: s4.Confidence is null ? null : new ConfidenceTerms(
                    s4.Confidence.Agreement, s4.Confidence.AgreementBasis,
                    s4.Confidence.Completeness, s4.Confidence.CompletenessBasis,
                    s4.Confidence.Independence, s4.Confidence.IndependenceBasis,
                    s4.Confidence.BindingCap, s4.Confidence.BindingCapReasons,
                    s4.Confidence.CapIsBinding)),

            VerifySatellite: new VerifySatelliteSection(
                // Detection and quantification are separate. The plume was seen; the
                // flux was never derived. These two flags must never be merged.
                PlumeDetected: s4.SatelliteAttributionStatus.Contains("DETECTION",
                    StringComparison.OrdinalIgnoreCase),
                PlumeDetectedEvidence: PlumeEvidence(dp, s5),
                Attribution: s5.Inherited?.SatelliteAttribution ?? "",
                EmissionQuantified: s4.SatelliteAttribution is not null,
                // Null. The numeric slot stays empty on purpose.
                FluxKgPerH: s4.SatelliteAttribution,
                UpperBound95KgPerH: s4.E4Constraint?.ValueKgPerH,
                ConstraintType: s4.E4Constraint?.Type ?? "",
                ConstraintBasis: s4.E4Constraint?.Basis ?? "",
                ConstraintNote: s4.E4Constraint?.Note ?? "",
                AttributionStatus: s4.SatelliteAttributionStatus,
                FacilityNdvi: NdviBlock.From(s2.VerFacility)),

            Reconcile: new ReconcileSection(
                Reconciliation: s4.Reconciliation,
                Reason: s4.ReconciliationReason,
                IndependentSources: s4.IndependentSources,
                // The pipeline's own count of evidence slots, from the record it fed to
                // the decision. This was a typed 5 -- correct today, and undetectable as
                // wrong if a sixth slot were ever added or one removed.
                EvidenceSlotsTotal: s5.Decision?.Inputs?.EvidenceSlotsTotal ?? s4.Sources.Count,
                Chi2Degenerate: s4.Chi2IsDegenerate,
                CovarianceRank: s4.CovarianceRank,
                DecisionOutcome: s5.Decision?.Outcome ?? "",
                DecisionReason: s5.Decision?.Reason ?? "",
                HumanReview: s5.Decision?.HumanReview ?? true,
                AutoExecutionPermitted: s5.Decision?.AutoExecutionPermitted ?? false,
                ExperimentC: s4.ExperimentC,
                RankingStability: s4.RankingStability,
                Ctxv: s4.CtxvStatus,
                Refusals: s4.Refusals),

            Reduce: new ReduceSection(
                Actions: s5.Actions,
                CatalogueSize: s5.ActionCatalogueSize,
                Applicable: s5.ActionsApplicable,
                Blocked: s5.ActionsBlocked,
                Residual: residual,
                BasisResidualTco2eYr: basis.ResidualTco2eYr,
                BasisDefinition: basis.Definition,
                Refusals: s5.Refusals),

            Restore: new RestoreSection(
                Company: plan.Company,
                Scenario: plan.Scenario,
                RequiredTrees: plan.RequiredTrees,
                ResidualIn: plan.ResidualIn,
                Sites: plan.Sites,
                Projects: plan.Projects,
                RegistryRows: registry.Rows,
                Totals: registry.Totals,
                RegistryHardRule: registry.HardRule,
                Rung: plan.Rung,
                RungLabel: plan.RungLabel,
                ConfidenceReason: plan.ConfidenceReason),

            VerifyRestoration: new VerifyRestorationSection(
                VerProject: NdviBlock.From(s2.VerProject),
                VerFacility: NdviBlock.From(s2.VerFacility),
                Screening: s2.Screening,
                TreesObserved: null,
                TreesObservedReason:
                    "PERMANENTLY NULL. Sentinel-2 L2A resolves 10 m, which observes canopy and " +
                    "shrub cover rather than stems. No counting method exists in this PoC, so " +
                    "this is null independently of whether vegetation change was detected."),

            AssetMarketplace: new AssetMarketplaceSection(
                Assets: assets.Assets,
                TwoAxes: assets.TwoAxes,
                ReadinessGate: assets.ReadinessGate,
                NAssets: assets.NAssets,
                LifecycleTransitionsDeclared: assets.LifecycleTransitionsDeclared,
                VerifiedAssetCount: assets.Assets.Count(a => a.Readiness == "verified"),
                TradableAssetCount: assets.Assets.Count(a => a.Tradable),
                AssetsWithAPrice: assets.Assets.Count(a => a.Price is not null),
                Refusals: assets.Refusals),

            StickyStatus: new StickyStatus(
                Confidence: confidence,
                // No "LOW" fallback. If the artifact ever stopped carrying the label, defaulting it
                // here would keep asserting a confidence verdict the pipeline never made.
                ConfidenceLabel: s5.Inherited?.ConfidenceLabel ?? "",
                Reconciliation: s4.Reconciliation,
                NetStatus: residual.NetStatus,
                IndependentSources: s4.IndependentSources,
                EvidenceSlotsTotal: s5.Decision?.Inputs?.EvidenceSlotsTotal ?? s4.Sources.Count,
                BannedState: Vocab.BannedState,
                TradingEnabled: false,
                PriceProduced: assets.Assets.Any(a => a.Price is not null)));
    }

    /// <summary>
    /// One component of the recorded facility met point.
    /// <para>
    /// Returns null rather than a default when S4 recorded no met point. A fallback
    /// here would be a coordinate invented in application code, which is the one
    /// thing a position on a map must never be.
    /// </para>
    /// </summary>
    private static double? MetPointPart(E4DiscriminatingPower dp, int index)
    {
        var mp = dp.AttributionRobustness?.FacilityMetPoint ?? [];
        return mp.Count > index ? mp[index] : null;
    }

    /// <summary>
    /// The evidence sentence for a detected plume, assembled from S4's recorded
    /// separation and bearing plus S5's recorded attribution string.
    /// <para>
    /// This sentence used to be authored here, and it was wrong: it stated the
    /// component lay "796 m north of the source centroid". S4 records 136.68 m, and
    /// S3's own prose says 137 m. The 796 figure was a leftover from before the S2-D4
    /// latitude-anchor correction, and because it lived in a string literal no test
    /// read it and no stage contradicted it -- the pipeline moved and the sentence did
    /// not. Composing it from the artifact makes that failure mode impossible.
    /// </para>
    /// </summary>
    private static string PlumeEvidence(E4DiscriminatingPower dp, S5Reduction s5)
    {
        var ar = dp.AttributionRobustness;
        var attribution = s5.Inherited?.SatelliteAttribution;

        var parts = new List<string> { "a filter-passing EMIT CH4PLM component lies within the AOI" };

        if (ar?.SeparationM is { } sep)
        {
            parts.Add($"the recorded separation from the facility met point is {sep:N0} m");
        }
        if (ar?.BearingFacilityToComponentDeg is { } bearing)
        {
            parts.Add($"on a recorded bearing of {bearing:N1} deg");
        }
        if (!string.IsNullOrWhiteSpace(attribution))
        {
            parts.Add($"attribution as recorded: {attribution}");
        }
        if (ar?.SeparationM is null && ar?.BearingFacilityToComponentDeg is null)
        {
            parts.Add("no separation or bearing was recorded for this component");
        }

        return string.Join("; ", parts) + ".";
    }

    /// <summary>
    /// The measured facility footprint, taken from the artifact.
    /// <para>
    /// Failing here is deliberate. A facility with no geometry cannot be drawn, and
    /// defaulting to an empty list would let a map render an empty frame that looks
    /// like "no emissions here" rather than "the pipeline did not record where the
    /// facility is". Those are different statements and only one of them is true.
    /// </para>
    /// </summary>
    private IReadOnlyList<double> FacilityBbox()
    {
        var plan = store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var bbox = plan.Company?.FacilityBboxWgs84 ?? [];
        if (bbox.Count != 4)
        {
            throw new InvalidOperationException(
                "data/s6/restoration_plan.json company.facility_bbox_wgs84 must hold " +
                $"[west, south, east, north]; found {bbox.Count} value(s). The facility " +
                "footprint is read from the artifact only -- no coordinate is written " +
                "in application code.");
        }
        return bbox;
    }

    /// <summary>
    /// Cross-artifact invariants. These run once on the assembled chain rather than
    /// per-record, because each one is a statement about the chain as a whole: if
    /// any of them fails, the numbers on screen would tell a story the evidence
    /// does not support.
    /// </summary>
    private static void RunGlobalChecks(
        S4Reconciliation s4, S5Reduction s5, RestorationPlan plan,
        TreeRegistry registry, Sentinel2Verification s2, AssetRegistry assets)
    {
        // The verdict must still be unresolved. If a future run reaches agreement,
        // the wording of the whole screen changes and that deserves a deliberate edit.
        Guardrails.G01NoAffirmativeConfirmation(
        [
            ("s4.reconciliation_reason", s4.ReconciliationReason),
            ("s5.decision.reason", s5.Decision?.Reason ?? ""),
            ("s4.ground_estimate_basis", s4.GroundEstimateBasis),
            ("s4.e4_constraint.note", s4.E4Constraint?.Note ?? ""),
            ("s2.ver_project.caveat", s2.VerProject?.Result?.Caveat ?? ""),
            ("s2.ver_facility.caveat", s2.VerFacility?.Result?.Caveat ?? ""),
            ("plan.required_trees.caveat", plan.RequiredTrees?.Caveat ?? ""),
            ("registry.hard_rule", registry.HardRule),
        ]);

        Guardrails.G02DetectionIsNotMeasurement(
            plumeDetected: true,
            emissionQuantified: s4.SatelliteAttribution is not null,
            satelliteValue: s4.SatelliteAttribution,
            field: "s4.satellite_attribution");

        Guardrails.G08NoNetClaim(
            s5.Residual?.NetStatus ?? "", figureLabelledNet: false, field: "chain");

        Guardrails.G09ResidualCarriesNotNet(
            s5.Residual?.Basis?.IsNet, s5.Residual?.NetStatus, "s5.residual.basis");

        // Both verifications must be either genuinely computed or honestly null.
        Guardrails.G10NoSyntheticSubstitution(
            s2.VerProject?.Result?.Status,
            hasAnyValue: s2.VerProject?.Result?.DeltaNdviDid is not null,
            field: "ver_project",
            effectDetected: s2.VerProject?.Result?.EffectDetected);

        Guardrails.G10NoSyntheticSubstitution(
            s2.VerFacility?.Result?.Status,
            hasAnyValue: s2.VerFacility?.Result?.DeltaNdviDid is not null,
            field: "ver_facility",
            effectDetected: s2.VerFacility?.Result?.EffectDetected);

        // The banned state is the NAME of the state that does not exist, not a value
        // on either axis. An earlier version passed it as the readiness argument to
        // G05, and the guard correctly refused to serve -- which is the guard working
        // as intended. What belongs here is a consistency check: the artifact and the
        // C# constant must name the same prohibited state, or the UI would describe
        // the rule differently from the rule that actually runs.
        if (!string.Equals(assets.TwoAxes?.BannedState, Domain.Vocab.BannedState,
                StringComparison.OrdinalIgnoreCase))
        {
            throw new GuardrailViolationException(
                GuardrailId.G05NoCertifiedState,
                "the artifact's banned state must match the one this build bans",
                $"artifact says '{assets.TwoAxes?.BannedState}', build bans '{Domain.Vocab.BannedState}'");
        }

        // The screening rule must require both significance and magnitude.
        var scr = s2.Screening;
        if (scr is not null)
        {
            foreach (var (key, result) in new[]
                     {
                         ("ver_project", s2.VerProject?.Result),
                         ("ver_facility", s2.VerFacility?.Result),
                     })
            {
                if (result?.Status != "COMPUTED") continue;

                // Evaluate the pre-registered rule exactly as it was registered: both
                // p < alpha AND |DiD| > effect_min. If a threshold is absent the rule
                // cannot be evaluated, which is itself a finding rather than a pass.
                if (result.PValue is null || result.DeltaNdviDid is null)
                {
                    throw new GuardrailViolationException(
                        GuardrailId.G10NoSyntheticSubstitution,
                        "a COMPUTED result must carry p_value and delta_ndvi_did",
                        $"{key} is COMPUTED but reports p={result.PValue?.ToString() ?? "null"} " +
                        $"DiD={result.DeltaNdviDid?.ToString() ?? "null"}");
                }

                var expected = result.PValue < scr.Alpha
                               && Math.Abs(result.DeltaNdviDid.Value) > scr.EffectMinNdvi;

                if (result.EffectDetected != expected)
                {
                    throw new GuardrailViolationException(
                        GuardrailId.G10NoSyntheticSubstitution,
                        "effect_detected must equal (p < alpha) AND (|DiD| > effect_min)",
                        $"{key} reports effect_detected={result.EffectDetected} but the " +
                        $"pre-registered rule evaluates to {expected}");
                }
            }
        }
    }
}

// -----------------------------------------------------------------------------

/// <summary>NDVI figures for one verification, quoted verbatim with their caveats.</summary>
public sealed record NdviBlock(
    string? VerificationId,
    string? Question,
    string? DataSource,
    double? Before,
    double? After,
    double? ControlBefore,
    double? ControlAfter,
    string? ControlName,
    double? DeltaTreatment,
    double? DeltaControl,
    double? DeltaDid,
    double? CohenD,
    double? PValue,
    int? NPxTreatment,
    int? NPxControl,
    bool? EffectDetected,
    string? Claim,
    double? EffectMinNdvi,
    double? Alpha,
    string? Status,
    string? Caveat,
    string? EffectSizeInterpretation,
    IReadOnlyList<string> NotClaimed)
{
    /// <summary>
    /// True when both pre-registered thresholds are known. Without both, the verdict
    /// is unknown rather than false: assuming a floor of 0 would call every
    /// difference an effect, and assuming 0.01 would call none of them one.
    /// </summary>
    public bool ThresholdsKnown =>
        PValue is not null && Alpha is not null && EffectMinNdvi is not null;

    /// <summary>
    /// True when p clears alpha but the magnitude does not clear the floor. This is
    /// the case that matters in this project: the p-value is astronomically small
    /// while the effect is operationally meaningless, and the pre-registered rule
    /// requires both.
    /// </summary>
    public bool SignificanceWithoutMagnitude =>
        ThresholdsKnown
        && PValue < Alpha
        && (DeltaDid is null || Math.Abs(DeltaDid.Value) <= EffectMinNdvi);

    /// <summary>True only when both pre-registered conditions were evaluated and both passed.</summary>
    public bool MeetsPreRegisteredRule =>
        ThresholdsKnown
        && PValue < Alpha
        && DeltaDid is not null
        && Math.Abs(DeltaDid.Value) > EffectMinNdvi;

    public static NdviBlock? From(S2Verification? v)
    {
        if (v is null) return null;
        var r = v.Result;
        var sel = v.ControlSelected;
        return new NdviBlock(
            v.VerificationId, v.Question, v.DataSource,
            r?.NdviBefore ?? v.Treatment?.Before?.NdviMean,
            r?.NdviAfter ?? v.Treatment?.After?.NdviMean,
            r?.ControlBefore ?? sel?.BeforeNdvi,
            r?.ControlAfter ?? sel?.AfterNdvi,
            sel?.Name,
            r?.DeltaTreatment, r?.DeltaControl, r?.DeltaNdviDid,
            r?.EffectSizeCohenD, r?.PValue, r?.NPxTreatment, r?.NPxControl,
            r?.EffectDetected, r?.Claim,
            // Read straight through. An earlier version defaulted these to 0.01 and
            // 0.05, which put two pre-registered thresholds into the source as
            // literals. A threshold that can be invented by omission is not
            // pre-registered; it is a default wearing a lab coat.
            r?.MinEffectNdvi,
            r?.Alpha,
            r?.Status, r?.Caveat, r?.EffectSizeInterpretation,
            r?.NotClaimed ?? []);
    }
}

public sealed record FacilityBlock(
    string FacilityName, bool IsAnonymisedOperator,
    IReadOnlyList<double> BboxWgs84,
    /// <summary>
    /// Always null in this PoC. No stage emits a facility footprint area as a number,
    /// so there is no field to read and none is published. S5 records one only as
    /// prose, which is quoted in <see cref="FacilityBlock.AreaKm2Reason"/> rather than
    /// parsed into a value here.
    /// </summary>
    double? AreaKm2, string AreaKm2Reason,
    /// <summary>[lat, lon] as S4 recorded them, or null if it recorded none.</summary>
    double? MetPointLat, double? MetPointLon);

public sealed record ConfidenceTerms(
    double Agreement, string AgreementBasis,
    double Completeness, string CompletenessBasis,
    double Independence, string IndependenceBasis,
    double BindingCap, IReadOnlyList<string> BindingCapReasons, bool CapIsBinding);

public sealed record MeasureSection(
    double BottomUpKgPerH, double BottomUpSigmaKgPerH, double RelativeSigma,
    double GrossTco2eYr, bool IsGross, bool IsNet, string NetStatus,
    IReadOnlyList<string> NetBlockedOn, string NetBlockedReason, string Basis,
    double R4, double? Confidence, string ConfidenceLabel, ConfidenceTerms? ConfidenceTerms);

public sealed record VerifySatelliteSection(
    bool PlumeDetected, string PlumeDetectedEvidence, string Attribution,
    bool EmissionQuantified, double? FluxKgPerH, double? UpperBound95KgPerH,
    string ConstraintType, string ConstraintBasis, string ConstraintNote,
    string AttributionStatus, NdviBlock? FacilityNdvi);

public sealed record ReconcileSection(
    string Reconciliation, string Reason, int IndependentSources, int EvidenceSlotsTotal,
    bool Chi2Degenerate, int CovarianceRank,
    string DecisionOutcome, string DecisionReason, bool HumanReview,
    bool AutoExecutionPermitted,
    NotComputableBlock? ExperimentC, NotComputableBlock? RankingStability,
    CtxvStatus? Ctxv, IReadOnlyList<Refusal> Refusals);

public sealed record ReduceSection(
    IReadOnlyList<ReductionAction> Actions, int CatalogueSize, int Applicable, int Blocked,
    ResidualBlock Residual, double BasisResidualTco2eYr, string BasisDefinition,
    IReadOnlyList<Refusal> Refusals);

public sealed record RestoreSection(
    Company? Company, Scenario? Scenario, RequiredTrees? RequiredTrees,
    ResidualIn? ResidualIn, IReadOnlyList<Site> Sites,
    IReadOnlyList<RestorationProject> Projects,
    IReadOnlyList<TreeRegistryRow> RegistryRows,
    RegistryTotals? Totals, string RegistryHardRule, int Rung, string RungLabel,
    string ConfidenceReason);

public sealed record VerifyRestorationSection(
    NdviBlock? VerProject, NdviBlock? VerFacility, S2Screening? Screening,
    int? TreesObserved, string TreesObservedReason);

public sealed record AssetMarketplaceSection(
    IReadOnlyList<AssetRecord> Assets, TwoAxes? TwoAxes, ReadinessGate? ReadinessGate,
    int NAssets, IReadOnlyList<LifecycleTransition> LifecycleTransitionsDeclared,
    int VerifiedAssetCount, int TradableAssetCount, int AssetsWithAPrice,
    IReadOnlyList<Refusal> Refusals);

/// <summary>
/// The permanently visible header. These five facts are the ones most likely to be
/// lost in a screenshot or a summary, so they are pinned rather than buried in a
/// section: low confidence, unresolved reconciliation, blocked net, no trading, no
/// certification.
/// </summary>
public sealed record StickyStatus(
    double? Confidence, string ConfidenceLabel, string Reconciliation, string NetStatus,
    int IndependentSources, int EvidenceSlotsTotal, string BannedState,
    bool TradingEnabled, bool PriceProduced);

public sealed record ChainView(
    FacilityBlock Facility,
    MeasureSection Measure,
    VerifySatelliteSection VerifySatellite,
    ReconcileSection Reconcile,
    ReduceSection Reduce,
    RestoreSection Restore,
    VerifyRestorationSection VerifyRestoration,
    AssetMarketplaceSection AssetMarketplace,
    StickyStatus StickyStatus);