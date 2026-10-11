namespace EcoBrain.Domain;

/// <summary>
/// Thrown when a guardrail refuses to let a response leave the system.
/// <para>
/// A violation means the code was about to publish something the evidence does
/// not support: a satellite point estimate that was never quantified, a verified
/// asset with no positive independent check, a price on a non-tradable record.
/// The API would rather fail loudly than serve a plausible lie, so this surfaces
/// as an HTTP 500 carrying the guardrail id rather than being swallowed.
/// </para>
/// </summary>
public sealed class GuardrailViolationException : Exception
{
    public GuardrailViolationException(GuardrailId id, string rule, string detail)
        : base($"[{id}] {rule}: {detail}")
    {
        Guardrail = id;
        Rule = rule;
        Detail = detail;
    }

    public GuardrailId Guardrail { get; }
    public string Rule { get; }
    public string Detail { get; }
}

/// <summary>
/// Reads the artifact tree from disk and reports where it is.
/// Kept in Domain as a description of the dependency, with no implementation,
/// so Domain stays free of I/O and Infrastructure owns the actual file access.
/// </summary>
public interface IArtifactStore
{
    /// <summary>Absolute path to the repository root that holds <c>data/</c>.</summary>
    string RepoRoot { get; }

    /// <summary>
    /// Deserialise an artifact, verifying it against the declared contract first.
    /// Throws <see cref="ContractViolationException"/> rather than returning a
    /// partially-populated object.
    /// </summary>
    T Read<T>(string relativePath) where T : class;

    /// <summary>Read a contract-manifest entry without deserialising the payload.</summary>
    ArtifactContract? Contract(string relativePath);

    /// <summary>Every contracted artifact, for the provenance screen.</summary>
    IReadOnlyList<ArtifactContract> AllContracts();

    /// <summary>Relative path to contract, preserving the path for display.</summary>
    IReadOnlyList<KeyValuePair<string, ArtifactContract>> ContractMap();

    /// <summary>Version string of the contract manifest currently loaded.</summary>
    string ContractVersion { get; }

    /// <summary>
    /// Check an artifact against its declared shape. Returns the problems found;
    /// an empty list means it conforms.
    /// </summary>
    IReadOnlyList<string> Verify(string relativePath);

    /// <summary>
    /// Confirm that every leaf the contract recorded as null is still null.
    /// <para>
    /// This is the check that catches a stage quietly beginning to manufacture a
    /// value where the honest answer was "unknown" -- a satellite flux that was
    /// never quantified, a tree count no method can produce.
    /// </para>
    /// </summary>
    IReadOnlyList<string> VerifyStillNull(string relativePath);

    /// <summary>
    /// Recompute an artifact's SHA-256 so hand edits are distinguishable from a
    /// legitimate re-run of the producing stage.
    /// </summary>
    string Fingerprint(string relativePath);
}

/// <summary>Thrown when an artifact does not match its declared contract.</summary>
public sealed class ContractViolationException : Exception
{
    public ContractViolationException(string path, IReadOnlyList<string> problems)
        : base($"artifact contract violation in {path}: {string.Join("; ", problems)}")
    {
        Path = path;
        Problems = problems;
    }

    public string Path { get; }
    public IReadOnlyList<string> Problems { get; }
}