using EcoBrain.Domain;

namespace EcoBrain.Application;

/// <summary>
/// A data-discovery surface: where the evidence is, what it says, and where there
/// is none.
/// <para>
/// This composer exists because a map is the one view that invites the question
/// "what about over there?", and the honest answer has to be part of the product
/// rather than a gap a user has to discover. It composes; it does not compute. No
/// coordinate, no area, no count and no status originates here -- each is copied
/// from the stage that produced it. A location with no recorded evidence is not a
/// location with zero emissions; it is a location this system did not measure, and
/// <see cref="MapView.NoDataOutcome"/> is the response.
/// </para>
/// <para>
/// Deliberately absent: any parameter that would let a caller nominate a site. A
/// click cannot re-target S0-S7. The EMIT AOI is a pre-registered constant in the
/// Python chain and the bottom-up inventory needs a registered project document per
/// facility, so a request for an arbitrary point could only ever be answered with a
/// refusal. Encoding that refusal here, once, is cheaper and more honest than
/// discovering it per request.
/// </para>
/// </summary>
public sealed class MapComposer(IArtifactStore store)
{
    public MapView Compose()
    {
        var s4 = store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var s5 = store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var plan = store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var registry = store.Read<TreeRegistry>("data/s6/tree_registry.json");
        var s2 = store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
        var assets = store.Read<AssetRegistry>("data/s7/asset_registry.json");

        var entities = new List<MapEntity>();

        // Which artifact key records each entity's footprint. Populated as entities
        // are built and used later to name the missing key if the footprint turns out
        // to be absent -- so a withheld marker tells a reader where to look, rather
        // than leaving one fewer pin than expected on screen.
        var footprintFields = new Dictionary<string, string>(StringComparer.Ordinal);
        var withheld = new List<MapWithheld>();

        // ---------------------------------------------------------------------
        // 1. The measured facility. Real coordinates, real EMIT overpasses, and a
        //    reconciliation that did not resolve. The plume was detected; no flux
        //    was ever derived. Those are separate facts and the card keeps them so.
        // ---------------------------------------------------------------------
        var facilityBbox = plan.Company?.FacilityBboxWgs84 ?? [];
        NoteFootprint("FACILITY", facilityBbox, "company.facility_bbox_wgs84", footprintFields);
        var facilityVer = s2.VerFacility?.Result;

        Guardrails.G02DetectionIsNotMeasurement(
            plumeDetected: s4.SatelliteAttributionStatus.Contains("DETECTION",
                StringComparison.OrdinalIgnoreCase),
            emissionQuantified: s4.SatelliteAttribution is not null,
            satelliteValue: s4.SatelliteAttribution,
            field: "map.facility");

        entities.Add(new MapEntity(
            EntityId: "FACILITY",
            Kind: "measured_facility",
            Label: s2.VerFacility?.Target ?? plan.Company?.DisplayName ?? "",
            BboxWgs84: facilityBbox,
            ControlBboxWgs84: null,
            AreaM2: null,
            LandState: null,
            IsIllustrative: false,
            Route: "/chain",
            Facts:
            [
                new MapFact("ground estimate", $"{s4.YHatKgPerH:N2} kg CH4/h",
                    "gross, Bottom-Up from a registered CDM project document"),
                new MapFact("uncertainty", $"± {s4.SigmaYKgPerH:N2} kg/h",
                    "the interval is wider than the value"),
                new MapFact("EMIT plume", "detected", "a filter-passing component lies in the AOI"),
                new MapFact("EMIT flux", "not quantified",
                    "the retrieval never produced a rate; the numeric slot stays empty"),
                new MapFact("reconciliation", s4.Reconciliation,
                    $"{s4.IndependentSources} independent source(s); two are required to agree"),
                new MapFact("confidence", $"{s4.Confidence?.Final:N2} %",
                    "product of agreement, completeness and independence"),
                new MapFact("net", s5.Residual?.NetStatus ?? "BLOCKED",
                    "capture efficiency (M1-M4) is unknown, so gross cannot become net"),
            ],
            NotClaims:
            [
                "no confirmed emission",
                "no quantified satellite flux",
                "no net figure",
                "no compliance finding",
            ],
            // Tier and rung are S5's own verdict on this chain, not a judgement made here.
                // The rung used to be typed into this file as 3 and the tier as
                // "measured" with the label spelled out beside them -- three values
                // that would have kept claiming RUNG-3 after the pipeline decided
                // otherwise.
                Tier: TierFromRungLabel(s5.Decision?.RungLabel),
                Rung: s5.Decision?.Rung ?? 0,
                RungLabel: s5.Decision?.RungLabel ?? "",
            Confidence: s4.Confidence?.Final,
            Provenance: "data/recon/s4_reconciliation.json; data/s5/s5_reduction.json; " +
                         "facility geometry from data/s6/restoration_plan.json " +
                         "company.facility_bbox_wgs84",
            SourceArtifacts:
            [
                "data/recon/s4_reconciliation.json",
                "data/s5/s5_reduction.json",
                "data/s6/restoration_plan.json",
                "data/s7/sentinel2_verification.json",
            ]));

        // ---------------------------------------------------------------------
        // 2-3. Restoration sites. Scenario parcels, declared as illustrative by S6.
        //      The tree figures are a scenario built on an illustrative rate; they
        //      are not planted trees and no stem has ever been counted.
        // ---------------------------------------------------------------------
        foreach (var site in plan.Sites)
        {
            NoteFootprint(site.SiteId, site.BboxWgs84, $"sites[{site.SiteId}].bbox_wgs84", footprintFields);

            var project = plan.Projects.FirstOrDefault(p => p.SiteId == site.SiteId);
            var row = project is null
                ? null
                : registry.Rows.FirstOrDefault(r => r.ProjectId == project.ProjectId);

            var ver = s2.VerProject?.Result;

            Guardrails.G03TreesObservedStaysNull(row?.TreesObserved, $"map[{site.SiteId}]");
            Guardrails.G05NoCertifiedState(
                row?.Status, null, $"map[{site.SiteId}]");

            var verificationRan = ver is not null;

            entities.Add(new MapEntity(
                EntityId: site.SiteId,
                Kind: "restoration_site",
                Label: site.Name,
                BboxWgs84: site.BboxWgs84,
                ControlBboxWgs84: site.ControlBboxWgs84,
                AreaM2: site.AreaM2,
                LandState: site.LandState,
                IsIllustrative: true,
                Route: "/chain",
                Facts:
                [
                    new MapFact("trees required (scenario)", row?.TreesRequired.ToString("N0")
                        ?? "— not available —",
                        "residual ÷ an ILLUSTRATIVE rate; not a planting record"),
                    new MapFact("trees registered", row?.TreesRegisteredPlanted.ToString("N0")
                        ?? "— not available —",
                        "a party self-report, RUNG-1, unverified"),
                    new MapFact("trees observed", "— not available —",
                        row?.TreesObservedReason
                        ?? "PERMANENTLY NULL. 10 m imagery resolves canopy, not stems."),
                    new MapFact("Sentinel-2", verificationRan ? ver!.Claim! : "NOT_RUN",
                        verificationRan
                            ? $"DiD {ver!.DeltaNdviDid:E3}, p {ver.PValue:E2}, Cohen d {ver.EffectSizeCohenD:N4}"
                            : "no imagery comparison was run for this parcel"),
                    new MapFact("site status", project?.Status ?? "— not available —",
                        project?.StatusReason ?? ""),
                ],
                NotClaims:
                [
                    "no tree is verified",
                    "no carbon is sequestered or verified",
                    "this is not an offset and not a credit",
                    "NDVI change would not attribute change to afforestation",
                ],
                Tier: "illustrative",
                Rung: row?.Rung ?? project?.Rung ?? 0,
                RungLabel: row?.RungLabel ?? project?.RungLabel ?? "",
                Confidence: row?.Confidence,
                Provenance: row?.Provenance?.Count > 0
                    ? "data/s6/tree_registry.json; rate from data/s6/assumption_ledger.json"
                    : "data/s6/restoration_plan.json; rate from data/s6/assumption_ledger.json",
                SourceArtifacts:
                [
                    "data/s6/restoration_plan.json",
                    "data/s6/tree_registry.json",
                    "data/s6/assumption_ledger.json",
                    "data/s7/sentinel2_verification.json",
                ]));
        }

        // ---------------------------------------------------------------------
        // 4-5. Environmental assets. Two, both sitting on the sites above, both
        //      estimated/draft, neither tradable and neither priced.
        // ---------------------------------------------------------------------
        foreach (var a in assets.Assets)
        {
            var bbox = a.Location?.BboxWgs84 ?? [];
            NoteFootprint(a.AssetId, bbox, $"assets[{a.AssetId}].location.bbox_wgs84", footprintFields);

            Guardrails.G03TreesObservedStaysNull(a.TreesObserved, $"map[{a.AssetId}]");
            Guardrails.G04NoPriceNoTradable(
                a.Tradable, a.Price, a.PriceCurrency, $"map[{a.AssetId}]");
            Guardrails.G05NoCertifiedState(a.Readiness, a.State, $"map[{a.AssetId}]");
            Guardrails.G06ReadinessNeedsIndependentProof(
                a.Readiness, s2.VerProject?.Result?.EffectDetected, $"map[{a.AssetId}]");

            entities.Add(new MapEntity(
                EntityId: a.AssetId,
                Kind: "environmental_asset",
                Label: $"{a.AssetId} · {plan.Projects.FirstOrDefault(p => p.ProjectId == a.ProjectId)?.SiteName ?? a.ProjectId}",
                BboxWgs84: bbox,
                ControlBboxWgs84: null,
                AreaM2: a.Location?.AreaM2,
                LandState: a.Location?.LandState,
                IsIllustrative: true,
                Route: "/marketplace",
                Facts:
                [
                    new MapFact("readiness", a.Readiness, a.ReadinessReason ?? ""),
                    new MapFact("lifecycle", a.State, a.StateReason ?? ""),
                    new MapFact("trees target", a.TreesTarget.ToString("N0"), "a scenario figure"),
                    new MapFact("trees observed", "— not available —",
                        "PERMANENTLY NULL. No method here can count stems."),
                    new MapFact("tradable", "false", "no order, bid or settlement endpoint exists"),
                    new MapFact("price", "— not available —", "no monetary field is non-null"),
                ],
                NotClaims:
                [
                    $"no state of '{Vocab.BannedState}' exists",
                    "no carbon credit, no token, no security",
                    "not for sale and not inventory",
                    $"surplus_trees is an obligation gap ({a.SurplusTrees:N0}), not stock",
                ],
                Tier: a.Tier,
                Rung: a.Rung,
                RungLabel: a.RungLabel,
                Confidence: a.Confidence,
                Provenance: a.Provenance?.Count > 0
                    ? "data/s7/asset_registry.json"
                    : "data/s7/asset_registry.json",
                SourceArtifacts: ["data/s7/asset_registry.json", "data/s6/restoration_plan.json"]));
        }

        // ---------------------------------------------------------------------
        // Every published figure carries its wrapper. A marker on a map is a
        // published figure about a place, so it is held to the same rule as a
        // number in a table.
        // ---------------------------------------------------------------------
        foreach (var e in entities)
        {
            Guardrails.G07WrapperAlwaysPresent(
                e.Tier, e.Rung, e.RungLabel, e.Provenance, $"map[{e.EntityId}]");
            Guardrails.G01NoAffirmativeConfirmation(
                e.Facts.Select(f => ($"{e.EntityId}.{f.Label}", f.Value))
                 .Append(($"{e.EntityId}.not_claims", string.Join(" ", e.NotClaims))));
        }

        // ---------------------------------------------------------------------
        // Only a place with a recorded footprint reaches the screen. Everything read
        // above has already been held to its guardrails -- those are statements about
        // the data and run whether or not the data can be plotted -- and what remains
        // here is the draw decision and its reason.
        //
        // Withdrawing is not suppressing. The rule this surface has to satisfy is
        // that it displays only regions it holds data for, so a region without one
        // must not be placed at a guess; but dropping it silently would be the same
        // failure wearing different clothes, because the reader would see four pins
        // and no explanation. Each withheld entity therefore travels out with its
        // identity, its label and the artifact key that is missing, so the omission
        // is part of the response rather than a hole in it.
        // ---------------------------------------------------------------------
        var drawn = new List<MapEntity>();
        foreach (var e in entities)
        {
            if (HasFootprint(e.BboxWgs84))
            {
                drawn.Add(e);
                continue;
            }

            withheld.Add(new MapWithheld(
                e.EntityId,
                e.Label,
                $"no [west, south, east, north] is recorded at "
                + $"{footprintFields.GetValueOrDefault(e.EntityId, "its artifact key")}. "
                + "The region is withheld rather than placed at an invented position, "
                + "and no estimate was created for it."));
        }

        return new MapView(
            IsACalculationSurface: false,
            WhatThisIs:
                "A map of the evidence this system holds, plotted only where the "
                + "artifact records a footprint. Selecting a place shows the results "
                + "already computed for it; it does not start a new calculation.",
            WhatThisIsNot:
            [
                "not a facility lookup -- no site can be nominated, typed or searched",
                "not an on-demand calculator -- clicking a coordinate computes nothing",
                "not a coverage map -- a blank area means 'not measured here', not 'clean'",
                "not a basemap of emissions -- the imagery underneath is context only",
            ],
            EntityCount: drawn.Count,
            Entities: drawn,
            Withheld: withheld,
            NoDataOutcome: "NO_DATA",
            NoDataStatus: "NOT_COMPUTABLE",
            NoDataHeadline: "لا توجد بيانات كافية لهذا الموقع",
            NoDataHeadlineEn: "No data for this location",
            NoDataReason:
                "This location is not in the evidence registry. No EMIT scene was " +
                "acquired over it, no registered facility inventory covers it, and no " +
                "Sentinel-2 comparison was run for it. None of those can be supplied by " +
                "clicking a map.",
            NoDataWhatWouldBeNeeded:
            [
                "an EMIT methane overpass tasked over this footprint",
                "a registered project document for the operator (the Bottom-Up chain reads one)",
                "atmospheric context at the boundary layer height for that overpass",
            ],
            NoEstimateStatement:
                "لم يتم إنشاء أي تقدير. / No estimate was created.",
            NoEstimateStatementEn:
                "No estimate, no default, no interpolation and no zero was produced. " +
                "An unmeasured location is not a clean one.",
            Imagery: new MapImagery(
                Provider: "Esri World Imagery",
                TileUrlTemplate:
                    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/" +
                    "MapServer/tile/{z}/{y}/{x}",
                Attribution: "Esri, Maxar, Earthstar Geographics",
                RequiresNetwork: true,
                Policy:
                    "Imagery is display context only. No figure in this system is derived " +
                    "from these tiles, and if they fail to load the data overlay, the " +
                    "markers and every number remain fully usable.",
                FailureNotice:
                    "Satellite imagery unavailable. Showing the data overlay without imagery."));
    }

