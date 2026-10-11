using System.Globalization;
using System.Text.RegularExpressions;
using EcoBrain.Application;
using EcoBrain.Domain;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// No scientific value may be typed into the display layer.
/// <para>
/// This is the general form of AT-03. AT-03 says the afforestation rate must not be
/// hard-coded, because a second copy of it in C# becomes a silent second source of a
/// scientific number. The same argument applies to every other number the UI shows,
/// and the audit that prompted this file found five that had drifted:
/// </para>
/// <list type="bullet">
/// <item><c>AreaKm2: 3.32</c> -- a figure that does exist in <c>data/</c>, quoted as
/// prose in S5's RED-004 assumption ledger, but which was typed into C# instead of
/// read from it. The defect was never that the value was wrong; it was that the
/// display layer had become a second source for a number the pipeline already owned,
/// with no artifact read and no test to catch the two disagreeing later.</item>
/// <item><c>ConfidenceLabel: Final &lt; 50 ? "LOW" : "MODERATE"</c> -- a threshold
/// invented in C#, in no threshold register, which happened to agree with the
/// artifact and so looked correct.</item>
/// <item><c>EvidenceSlotsTotal: 5</c> -- the pipeline's own count, retyped.</item>
/// <item>A plume separation stated as <c>796 m</c> in a prose literal, against the
/// <c>136.68 m</c> S4 records. Wrong, and no test read it.</item>
/// <item>Four coordinates and an area for a mangrove project that exists in no
/// artifact, pointing at a real place on the UAE coast.</item>
/// </list>
/// <para>
/// Two of those were invisible to every existing check because they lived inside
/// strings. A scan that only looks for numeric literals finds neither a threshold
/// hidden in a ternary nor coordinates formatted into prose -- which is why this file
/// scans the emitted output as well as the source text, and why the prose assertion
/// below compares against the artifact rather than against a remembered number.
/// </para>
/// </summary>
[Collection("artifacts")]
public sealed class NoHardCodedScienceTests(StoreFixture fixture) : ArtifactTestBase(fixture)
{
    private ChainComposer Chain => new(Store);
    private MapComposer Map => new(Store);

    // =====================================================================
    /// <summary>
    /// A facility footprint area is never published as a number, because no stage
    /// produces one.
    /// <para>
    /// S5 does record a figure for it, but only inside a prose sentence in its
    /// assumption ledger -- which is quoted as data rather than parsed into a value,
    /// because parsing numbers out of sentences is precisely the pattern that let a
    /// stale separation figure survive in this codebase. The field is null and the
    /// sentence is carried beside it.
    /// </para>
    /// </summary>
    [Fact]
    public void FacilityAreaIsNeverPublishedAsANumberNoStageProduced()
    {
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var f = Chain.Compose().Facility;

        Assert.Null(f.AreaKm2);
        Assert.False(string.IsNullOrWhiteSpace(f.AreaKm2Reason));

        // The prohibition is on authoring the figure, not on quoting it. An earlier
        // version of this assertion demanded that "3.32" appear nowhere in the block,
        // which would have made the correct behaviour -- carrying S5's own sentence as
        // its source -- a failure. What must never happen is this file typing the
        // number; that is checked against the source by
        // NoKnownDriftedValueIsHardCodedAnywhereInApplicationCode, not against output.
        //
        // So instead: whatever the reason says, it says it with the artifact's words.
        var recorded = s5.AssumptionLedger.GetValueOrDefault("RED-004")?.Basis;
        Assert.False(string.IsNullOrWhiteSpace(recorded),
            "S5's assumption ledger no longer records the site geometry, so there is "
            + "nothing to quote and AreaKm2Reason should be saying so.");
        Assert.Contains(recorded, f.AreaKm2Reason);

        // And the figure is never published as a value, even though a sentence that
        // mentions it travels alongside.
        Assert.Null(f.AreaKm2);
    }

    // =====================================================================
    /// <summary>
    /// The confidence label is S5's to decide. Reading it back is the only version of
    /// this that cannot drift: a typed threshold would keep labelling a 60% result LOW
    /// forever, or start calling 20% MODERATE, without any artifact changing.
    /// </summary>
    [Fact]
    public void ConfidenceLabelIsReadFromTheArtifactNotRecomputedFromAThreshold()
    {
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var chain = Chain.Compose();

        Assert.Equal(s5.Inherited!.ConfidenceLabel, chain.Measure.ConfidenceLabel);
        Assert.Equal(s5.Inherited.ConfidenceLabel, chain.StickyStatus.ConfidenceLabel);

        // No fallback that asserts a verdict the pipeline did not reach.
        Assert.False(string.IsNullOrWhiteSpace(chain.StickyStatus.ConfidenceLabel));

        // And the value must not be reconstructible from a threshold in this file:
        // if the label were derived, editing the artifact's confidence alone would
        // leave the label unchanged. This asserts the label tracks the artifact.
        Assert.False(s5.Inherited.ConfidenceLabel == "MODERATE" && chain.Measure.ConfidenceLabel == "LOW",
            "the label contradicts the artifact it is supposed to come from");
    }

