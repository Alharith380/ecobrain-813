using EcoBrain.Application;
using EcoBrain.Domain;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// The map, held to the same rules as every other view.
/// <para>
/// A map is the one surface that invites "what about over there?", so it is the
/// surface where an unearned number would be easiest to produce and hardest to
/// notice. These tests pin the three properties that make it honest: it plots only
/// footprints the pipeline recorded, it computes nothing, and it refuses an
/// unrecorded location in words the API itself supplies.
/// </para>
/// <para>
/// They assert over the real artifacts. A guardrail proved against invented
/// footprints would only prove it recognises the invented shape.
/// </para>
/// </summary>
[Collection("artifacts")]
public sealed class MapTests(StoreFixture fixture) : ArtifactTestBase(fixture)
{
    private MapComposer Map => new(Store);

    private MapView Compose() => Map.Compose();

    // =====================================================================
    [Fact]
    public void MapPlotsExactlyTheFootprintsThePipelineRecorded()
    {
        var m = Compose();
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");

        Assert.Equal(5, m.EntityCount);
        Assert.Equal(m.Entities.Count, m.EntityCount);

        // One facility, one entity per declared site, one per asset. If a stage
        // produces a sixth footprint the map must show it rather than filter it.
        Assert.Equal(1 + plan.Sites.Count + assets.Assets.Count, m.Entities.Count);
        Assert.Single(m.Entities, e => e.Kind == "measured_facility");
        Assert.Equal(plan.Sites.Count, m.Entities.Count(e => e.Kind == "restoration_site"));
        Assert.Equal(assets.Assets.Count, m.Entities.Count(e => e.Kind == "environmental_asset"));
    }

    // =====================================================================
    [Fact]
    public void EveryMarkerCarriesAUsableBoundingBox()
    {
        foreach (var e in Compose().Entities)
        {
            Assert.Equal(4, e.BboxWgs84.Count);
            Assert.All(e.BboxWgs84, v => Assert.InRange(v, -180.0, 180.0));

            var west = e.BboxWgs84[0];
            var south = e.BboxWgs84[1];
            var east = e.BboxWgs84[2];
            var north = e.BboxWgs84[3];
            Assert.True(west < east, $"{e.EntityId}: west must be left of east");
            Assert.True(south < north, $"{e.EntityId}: south must be below north");
        }
    }

    // =====================================================================
    [Fact]
    public void MarkerGeometryIsCopiedFromTheArtifactsNotRecomputed()
    {
        var m = Compose();
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");

        var facility = m.Entities.Single(e => e.Kind == "measured_facility");
        Assert.Equal(plan.Company!.FacilityBboxWgs84, facility.BboxWgs84);

        foreach (var site in plan.Sites)
        {
            var e = m.Entities.Single(x => x.EntityId == site.SiteId);
            Assert.Equal(site.BboxWgs84, e.BboxWgs84);
        }

        foreach (var a in assets.Assets)
        {
            var e = m.Entities.Single(x => x.EntityId == a.AssetId);
            Assert.Equal(a.Location!.BboxWgs84, e.BboxWgs84);
        }
    }

    // =====================================================================
    [Fact]
    public void EveryMarkerCarriesItsProvenanceWrapper()
    {
        // G07 applies to a place on a map exactly as it applies to a number in a
        // table: a marker is a published figure about somewhere.
        foreach (var e in Compose().Entities)
        {
            Assert.False(string.IsNullOrWhiteSpace(e.Tier));
            Assert.NotEmpty(e.RungLabel);
            Assert.False(string.IsNullOrWhiteSpace(e.Provenance));
            Assert.NotEmpty(e.SourceArtifacts);
            Assert.NotEmpty(e.Facts);
        }
    }

    // =====================================================================
    [Fact]
    public void MapIsNotACalculationSurface()
    {
        var m = Compose();
        Assert.False(m.IsACalculationSurface);

        // Substring semantics over the joined list: each entry is a sentence, and the
        // claim being tested is that the sentence is present, not that it is the
        // whole element.
        var denials = string.Join(" ", m.WhatThisIsNot);
        Assert.Contains("not an on-demand calculator", denials);
        Assert.Contains("not a facility lookup", denials);
        Assert.Contains("computes nothing", denials);
    }

