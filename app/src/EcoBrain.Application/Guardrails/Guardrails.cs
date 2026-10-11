using System.Text.RegularExpressions;
using EcoBrain.Domain;

// The namespace deliberately does not repeat the class name. An earlier version
// declared `namespace EcoBrain.Application.Guardrails`, and every call site reading
// `Guardrails.G01...` then bound to the namespace instead of the type, making the
// members unreachable. The folder keeps the file organised; the type lives directly
// in EcoBrain.Application.
namespace EcoBrain.Application;

/// <summary>
/// The prohibitions, re-implemented in C# and run before any response is serialised.
/// <para>
/// These rules already exist on the Python side. Re-implementing them is not
/// duplication for its own sake: the prohibitions used to be enforced at the point
/// of computation, and the application layer is now a different process with a
/// different set of code paths. Had the guards been left behind, the port would
/// quietly have become the first version of this system able to emit a claim the
/// evidence does not support. These are the AT-01..AT-12 rules, restated as
/// assertions over the outgoing response rather than over the outgoing file.
/// </para>
/// <para>
/// Each guard either passes or throws. There is no warning mode and no partial
/// emission, because a warning that is merely logged is a guardrail that has
/// already failed.
/// </para>
/// </summary>
public static partial class Guardrails
{
    // G01. Affirmative confirmation language is permitted only inside a negation.
    // Matching the vocabulary rather than a fixed sentence list means a reworded
    // claim is still caught.
    [GeneratedRegex(
        @"\b(is|are|was|were|has been|have been)\s+(confirmed|corroborated|validated|proven)\b" +
        @"|\bconfirms the\b|\bcorroborates the\b|\bproves the\b|\bproven\b",
        RegexOptions.IgnoreCase)]
    private static partial Regex AffirmativeClaim();

    // ...and the words that make an occurrence an explicit denial rather than a claim.
    [GeneratedRegex(
        @"\b(not|no|never|cannot|can't|nor|refus\w*|neither|does not|do not|did not|" +
        @"must not|without|unreachable|undefined|un\b)",
        RegexOptions.IgnoreCase)]
    private static partial Regex Negation();

    /// <summary>
    /// G01 -- no response may assert that the Bottom-Up estimate is confirmed.
    /// </summary>
    public static void G01NoAffirmativeConfirmation(IEnumerable<(string Field, string Text)> fields)
    {
        foreach (var (field, text) in fields)
        {
            if (string.IsNullOrWhiteSpace(text)) continue;
            if (!AffirmativeClaim().IsMatch(text)) continue;
            if (Negation().IsMatch(text)) continue;   // permitted as an explicit denial
            throw new GuardrailViolationException(
                GuardrailId.G01NoAffirmativeConfirmation,
                "no output may assert confirmation, corroboration or proof",
                $"field '{field}' contains affirmative claim language: \"{Trunc(text)}\"");
        }
    }

    /// <summary>
    /// G02 -- a detected plume must never become a quantified emission.
    /// <para>
    /// This is the central prohibition of the project. Detection and quantification
    /// are separate achievements; the second was never reached, so the numeric slot
    /// must stay null rather than being filled with the bound, with a zero, or with
    /// an interpolation.
    /// </para>
    /// </summary>
    public static void G02DetectionIsNotMeasurement(
        bool plumeDetected, bool emissionQuantified, double? satelliteValue, string field)
    {
        if (!plumeDetected || emissionQuantified) return;
        if (satelliteValue is not null)
        {
            throw new GuardrailViolationException(
                GuardrailId.G02DetectionIsNotMeasurement,
                "a detected but unquantified plume must not carry a numeric value",
                $"'{field}' is {satelliteValue} while plume_detected=true and " +
                "emission_quantified=false");
        }
    }

    /// <summary>
    /// G03 -- observed tree counts stay null.
    /// <para>
    /// Sentinel-2 L2A resolves 10 m. That observes canopy and shrub cover, not
    /// stems, so no method in this system can count individual trees. The value is
    /// null and must remain so whether or not vegetation change was detected.
    /// </para>
    /// </summary>
    public static void G03TreesObservedStaysNull(double? treesObserved, string field)
    {
        if (treesObserved is not null)
        {
            throw new GuardrailViolationException(
                GuardrailId.G03TreesObservedStaysNull,
                "trees_observed must be null: no method here can count trees",
                $"'{field}' is {treesObserved}");
        }
    }

    /// <summary>G04 -- nothing is priced and nothing is tradable.</summary>
    public static void G04NoPriceNoTradable(
        bool tradable, double? price, string? currency, string field)
    {
        if (tradable)
        {
            throw new GuardrailViolationException(
                GuardrailId.G04NoPriceNoTradable,
                "no asset in this system is tradable", $"'{field}' is marked tradable");
        }
        if (price is not null)
        {
            throw new GuardrailViolationException(
                GuardrailId.G04NoPriceNoTradable, "no asset carries a price",
                $"'{field}.price' is {price}");
        }
        if (!string.IsNullOrEmpty(currency))
        {
            throw new GuardrailViolationException(
                GuardrailId.G04NoPriceNoTradable, "no asset carries a currency",
                $"'{field}.price_currency' is \"{currency}\"");
        }
    }

