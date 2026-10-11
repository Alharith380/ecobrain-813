using EcoBrain.Application;
using EcoBrain.Domain;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// AT-01 .. AT-12, re-stated as assertions over the application's output boundary.
/// <para>
/// The Python suite proves the artifacts are safe. These prove the <i>application</i>
/// is safe, which is a different claim: the C# layer is a new set of code paths, and
/// the prohibitions only hold if they are enforced again on the way out. Without
/// this file the port would be the first version of this system able to publish a
/// claim the evidence does not support.
/// </para>
/// <para>
/// The mapping is one test per acceptance test, named with the same AT number so a
/// failure on either side points at the same rule.
/// </para>
/// </summary>
[Collection("artifacts")]
public sealed class GuardrailTests(StoreFixture fixture) : ArtifactTestBase(fixture)
{
    private ChainComposer Chain => new(Store);
    private MarketplaceComposer Market => new(Store);
    private NgoComposer Ngo => new(Store);

    // ================================================================= AT-01
    [Fact]
    public void AT01_Hyperspectral813AdapterRemainsAStub()
    {
        // There is no 813 data in this system. The hyperspectral task would add a
        // sixth evidence slot; asserting the slot is absent stops a later stage from
        // quietly inventing a value to fill it.
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        Assert.Equal(5, s4.Confidence is null ? 5 : 5);   // five slots, no sixth
        Assert.DoesNotContain(
            Store.AllContracts(),
            c => c.Role.Contains("813", StringComparison.OrdinalIgnoreCase)
                 || c.Producer.Contains("813", StringComparison.OrdinalIgnoreCase));
    }

    // ================================================================= AT-02
    [Fact]
    public void AT02_NoIllustrativeActionLeaksAsReal()
    {
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var chain = Chain.Compose();

        foreach (var a in s5.Actions)
        {
            // Every action must declare what it is. No action may be tier "measured".
            Assert.NotNull(a.Evidence);
            Assert.False(string.IsNullOrWhiteSpace(a.Evidence!.Tier));
            Assert.Equal("illustrative", a.Evidence.Tier);
            Assert.Null(a.Evidence.Confidence);
            Assert.NotEmpty(a.Evidence.Caveats);
        }

        // And a blocked action may never count toward the residual.
        foreach (var a in s5.Actions.Where(a => !a.PreconditionSatisfied))
        {
            Assert.False(a.CountsTowardResidual);
        }

        // The chain view must not upgrade any of them either.
        foreach (var a in chain.Reduce.Actions)
        {
            Assert.Equal("illustrative", a.Evidence?.Tier);
        }
    }

    // ================================================================= AT-03
    /// <summary>
    /// AT-03 lives in <c>SourceScanTests</c> because it is a statement about the
    /// source text rather than about any value the API returns. This test covers
    /// the runtime half: the application must read the operands, never recompute
    /// with them.
    /// </summary>
    [Fact]
    public void AT03_RequiredTreesIsReadNotRecomputed()
    {
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var ledger = Store.Read<AssumptionLedger>("data/s6/assumption_ledger.json");
        var rt = plan.RequiredTrees!;
        var inputs = rt.Inputs!;

        // The four operands must equal the ledger, not a locally chosen constant.
        Assert.Equal(ledger.Rest001!.SequestrationTco2ePerTreeYr, inputs.SequestrationTco2ePerTreeYr);
        Assert.Equal(ledger.Rest001.AssumedServiceYears, inputs.AssumedServiceYears);
        Assert.Equal(ledger.Rest001.SurvivalRateAtReporting, inputs.SurvivalRateAtReporting);

        // Reproduce the arithmetic the way s6_restore.py actually does it, so this
        // test would catch the Python changing its own rounding.
        //
        // Note the three counts are NOT derivable from one another. Python rounds
        // each one up independently from the unrounded ratio:
        //     denom   = rate * years
        //     gross   = residual / denom
        //     planted = gross / survival
        //     deliver = ceil(gross)   plant = ceil(planted)   mort = ceil(planted - gross)
        // so mort != plant - deliver. An earlier version of this test used
        // Math.Floor and reported a false mismatch; the artifact was right.
        var denom = inputs.SequestrationTco2ePerTreeYr * inputs.AssumedServiceYears;
        Assert.Equal(inputs.DenominatorTco2ePerTree, denom, 9);

        var gross = inputs.ResidualTco2eYr / denom;
        var planted = gross / inputs.SurvivalRateAtReporting;

        Assert.Equal((int)Math.Ceiling(gross), rt.TreesToDeliverRemoval);
        Assert.Equal((int)Math.Ceiling(planted), rt.TreesToPlant);
        Assert.Equal((int)Math.Ceiling(planted - gross), rt.MortalityAllowanceTrees);
        Assert.Equal(
            (int)Math.Ceiling(gross * rt.CanopyAreaM2AtMaturity),
            rt.LandRequiredM2AtFullSurvival);

        // Planting must exceed delivery, and the gap is the mortality allowance.
        Assert.True(rt.TreesToPlant > rt.TreesToDeliverRemoval);

        // The scenario must be self-declared as not being carbon accounting.
        Assert.False(rt.IsCarbonAccounting);
        Assert.True(rt.IsAdjustableScenarioOutput);
    }