    /// <summary>
    /// The evidence class, read out of the rung label the artifact itself wrote.
    /// <para>
    /// No stage records a <c>tier</c> for the facility figure, so there is no field to
    /// read. The vocabulary word does exist, though, inside the rung label S5 wrote:
    /// "RUNG-3 measured -- the bottom-up chain is calibrated and tested". So the word
    /// is the pipeline's, and this only extracts it.
    /// </para>
    /// <para>
    /// The mapping covers only the rungs that actually occur in the artifacts:
    /// 0 = assertion, 1 = party-reported, 3 = measured. Rung 2 occurs nowhere, so its
    /// word has never been written by anything and is not guessed here -- if a future
    /// run produces it, this throws rather than inventing a class for it. Guessing
    /// would put an unrecorded word on a figure; failing puts a loud error on a code
    /// path nobody has exercised yet, which is the cheaper mistake.
    /// </para>
    /// </summary>
    private static string TierFromRungLabel(string? rungLabel)
    {
        if (string.IsNullOrWhiteSpace(rungLabel))
        {
            throw new InvalidOperationException(
                "data/s5/s5_reduction.json decision.rung_label is absent, so the facility " +
                "has no recorded evidence class. Publishing one would mean inventing it.");
        }

        // Exactly the words the artifacts use, keyed on the rung they attach them to.
        string[] attested = ["RUNG-0 assertion", "RUNG-1 party-reported", "RUNG-3 measured"];

        foreach (var phrase in attested)
        {
            if (rungLabel.Replace("  ", " ", StringComparison.Ordinal)
                         .StartsWith(phrase, StringComparison.OrdinalIgnoreCase))
            {
                return phrase["RUNG-".Length..].Split(' ')[1];
            }
        }

        throw new InvalidOperationException(
            $"decision.rung_label \"{rungLabel}\" uses a rung whose evidence class has " +
            "never been written by any artifact. It is not guessed here. Add the rung's " +
            "word to the attested list once a stage has actually emitted it.");
    }

