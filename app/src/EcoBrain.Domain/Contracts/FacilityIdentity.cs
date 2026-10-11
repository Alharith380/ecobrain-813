using System.Text.Json.Serialization;

namespace EcoBrain.Domain;

// =============================================================================
// Facility identity and attribution geometry.
//
// Two contracted artifacts, read for exactly two reasons, both of which are the
// display layer's need for a name and a position that it used to type by hand.
//
// Nothing here interprets the values. A facility label is copied; a separation is
// copied; a bearing is copied. If a field is absent the property is null and the
// caller renders an explicit unknown, because the alternative -- a typed-in
// fallback -- is indistinguishable on screen from a measurement.
// =============================================================================

/// <summary>
/// S3 -- <c>data/recon/s3_reconciliation.json</c>, identity fields only.
/// <para>
/// This is the contracted record of which facility the whole chain concerns, and it
/// carries the OSM feature id. The C# layer previously showed a bare
/// "Al Qusais Landfill", which was a hand-truncation of this string: it dropped the
/// one token that lets a reader check the identification against a public map. A
/// name is a scientific claim about identity, so it is read rather than retyped.
/// </para>
/// </summary>
public sealed class S3Reconciliation
{
    [JsonPropertyName("facility")] public string Facility { get; init; } = "";
    [JsonPropertyName("quantity")] public string Quantity { get; init; } = "";
}

/// <summary>
/// The geometry the attribution rests on, as S4 recorded it.
/// <para>
/// This block answers "how far was the detected component from the facility, and in
/// what direction" -- the two numbers a containment claim is made of. The display
/// layer used to state a separation in prose. It stated the wrong one: 796 m,
/// against the 136.68 m recorded here. Nothing in the pipeline had changed; a
/// sentence in C# had simply stopped being true after the S2-D4 geolocation
/// correction and nothing re-read it. That is the entire argument for reading
/// prose fields from artifacts rather than authoring them.
/// </para>
/// </summary>
public sealed class AttributionRobustness
{
    /// <summary>[lat, lon] of the recorded facility met point, in WGS84 degrees.</summary>
    [JsonPropertyName("facility_met_point")] public IReadOnlyList<double> FacilityMetPoint { get; init; } = [];

    /// <summary>Metres between the facility met point and the accepted component centroid.</summary>
    [JsonPropertyName("separation_m")] public double? SeparationM { get; init; }

    /// <summary>Bearing from the facility to that component, in degrees.</summary>
    [JsonPropertyName("bearing_facility_to_component_deg")]
    public double? BearingFacilityToComponentDeg { get; init; }
}

/// <summary>
/// S4 -- <c>data/recon/s4_e4_discriminating_power.json</c>, attribution block only.
/// </summary>
public sealed class E4DiscriminatingPower
{
    [JsonPropertyName("attribution_robustness")] public AttributionRobustness? AttributionRobustness { get; init; }
}