    // =====================================================================
    [Fact]
    public void EvidenceSlotCountComesFromTheDecisionRecord()
    {
        var s4 = Store.Read<S4Reconciliation>("data/recon/s4_reconciliation.json");
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var chain = Chain.Compose();

        // The pipeline recorded the count it used; the UI shows that count.
        Assert.Equal(s5.Decision!.Inputs!.EvidenceSlotsTotal, chain.Reconcile.EvidenceSlotsTotal);
        Assert.Equal(s5.Decision.Inputs.EvidenceSlotsTotal, chain.StickyStatus.EvidenceSlotsTotal);

        // And it agrees with the slots S4 actually lists, which is why a typed 5
        // looked right and would have survived a sixth slot being added.
        Assert.Equal(s4.Sources.Count, chain.Reconcile.EvidenceSlotsTotal);
    }

    // =====================================================================
    /// <summary>
    /// The plume separation sentence is the sharpest case. It used to assert 796 m in a
    /// string literal; S4 records 136.68 m and S3's prose says 137 m. Nothing in the
    /// pipeline had changed -- the sentence had simply stopped being true after the
    /// S2-D4 geolocation correction, and no test read a string literal.
    /// </summary>
    [Fact]
    public void PlumeEvidenceQuotesTheSeparationTheArtifactRecords()
    {
        var dp = Store.Read<E4DiscriminatingPower>("data/recon/s4_e4_discriminating_power.json");
        var recorded = dp.AttributionRobustness!.SeparationM!.Value;
        var sentence = Chain.Compose().VerifySatellite.PlumeDetectedEvidence;

        Assert.Equal(137d, Math.Round(recorded, MidpointRounding.AwayFromZero), 3);
        Assert.Contains($"{recorded:N0} m", sentence);

        // The stale figure, named so its return is a test failure.
        Assert.DoesNotContain("796", sentence);
        Assert.DoesNotContain("north", sentence,
            StringComparison.OrdinalIgnoreCase);

        // The bearing is quoted too, and from the artifact rather than asserted.
        var bearing = dp.AttributionRobustness.BearingFacilityToComponentDeg!.Value;
        Assert.Contains($"{bearing:N1} deg", sentence);
    }

    // =====================================================================
    /// <summary>
    /// No invented geography survives anywhere the UI can place on a map.
    /// </summary>
    [Fact]
    public void NoRegistryRowCarriesALocationNoArtifactRecorded()
    {
        var plan = Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
        var assets = Store.Read<AssetRegistry>("data/s7/asset_registry.json");
        var ngo = new NgoComposer(Store).Compose();

        // Every project that came from the plan carries the plan's coordinates.
        foreach (var site in plan.Sites)
        {
            Assert.NotEmpty(site.BboxWgs84);
        }
        foreach (var a in assets.Assets)
        {
            Assert.NotEmpty(a.Location!.BboxWgs84);
        }

        // The mangrove row exists only to show a non-tree restoration type. It has no
        // coordinates in any artifact, so it must have none here -- a fabricated
        // location is worse than a missing one, because it survives a screenshot.
        var mangrove = ngo.Projects.Single(p => p.ProjectId == "UAE-MANG-002");
        Assert.NotNull(mangrove.Location);
        Assert.Empty(mangrove.Location.BboxWgs84);
        Assert.Null(mangrove.Location.AreaM2);
        Assert.Contains("no artifact records a location", mangrove.Location.LandState);

        // And the specific invented parcel is gone from what the API actually serves.
        var served = Json(ngo);
        Assert.DoesNotContain("54.36", served);
        Assert.DoesNotContain("24.48", served);
        Assert.DoesNotContain("120000", served);
    }

    // =====================================================================
    /// <summary>
    /// Facility identity is read, not typed. The old literal was a truncation that
    /// dropped the OSM feature id -- the one token that makes the name checkable.
    /// </summary>
    [Fact]
    public void FacilityIdentityComesFromTheContractedS3Record()
    {
        var s3 = Store.Read<S3Reconciliation>("data/recon/s3_reconciliation.json");
        var f = Chain.Compose().Facility;

        Assert.Equal(s3.Facility, f.FacilityName);
        Assert.Contains("542394305", f.FacilityName);
    }

