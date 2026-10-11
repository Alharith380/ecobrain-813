using EcoBrain.Domain;

namespace EcoBrain.Application;

/// <summary>
/// Assembles the S8 marketplace listings from artifacts that already exist.
/// <para>
/// This is composition, not computation. Each figure is copied from a stage
/// output that Python already decided; the only work done here is joining an asset
/// to its project and its reduction position. In particular
/// <c>required_trees</c> is never re-derived -- dividing the residual by a rate
/// would mean the C# layer held a sequestration constant, which is precisely what
/// acceptance test AT-03 forbids on the Python side.
/// </para>
/// </summary>
public sealed class MarketplaceComposer(IArtifactStore store)
{
    public MarketplaceView Compose()
    {
        var assets = store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var plan = store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var registry = store.Read<TreeRegistry>("data/s6/tree_registry.json");
        var s5 = store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var s4 = store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var s2 = store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");

        var residual = s5.Residual
            ?? throw new InvalidOperationException("s5_reduction.json has no residual block");
        var basis = residual.Basis
            ?? throw new InvalidOperationException(
                $"residual basis variant '{residual.BasisVariant}' is absent from variants");

        // G09 -- the residual must keep declaring itself non-net before we build on it.
        Guardrails.G09ResidualCarriesNotNet(basis.IsNet, residual.NetStatus, "s5.residual.basis");

        // G02 -- carry the detection/quantification distinction through unchanged.
        Guardrails.G02DetectionIsNotMeasurement(
            s4.SatelliteAttribution is not null ? true : false,
            emissionQuantified: false,
            satelliteValue: s4.SatelliteAttribution,
            field: "s4.satellite_attribution");

        var ver = s2.VerProject?.Result;
        var listings = new List<MarketplaceListing>(assets.Assets.Count);

        foreach (var a in assets.Assets)
        {
            var row = registry.Rows.FirstOrDefault(r => r.ProjectId == a.ProjectId);
            var project = plan.Projects.FirstOrDefault(p => p.ProjectId == a.ProjectId);

            Guardrails.G03TreesObservedStaysNull(a.TreesObserved, $"asset[{a.AssetId}].trees_observed");
            Guardrails.G04NoPriceNoTradable(a.Tradable, a.Price, a.PriceCurrency, $"asset[{a.AssetId}]");
            Guardrails.G05NoCertifiedState(a.Readiness, a.State, $"asset[{a.AssetId}]");
            Guardrails.G06ReadinessNeedsIndependentProof(
                a.Readiness, ver?.EffectDetected, $"asset[{a.AssetId}]");
            Guardrails.G07WrapperAlwaysPresent(
                a.Tier, a.Rung, a.RungLabel, a.Provenance?.Count > 0 ? "present" : null,
                $"asset[{a.AssetId}]");

            listings.Add(new MarketplaceListing(
                ListingId: $"LST-{a.AssetId}",
                CompanyId: a.OwnerId ?? plan.Company?.CompanyId ?? "",
                CompanyDisplay: plan.Company?.DisplayName ?? "",
                EmissionsTco2eYr: residual.ImpactTco2eYr,
                EmissionsIsGross: residual.ImpactIsGross,
                EmissionsIsNet: false,
                EmissionsBasis: residual.ImpactBasis,
                ReductionTco2eYr: residual.ReductionApplicableTco2eYr,
                ReductionBasis:
                    $"only actions whose precondition the PoC can satisfy " +
                    $"({s5.ActionsApplicable} of {s5.ActionCatalogueSize})",
                ResidualTco2eYr: basis.ResidualTco2eYr,
                ResidualBasisVariant: residual.BasisVariant,
                NetStatus: residual.NetStatus,
                TreesRequired: a.TreesTarget,
                TreesRegistered: row?.TreesRegisteredPlanted ?? a.TreesClaimed,
                // Null by rule. No method in this system can count stems from 10 m imagery.
                TreesVerified: null,
                TreesVerifiedReason:
                    "no method in this PoC can count trees; Sentinel-2 resolves 10 m canopy, " +
                    "not stems. This stays null whether or not vegetation change was detected.",
                GapTrees: a.SurplusTrees,
                GapMeaning: a.SurplusMeaning,
                Readiness: a.Readiness,
                LifecycleState: a.State,
                Status: a.Status,
                Tradable: false,
                Price: null,
                PriceCurrency: null,
                PriceDisplay: "SIMULATED - no price is produced by this system",
                ActionsAvailable: Array.Empty<string>(),
                ActionsWithheldReason:
                    "no order, bid, offer, purchase or settlement action exists. " +
                    "This is a record display, not a trading surface.",
                AssetId: a.AssetId,
                ProjectId: a.ProjectId,
                // The location the S7 registry already records. This was read by the
                // DTO and then dropped on the way to the response, so a page that
                // tried to show a listing's footprint rendered nothing at all --
                // an absent coordinate, silently, on a board about provenance.
                BboxWgs84: a.Location?.BboxWgs84 ?? [],
                AreaM2: a.Location?.AreaM2,
                LandState: a.Location?.LandState,
                VerificationStatus: a.VerificationStatus,
                VerificationDetail: a.VerificationDetail,
                IndependentCheck: ver is null ? null : new IndependentCheck(
                    ver.Status, ver.Claim, ver.EffectDetected, ver.DeltaNdviDid,
                    ver.PValue, ver.EffectSizeCohenD,
                    s2.VerProject?.DataSource),
                AssumptionId: a.AssumptionId,
                Tier: a.Tier,
                Rung: a.Rung,
                RungLabel: a.RungLabel,
                Confidence: a.Confidence,
                ConfidenceReason: a.ConfidenceReason,
                Provenance: a.Provenance));
        }

        return new MarketplaceView(
            IsAFinancialMarket: false,
            WhatThisIs:
                "A listing board over provenance: companies, their reduction position, their " +
                "restoration registry, the assets those projects produced, and the evidence " +
                "behind each figure.",
            WhatThisIsNot: new[]
            {
                "no order book, no bids, no asks, no matching engine",
                "no price, no currency, no settlement, no transfer of value",
                "no carbon credit, no token, no blockchain ledger",
                $"no certification body and no '{Vocab.BannedState}' state",
                "no financial trading of any kind",
            },
            ReadinessRule: assets.ReadinessGate?.Rule ?? "",
            SurplusRule:
                "surplus_trees is an OBLIGATION GAP - required minus registered-planted. " +
                "It is not inventory, not stock and not for sale.",
            VerifiedAssetCount: listings.Count(l => l.Readiness == "verified"),
            TradableAssetCount: listings.Count(l => l.Tradable),
            AssetsWithAPrice: listings.Count(l => l.Price is not null),
            Reconciliation: s4.Reconciliation,
            Confidence: s4.Confidence?.Final,
            Listings: listings);
    }
}

