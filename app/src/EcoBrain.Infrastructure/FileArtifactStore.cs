using System.Security.Cryptography;
using System.Text.Json;
using EcoBrain.Domain;
using Microsoft.Extensions.Logging;

namespace EcoBrain.Infrastructure;

/// <summary>
/// Reads the artifacts produced by the Python scientific pipeline, checking each
/// one against its declared contract before handing it over.
/// <para>
/// The consumer is not allowed to be casual about this boundary. The artifacts
/// are written by one toolchain and read by another with no shared type system,
/// so the only thing standing between a renamed JSON key and a plausible-looking
/// wrong number on screen is this check. Verification failures raise rather than
/// degrade: a partially-populated object is the dangerous case, because it renders
/// as confident emptiness.
/// </para>
/// <para>
/// No scientific value is computed here. This class moves bytes and checks shape.
/// </para>
/// </summary>
public sealed class FileArtifactStore : IArtifactStore
{
    private static readonly JsonSerializerOptions Options = new()
    {
        PropertyNameCaseInsensitive = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true,
        NumberHandling = System.Text.Json.Serialization.JsonNumberHandling.AllowNamedFloatingPointLiterals,
    };

    private readonly ILogger<FileArtifactStore> _log;
    // Cached as object rather than Lazy<T>: this class is not generic, so the method's
    // T is not in scope for a field declaration. The cast is safe because the stored
    // value was produced by the same deserialiser call being returned.
    private readonly Dictionary<string, Lazy<object>> _cache = new(StringComparer.OrdinalIgnoreCase);
    private readonly object _gate = new();
    private readonly ContractManifest _manifest;

    public FileArtifactStore(string repoRoot, ILogger<FileArtifactStore> log)
    {
        RepoRoot = Path.GetFullPath(repoRoot);
        _log = log;

        var manifestPath = Path.Combine(RepoRoot, "contracts", "artifact_contracts.json");
        if (!File.Exists(manifestPath))
        {
            throw new FileNotFoundException(
                $"contract manifest not found at {manifestPath}. Run " +
                "`python -W ignore scientific/make_contracts.py` to generate it. " +
                "Refusing to read artifacts without a declared contract.", manifestPath);
        }

        _manifest = JsonSerializer.Deserialize<ContractManifest>(
            File.ReadAllText(manifestPath), Options)
            ?? throw new InvalidOperationException($"contract manifest at {manifestPath} is empty");

        _log.LogInformation(
            "artifact store rooted at {RepoRoot}; {Count} artifacts under contract v{Version}",
            RepoRoot, _manifest.Artifacts.Count, _manifest.ContractVersion);
    }

    public string RepoRoot { get; }

    public T Read<T>(string relativePath) where T : class
    {
        var norm = relativePath.Replace('\\', '/');

        lock (_gate)
        {
            if (!_cache.TryGetValue(norm, out var lazy))
            {
                lazy = new Lazy<object>(
                    () => Load<T>(norm), LazyThreadSafetyMode.ExecutionAndPublication);
                _cache[norm] = lazy;
            }
            // Force evaluation here so the exception surfaces from Read, not later.
            return (T)lazy.Value;
        }
    }

    private T Load<T>(string norm) where T : class
    {
        var full = Path.Combine(RepoRoot, norm.Replace('/', Path.DirectorySeparatorChar));
        if (!File.Exists(full))
        {
            throw new FileNotFoundException(
                $"artifact missing: {norm}. The producing Python stage has not been run, " +
                $"or it wrote somewhere else. Expected at {full}", full);
        }

        var problems = Verify(norm);
        if (problems.Count > 0)
        {
            // Loud, attributed, and specific about which key broke.
            throw new ContractViolationException(norm, problems);
        }

        var json = File.ReadAllText(full);
        try
        {
            return JsonSerializer.Deserialize<T>(json, Options)
                   ?? throw new InvalidOperationException($"{norm} deserialised to null");
        }
        catch (JsonException ex)
        {
            throw new ContractViolationException(norm, new[]
            {
                $"deserialisation failed at line {ex.LineNumber}, byte {ex.BytePositionInLine}: {ex.Message}"
            });
        }
    }

    /// <summary>
    /// Compare the artifact against its declared shape. Returns the problems found;
    /// an empty list means it conforms.
    /// </summary>
    public IReadOnlyList<string> Verify(string relativePath)
    {
        var norm = relativePath.Replace('\\', '/');
        var problems = new List<string>();

        if (!_manifest.Artifacts.TryGetValue(norm, out var contract))
        {
            problems.Add(
                $"{norm} is not declared in the contract manifest. Add it via " +
                "scientific/make_contracts.py so its shape is checked rather than assumed.");
            return problems;
        }

        var full = Path.Combine(RepoRoot, norm.Replace('/', Path.DirectorySeparatorChar));
        if (!File.Exists(full))
        {
            problems.Add("file does not exist");
            return problems;
        }

        if (contract.MediaType != "application/json")
        {
            // CSV: the header is the contract. Cheap check, still worth doing.
            var header = File.ReadLines(full).FirstOrDefault() ?? "";
            var cols = header.Trim().TrimStart('﻿').Split(',').Select(c => c.Trim()).ToList();
            foreach (var missing in contract.Columns.Where(c => !cols.Contains(c)))
            {
                problems.Add($"csv column '{missing}' declared in the contract is absent from the header");
            }
            return problems;
        }

        using var doc = JsonDocument.Parse(File.ReadAllText(full));
        var root = doc.RootElement;

        foreach (var key in contract.TopLevelKeys)
        {
            if (!root.TryGetProperty(key, out _))
            {
                problems.Add($"required top-level key '{key}' is missing");
            }
        }

        // Type drift on declared leaves. Widening a value to null is reported,
        // because a null where a number was declared usually means the producer
        // stopped computing something -- exactly what must not pass unnoticed.
        foreach (var (path, declared) in contract.KeyTypes)
        {
            if (!TryResolve(root, path, out var el)) continue;

            var actual = Describe(el);
            if (actual == declared) continue;

            var benign = declared == "null" && actual != "null";
            if (!benign)
            {
                problems.Add($"'{path}' is {actual} but the contract declares {declared}");
            }
        }

        return problems;
    }