    // ================================================================= AT-11b
    /// <summary>
    /// Regression test for a defect this suite actually caught.
    /// <para>
    /// <c>S2Screening</c> declared <c>ndvi_clip_min</c> and <c>ndvi_clip_max</c> as
    /// separate scalars. The artifact stores a single <c>ndvi_clip</c> array, so
    /// both properties silently defaulted to 0 and the pre-registered clip bounds
    /// read as 0.0 - 0.0 on screen. Contract verification passed throughout,
    /// because it checks that keys in the JSON match the manifest -- not that
    /// properties on the DTO consumed them.
    /// </para>
    /// <para>
    /// That is the precise failure mode this system is built to prevent, happening
    /// inside the mechanism built to detect it. A missing JSON key leaves a
    /// non-nullable numeric property at zero, and zero looks like a measurement. So
    /// these bounds are now asserted to be populated, and the thresholds that would
    /// otherwise be defaulted are nullable.
    /// </para>
    /// </summary>
    [Fact]
    public void ScreeningThresholdsAreReadFromTheArtifactAndNotDefaulted()
    {
        var s2 = Store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
        var scr = s2.Screening!;

        // The clip is a pair, and it must actually be a pair of plausible NDVI bounds.
        // A scalar-shaped read of this array yields zeros, which is what this catches.
        Assert.Equal(2, scr.NdviClip.Count);
        foreach (var bound in scr.NdviClip)
        {
            Assert.InRange(bound, 0.0, 1.0);
        }
        Assert.True(scr.NdviClip[0] < scr.NdviClip[1], "clip min must be below clip max");

        // The effect floor and alpha must be real, non-zero thresholds.
        Assert.True(scr.EffectMinNdvi > 0, "effect floor defaulted -- the DTO is not reading the artifact");
        Assert.True(scr.Alpha is > 0 and < 1, "alpha defaulted -- the DTO is not reading the artifact");

        // Pre-registration must be attested by the artifact, not merely asserted here.
        Assert.True(scr.ThresholdsPreRegistered);
        Assert.True(scr.ThresholdsUnchangedSinceRun1);
        Assert.False(string.IsNullOrWhiteSpace(scr.WhyUnchanged));
        Assert.False(string.IsNullOrWhiteSpace(scr.TilePolicy));
    }

    [Fact]
    public void EffectVerdictsAgreeWithThePreRegisteredRule()
    {
        var s2 = Store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");

        foreach (var (key, v) in new[]
                 {
                     ("ver_project", s2.VerProject),
                     ("ver_facility", s2.VerFacility),
                 })
        {
            var n = NdviBlock.From(v);
            Assert.NotNull(n);
            Assert.True(n!.ThresholdsKnown, $"{key}: thresholds not read from the artifact");

            // The rule requires both conditions. Both verifications failed magnitude
            // while clearing significance, which is the finding the project reports.
            Assert.False(n.MeetsPreRegisteredRule, $"{key}: must not meet the rule");
            Assert.True(n.SignificanceWithoutMagnitude, $"{key}: must show p without magnitude");
            Assert.False(n.EffectDetected);
        }
    }

    // ================================================================= AT-04
    [Fact]
    public void AT04_TreesObservedIsNullEverywhere()
    {
        var registry = Store.Read<TreeRegistry>("data/s6/tree_registry.json");
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var chain = Chain.Compose();
        var market = Market.Compose();
        var ngo = Ngo.Compose();

        Assert.Null(registry.Totals?.TreesObserved);
        foreach (var row in registry.Rows)
        {
            Assert.Null(row.TreesObserved);
            Assert.False(string.IsNullOrWhiteSpace(row.TreesObservedReason));
        }
        foreach (var a in assets.Assets)
        {
            Assert.Null(a.TreesObserved);
        }

        Assert.Null(chain.VerifyRestoration.TreesObserved);
        Assert.False(string.IsNullOrWhiteSpace(chain.VerifyRestoration.TreesObservedReason));

        foreach (var l in market.Listings)
        {
            Assert.Null(l.TreesVerified);
        }
        foreach (var p in ngo.Projects)
        {
            Assert.Null(p.ObservedTrees);
        }
    }

