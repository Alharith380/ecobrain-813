using System.Text.Json;
using EcoBrain.Application;
using EcoBrain.Domain;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// A region this system has no footprint for must not be plotted -- and the fact
/// that it was withheld has to travel with the response.
/// <para>
/// Two failures are being guarded against, and they look alike from the outside.
/// The first is drawing a place that has no recorded extent, which would mean
/// putting a pin somewhere the pipeline never measured. The second is silently
/// dropping it, which reads identically on screen to never having considered the
/// place: four pins and no explanation tells a reader nothing about whether the map
/// is complete or merely short by one.
/// </para>
/// <para>
/// The store is faked for one artifact only, and only in memory. The plan is
/// deserialised fresh from disk rather than reusing the shared store's instance, so
/// clearing a bbox here cannot leak into any other test in this collection.
/// </para>
/// </summary>
[Collection("artifacts")]
public sealed class MapWithholdingTests(StoreFixture fixture) : ArtifactTestBase(fixture)
{
    private const string PlanPath = "data/s6/restoration_plan.json";

    // =====================================================================
    /// <summary>
    /// Today every footprint is present, so nothing is withheld and the count of
    /// drawn markers matches the count of records read. This is the baseline the
    /// next test deliberately breaks.
    /// </summary>
    [Fact]
    public void EveryRecordedFootprintIsDrawnAndNothingIsWithheld()
    {
        var m = new MapComposer(Store).Compose();

        Assert.Empty(m.Withheld);
        Assert.Equal(5, m.EntityCount);
        Assert.Equal(m.EntityCount, m.Entities.Count);
        Assert.All(m.Entities, e => Assert.Equal(4, e.BboxWgs84.Count));
    }

    // =====================================================================
    /// <summary>
    /// Strip one site's footprint and the region stops being drawn -- while naming
    /// itself and the artifact key that is missing.
    /// <para>
    /// This is the whole of "the map shows only regions it holds data for", tested by
    /// actually removing the data rather than by trusting the code path that would
    /// handle it.
    /// </para>
    /// </summary>
    [Fact]
    public void ARegionWithNoRecordedFootprintIsWithheldRatherThanPlotted()
    {
        var real = Store.Read<RestorationPlan>(PlanPath);
        var target = real.Sites[1];
        Assert.Equal(4, target.BboxWgs84.Count);   // precondition: it has one to remove

        var store = new FootprintLessStore(Store, target.SiteId);
        var m = new MapComposer(store).Compose();

        // The region itself is gone from the plot...
        Assert.DoesNotContain(m.Entities, e => e.EntityId == target.SiteId);
        Assert.Equal(4, m.EntityCount);

        // ...and it is reported, with the field a reader would go and check.
        Assert.Single(m.Withheld);
        var w = m.Withheld.Single();
        Assert.Equal(target.SiteId, w.EntityId);
        Assert.Equal(target.Name, w.Label);
        Assert.Contains($"sites[{target.SiteId}].bbox_wgs84", w.Reason);
        Assert.Contains("no estimate was created", w.Reason);

        // What remains still satisfies the wrapper rule: everything drawn carries its
        // provenance, so a withheld entry cannot become the unguarded gap.
        Assert.All(m.Entities, e =>
            Assert.False(string.IsNullOrWhiteSpace(e.Provenance)));
        Assert.False(m.IsACalculationSurface);
    }

    // =====================================================================
    /// <summary>
    /// Withdrawing must not be confused with measuring. A withheld region gets no
    /// facts of its own -- it carries only why it is absent, so there is nowhere for a
    /// default value or a zero to appear.
    /// </summary>
    [Fact]
    public void WithheldRegionsCarryNoFiguresThatCouldBeReadAsData()
    {
        var real = Store.Read<RestorationPlan>(PlanPath);
        var store = new FootprintLessStore(Store, real.Sites[1].SiteId);
        var m = new MapComposer(store).Compose();

        var w = m.Withheld.Single();

        // MapWithheld has exactly these three fields. Asserting the shape here means a
        // future attempt to widen it with an emission value, an area or a tree count
        // fails at compile time rather than quietly putting a number on a place this
        // system declined to measure.
        var props = typeof(MapWithheld).GetProperties().Select(p => p.Name).Order();
        Assert.Equal(
            new[] { "EntityId", "Label", "Reason" },
            props.ToArray());
        Assert.False(string.IsNullOrWhiteSpace(w.Reason));
    }

    /// <summary>
    /// Delegates to the real store for everything, returning an independently
    /// deserialised plan in which one site has no footprint.
    /// <para>
    /// Independently is load-bearing. The shared fixture's store is used by every
    /// other test in this collection, so mutating its graph would silently change
    /// their results too.
    /// </para>
    /// </summary>
    private sealed class FootprintLessStore(IArtifactStore inner, string siteId) : IArtifactStore
    {
        public string RepoRoot => inner.RepoRoot;
        public string ContractVersion => inner.ContractVersion;

        public T Read<T>(string relativePath) where T : class
        {
            var value = inner.Read<T>(relativePath);
            if (value is not RestorationPlan plan || relativePath != PlanPath)
            {
                return value;
            }

            var fresh = JsonSerializer.Deserialize<RestorationPlan>(
                File.ReadAllText(Path.Combine(inner.RepoRoot, relativePath)))
                ?? throw new InvalidOperationException(
                    $"could not re-read {relativePath} for the withholding test");

            var site = fresh.Sites.Single(s => s.SiteId == siteId);

            // Clears the values behind the interface: System.Text.Json materialises
            // IReadOnlyList<double> as List<double>, which is mutable through the
            // concrete reference. The site is now present but footprint-less, which is
            // the state under test.
            ((List<double>)site.BboxWgs84).Clear();

            return (T)(object)fresh;
        }

        public ArtifactContract? Contract(string relativePath) => inner.Contract(relativePath);
        public IReadOnlyList<ArtifactContract> AllContracts() => inner.AllContracts();
        public IReadOnlyList<KeyValuePair<string, ArtifactContract>> ContractMap() => inner.ContractMap();
        public IReadOnlyList<string> Verify(string relativePath) => inner.Verify(relativePath);
        public IReadOnlyList<string> VerifyStillNull(string relativePath) => inner.VerifyStillNull(relativePath);
        public string Fingerprint(string relativePath) => inner.Fingerprint(relativePath);
    }
}
