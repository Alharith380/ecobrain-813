using EcoBrain.Domain;

namespace EcoBrain.Application;

/// <summary>
/// Builds the NGO / charity directory: a registry of organisations, projects,
/// funding status and verification status.
/// <para>
/// No HTTP client exists in this class and none is added. The directive scopes this
/// layer to a registry, and an organisation's real-world existence is not
/// something this PoC can establish, so every record is marked illustrative.
/// Including a project type that is not afforestation is deliberate: a registry
/// that can only hold tree counts would misrepresent how restoration is measured.
/// </para>
/// </summary>
public sealed class NgoComposer(IArtifactStore store)
{
    private static readonly Organisation[] Organisations =
    [
        new("NGO-A", "Illustrative arid-rewilding trust",
            "native desert afforestation", ["Al Ain", "Dubai"]),
        new("NGO-B", "Illustrative mangrove and coastal trust",
            "mangrove and coastal", ["Abu Dhabi"]),
    ];

    public NgoView Compose()
    {
        var plan = store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var registry = store.Read<TreeRegistry>("data/s6/tree_registry.json");

        var projects = new List<NgoProject>();

        foreach (var row in registry.Rows)
        {
            var project = plan.Projects.FirstOrDefault(p => p.ProjectId == row.ProjectId);
            if (project is null) continue;

            Guardrails.G03TreesObservedStaysNull(
                row.TreesObserved, $"ngo project [{row.ProjectId}].observed_trees");

            projects.Add(new NgoProject(
                ProjectId: row.ProjectId,
                NgoId: "NGO-A",
                CompanyId: row.CompanyId,
                Title: row.ProjectId,
                Location: project.Location,
                RestorationType: "native_afforestation",
                Species: project.Species.Select(s => s.Name).ToList(),
                TargetTrees: project.TreesRequired,
                RegisteredTrees: row.TreesRegisteredPlanted,
                ObservedTrees: null,
                ObservedTreesReason: row.TreesObservedReason,
                VerificationStatus: row.VerificationStatus,
                VerificationDetail: row.VerificationDetail,
                FundingStatus: "UNFUNDED",
                FundingAmount: null,
                FundingCurrency: null,
                FundingNote:
                    "No funding figure exists and none is displayed. The registry records that " +
                    "funding has not been sought, which is a fact; it does not invent a requirement.",
                AssumptionId: row.AssumptionId,
                Tier: row.ClaimEvidence?.Tier ?? "",
                Rung: row.Rung,
                RungLabel: row.RungLabel,
                Confidence: row.Confidence,
                Provenance: row.Provenance));
        }

        // A restoration type that is not measured in trees. Without this row the
        // registry would imply that all restoration reduces to a stem count.
        projects.Add(new NgoProject(
            ProjectId: "UAE-MANG-002",
            NgoId: "NGO-B",
            CompanyId: null,
            Title: "Illustrative coastal belt",
            // The project row exists to demonstrate a restoration type that is not measured
            // in trees. Its geography does not, because there is none to read: no
            // artifact records a mangrove parcel, so the bbox and area are null and
            // the registry says why. This used to carry bbox
            // [54.3600, 24.4800, 54.3900, 24.5000] and AreaM2 = 120000 -- four
            // coordinates and an area invented in this file, pointing at a real
            // place on the UAE coast, for a project that does not exist. A fabricated
            // location is worse than a missing one: it survives a screenshot and it
            // looks like a site somebody chose.
            Location: new GeoLocation
            {
                BboxWgs84 = [],
                AreaM2 = null,
                LandState = "not surveyed -- no artifact records a location for this type",
                Role = null,
            },
            RestorationType: "mangrove_replanting",
            Species: ["Grey mangrove (illustrative)"],
            TargetTrees: null,
            TargetTreesReason:
                "mangrove projects are measured by area and stem density, not by tree count. " +
                "This project deliberately carries no tree target so the registry does not force " +
                "every restoration type into the same unit.",
            RegisteredTrees: null,
            ObservedTrees: null,
            ObservedTreesReason: "no survey method is defined for this type in this PoC",
            VerificationStatus: "NOT_SURVEYED",
            VerificationDetail:
                "this project has no imagery analysis and no site survey; it is a shape " +
                "demonstration for a non-tree restoration type",
            FundingStatus: "SEEKING",
            FundingAmount: null,
            FundingCurrency: null,
            FundingNote: "SIMULATED status only. No amount is produced and no organisation was contacted.",
            AssumptionId: null,
            Tier: "illustrative",
            Rung: 0,
            RungLabel: "RUNG-0 assertion -- a registry shape, nothing observed",
            Confidence: null,
            Provenance: null));

        return new NgoView(
            ExternalApiCalls: 0,
            ExternalApiPolicy:
                "NO API is called for any organisation. The directive scopes this layer to a " +
                "registry only. No HTTP client is referenced by this code.",
            Organisations: Organisations.Select(o => o with
            {
                Statement =
                    $"ILLUSTRATIVE record. {o.NgoId} does not exist and is not affiliated with any " +
                    "real organisation. It exists so the funding and verification registry has a shape.",
            }).ToList(),
            Projects: projects,
            WhatThisIsNot: new[]
            {
                "no organisation was contacted, verified or represented",
                "no funding amount is produced anywhere",
                "no monetary field is non-null",
                "no NGO is claimed to be real",
            });
    }
}

public sealed record Organisation(
    string NgoId,
    string Name,
    string Focus,
    IReadOnlyList<string> Regions)
{
    public bool IsRealOrganisation => false;
    public string Statement { get; init; } = "";
}

public sealed record NgoProject(
    string ProjectId,
    string NgoId,
    string? CompanyId,
    string Title,
    GeoLocation? Location,
    string RestorationType,
    IReadOnlyList<string> Species,
    int? TargetTrees,
    string? TargetTreesReason = null,
    int? RegisteredTrees = null,
    int? ObservedTrees = null,
    string? ObservedTreesReason = null,
    string VerificationStatus = "",
    string VerificationDetail = "",
    string FundingStatus = "",
    double? FundingAmount = null,
    string? FundingCurrency = null,
    string FundingNote = "",
    string? AssumptionId = null,
    string Tier = "",
    int Rung = 0,
    string RungLabel = "",
    double? Confidence = null,
    ProvenanceMap? Provenance = null);

public sealed record NgoView(
    int ExternalApiCalls,
    string ExternalApiPolicy,
    IReadOnlyList<Organisation> Organisations,
    IReadOnlyList<NgoProject> Projects,
    IReadOnlyList<string> WhatThisIsNot);