    /// <summary>
    /// Confirm that every leaf which was null when the contract was generated is
    /// still null.
    /// <para>
    /// A populated leaf here means a stage started manufacturing a value where the
    /// honest answer was "unknown" -- for example a satellite flux or a tree count.
    /// </para>
    /// <para>
    /// This reads <c>null_leaves</c>, not <c>nullable_keys</c>. The latter pins leaf
    /// <i>names</i> that were honest nulls at some earlier run (<c>p_value</c>,
    /// <c>ndvi_mean</c>) whether or not they hold a value now, so <c>p_value</c> is
    /// pinned for a COMPUTED verification and carries a real 8.31e-37. Reading the
    /// pins as if they were current nulls reported fourteen false drifts on the first
    /// run of this check -- and a check that cries wolf is a check that gets deleted.
    /// </para>
    /// </summary>
    public IReadOnlyList<string> VerifyStillNull(string relativePath)
    {
        var norm = relativePath.Replace('\\', '/');
        var problems = new List<string>();
        if (!_manifest.Artifacts.TryGetValue(norm, out var contract))
        {
            return new[] { $"{norm} has no contract entry, so its null slots cannot be checked" };
        }

        var full = Path.Combine(RepoRoot, norm.Replace('/', Path.DirectorySeparatorChar));
        if (!File.Exists(full)) return new[] { $"{norm} does not exist" };

        // CSV artifacts carry no JSON leaves, so there is nothing null-shaped to
        // check. Parsing one as JSON throws a JsonReaderException that looks like a
        // corrupt file rather than a type mismatch, which is exactly the kind of
        // misleading failure this class exists to avoid.
        if (_manifest.Artifacts[norm].MediaType != "application/json") return [];

        using var doc = JsonDocument.Parse(File.ReadAllText(full));
        foreach (var path in contract.NullLeaves)
        {
            if (!TryResolve(doc.RootElement, path, out var el)) continue;
            if (el.ValueKind != JsonValueKind.Null)
            {
                problems.Add(
                    $"'{path}' was recorded as null and is now {Describe(el)}. The contract " +
                    "must be regenerated deliberately, with the evidence that justifies it.");
            }
        }
        return problems;
    }

    private static bool TryResolve(JsonElement root, string path, out JsonElement el)
    {
        el = default;
        // The manifest writes array elements as "foo[]"; the first element stands in
        // for the array's shape.
        var cleaned = path.Replace("[]", "");
        var parts = cleaned.Split('.', StringSplitOptions.RemoveEmptyEntries);
        var cur = root;
        foreach (var part in parts)
        {
            if (cur.ValueKind != JsonValueKind.Object) return false;
            if (!cur.TryGetProperty(part, out cur)) return false;
        }
        el = cur;
        return true;
    }

    private static string Describe(JsonElement el) => el.ValueKind switch
    {
        JsonValueKind.Null => "null",
        JsonValueKind.True or JsonValueKind.False => "boolean",
        JsonValueKind.Number => "number",
        JsonValueKind.String => "string",
        JsonValueKind.Array => "array",
        JsonValueKind.Object => "object",
        _ => "undefined",
    };

    public ArtifactContract? Contract(string relativePath) =>
        _manifest.Artifacts.GetValueOrDefault(relativePath.Replace('\\', '/'));

    public IReadOnlyList<ArtifactContract> AllContracts() =>
        _manifest.Artifacts
            .Select(kv => (kv.Key, kv.Value))
            .OrderBy(x => x.Key, StringComparer.Ordinal)
            .Select(x => x.Item2)
            .ToList();

    /// <summary>Full relative path -> contract, for the provenance screen.</summary>
    public IReadOnlyList<KeyValuePair<string, ArtifactContract>> ContractMap() =>
        _manifest.Artifacts.OrderBy(kv => kv.Key, StringComparer.Ordinal).ToList();

    public string ContractVersion => _manifest.ContractVersion;

    /// <summary>Recompute the artifact fingerprint so drift in the payload is visible.</summary>
    public string Fingerprint(string relativePath)
    {
        var full = Path.Combine(RepoRoot, relativePath.Replace('/', Path.DirectorySeparatorChar));
        if (!File.Exists(full)) return "";
        using var sha = SHA256.Create();
        using var fs = File.OpenRead(full);
        return Convert.ToHexString(sha.ComputeHash(fs)).ToLowerInvariant();
    }
}