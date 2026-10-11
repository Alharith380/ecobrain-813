using System.Globalization;
using System.Text.RegularExpressions;
using EcoBrain.Domain;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// Rules that can only be proved by reading the source text.
/// <para>
/// AT-03 is the important one. The afforestation rate lives in
/// <c>data/s6/assumption_ledger.json</c> and nowhere else, and the tree count in
/// the artifacts was computed in Python. If a copy of that rate ever appeared as a
/// numeric literal in this codebase, the C# layer would have become a second,
/// silent source of a scientific number -- and the divergence between the two would
/// be invisible until someone changed the ledger and noticed the UI did not move.
/// </para>
/// <para>
/// So this scans every .cs file under <c>app/src</c> and fails if the rate, the
/// service life, the survival rate or the resulting tree count appears as a
/// literal. Reading the values from the ledger at runtime rather than hard-coding
/// them here is what keeps the test honest when the ledger is edited.
/// </para>
/// </summary>
[Collection("artifacts")]
public sealed class SourceScanTests(StoreFixture fixture) : ArtifactTestBase(fixture)
{
    private static readonly Regex NumericLiteral = new(
        @"(?<![\w.])(?<n>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?![\w.])",
        RegexOptions.Compiled);

    // CsSources() now lives on ArtifactTestBase so the source-scanning rules cannot
    // drift apart: two copies with two notions of which files count, or of what a
    // comment is, is how one of them quietly starts scanning less than the other.

    /// <summary>Every numeric literal in a file, as (path, line, value).</summary>
    private static IEnumerable<(string Path, int Line, string Value, string Literal)> Literals(
        (string Path, string Text) src)
    {
        var lines = src.Text.Split('\n');
        for (var i = 0; i < lines.Length; i++)
        {
            // Skip comment-only lines: a number quoted in prose is documentation,
            // not a constant. This is what lets the reasoning be written down.
            var line = lines[i];
            var trimmed = line.TrimStart();
            if (trimmed.StartsWith("//") || trimmed.StartsWith("*") || trimmed.StartsWith("/*"))
            {
                continue;
            }
            foreach (Match m in NumericLiteral.Matches(line))
            {
                yield return (src.Path, i + 1, m.Groups["n"].Value, m.Value);
            }
        }
    }

    // ================================================================= AT-03
    [Fact]
    public void AT03_NoSequestrationRateIsHardCodedAnywhere()
    {
        var ledger = Store.Read<AssumptionLedger>("data/s6/assumption_ledger.json");
        var rest = ledger.Rest001!;
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var rt = plan.RequiredTrees!;

        // The forbidden values, read from the ledger rather than typed here.
        var forbidden = new (string What, double Value)[]
        {
            ("sequestration rate (tCO2e/tree/yr)", rest.SequestrationTco2ePerTreeYr),
            ("assumed service years", rest.AssumedServiceYears),
            ("survival rate at reporting", rest.SurvivalRateAtReporting),
            ("canopy area at maturity (m2)", rest.CanopyAreaM2AtMaturity),
            ("trees to deliver removal", rt.TreesToDeliverRemoval),
            ("trees to plant", rt.TreesToPlant),
            ("mortality allowance", rt.MortalityAllowanceTrees),
            ("land required at full survival (m2)", rt.LandRequiredM2AtFullSurvival),
        };

        // Pre-registered screening thresholds, also single-source-of-truth in Python.
        var s2 = Store.Read<Sentinel2Verification>("data/s7/sentinel2_verification.json");
        var scr = s2.Screening!;
        var screening = new (string What, double Value)[]
        {
            ("MAX_CLOUD", scr.MaxCloudPct),
            ("MIN_CLEAR_FRACTION", scr.MinClearFraction),
            ("NDVI clip min", scr.NdviClip[0]),
            ("NDVI clip max", scr.NdviClip[1]),
            ("EFFECT_MIN", scr.EffectMinNdvi),
        };

        var all = forbidden.Concat(screening).ToArray();
        var sources = CsSources();
        var hits = new List<string>();

        foreach (var src in sources)
        {
            foreach (var lit in Literals(src))
            {
                if (!double.TryParse(lit.Value, NumberStyles.Float, CultureInfo.InvariantCulture, out var v))
                {
                    continue;
                }
                foreach (var (what, target) in all)
                {
                    // Zero and one are not distinctive constants: they occur in every
                    // file as an array index, a line number or an enum value, so
                    // matching against them would report noise. A ledger operand that
                    // happens to be 0.44 or a threshold of 0.01 is worth checking; one
                    // that happens to be 0 is not, and pretending otherwise would bury
                    // the real findings in false ones.
                    if (Math.Abs(target) < 1e-9 || Math.Abs(target - 1.0) < 1e-9) continue;

                    if (MatchesExactly(v, target))
                    {
                        hits.Add($"{lit.Path}:{lit.Line}  literal {lit.Literal} equals the {what} ({target})");
                    }
                }
            }
        }

        Assert.True(
            hits.Count == 0,
            "a scientific constant from the ledger has been duplicated into C# source.\n"
            + "  The C# layer must read these from the artifacts, never restate them:\n"
            + string.Join("\n", hits.Select(h => "  - " + h)));
    }

