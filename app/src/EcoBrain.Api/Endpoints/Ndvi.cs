using EcoBrain.Application;
using EcoBrain.Domain;

namespace EcoBrain.Api;

/// <summary>
/// Lets the individual section endpoints reuse the same NDVI view model the S9
/// single screen uses, so a deep link and the full screen cannot disagree about
/// what a verification found.
/// </summary>
internal static class Ndvi
{
    public static NdviBlock? From(Domain.S2Verification? v) => NdviBlock.From(v);
}