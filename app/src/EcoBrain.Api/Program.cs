using System.Text.Json;
using System.Text.Json.Serialization;
using EcoBrain.Application;
using EcoBrain.Domain;
using EcoBrain.Infrastructure;

var builder = WebApplication.CreateBuilder(args);

// ---------------------------------------------------------------------------
// Locate the repository root. The API reads artifacts the Python pipeline wrote,
// so it has to find the same tree the pipeline wrote into.
// ---------------------------------------------------------------------------
var repoRoot = ResolveRepoRoot(builder.Configuration["EcoBrain:RepoRoot"]);

builder.Services.AddSingleton<IArtifactStore>(sp =>
    new FileArtifactStore(repoRoot, sp.GetRequiredService<ILogger<FileArtifactStore>>()));
builder.Services.AddSingleton<ChainComposer>();
builder.Services.AddSingleton<MarketplaceComposer>();
builder.Services.AddSingleton<NgoComposer>();
builder.Services.AddSingleton<ProvenanceComposer>();
builder.Services.AddSingleton<MapComposer>();

builder.Services.ConfigureHttpJsonOptions(o =>
{
    // Property names are emitted as declared so the React client can rely on them.
    o.SerializerOptions.PropertyNamingPolicy = null;
    o.SerializerOptions.DefaultIgnoreCondition = JsonIgnoreCondition.Never;
    o.SerializerOptions.WriteIndented = false;
    // Preserve null so an honest "unknown" reaches the browser as null rather than
    // vanishing. A dropped null is indistinguishable from a field that was never
    // part of the contract.
    o.SerializerOptions.NumberHandling = JsonNumberHandling.AllowNamedFloatingPointLiterals;
});

// The React dev server runs on a different origin. In a proof of concept this is
// acceptable because there is nothing to authenticate against: the API is
// read-only, serves no user data and exposes no write endpoint.
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p
    .WithOrigins("http://localhost:5173", "http://127.0.0.1:5173")
    .AllowAnyHeader().AllowAnyMethod()));

var app = builder.Build();
app.UseCors();

var log = app.Services.GetRequiredService<ILogger<Program>>();

// ---------------------------------------------------------------------------
// A guardrail violation is reported as a 500 carrying the guardrail id, not as a
// degraded response. Serving a plausible but unsupported figure would defeat the
// purpose of the guards; failing is the correct behaviour.
// ---------------------------------------------------------------------------
app.Use(async (ctx, next) =>
{
    try { await next(); }
    catch (GuardrailViolationException ex)
    {
        log.LogError("GUARDRAIL {Guardrail} refused a response: {Detail}", ex.Guardrail, ex.Detail);
        ctx.Response.StatusCode = StatusCodes.Status500InternalServerError;
        await ctx.Response.WriteAsJsonAsync(new
        {
            error = "guardrail_violation",
            guardrail = ex.Guardrail.ToString(),
            rule = ex.Rule,
            detail = ex.Detail,
            note = "The API refuses to publish a figure the evidence does not support. " +
                   "This is a deliberate refusal, not a server fault.",
        });
    }
    catch (ContractViolationException ex)
    {
        log.LogError("CONTRACT VIOLATION in {Path}: {Problems}", ex.Path, string.Join("; ", ex.Problems));
        ctx.Response.StatusCode = StatusCodes.Status500InternalServerError;
        await ctx.Response.WriteAsJsonAsync(new
        {
            error = "contract_violation",
            artifact = ex.Path,
            problems = ex.Problems,
            note = "An artifact does not match contracts/artifact_contracts.json. " +
                   "Regenerate with `python -W ignore scientific/make_contracts.py` after " +
                   "reviewing whether the change is intended.",
        });
    }
});

// ===========================================================================
// Endpoints. Read-only by construction: there is no POST, PUT, PATCH or DELETE
// anywhere in this application. A marketplace that cannot be traded cannot
// accidentally be traded.
// ===========================================================================

var api = app.MapGroup("/api");

api.MapGet("/health", (IArtifactStore store) => Results.Ok(new
{
    status = "ok",
    repoRoot = store.RepoRoot,
    contracts = store.AllContracts().Count,
    note = "read-only API; no trading, pricing or write endpoint exists",
}));