    /// <summary>
    /// Compare with a tolerance tight enough to exclude coincidental near-misses.
    /// A relative tolerance of 1e-9 still catches an exact copy while ignoring
    /// unrelated integers that happen to be small.
    /// </summary>
    private static bool MatchesExactly(double a, double b)
    {
        if (a == b) return true;
        var scale = Math.Max(Math.Abs(a), Math.Abs(b));
        return scale > 0 && Math.Abs(a - b) / scale < 1e-9;
    }

    // ================================================================= AT-01
    [Fact]
    public void AT01_NoHyperspectral813PayloadIsFabricated()
    {
        // There is no 813 adapter data. Assert that no C# file declares a type or
        // property implying 813 measurements were ingested.
        var suspects = new List<string>();
        foreach (var src in CsSources())
        {
            foreach (var line in src.Text.Split('\n'))
            {
                var t = line.TrimStart();
                if (t.StartsWith("//") || t.StartsWith("*") || t.StartsWith("/*")) continue;

                if (Regex.IsMatch(line, @"JsonPropertyName\(\s*""[^""]*813", RegexOptions.IgnoreCase) ||
                    Regex.IsMatch(line, @"\b(Chl|Chlorophyll|Hyperspectral)\w*Sensor", RegexOptions.IgnoreCase))
                {
                    suspects.Add($"{src.Path}: {t}");
                }
            }
        }
        Assert.True(suspects.Count == 0,
            "C# source declares hyperspectral 813 fields, but no 813 data exists.\n"
            + string.Join("\n", suspects.Select(s => "  - " + s)));
    }

    // ================================================================= structural
    [Fact]
    public void ReadOnlyApiDeclaresNoWriteEndpoint()
    {
        // The marketplace cannot be traded if it has no verb with which to trade.
        // This scans the API entry point rather than trusting review discipline.
        var program = Path.Combine(Store.RepoRoot, "app", "src", "EcoBrain.Api", "Program.cs");
        Assert.True(File.Exists(program), $"API entry point not found at {program}");

        var text = File.ReadAllText(program);
        foreach (var verb in new[] { "MapPost", "MapPut", "MapPatch", "MapDelete" })
        {
            Assert.DoesNotContain(verb, text, StringComparison.Ordinal);
        }
    }

    [Fact]
    public void EveryContractedArtifactValidates()
    {
        // The whole point of the contract manifest: a renamed key must fail loudly
        // rather than deserialise to a default.
        var bad = new List<string>();
        foreach (var (path, contract) in Store.ContractMap())
        {
            foreach (var problem in Store.Verify(path))
            {
                bad.Add($"{path}: {problem}");
            }
        }
        Assert.True(bad.Count == 0,
            "artifacts do not match contracts/artifact_contracts.json:\n"
            + string.Join("\n", bad.Select(b => "  - " + b)));
    }