    /// <summary>
    /// Record which artifact key holds an entity's footprint, and reject a footprint
    /// that is present but malformed.
    /// <para>
    /// An absent footprint (zero values) is not an error: it means the pipeline
    /// recorded no extent for that place, and the entity is withheld below rather
    /// than drawn at a guess. A footprint with one, two or three values is different
    /// -- that is a damaged record, and a map built on it would show a degenerate
    /// rectangle somewhere between 0 and 180 degrees, so it fails loudly here.
    /// </para>
    /// </summary>
    private static void NoteFootprint(
        string entityId, IReadOnlyList<double> bbox, string field,
        Dictionary<string, string> footprintFields)
    {
        footprintFields[entityId] = field;

        if (bbox.Count is not 0 and not 4)
        {
            throw new InvalidOperationException(
                $"{field} must hold [west, south, east, north] or nothing; found "
                + $"{bbox.Count} value(s). A partially recorded footprint is a damaged "
                + "record, not missing data, and is not rendered.");
        }
    }

    /// <summary>Whether an entity has a complete four-value footprint to draw.</summary>
    private static bool HasFootprint(IReadOnlyList<double> bbox) => bbox.Count == 4;
}

/// <summary>One labelled line in an entity card. Every line is copied, never derived.</summary>
public sealed record MapFact(string Label, string Value, string Basis);