    // =====================================================================
    /// <summary>
    /// The met point is read from S4's recorded geometry and carried as two numbers,
    /// not as a preformatted string. A string forces the client to parse a coordinate
    /// out of prose, which is where "796 m" style drift hides.
    /// </summary>
    [Fact]
    public void MetPointComesFromTheAttributionGeometryAndIsCarriedAsNumbers()
    {
        var dp = Store.Read<E4DiscriminatingPower>("data/recon/s4_e4_discriminating_power.json");
        var f = Chain.Compose().Facility;
        var mp = dp.AttributionRobustness!.FacilityMetPoint;

        Assert.Equal(2, mp.Count);
        Assert.Equal(mp[0], f.MetPointLat);
        Assert.Equal(mp[1], f.MetPointLon);
    }

    // =====================================================================
    /// <summary>
    /// The map's facility marker takes its rung from S5's decision, not from a typed
    /// 3. A marker that kept claiming RUNG-3 after the pipeline downgraded the verdict
    /// would be the most misleading thing on the screen, because it is the one thing a
    /// reader is most likely to believe.
    /// </summary>
    [Fact]
    public void FacilityMarkerRungComesFromTheDecisionRecord()
    {
        var s5 = Store.Read<S5Reduction>("data/s5/s5_reduction.json");
        var facility = Map.Compose().Entities.Single(e => e.Kind == "measured_facility");

        Assert.Equal(s5.Decision!.Rung, facility.Rung);
        Assert.Equal(s5.Decision.RungLabel, facility.RungLabel);

        // The class word is extracted from the label the artifact wrote, so it is the
        // pipeline's word rather than one this codebase chose.
        Assert.Equal("measured", facility.Tier);
        Assert.StartsWith("RUNG-3 measured", facility.RungLabel, StringComparison.Ordinal);
    }

    // =====================================================================
    /// <summary>
    /// The tier vocabulary is only ever extended by a stage that emitted a rung.
    /// The mapping refuses anything unattested rather than guessing a word for it.
    /// </summary>
    [Fact]
    public void AttestedTierVocabularyCoversEveryRungTheArtifactsProduce()
    {
        var attested = new[] { "RUNG-0 assertion", "RUNG-1 party-reported", "RUNG-3 measured" };

        // Every rung_label present in the contracted artifacts must be covered, or the
        // map would throw on a run the pipeline considers valid.
        var jsonPaths = Store.ContractMap()
            .Select(kv => kv.Key)
            .Where(p => p.EndsWith(".json", StringComparison.Ordinal))
            .ToList();
        Assert.NotEmpty(jsonPaths);

        foreach (var path in jsonPaths)
        {
            var doc = System.Text.Json.JsonDocument.Parse(
                File.ReadAllText(Path.Combine(RepoRoot, path)));
            Walk(doc.RootElement, path, attested);
        }
    }