    [Fact]
    public void NoNullSlotInTheContractHasBeenQuietlyPopulated()
    {
        // The check that matters most for honesty: a leaf recorded as null that now
        // holds a value means some stage began manufacturing a number.
        var bad = new List<string>();
        foreach (var (path, _) in Store.ContractMap())
        {
            bad.AddRange(Store.VerifyStillNull(path));
        }
        Assert.True(bad.Count == 0,
            "a leaf the contract recorded as null is now populated:\n"
            + string.Join("\n", bad.Select(b => "  - " + b)));
    }

    [Fact]
    public void BannedStateConstantMatchesTheArtifact()
    {
        // The constant in C# and the string in the artifact must not drift apart,
        // or the UI would describe the rule differently from the rule that runs.
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");
        Assert.Equal(Vocab.BannedState, assets.TwoAxes!.BannedState);
    }

    // =====================================================================
    /// <summary>
    /// No geographic coordinate may be written as a literal in application code.
    /// <para>
    /// The facility footprint was one: <c>[55.42462, 25.27194, 55.44539, 25.28628]</c>
    /// typed into the chain composer while the same four numbers sat unread in
    /// <c>restoration_plan.json</c>. Nothing was wrong with the values, which is
    /// exactly why it was dangerous -- a coordinate in code can drift from the
    /// pipeline that produced it with no test failing, and a map then draws a
    /// boundary no stage ever recorded. Nobody can check a drawn rectangle against a
    /// source document, so the drift would be invisible until someone compared it by
    /// hand.
    /// </para>
    /// <para>
    /// Every coordinate the map plots must therefore be read from an artifact. This
    /// scans for the recorded degrees as literals. Small integers are excluded: 0,
    /// 1 and 4 appear as array bounds and counts, and matching those would bury the
    /// real finding in noise.
    /// </para>
    /// </summary>
    [Fact]
    public void NoGeographicCoordinateIsHardCodedInApplicationCode()
    {
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");

        var degrees = new List<double> { plan.Company!.FacilityBboxWgs84[0] };
        degrees.AddRange(plan.Sites.SelectMany(s => s.BboxWgs84));
        degrees.AddRange(assets.Assets.SelectMany(a => a.Location!.BboxWgs84));

        // Distinct, non-integral, and above a degree of precision that no code
        // constant would plausibly use.
        var forbidden = degrees
            .Where(d => Math.Abs(d - Math.Round(d)) > 1e-9)
            .Distinct()
            .ToArray();
        Assert.NotEmpty(forbidden);

        var hits = new List<string>();
        foreach (var src in CsSources())
        {
            foreach (var lit in Literals(src))
            {
                if (!double.TryParse(lit.Value, NumberStyles.Float, CultureInfo.InvariantCulture, out var v))
                {
                    continue;
                }
                foreach (var target in forbidden)
                {
                    if (MatchesExactly(v, target))
                    {
                        hits.Add($"{src.Path}:{lit.Line}  {lit.Literal} equals a recorded coordinate ({target})");
                    }
                }
            }
        }

        Assert.True(hits.Count == 0,
            "a geographic coordinate is written as a literal instead of read from an artifact:\n"
            + string.Join("\n", hits.Select(h => "  - " + h)));
    }

    // =====================================================================
    /// <summary>
    /// The map must not grow a parameter. A route that accepted a coordinate, a
    /// facility id or a bbox would be one query away from being an on-demand
    /// calculator, and the refusal it advertises would become a lie.
    /// </summary>
    [Fact]
    public void MapEndpointTakesNoParameterThatCouldNameALocation()
    {
        var program = File.ReadAllText(Path.Combine(Store.RepoRoot, "app", "src", "EcoBrain.Api", "Program.cs"));

        var line = program
            .Split('\n')
            .FirstOrDefault(l => l.Contains("MapGet(\"/map\"", StringComparison.Ordinal));

        Assert.NotNull(line);

        // A bare service parameter and nothing else: no HttpRequest, no query
        // collection, no string, no coordinate.
        Assert.DoesNotContain("HttpRequest", line);
        Assert.DoesNotContain("HttpContext", line);
        Assert.DoesNotContain("Query", line);
        Assert.DoesNotContain("string ", line);
        Assert.DoesNotContain("{", line);
    }
}
