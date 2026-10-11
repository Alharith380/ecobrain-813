using EcoBrain.Application;
using EcoBrain.Domain;
using EcoBrain.Infrastructure;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace EcoBrain.Tests;

/// <summary>
/// Shared fixture: the real artifact store over the real repository.
/// <para>
/// These tests deliberately do not use synthetic artifacts. A guardrail proved
/// against invented data only proves it recognises the invented shape. Every
/// assertion below is made against the files the Python pipeline actually wrote,
/// so a regression in the real output is caught here rather than in a demo.
/// </para>
/// </summary>
public sealed class StoreFixture
{
    // The single IArtifactStore implementation: reads from disk, verifies each
    // artifact against contracts/artifact_contracts.json before returning it.
    public IArtifactStore Store { get; }

    /// <summary>The repository root the store reads, for tests that read authored source.</summary>
    public string RepoRoot { get; }

    public StoreFixture()
    {
        var root = ResolveRoot();
        RepoRoot = root;
        Store = new FileArtifactStore(root, NullLogger<FileArtifactStore>.Instance);
    }

    private static string ResolveRoot()
    {
        var configured = Environment.GetEnvironmentVariable("ECOBRAIN_ROOT");
        if (!string.IsNullOrWhiteSpace(configured) && Directory.Exists(configured))
        {
            return configured;
        }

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
            "could not locate the repository root; set ECOBRAIN_ROOT");
    }
}

[CollectionDefinition("artifacts")]
public sealed class ArtifactCollection : ICollectionFixture<StoreFixture>;

[Collection("artifacts")]
public abstract class ArtifactTestBase(StoreFixture fixture)
{
    protected IArtifactStore Store { get; } = fixture.Store;

    /// <summary>
    /// The composed JSON of a view, read through the real store.
    /// <para>
    /// Serialising the view-model objects and asserting over the text is what makes
    /// "this value is not published" a checkable claim rather than an intention. A null
    /// property can be omitted by a serializer; a field asserted on an object can be
    /// satisfied by a default the UI never reads. The bytes on the wire are the thing
    /// the reader sees, so the bytes are what gets tested.
    /// </para>
    /// </summary>
    protected static string Json<T>(T view) => System.Text.Json.JsonSerializer.Serialize(view);

    /// <summary>The repository root, for tests that must read authored source.</summary>
    protected string RepoRoot => fixture.RepoRoot;

    /// <summary>
    /// Every authored C# source under <c>app/src</c>, build output excluded.
    /// <para>
    /// Shared rather than duplicated so a source-scanning rule cannot be written twice
    /// with two different notions of what counts as a comment -- the usual result being
    /// that one copy quietly scans less than the other and reports fewer findings.
    /// </para>
    /// </summary>
    protected IReadOnlyList<(string Path, string Text)> CsSources()
    {
        var root = Path.Combine(RepoRoot, "app", "src");
        if (!Directory.Exists(root))
        {
            throw new InvalidOperationException($"expected C# sources at {root}");
        }

        var files = Directory
            .EnumerateFiles(root, "*.cs", SearchOption.AllDirectories)
            .Where(p => !p.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}", StringComparison.Ordinal))
            .Where(p => !p.Contains($"{Path.DirectorySeparatorChar}bin{Path.DirectorySeparatorChar}", StringComparison.Ordinal));

        return files
            .Select(p => (Path: Path.GetRelativePath(RepoRoot, p), Text: File.ReadAllText(p)))
            .ToList();
    }

    /// <summary>
    /// Whether a source line is prose rather than code.
    /// <para>
    /// This exists because some of the rules in this suite are about values rather than
    /// tokens, and a value named in a comment that documents its own removal is
    /// documentation. Without this exemption every explanatory comment would have to
    /// avoid the number it is explaining, which is the wrong trade: the reasoning is
    /// the part worth keeping.
    /// </para>
    /// </summary>
    protected static bool IsCommentLine(string line)
    {
        var t = line.TrimStart();
        return t.StartsWith("//", StringComparison.Ordinal)
            || t.StartsWith("*", StringComparison.Ordinal)
            || t.StartsWith("/*", StringComparison.Ordinal);
    }

    /// <summary>
    /// Whether a source path is in the test project rather than a shipped layer.
    /// <para>
    /// Rules about what may appear in a published figure do not apply to a test that
    /// needs an example value to assert on. The exclusion is by project rather than by
    /// loose heuristics so it cannot quietly widen later to cover production files.
    /// </para>
    /// </summary>
    protected static bool IsTestProject(string relativePath)
        => relativePath.Contains(
               $"EcoBrain.Guardrails.Tests{Path.DirectorySeparatorChar}",
               StringComparison.Ordinal)
           || relativePath.StartsWith("EcoBrain.Guardrails.Tests", StringComparison.Ordinal);
}