/// <summary>
/// The S8 listing. The column set is fixed by the brief and every one of them is
/// present, including the ones whose honest value is null.
/// </summary>
public sealed record MarketplaceListing(
    string ListingId,
    string CompanyId,
    string CompanyDisplay,
    double EmissionsTco2eYr,
    bool EmissionsIsGross,
    bool EmissionsIsNet,
    string EmissionsBasis,
    double ReductionTco2eYr,
    string ReductionBasis,
    double ResidualTco2eYr,
    string ResidualBasisVariant,
    string NetStatus,
    int TreesRequired,
    int TreesRegistered,
    int? TreesVerified,
    string TreesVerifiedReason,
    int GapTrees,
    string GapMeaning,
    string Readiness,
    string LifecycleState,
    string Status,
    bool Tradable,
    double? Price,
    string? PriceCurrency,
    string PriceDisplay,
    IReadOnlyList<string> ActionsAvailable,
    string ActionsWithheldReason,
    string AssetId,
    string ProjectId,
    /// <summary>[west, south, east, north] in WGS84 degrees, as recorded by S7.</summary>
    IReadOnlyList<double> BboxWgs84,
    double? AreaM2,
    string? LandState,
    string VerificationStatus,
    string VerificationDetail,
    IndependentCheck? IndependentCheck,
    string AssumptionId,
    string Tier,
    int Rung,
    string RungLabel,
    double? Confidence,
    string ConfidenceReason,
    ProvenanceMap? Provenance);

/// <summary>
/// The independent verification behind a listing, quoted verbatim from S7.
/// Kept as its own object so the numbers travel with the caveat explaining what
/// they do and do not mean.
/// </summary>
public sealed record IndependentCheck(
    string? Status,
    string? Claim,
    bool? EffectDetected,
    double? DeltaNdviDid,
    double? PValue,
    double? CohenD,
    string? DataSource);

public sealed record MarketplaceView(
    bool IsAFinancialMarket,
    string WhatThisIs,
    IReadOnlyList<string> WhatThisIsNot,
    string ReadinessRule,
    string SurplusRule,
    int VerifiedAssetCount,
    int TradableAssetCount,
    int AssetsWithAPrice,
    string Reconciliation,
    double? Confidence,
    IReadOnlyList<MarketplaceListing> Listings);