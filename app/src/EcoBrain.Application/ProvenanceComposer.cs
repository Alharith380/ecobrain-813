using System.Security.Cryptography;
using EcoBrain.Domain;

namespace EcoBrain.Application;

/// <summary>
/// The provenance screen: for every figure the UI shows, which file it came from,
/// which script wrote that file, at which stage, and whether the file has changed
/// since the contract was declared.
/// <para>
/// The hash is recomputed live rather than trusted from the manifest, so a hand-
/// edited artifact shows up as drift. It is reported, not fatal, because re-running
/// a Python stage legitimately changes the bytes while leaving the science intact.
/// What must never happen is an edit that changes a number without anyone noticing,
/// and that is what this makes visible.
/// </para>
/// </summary>
public sealed class ProvenanceComposer(IArtifactStore store)
{
    public ProvenanceView Compose()
    {
        var rows = new List<ProvenanceRow>();

        foreach (var (path, contract) in store.ContractMap())
        {
            var full = Path.Combine(store.RepoRoot, path.Replace('/', Path.DirectorySeparatorChar));
            if (!File.Exists(full))
            {
                rows.Add(new ProvenanceRow(path, contract, "", 0, "MISSING", false,
                    "the producing stage has not been run"));
                continue;
            }

            var live = store.Fingerprint(path);
            var size = new FileInfo(full).Length;
            var unchanged = string.Equals(live, contract.Sha256, StringComparison.Ordinal);

            var problems = store.Verify(path);

            // A contract that recorded a leaf as null must still find it null. This is
            // the check that catches a stage quietly starting to manufacture a value
            // where the honest answer was "unknown".
            var nullViolations = store.VerifyStillNull(path);

            var status = problems.Count > 0 ? "CONTRACT_DRIFT"
                : nullViolations.Count > 0 ? "NULL_SLOT_POPULATED"
                : unchanged ? "VERIFIED" : "CHANGED_SINCE_DECLARED";

            var note = problems.Count > 0
                ? string.Join("; ", problems)
                : nullViolations.Count > 0
                    ? string.Join("; ", nullViolations)
                    : unchanged
                        ? "matches the declared fingerprint"
                        : "re-run of the producing stage changed the bytes; contract still validates";

            rows.Add(new ProvenanceRow(path, contract, live, size, status, unchanged, note,
                problems.Count, nullViolations.Count,
                nullViolations.Count > 0
                    ? nullViolations.Select(v => new NullSlotFinding(
                        Path: v.Split('\'')[1],
                        Message: v)).ToList()
                    : []));
        }

        return new ProvenanceView(
            RepoRoot: store.RepoRoot,
            ContractVersion: store.ContractVersion,
            ContractPath: "contracts/artifact_contracts.json",
            ConsumerMayRecompute: false,
            Policy: new[]
            {
                "C# composes and displays. It never re-derives a scientific value.",
                "A missing required key or a type change refuses to serve rather than " +
                "returning a partially-populated object.",
                "A hash change is reported as provenance, not treated as an error: " +
                "re-running a stage legitimately rewrites the file.",
                "A leaf recorded as null that is now populated is reported as a finding, " +
                "because that means a stage began manufacturing a value.",
            },
            Rows: rows,
            TotalArtifacts: rows.Count,
            Verified: rows.Count(r => r.Status == "VERIFIED"),
            Drifted: rows.Count(r => r.Status == "CONTRACT_DRIFT"),
            NullSlotsPopulated: rows.Count(r => r.Status == "NULL_SLOT_POPULATED"),
            Missing: rows.Count(r => r.Status == "MISSING"));
    }
}

public sealed record ProvenanceRow(
    string Path,
    ArtifactContract Contract,
    string LiveSha256,
    long Bytes,
    string Status,
    bool MatchesDeclaredFingerprint,
    string Note,
    int ContractProblems = 0,
    int NullSlotViolations = 0,
    IReadOnlyList<NullSlotFinding>? NullSlotFindings = null);

/// <summary>
/// A leaf the contract recorded as null which is no longer null. Reported rather
/// than corrected: deciding whether new evidence justifies populating it is a
/// scientific judgement, not a mechanical one.
/// </summary>
public sealed record NullSlotFinding(string Path, string Message);

public sealed record ProvenanceView(
    string RepoRoot,
    string ContractVersion,
    string ContractPath,
    bool ConsumerMayRecompute,
    IReadOnlyList<string> Policy,
    IReadOnlyList<ProvenanceRow> Rows,
    int TotalArtifacts,
    int Verified,
    int Drifted,
    int NullSlotsPopulated,
    int Missing);