// --- S9: the single screen -------------------------------------------------
api.MapGet("/chain", (ChainComposer c) => Guarded(() => c.Compose()));

// --- S8: marketplace and NGO ---------------------------------------------
api.MapGet("/marketplace", (MarketplaceComposer c) => Guarded(() => c.Compose()));
api.MapGet("/ngo", (NgoComposer c) => Guarded(() => c.Compose()));

// --- S8: asset registry detail -------------------------------------------
api.MapGet("/assets", (IArtifactStore store) =>
{
    var reg = store.Read<AssetRegistry>("data/s7/asset_registry.json");
    Guardrails.G03TreesObservedStaysNull(
        reg.Assets.Where(a => a.TreesObserved is not null).Select(a => a.TreesObserved).FirstOrDefault(),
        "assets[].trees_observed");
    foreach (var a in reg.Assets)
    {
        Guardrails.G04NoPriceNoTradable(a.Tradable, a.Price, a.PriceCurrency, $"asset[{a.AssetId}]");
        Guardrails.G05NoCertifiedState(a.Readiness, a.State, $"asset[{a.AssetId}]");
    }
    return Results.Ok(reg);
});

api.MapGet("/assets/{assetId}", (string assetId, IArtifactStore store) =>
{
    var reg = store.Read<AssetRegistry>("data/s7/asset_registry.json");
    var asset = reg.Assets.FirstOrDefault(a =>
        string.Equals(a.AssetId, assetId, StringComparison.OrdinalIgnoreCase));
    return asset is null
        ? Results.NotFound(new { error = "not_found", assetId })
        : Results.Ok(asset);
});

// --- individual sections, for deep-linking and debugging ------------------
api.MapGet("/measure", (IArtifactStore s) => Guarded(() =>
{
    var s4 = s.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
    var s5 = s.Read<S5Reduction>("data/s5/s5_reduction.json");
    return Results.Ok(new
    {
        ground_estimate_kg_per_h = s4.GroundEstimateKgPerH,
        sigma_kg_per_h = s4.GroundEstimateSigmaKgPerH,
        basis = s4.GroundEstimateBasis,
        y_hat_kg_per_h = s4.YHatKgPerH,
        gross_tco2e_yr = s5.Residual?.ImpactTco2eYr,
        is_gross = s5.Residual?.ImpactIsGross,
        is_net = false,
        net_status = s5.Residual?.NetStatus,
        R4 = s4.R4,
        confidence = s4.Confidence?.Final,
        confidence_terms = s4.Confidence,
        refusals = s4.Refusals,
    });
}));

api.MapGet("/verify-satellite", (IArtifactStore s) => Guarded(() =>
{
    var s4 = s.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
    var s2 = s.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
    Guardrails.G02DetectionIsNotMeasurement(
        plumeDetected: true, emissionQuantified: s4.SatelliteAttribution is not null,
        satelliteValue: s4.SatelliteAttribution, field: "satellite_attribution");
    return Results.Ok(new
    {
        plume_detected = s4.SatelliteAttributionStatus.Contains("DETECTION",
            StringComparison.OrdinalIgnoreCase),
        emission_quantified = s4.SatelliteAttribution is not null,
        flux_kg_per_h = s4.SatelliteAttribution,
        e4_constraint = s4.E4Constraint,
        attribution_status = s4.SatelliteAttributionStatus,
        ndvi = EcoBrain.Api.Ndvi.From(s2.VerFacility),
    });
}));

api.MapGet("/reconcile", (IArtifactStore s) => Guarded(() =>
{
    var s4 = s.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
    var s5 = s.Read<S5Reduction>("data/s5/s5_reduction.json");
    return Results.Ok(new
    {
        reconciliation = s4.Reconciliation,
        reason = s4.ReconciliationReason,
        independent_sources = s4.IndependentSources,
        chi2_is_degenerate = s4.Chi2IsDegenerate,
        covariance_rank = s4.CovarianceRank,
        decision = s5.Decision,
        experiment_c = s4.ExperimentC,
        ranking_stability = s4.RankingStability,
        ctxv_status = s4.CtxvStatus,
    });
}));

