using EcoBrain.Application;
using EcoBrain.Domain;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// The parts must add up to the whole they were apportioned from.
/// <para>
/// No acceptance test covered this, and the omission had a real consequence. S6 split
/// the planted-tree total across two sites by area and ceiling'd each share on its
/// own: <c>27,877.840909 + 21,187.159091 = 49,065</c> exactly, yet two independent
/// ceilings produced 27,878 + 21,188 = 49,066. The plan therefore published
/// <c>trees_to_plant = 49,065</c> in one field and rows summing to 49,066 in the
/// same document, with the registry total, the gap and both asset targets inheriting
/// the larger figure -- one tree that existed in no scenario.
/// </para>
/// <para>
/// It survived because every check was per-row. <c>AT-07</c> asserts that each
/// asset's <c>trees_target</c> equals its project's <c>trees_required</c>, which is
/// true and stays true whether the rows sum correctly or not. Traceability and
/// additivity are different properties, and only the second was unguarded. These
/// assertions are written against the pipeline's own artifacts, not against the
/// values remembered from the run that exposed the defect.
/// </para>
/// </summary>
[Collection("artifacts")]
public sealed class AggregationTests(StoreFixture fixture) : ArtifactTestBase(fixture)
{
    private RestorationPlan Plan => Store.Read<RestorationPlan>("data/s6/restoration_plan.json");
    private TreeRegistry Registry => Store.Read<TreeRegistry>("data/s6/tree_registry.json");
    private AssetRegistry Assets => Store.Read<AssetRegistry>("data/s7/asset_registry.json");

    // =====================================================================
    /// <summary>
    /// The plan's site rows sum to the total the plan itself records one block away.
    /// <para>
    /// The whole defect was these two numbers disagreeing inside a single file. A test
    /// that states the intended identity -- rather than either value -- keeps holding
    /// if the scenario ever changes, which a test asserting 49,065 would not.
    /// </para>
    /// </summary>
    [Fact]
    public void PlanSiteRowsSumToTheRecordedPlantTotal()
    {
        var plan = Plan;
        var recorded = plan.RequiredTrees!.TreesToPlant;
        var sumOfRows = plan.Projects.Sum(p => p.TreesRequired);

        Assert.True(sumOfRows == recorded,
            $"the site rows sum to {sumOfRows:N0} but the plan records "
            + $"trees_to_plant {recorded:N0}. Ceil rounding applied per site before "
            + "summing cannot preserve the total; apportion with largest remainder "
            + "instead of rounding each share up independently.");
    }

    // =====================================================================
    /// <summary>
    /// The registry total is the sum of its own rows, and both agree with the plan.
    /// <para>
    /// Three artifacts read the same quantity, so they are checked against each other
    /// rather than each against a memorised number. If any one of them drifted the
    /// mismatch would surface here regardless of direction.
    /// </para>
    /// </summary>
    [Fact]
    public void RegistryTotalsAgreeWithTheirRowsAndWithThePlan()
    {
        var plan = Plan;
        var registry = Registry;

        Assert.NotNull(registry.Totals);
        Assert.NotNull(plan.RequiredTrees);

        var totals = registry.Totals;
        var recorded = plan.RequiredTrees.TreesToPlant;

        Assert.Equal(registry.Rows.Sum(r => r.TreesRequired), totals.TreesRequired);
        Assert.Equal(
            registry.Rows.Sum(r => r.ObligationGap?.GapTrees ?? 0),
            totals.GapTrees);

        Assert.Equal(recorded, totals.TreesRequired);
    }

    // =====================================================================
    /// <summary>
    /// Asset targets are a third copy of the same apportionment and must agree too.
    /// </summary>
    [Fact]
    public void AssetTargetsSumToTheSameRecordedTotal()
    {
        var plan = Plan;
        var assets = Assets;
        var registry = Registry;

        Assert.NotNull(plan.RequiredTrees);
        Assert.NotNull(registry.Totals);

        Assert.Equal(plan.RequiredTrees.TreesToPlant, assets.Assets.Sum(a => a.TreesTarget));

        // The gap is the total minus what was claimed, so it is restated from those
        // two operands: a shift in either surfaces on the line where a reader would
        // notice it rather than only in a spot-checked total.
        Assert.Equal(
            registry.Totals.TreesRequired - assets.Assets.Sum(a => a.TreesClaimed),
            registry.Totals.GapTrees);
    }

    // =====================================================================
    /// <summary>
    /// The gap follows from the totals rather than being a figure of its own.
    /// <para>
    /// The requirement is 49,065 and 8,100 were claimed, so the gap is 40,965 -- and
    /// this assertion is written as an identity rather than as that figure, so it
    /// holds if either operand ever moves. <c>POC_SPEC.md</c> 14.7.2 recorded the gap
    /// as 40,966 while the apportionment still overstated the requirement by one; the
    /// spec has since been corrected to 40,965 by owner instruction, as a consistency
    /// edit against the artifacts rather than a change to any threshold, assumption or
    /// equation. The spec is frozen on those, not on a record of what the pipeline
    /// emitted.
    /// </para>
    /// </summary>
    [Fact]
    public void GapIsRequirementMinusClaimed()
    {
        var registry = Registry;
        var assets = Assets;

        Assert.NotNull(registry.Totals);
        var totals = registry.Totals;

        Assert.Equal(
            totals.TreesRequired - totals.TreesRegisteredPlanted,
            totals.GapTrees);
        Assert.Equal(totals.TreesRegisteredPlanted, assets.Assets.Sum(a => a.TreesClaimed));
    }
}