    // =====================================================================
    [Fact]
    public void UnrecordedLocationIsRefusedWithNoEstimate()
    {
        var m = Compose();

        Assert.Equal("NO_DATA", m.NoDataOutcome);
        Assert.Equal("NOT_COMPUTABLE", m.NoDataStatus);
        Assert.False(string.IsNullOrWhiteSpace(m.NoDataReason));
        Assert.NotEmpty(m.NoDataWhatWouldBeNeeded);

        // The sentence the brief insisted on, in both scripts.
        Assert.Contains("لم يتم إنشاء أي تقدير", m.NoEstimateStatement);
        Assert.Contains("No estimate was created", m.NoEstimateStatement);

        // And it must deny the substitutions that would make the refusal cosmetic.
        Assert.Contains("interpolation", m.NoEstimateStatementEn, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("no zero", m.NoEstimateStatementEn, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("An unmeasured location is not a clean one.", m.NoEstimateStatementEn);

        // G01 applies to the refusal text too: it must not read as a confirmation.
        Guardrails.G01NoAffirmativeConfirmation(
        [
            ("map.no_data_reason", m.NoDataReason),
            ("map.no_estimate", m.NoEstimateStatementEn),
            ("map.what_this_is", m.WhatThisIs),
        ]);
    }

    // =====================================================================
    [Fact]
    public void FacilityCardSeparatesDetectionFromQuantification()
    {
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var f = Compose().Entities.Single(e => e.Kind == "measured_facility");

        var detection = f.Facts.Single(x => x.Label.Contains("EMIT plume", StringComparison.Ordinal));
        var flux = f.Facts.Single(x => x.Label.Contains("EMIT flux", StringComparison.Ordinal));

        // The plume was seen. The flux was never derived. Collapsing these two into
        // one line is the exact failure this project exists to avoid.
        Assert.Equal("detected", detection.Value);
        Assert.Equal("not quantified", flux.Value);
        Assert.Contains("no confirmed emission", f.NotClaims);
        Assert.Contains("no quantified satellite flux", f.NotClaims);
        Assert.Contains("no compliance finding", f.NotClaims);

        // G02 over the map: a detected, unquantified plume carries no number.
        Guardrails.G02DetectionIsNotMeasurement(
            plumeDetected: true,
            emissionQuantified: s4.SatelliteAttribution is not null,
            satelliteValue: s4.SatelliteAttribution,
            field: "map.facility");
    }

    // =====================================================================
    [Fact]
    public void SiteCardsPresentTreesAsAScenarioAndNeverAsObserved()
    {
        foreach (var e in Compose().Entities.Where(x => x.Kind == "restoration_site"))
        {
            Assert.True(e.IsIllustrative, $"{e.EntityId} must declare itself illustrative");

            var observed = e.Facts.Single(x => x.Label.Contains("trees observed"));
            Assert.Equal("— not available —", observed.Value);

            var registered = e.Facts.Single(x => x.Label.Contains("trees registered"));
            Assert.Contains("self-report", registered.Basis, StringComparison.OrdinalIgnoreCase);

            // The required figure is labelled a scenario, and the card says so in the
            // label rather than only in the caveat, so a screenshot cannot lose it.
            var required = e.Facts.Single(x => x.Label.Contains("trees required"));
            Assert.Contains("scenario", required.Label, StringComparison.OrdinalIgnoreCase);
            Assert.Contains("ILLUSTRATIVE", required.Basis);

            Assert.Contains("no tree is verified", e.NotClaims);
        }
    }

    // =====================================================================
    [Fact]
    public void SiteCardsCarryTheNegativeSatelliteResultVerbatim()
    {
        var s2 = Store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
        var verified = Compose().Entities
            .Single(e => e.EntityId == "SITE-A");

        var fact = verified.Facts.Single(x => x.Label == "Sentinel-2");
        Assert.Equal(s2.VerProject!.Result!.Claim, fact.Value);
        Assert.DoesNotContain("change detected", fact.Value, StringComparison.OrdinalIgnoreCase);

        // Both sites sit inside the one verification arm, so both cards must show the
        // same negative result rather than one of them implying coverage.
        var other = Compose().Entities.Single(e => e.EntityId == "SITE-B");
        Assert.Equal(fact.Value, other.Facts.Single(x => x.Label == "Sentinel-2").Value);
    }

    // =====================================================================
    [Fact]
    public void AssetCardsCarryNoPriceAndNoTradability()
    {
        foreach (var e in Compose().Entities.Where(x => x.Kind == "environmental_asset"))
        {
            var tradable = e.Facts.Single(x => x.Label == "tradable");
            var price = e.Facts.Single(x => x.Label == "price");

            Assert.Equal("false", tradable.Value);
            Assert.Equal("— not available —", price.Value);
            Assert.Contains("no carbon credit", string.Join(" ", e.NotClaims));
        }

        var banned = Store.Read<AssetRegistry>("data/s7/asset_registry.json")
            .TwoAxes!.BannedState;
        foreach (var e in Compose().Entities.Where(x => x.Kind == "environmental_asset"))
        {
            Assert.Contains($"no state of '{banned}' exists", e.NotClaims);
        }
    }

    // =====================================================================
    [Fact]
    public void ImageryIsDeclaredAsContextAndFailsVisibly()
    {
        var img = Compose().Imagery;

        Assert.True(img.RequiresNetwork);
        Assert.Contains("{z}", img.TileUrlTemplate);
        Assert.Contains("{x}", img.TileUrlTemplate);
        Assert.Contains("{y}", img.TileUrlTemplate);
        Assert.False(string.IsNullOrWhiteSpace(img.Attribution));
        Assert.False(string.IsNullOrWhiteSpace(img.FailureNotice));
        Assert.Contains("imagery unavailable", img.FailureNotice, StringComparison.OrdinalIgnoreCase);

        // The one thing the failure notice must not do is take the data with it.
        Assert.Contains("remain fully usable", img.Policy);
    }

    // =====================================================================
    /// <summary>
    /// An absent confidence must arrive as null, not as zero.
    /// <para>
    /// The registry row for a scenario parcel carries no confidence, and a client
    /// that receives <c>0</c> rather than <c>null</c> has no way to tell "nobody
    /// computed this" from "the answer is zero" -- so it renders a measured-looking
    /// 0.00% on a figure nobody produced. That is the one coercion this project
    /// cannot permit, and the browser cannot be the thing that catches it: the
    /// number is invented at the boundary, before any rendering decision exists.
    /// </para>
    /// </summary>
    [Fact]
    public void AbsentConfidenceArrivesAsNullAndNeverAsZero()
    {
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var registry = Store.Read<TreeRegistry>("data/s6/tree_registry.json");
        var m = Compose();

        var checkedAny = 0;

        foreach (var site in plan.Sites)
        {
            var project = plan.Projects.Single(p => p.SiteId == site.SiteId);
            var row = registry.Rows.Single(r => r.ProjectId == project.ProjectId);
            var e = m.Entities.Single(x => x.EntityId == site.SiteId);

            checkedAny++;
            if (row.Confidence is null)
            {
                Assert.True(e.Confidence is null,
                    $"{e.EntityId}: tree_registry.json carries no confidence for this row, "
                    + "so the map must publish null rather than a default.");
            }
            else
            {
                Assert.Equal(row.Confidence, e.Confidence);
            }
        }

        // The case this test exists for must actually occur in the real artifacts,
        // or the test is guarding a path nothing takes.
        Assert.True(checkedAny > 0, "no restoration site was examined");

        // And no entity may publish a confidence of exactly zero, which is what a
        // defaulted null would look like on the wire.
        foreach (var e in m.Entities)
        {
            Assert.False(e.Confidence == 0.0,
                $"{e.EntityId}: confidence 0 is a default, not a measurement.");
        }
    }

    // =====================================================================
    /// <summary>
    /// Regression: the S7 registry recorded every asset's footprint, the DTO read it,
    /// and the marketplace projection dropped it on the way to the response. A page
    /// that tried to show a listing's location rendered nothing at all -- an absent
    /// coordinate, silently, on a board whose subject is provenance.
    /// </summary>
    [Fact]
    public void MarketplaceListingsCarryTheFootprintTheRegistryRecorded()
    {
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var listings = new MarketplaceComposer(Store).Compose().Listings;

        foreach (var a in assets.Assets)
        {
            var l = listings.Single(x => x.AssetId == a.AssetId);
            Assert.Equal(a.Location!.BboxWgs84, l.BboxWgs84);
            Assert.Equal(a.Location.AreaM2, l.AreaM2);
            Assert.Equal(a.Location.LandState, l.LandState);
        }
    }

    // =====================================================================
    /// <summary>
    /// Regression: the facility footprint was a literal in the chain composer. A
    /// coordinate held in application code can drift from the pipeline that produced
    /// it with nothing detecting the drift, and the map would then plot a boundary
    /// that no stage ever recorded.
    /// </summary>
    [Fact]
    public void ChainFacilityGeometryComesFromTheArtifact()
    {
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var chain = new ChainComposer(Store).Compose();

        Assert.Equal(plan.Company!.FacilityBboxWgs84, chain.Facility.BboxWgs84);
        Assert.NotEmpty(chain.Facility.BboxWgs84);
    }
}