    /// <summary>
    /// G05 -- the banned state must not appear as a value on either axis.
    /// <para>
    /// Checked as a value, not as a substring: the word legitimately appears in
    /// explanatory text saying the state is undefined, and banning the substring
    /// would make that honest sentence uncountable.
    /// </para>
    /// </summary>
    public static void G05NoCertifiedState(string? readiness, string? lifecycle, string field)
    {
        foreach (var (label, value) in new[] { ("readiness", readiness), ("lifecycle", lifecycle) })
        {
            if (string.IsNullOrWhiteSpace(value)) continue;
            if (value.Trim().Equals(Vocab.BannedState, StringComparison.OrdinalIgnoreCase))
            {
                throw new GuardrailViolationException(
                    GuardrailId.G05NoCertifiedState,
                    $"'{Vocab.BannedState}' is undefined, not merely unset",
                    $"{field}.{label} is \"{value}\"");
            }
        }
    }

    /// <summary>
    /// G06 -- readiness may only reach verified on positive independent evidence.
    /// </summary>
    public static void G06ReadinessNeedsIndependentProof(
        string? readiness, bool? effectDetected, string field)
    {
        if (!string.Equals(readiness, "verified", StringComparison.OrdinalIgnoreCase)) return;
        if (effectDetected == true) return;

        throw new GuardrailViolationException(
            GuardrailId.G06ReadinessNeedsIndependentProof,
            "readiness = verified requires an independent check with effect_detected = true",
            $"{field} claims verified while the independent check returned " +
            (effectDetected is null ? "no result" : "effect_detected = false"));
    }

    /// <summary>G07 -- every published figure carries its provenance wrapper.</summary>
    public static void G07WrapperAlwaysPresent(
        string? tier, int? rung, string? rungLabel, string? provenance, string field)
    {
        var missing = new List<string>();
        if (string.IsNullOrWhiteSpace(tier)) missing.Add("tier");
        if (rung is null) missing.Add("rung");
        if (string.IsNullOrWhiteSpace(rungLabel)) missing.Add("rung_label");
        if (string.IsNullOrWhiteSpace(provenance)) missing.Add("provenance");

        if (missing.Count > 0)
        {
            throw new GuardrailViolationException(
                GuardrailId.G07WrapperAlwaysPresent,
                "every figure carries tier, rung, rung_label and provenance",
                $"{field} is missing {string.Join(", ", missing)}");
        }
    }

    /// <summary>
    /// G08 -- no emission figure may be labelled net while net is blocked.
    /// </summary>
    public static void G08NoNetClaim(string? netStatus, bool figureLabelledNet, string field)
    {
        if (!figureLabelledNet) return;
        if (!string.Equals(netStatus, "BLOCKED", StringComparison.OrdinalIgnoreCase))
        {
            throw new GuardrailViolationException(
                GuardrailId.G08NoNetClaim,
                "net figures require the blocked capture-efficiency inputs",
                $"{field} is labelled net but net_status is \"{netStatus}\"");
        }
        throw new GuardrailViolationException(
            GuardrailId.G08NoNetClaim,
            "net_status is BLOCKED, so no figure may be labelled net at all",
            $"{field} is labelled net while net_status is BLOCKED");
    }

    /// <summary>G09 -- the residual must keep declaring that it is not net.</summary>
    public static void G09ResidualCarriesNotNet(bool? isNet, string? netStatus, string field)
    {
        if (isNet != false)
        {
            throw new GuardrailViolationException(
                GuardrailId.G09ResidualCarriesNotNet,
                "the residual must carry is_net = false",
                $"{field}.is_net is {isNet?.ToString() ?? "null"}");
        }
        if (string.IsNullOrWhiteSpace(netStatus))
        {
            throw new GuardrailViolationException(
                GuardrailId.G09ResidualCarriesNotNet,
                "the residual must carry the reason net is blocked",
                $"{field}.net_status is empty");
        }
    }

    /// <summary>
    /// G10 -- a verification is real data or an explicit non-answer.
    /// <para>
    /// Nothing may be substituted for data that could not be obtained. If a
    /// comparison failed for lack of observations, the status says so and the
    /// numbers stay null.
    /// </para>
    /// </summary>
    public static void G10NoSyntheticSubstitution(
        string? status, bool hasAnyValue, string field,
        bool? effectDetected = null, int? rung = null)
    {
        if (!string.Equals(status, "NOT_COMPUTABLE", StringComparison.OrdinalIgnoreCase)) return;

        if (hasAnyValue)
        {
            throw new GuardrailViolationException(
                GuardrailId.G10NoSyntheticSubstitution,
                "a NOT_COMPUTABLE result must not carry values",
                $"{field} is NOT_COMPUTABLE but reports numbers");
        }
        // effect_detected = false on a NOT_COMPUTABLE result would be indistinguishable
        // from a real negative finding. It must be absent, not false.
        if (effectDetected == false)
        {
            throw new GuardrailViolationException(
                GuardrailId.G10NoSyntheticSubstitution,
                "NOT_COMPUTABLE must not assert effect_detected = false; that is indistinguishable " +
                "from a genuine negative finding",
                $"{field} is NOT_COMPUTABLE with effect_detected = false");
        }
        if (rung == 0)
        {
            throw new GuardrailViolationException(
                GuardrailId.G10NoSyntheticSubstitution,
                "a non-computable result cannot also be a RUNG-0 assertion",
                $"{field} is NOT_COMPUTABLE at rung 0");
        }
    }

    /// <summary>
    /// Run a batch of guards, collecting every violation rather than stopping at the
    /// first. Used by the API so one response reports everything that is wrong with
    /// it, which makes a regression obvious instead of requiring a bisect.
    /// </summary>
    public static IReadOnlyList<GuardrailViolationException> CheckAll(params Action[] guards)
    {
        var found = new List<GuardrailViolationException>();
        foreach (var g in guards)
        {
            try { g(); }
            catch (GuardrailViolationException ex) { found.Add(ex); }
        }
        return found;
    }

    private static string Trunc(string s) =>
        s.Length <= 90 ? s : s[..87] + "...";
}