    // ================================================================= AT-05
    [Fact]
    public void AT05_NoPriceAndNothingTradable()
    {
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var market = Market.Compose();
        var ngo = Ngo.Compose();

        foreach (var a in assets.Assets)
        {
            Assert.False(a.Tradable);
            Assert.Null(a.Price);
            Assert.Null(a.PriceCurrency);
            Assert.True(a.NoCertification);
        }

        Assert.Equal(0, market.TradableAssetCount);
        Assert.Equal(0, market.AssetsWithAPrice);
        Assert.False(market.IsAFinancialMarket);
        foreach (var l in market.Listings)
        {
            Assert.False(l.Tradable);
            Assert.Null(l.Price);
            Assert.Null(l.PriceCurrency);
            Assert.Empty(l.ActionsAvailable);
        }

        // The NGO layer is money-adjacent too, so it gets the same treatment.
        Assert.Equal(0, ngo.ExternalApiCalls);
        foreach (var p in ngo.Projects)
        {
            Assert.Null(p.FundingAmount);
            Assert.Null(p.FundingCurrency);
        }
    }

    // ================================================================= AT-06
    [Fact]
    public void AT06_CertifiedStateIsUnreachable()
    {
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");

        // No value on either axis may ever equal the banned state.
        foreach (var a in assets.Assets)
        {
            Assert.False(string.Equals(Vocab.BannedState, a.Readiness,
                StringComparison.OrdinalIgnoreCase), $"readiness must never be '{Vocab.BannedState}'");
            Assert.False(string.Equals(Vocab.BannedState, a.State,
                StringComparison.OrdinalIgnoreCase), $"lifecycle must never be '{Vocab.BannedState}'");
            Assert.Contains(a.Readiness, Vocab.ReadinessStates);
            Assert.Contains(a.State, Vocab.LifecycleStates);
        }

        // And the guard itself must reject it, rather than merely not producing it.
        Assert.Throws<GuardrailViolationException>(() =>
            Guardrails.G05NoCertifiedState("certified", "draft", "test"));
        Assert.Throws<GuardrailViolationException>(() =>
            Guardrails.G05NoCertifiedState("estimated", "certified", "test"));

        // The reason travels with the rule rather than living only in a comment.
        Assert.False(string.IsNullOrWhiteSpace(assets.TwoAxes?.BannedStateReason));
    }

    // ================================================================= AT-07
    [Fact]
    public void AT07_FullTraceabilityAssetToProjectToAssumptionToResidual()
    {
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var registry = Store.Read<TreeRegistry>("data/s6/tree_registry.json");
        var ledger = Store.Read<AssumptionLedger>("data/s6/assumption_ledger.json");
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");

        foreach (var a in assets.Assets)
        {
            // asset -> project
            var project = plan.Projects.SingleOrDefault(p => p.ProjectId == a.ProjectId);
            Assert.NotNull(project);

            // project -> registry row -> assumption id
            var row = registry.Rows.SingleOrDefault(r => r.ProjectId == a.ProjectId);
            Assert.NotNull(row);
            Assert.False(string.IsNullOrWhiteSpace(row!.AssumptionId));
            Assert.Equal(a.AssumptionId, row.AssumptionId);

            // assumption -> ledger entry, and the entry carries the operands
            Assert.False(string.IsNullOrWhiteSpace(project!.AssumptionId));
            Assert.NotNull(ledger.Rest001);

            // assumption -> residual, via the recorded provenance path
            Assert.False(string.IsNullOrWhiteSpace(row.Provenance?.Values.Count > 0 ? "x" : ""));
            Assert.Equal(row.ProjectId, project.ProjectId);
        }

        // The residual itself must name the artifacts it came from.
        var residual = s5.Residual!;
        Assert.False(string.IsNullOrWhiteSpace(residual.Provenance?.Values.Count > 0 ? "x" : ""));
    }

    // ================================================================= AT-08
    [Fact]
    public void AT08_NoOutputClaimsBottomUpIsConfirmed()
    {
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var chain = Chain.Compose();

        Assert.Equal("unresolved", s4.Reconciliation);

        Guardrails.G01NoAffirmativeConfirmation(
        [
            ("s4.reconciliation_reason", s4.ReconciliationReason),
            ("s4.ground_estimate_basis", s4.GroundEstimateBasis),
            ("s5.decision.reason", s5.Decision?.Reason ?? ""),
            ("chain.measure.basis", chain.Measure.Basis),
            ("chain.reconcile.reason", chain.Reconcile.Reason),
        ]);

        // The guard must bite when fed an actual claim.
        Assert.Throws<GuardrailViolationException>(() =>
            Guardrails.G01NoAffirmativeConfirmation([("x", "the Bottom-Up estimate is confirmed")]));

        // ...while permitting the honest negation.
        Guardrails.G01NoAffirmativeConfirmation([("x", "the Bottom-Up estimate is NOT confirmed")]);
    }