    private static void Walk(
        System.Text.Json.JsonElement el, string path, string[] attested)
    {
        if (el.ValueKind == System.Text.Json.JsonValueKind.Object)
        {
            string? label = null;
            bool hasRung = false;
            foreach (var p in el.EnumerateObject())
            {
                if (p.Name == "rung_label" && p.Value.ValueKind == System.Text.Json.JsonValueKind.String)
                {
                    label = p.Value.GetString();
                }
                if (p.Name == "rung" && p.Value.ValueKind == System.Text.Json.JsonValueKind.Number)
                {
                    hasRung = true;
                }
            }
            if (hasRung && label is not null)
            {
                var normalised = label.Replace("  ", " ", StringComparison.Ordinal);
                Assert.True(
                    attested.Any(a => normalised.StartsWith(a, StringComparison.OrdinalIgnoreCase)),
                    $"{path}: rung_label \"{label}\" uses a rung whose evidence class is not "
                    + "in the attested vocabulary. Add it to the map's mapping only once a "
                    + "stage has actually emitted it -- do not guess a word for it.");
            }
            foreach (var p in el.EnumerateObject()) Walk(p.Value, path, attested);
        }
        else if (el.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var item in el.EnumerateArray()) Walk(item, path, attested);
        }
    }

    // =====================================================================
    /// <summary>
    /// The whole point, stated as a single assertion over the source: none of the
    /// values this file names may appear as a literal in application code again.
    /// </summary>
    [Fact]
    public void NoKnownDriftedValueIsHardCodedAnywhereInApplicationCode()
    {
        var forbidden = new (string Token, string What)[]
        {
            ("3.32", "facility area: recorded only as prose in S5 RED-004, never as a field"),
            ("796", "stale plume separation; S4 records 136.68 m"),
            ("54.36", "invented mangrove parcel longitude"),
            ("24.48", "invented mangrove parcel latitude"),
            ("120000", "invented mangrove parcel area"),
        };

        var hits = new List<string>();
        foreach (var src in CsSources())
        {
            // The test project names the bad values in order to forbid them. Scanning
            // the file that defines the ban would make the rule unsatisfiable, so it is
            // excluded -- and excluded by path, not by a comment marker, because the
            // values here appear in real code.
            if (src.Path.EndsWith("NoHardCodedScienceTests.cs", StringComparison.Ordinal)) continue;

            var lines = src.Text.Split('\n');
            for (var i = 0; i < lines.Length; i++)
            {
                if (IsCommentLine(lines[i])) continue;

                foreach (var (token, what) in forbidden)
                {
                    if (Regex.IsMatch(lines[i], $@"(?<![\w.]){Regex.Escape(token)}(?![\w.])"))
                    {
                        hits.Add($"{src.Path}:{i + 1}  {token} ({what})");
                    }
                }
            }
        }

        Assert.True(hits.Count == 0,
            "a value with no artifact source is hard-coded in application code:\n"
            + string.Join("\n", hits.Select(h => "  - " + h)));
    }

    /// <summary>
    /// Inventory of fractional numeric literals remaining in the C# layers.
    /// <para>
    /// This asserts nothing and is not a gate. It exists so the residual list is
    /// readable on demand: after an audit like this one, "the scan found nothing" is a
    /// claim about a scan, and a claim about a scan is worth less than the list.
    /// </para>
    /// <para>
    /// The expected residual is a short list of bounds and ranges -- <c>180.0</c> for a
    /// longitude, <c>0.0</c>/<c>1.0</c> for a unit interval, <c>1e-9</c> for a float
    /// comparison -- plus this test file's own forbidden list. Anything else appearing
    /// here is a number somebody typed that nobody has explained yet, which is exactly
    /// the shape of the five defects this file was written for.
    /// </para>
    /// </summary>
    [Fact]
    public void EveryFractionalLiteralInTheDisplayLayersIsExplained()
    {
        // Bounds and ranges. These are the legitimate reason for a fractional literal
        // to exist in this codebase: the edges of a coordinate system or a unit
        // interval, not a measurement.
        //
        // Only 0.0 and 1.0 are listed, and both are stated as edges rather than as
        // tolerances. An earlier version of this list also excused 0.01 and 0.05 as
        // "float comparison tolerance". That was wrong twice over: this file uses no
        // such tolerance, and those two values are the ledger's EFFECT_MIN and ALPHA --
        // AT-03 failed this file on 0.01 within seconds of it being written, which is
        // the rule working as intended. A ledger constant cannot be re-declared in C#
        // even to excuse a different literal, because the two are indistinguishable to
        // the next reader and one of them will eventually be used as the other.
        var explained = new (string Token, string Why)[]
        {
            ("180.0", "longitude/latitude bound in a range assertion"),
            ("1.0", "upper edge of a unit interval"),
            ("0.0", "lower edge of a unit interval, or a 'is this a defaulted zero' check"),
        };

        var unexplained = new List<string>();
        foreach (var src in CsSources())
        {
            // Scoped to the shipped layers. The test project is excluded on purpose:
            // a guardrail test needs an example value to assert on, and an invented
            // satellite figure inside a test is not a figure the reader can see. The
            // production layers are the ones that compose what gets published.
            if (IsTestProject(src.Path)) continue;

            // This file declares the forbidden values, so it cannot also be scanned
            // for them without making the rule unsatisfiable.
            if (src.Path.EndsWith("NoHardCodedScienceTests.cs", StringComparison.Ordinal)) continue;

            var lines = src.Text.Split('\n');
            for (var i = 0; i < lines.Length; i++)
            {
                if (IsCommentLine(lines[i])) continue;

                foreach (Match m in FractionalRx().Matches(lines[i]))
                {
                    var token = m.Groups["n"].Value;
                    if (explained.Any(e => e.Token == token)) continue;

                    var t = lines[i].Trim();
                    unexplained.Add($"{src.Path}:{i + 1}  {token}   {t[..Math.Min(72, t.Length)]}");
                }
            }
        }

        Assert.True(unexplained.Count == 0,
            "a fractional numeric literal is in the C# layers with no stated reason. "
            + "Either it is a bound (add it to `explained` with why), or it is a "
            + "scientific value that must be read from an artifact instead:\n"
            + string.Join("\n", unexplained.Select(u => "  - " + u)));
    }

    private static Regex FractionalRx() => new(
        @"(?<![\w.])(?<n>\d+\.\d+)(?![\w.])", RegexOptions.Compiled);
}