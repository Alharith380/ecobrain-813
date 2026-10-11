namespace EcoBrain.Domain;

/// <summary>
/// Closed vocabularies for the asset lifecycle.
/// <para>
/// These are deliberately small and closed. There is no <c>Certified</c> member
/// anywhere in this file, and that absence is the design: the state is not
/// "unset" and waiting to be filled in, it is undefined. Adding it later requires
/// a certification body, an audit standard and a legal opinion, none of which
/// exist in this proof of concept.
/// </para>
/// </summary>
public enum Readiness
{
    /// <summary>Derived from the scenario in the assumption ledger. Not corroborated.</summary>
    Estimated = 0,

    /// <summary>
    /// Reachable only when an independent check returned a positive result.
    /// Reachable in the type system; not reachable with the evidence this PoC holds.
    /// </summary>
    Verified = 1,
}

/// <summary>
/// Where a record sits in its administrative life. Orthogonal to <see cref="Readiness"/>:
/// an asset can be verified and still be a draft, and neither axis implies the other.
/// </summary>
public enum Lifecycle
{
    Draft = 0,
    Issued = 1,
    Transferred = 2,
    Retired = 3,
}

/// <summary>
/// Provenance tier, mirroring <c>s5_core.Evidence.tier</c>. The ordering carries
/// no meaning; only the label does.
/// </summary>
public enum Tier
{
    Measured,
    Derived,
    Reported,
    Assumed,
    Illustrative,
    NotComputable,
    Missing,
}

/// <summary>
/// Identifier of a guardrail. Surfaced to the client so a refusal is
/// attributable rather than a bare 500.
/// </summary>
public enum GuardrailId
{
    G01NoAffirmativeConfirmation,
    G02DetectionIsNotMeasurement,
    G03TreesObservedStaysNull,
    G04NoPriceNoTradable,
    G05NoCertifiedState,
    G06ReadinessNeedsIndependentProof,
    G07WrapperAlwaysPresent,
    G08NoNetClaim,
    G09ResidualCarriesNotNet,
    G10NoSyntheticSubstitution,
}

public static class Vocab
{
    /// <summary>
    /// The word this system is built never to produce. Kept as a named constant so
    /// the guardrail that bans it and the documentation that explains why can never
    /// drift apart, and so a test can assert the ban is actually in force.
    /// </summary>
    public const string BannedState = "certified";

    /// <summary>
    /// The one label that must never appear on an emission figure produced while
    /// a plume is detected but not quantified.
    /// </summary>
    public const string ForbiddenNetLabel = "net";

    public static readonly IReadOnlyList<string> ReadinessStates = new[] { "estimated", "verified" };

    public static readonly IReadOnlyList<string> LifecycleStates =
        new[] { "draft", "issued", "transferred", "retired" };

    /// <summary>
    /// Human-readable gloss for each tier, shown as a chip next to every figure so
    /// a viewer never has to guess how solid a number is.
    /// </summary>
    public static string Describe(Tier t) => t switch
    {
        Tier.Measured       => "measured from instrument data",
        Tier.Derived        => "derived by computation from other evidence",
        Tier.Reported       => "party-reported, not independently checked",
        Tier.Assumed        => "human assumption, editable in the ledger",
        Tier.Illustrative   => "illustrative only",
        Tier.NotComputable => "not computable from available data",
        Tier.Missing        => "evidence absent",
        _                   => "unrecognised tier",
    };
}