/// <summary>
/// A place the pipeline recorded. <see cref="IsIllustrative"/> is carried explicitly
/// so a declared demonstration parcel is never presented in the same voice as the
/// one measured facility.
/// </summary>
public sealed record MapEntity(
    string EntityId,
    string Kind,
    string Label,
    IReadOnlyList<double> BboxWgs84,
    IReadOnlyList<double>? ControlBboxWgs84,
    double? AreaM2,
    string? LandState,
    bool IsIllustrative,
    string Route,
    IReadOnlyList<MapFact> Facts,
    IReadOnlyList<string> NotClaims,
    string Tier,
    int Rung,
    string RungLabel,
    double? Confidence,
    string Provenance,
    IReadOnlyList<string> SourceArtifacts);

/// <summary>
/// The refusal. Served by the API rather than written by the browser so that the
/// wording, the reason and the list of what would be required are one reviewed
/// artefact instead of five strings in a component.
/// </summary>
public sealed record MapView(
    bool IsACalculationSurface,
    string WhatThisIs,
    IReadOnlyList<string> WhatThisIsNot,
    int EntityCount,
    IReadOnlyList<MapEntity> Entities,
    IReadOnlyList<MapWithheld> Withheld,
    string NoDataOutcome,
    string NoDataStatus,
    string NoDataHeadline,
    string NoDataHeadlineEn,
    string NoDataReason,
    IReadOnlyList<string> NoDataWhatWouldBeNeeded,
    string NoEstimateStatement,
    string NoEstimateStatementEn,
    MapImagery Imagery);

/// <summary>
/// A place this pipeline knows about but did not plot, and why.
/// <para>
/// Emitted so that "only regions with data are shown" remains an observable claim.
/// Without it the absence of a marker is indistinguishable from never having
/// considered the place, and a reader cannot tell whether the map is complete or
/// merely short by one.
/// </para>
/// </summary>
public sealed record MapWithheld(
    string EntityId,
    string Label,
    string Reason);

public sealed record MapImagery(
    string Provider,
    string TileUrlTemplate,
    string Attribution,
    bool RequiresNetwork,
    string Policy,
    string FailureNotice);