api.MapGet("/reduce", (IArtifactStore s) => Guarded(() =>
{
    var s5 = s.Read<S5Reduction>("data/s5/s5_reduction.json");
    Guardrails.G09ResidualCarriesNotNet(
        s5.Residual?.Basis?.IsNet, s5.Residual?.NetStatus, "residual.basis");
    return Results.Ok(s5);
}));

api.MapGet("/restore", (IArtifactStore s) => Guarded(() => Results.Ok(new
{
    plan = s.Read<RestorationPlan>("data/s6/restoration_plan.json"),
    registry = s.Read<TreeRegistry>("data/s6/tree_registry.json"),
})));

api.MapGet("/verify-restoration", (IArtifactStore s) => Guarded(() =>
{
    var s2 = s.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
    Guardrails.G10NoSyntheticSubstitution(
        s2.VerProject?.Result?.Status,
        hasAnyValue: s2.VerProject?.Result?.DeltaNdviDid is not null,
        field: "ver_project", effectDetected: s2.VerProject?.Result?.EffectDetected);
    return Results.Ok(new
    {
        screening = s2.Screening,
        ver_project = EcoBrain.Api.Ndvi.From(s2.VerProject),
        ver_facility = EcoBrain.Api.Ndvi.From(s2.VerFacility),
        trees_observed = (int?)null,
        trees_observed_reason =
            "PERMANENTLY NULL. Sentinel-2 L2A resolves 10 m canopy, not stems.",
    });
}));

api.MapGet("/assumptions", (IArtifactStore s) => Guarded(() =>
{
    var ledger = s.Read<AssumptionLedger>("data/s6/assumption_ledger.json");
    return Results.Ok(new
    {
        note = "Read-only. Every human-chosen number behind the restoration scenario " +
               "lives here and nowhere else. Editing it changes the plan by re-running " +
               "the Python stage, not by any value in this application.",
        ledger,
    });
}));

api.MapGet("/provenance", (ProvenanceComposer c) => Guarded(() => c.Compose()));

// --- data discovery ---------------------------------------------------------
// A map of where the evidence is. It composes recorded footprints and recorded
// results; it exposes no parameter that would let a caller nominate a site, so it
// cannot become an on-demand calculator. The refusal for an unrecorded location
// travels in the payload rather than being assembled in the browser.
api.MapGet("/map", (MapComposer c) => Guarded(() => c.Compose()));

api.MapGet("/acceptance", (IArtifactStore s) =>
    s.Read<AcceptanceResults>("data/qa/acceptance_results.json"));

app.Logger.LogInformation("EcoBrain API reading artifacts from {RepoRoot}", repoRoot);
app.Run();

// ---------------------------------------------------------------------------

static IResult Guarded<T>(Func<T> build)
{
    // The composers throw GuardrailViolationException on a violation; letting it
    // propagate reaches the middleware, which reports it as a refusal.
    return Results.Ok(build());
}

static string ResolveRepoRoot(string? configured)
{
    if (!string.IsNullOrWhiteSpace(configured) && Directory.Exists(configured)) return configured;

    var env = Environment.GetEnvironmentVariable("ECOBRAIN_ROOT");
    if (!string.IsNullOrWhiteSpace(env) && Directory.Exists(env)) return env;

    // Walk up from the content root looking for data/ + contracts/.
    var probe = new DirectoryInfo(AppContext.BaseDirectory);
    while (probe is not null)
    {
        if (Directory.Exists(Path.Combine(probe.FullName, "data")) &&
            Directory.Exists(Path.Combine(probe.FullName, "contracts")))
        {
            return probe.FullName;
        }
        probe = probe.Parent;
    }

    throw new InvalidOperationException(
        "could not locate the repository root (a directory holding data/ and contracts/). " +
        "Set ECOBRAIN_ROOT or the EcoBrain:RepoRoot configuration value.");
}

/// <summary>Exposed so the guardrail test project can reference the entry assembly.</summary>
public partial class Program;