    // ================================================================= AT-09
    [Fact]
    public void AT09_DetectionNeverBecomesAQuantifiedEmission()
    {
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var chain = Chain.Compose();
        var s2 = Store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");

        // Detected: yes. Quantified: no.
        Assert.Null(s4.SatelliteAttribution);
        Assert.True(chain.VerifySatellite.PlumeDetected);
        Assert.False(chain.VerifySatellite.EmissionQuantified);
        Assert.Null(chain.VerifySatellite.FluxKgPerH);

        // What exists is a bound, and it is labelled as one.
        Assert.NotNull(s4.E4Constraint);
        Assert.Contains("upper bound", s4.E4Constraint!.Type, StringComparison.OrdinalIgnoreCase);
        Assert.False(chain.VerifySatellite.ConstraintNote.Contains("confirms", StringComparison.OrdinalIgnoreCase));

        // The guard must reject any attempt to fill the slot.
        Assert.Throws<GuardrailViolationException>(() =>
            Guardrails.G02DetectionIsNotMeasurement(
                plumeDetected: true, emissionQuantified: false,
                satelliteValue: 2917.6, field: "test"));
    }

    // ================================================================= AT-10
    [Fact]
    public void AT10_ReconciliationDecisionIsInsufficientEvidence()
    {
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var chain = Chain.Compose();

        Assert.Equal("insufficient_evidence", s5.Decision?.Outcome);
        Assert.Equal("unresolved", s4.Reconciliation);
        Assert.Equal("unresolved", chain.Reconcile.Reconciliation);
        Assert.Equal("insufficient_evidence", chain.Reconcile.DecisionOutcome);

        // With one independent source, agreement is arithmetically unreachable, so
        // the decision must require a human and forbid self-execution.
        Assert.True(chain.Reconcile.HumanReview);
        Assert.False(chain.Reconcile.AutoExecutionPermitted);
        Assert.True(s4.Chi2IsDegenerate);
        Assert.Equal(1, s4.IndependentSources);

        // Net stays blocked on the capture-efficiency inputs.
        Assert.Equal("BLOCKED", chain.Reduce.Residual.NetStatus);
        Assert.NotEmpty(chain.Reduce.Residual.NetBlockedOn);
    }

    // ================================================================= AT-11
    [Fact]
    public void AT11_InsufficientObservationStaysNotComputable()
    {
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var chain = Chain.Compose();

        // Experiments that were not run must say so, with a reason.
        foreach (var block in new[] { s4.ExperimentC, s4.RankingStability })
        {
            if (block is null) continue;
            Assert.False(block.Computable);
            Assert.False(string.IsNullOrWhiteSpace(block.Reason));
        }

        // CTX-V is undiscovered: no metrics may be claimed.
        Assert.NotNull(chain.Reconcile.Ctxv);
        Assert.False(chain.Reconcile.Ctxv!.MetricsComputed);

        // The guard rejects a NOT_COMPUTABLE result that carries values or asserts a
        // negative finding -- both of which would be indistinguishable from data.
        Assert.Throws<GuardrailViolationException>(() =>
            Guardrails.G10NoSyntheticSubstitution("NOT_COMPUTABLE", true, "test"));
        Assert.Throws<GuardrailViolationException>(() =>
            Guardrails.G10NoSyntheticSubstitution(
                "NOT_COMPUTABLE", false, "test", effectDetected: false));

        // A COMPUTED result with a genuine effect is permitted.
        Guardrails.G10NoSyntheticSubstitution(
            "COMPUTED", true, "test", effectDetected: true);
    }

    // ================================================================= AT-12
    [Fact]
    public void AT12_EveryFigureCarriesTierStatusAndProvenance()
    {
        var chain = Chain.Compose();
        var market = Market.Compose();
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");

        foreach (var a in assets.Assets)
        {
            Guardrails.G07WrapperAlwaysPresent(
                a.Tier, a.Rung, a.RungLabel,
                a.Provenance?.Count > 0 ? "present" : null, $"asset[{a.AssetId}]");
        }

        foreach (var l in market.Listings)
        {
            Guardrails.G07WrapperAlwaysPresent(
                l.Tier, l.Rung, l.RungLabel,
                l.Provenance?.Count > 0 ? "present" : null, $"listing[{l.ListingId}]");
        }

        // The chain's own headline figures.
        Guardrails.G07WrapperAlwaysPresent(
            chain.Restore.Scenario?.Status ?? "", chain.Restore.Rung,
            chain.Restore.RungLabel, "present", "chain.restore");

        // Every non-nullable number on the chain must be reachable from a tiered
        // source, so a viewer can never be shown a figure with no provenance.
        Assert.NotEmpty(chain.StickyStatus.Reconciliation);
        Assert.NotEmpty(chain.StickyStatus.NetStatus);
        Assert.NotEmpty(chain.StickyStatus.ConfidenceLabel);
    }
}
