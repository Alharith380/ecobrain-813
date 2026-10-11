/**
 * Typed API client.
 *
 * Two rules this file exists to enforce:
 *
 * 1. A null from the API is rendered as an explicit "unknown". It is never
 *    coerced to 0, to an empty string, or to an em dash that could be read as a
 *    measured value. `formatNumber` returns a marker for null and callers cannot
 *    accidentally skip it.
 *
 * 2. No scientific value is computed here. The client formats and arranges; every
 *    number it displays was decided by the Python pipeline and carried across
 *    unchanged. There is no arithmetic in this file beyond thousands separators.
 */

const BASE = '/api'

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { headers: { Accept: 'application/json' } })
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = (await res.json()) as { error?: string; guardrail?: string; rule?: string }
      if (body.guardrail) detail = `${body.guardrail}: ${body.rule ?? ''} -- ${body.error ?? ''}`
      else if (body.error) detail = `${body.error}`
    } catch {
      /* response had no JSON body; the status line is all we have */
    }
    throw new ApiError(path, res.status, detail)
  }
  return (await res.json()) as T
}

export class ApiError extends Error {
  constructor(
    readonly path: string,
    readonly status: number,
    message: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

// ===========================================================================
// Formatting. The only transformations permitted on a scientific value.
// ===========================================================================

/** Rendered in place of any value the system does not have. */
export const UNKNOWN = '— not available —'

/**
 * Format a number, or return the explicit unknown marker when it is null.
 * A null here always means the pipeline declined to produce a value, so it must
 * never be allowed to look like a zero.
 */
export function num(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined) return UNKNOWN
  return v.toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

/** Format a fraction as a percentage, or the unknown marker. */
export function pct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined) return UNKNOWN
  return `${(v * 100).toFixed(digits)}%`
}

/**
 * Format a p-value in scientific notation, which is the only readable form when
 * the exponent runs to minus fifty-seven. Small p-values are not evidence of a
 * large effect; the effect-size figures are shown alongside for that reason.
 */
export function pval(v: number | null | undefined): string {
  if (v === null || v === undefined) return UNKNOWN
  if (v === 0) return '0'
  if (v >= 1e-4) return v.toFixed(6)
  return v.toExponential(2)
}

/** Format an NDVI difference, which is small and needs more decimals than a count. */
export function ndvi(v: number | null | undefined, digits = 6): string {
  if (v === null || v === undefined) return UNKNOWN
  return v.toFixed(digits)
}

/** Render a possibly-null string, using the unknown marker when absent. */
export function text(v: string | null | undefined): string {
  if (v === null || v === undefined || v === '') return UNKNOWN
  return v
}

// ===========================================================================
// Endpoints
// ===========================================================================

export const api = {
  health: () => get<{ status: string; repoRoot: string; contracts: number; note: string }>('/health'),
  chain: () => get<ChainView>('/chain'),
  marketplace: () => get<MarketplaceView>('/marketplace'),
  ngo: () => get<NgoView>('/ngo'),
  provenance: () => get<ProvenanceView>('/provenance'),
  acceptance: () => get<AcceptanceResults>('/acceptance'),
  assets: () => get<AssetRegistry>('/assets'),
  map: () => get<MapView>('/map'),
}

// ===========================================================================
// Response shapes. These mirror the C# records in EcoBrain.Application.
// ===========================================================================

export interface EvidenceBlock {
  tier: string
  rung: number
  rung_label: string
  value: number | null
  confidence: number | null
  provenance: string
  caveats: string[]
}

export interface Refusal {
  refused: string
  because: string
  evidence: string
}

export interface NotComputableBlock {
  computable: boolean
  reason: string | null
}

export interface ConfidenceTerms {
  Agreement: number
  AgreementBasis: string
  Completeness: number
  CompletenessBasis: string
  Independence: number
  IndependenceBasis: string
  BindingCap: number
  BindingCapReasons: string[]
  CapIsBinding: boolean
}

export interface ConfidenceBlock {
  C_agreement: number
  C_agreement_basis: string
  C_completeness: number
  C_completeness_basis: string
  C_independence: number
  C_independence_basis: string
  confidence_raw: number
  confidence_raw_if_agreement_assumed_perfect: number
  binding_cap: number
  binding_cap_reasons: string[]
  confidence_final: number
  cap_is_binding: boolean
  robust_to_agreement_floor: boolean
  caps_applied: { reason: string; cap: number }[]
}

export interface E4Constraint {
  type: string
  value_kg_per_h: number
  basis: string
  contains_E1_central: boolean
  contains_E1_high_tonnage_case: boolean
  note: string
}

export interface CtxvStatus {
  target: string
  cmr_discovery: string
  download: string
  metrics_computed: boolean
  note: string
}

export interface ResidualVariant {
  residual_tco2e_yr: number
  definition: string
  is_basis: boolean
  is_net: boolean
  evidence: EvidenceBlock | null
}

export interface ResidualBlock {
  basis_variant: string
  basis_variant_reason: string
  impact_tco2e_yr: number
  impact_basis: string
  impact_is_gross: boolean
  reduction_applicable_tco2e_yr: number
  reduction_full_scenario_tco2e_yr: number
  variants: Record<string, ResidualVariant>
  net_status: string
  net_blocked_on: string[]
  net_blocked_reason: string
  residual_is_partial_by_construction: boolean
  confidence: number | null
  confidence_is_low: boolean
  rung: number
  rung_label: string
}

export interface ReductionAction {
  action_id: string
  category: string
  label: string
  mechanism: string
  status: string
  precondition: string
  precondition_satisfied: boolean
  blocked_reason: string | null
  unblocked_by: string | null
  reduction_tco2e_yr: number
  counts_toward_residual: boolean
  assumption_id: string | null
  evidence: EvidenceBlock | null
}

export interface GeoLocation {
  bbox_wgs84: number[]
  area_m2: number | null
  land_state: string | null
  role: string | null
}

export interface Species {
  name: string
  scientific: string
  type: string
  narrative_appropriate: boolean
}

export interface RequiredTreesInputs {
  residual_tco2e_yr: number
  sequestration_tco2e_per_tree_yr: number
  assumed_service_years: number
  survival_rate_at_reporting: number
  denominator_tco2e_per_tree: number
}

export interface RequiredTrees {
  formula: string
  is_carbon_accounting: boolean
  is_adjustable_scenario_output: boolean
  inputs: RequiredTreesInputs | null
  trees_to_deliver_removal: number
  trees_to_plant: number
  mortality_allowance_trees: number
  sensitivity: { low: number; central: number; high: number } | null
  sensitivity_note: string
  canopy_area_m2_at_maturity: number
  land_required_m2_at_full_survival: number
  provenance: Record<string, string>
  caveat: string
}

export interface Scenario {
  scenario_id: string
  assumption_id: string
  status: string
  rung: number
  statement: string
  species: Species[]
  adjustable: boolean
  edit_to_change: string
}

export interface ObligationGap {
  gap_trees: number
  overplanted_trees: number
  definition: string
  assumption_id: string
  status: string
  rung: number
  caveat: string
}

export interface TreeRegistryRow {
  registry_id: string
  project_id: string
  company_id: string | null
  site_id: string | null
  location: GeoLocation | null
  scenario_id: string
  assumption_id: string
  trees_required: number
  trees_registered_planted: number
  trees_registered_planted_evidence: EvidenceBlock | null
  trees_observed: number | null
  trees_observed_reason: string
  verification_status: string
  verification_detail: string
  obligation_gap: ObligationGap | null
  status: string
  rung: number
  rung_label: string
  confidence: number | null
  provenance: Record<string, string>
}

export interface RegistryTotals {
  trees_required: number
  trees_registered_planted: number
  trees_observed: number | null
  gap_trees: number
}

export interface RestorationProject {
  project_id: string
  site_id: string
  site_name: string
  company_id: string | null
  ngo_id: string | null
  location: GeoLocation | null
  control_location: GeoLocation | null
  scenario_id: string
  assumption_id: string
  trees_required: number
  allocation_rule: string
  species: Species[]
  planting_date: string | null
  status: string
  status_reason: string
  verification: ProjectVerification | null
  rung: number
  rung_label: string
}

export interface ProjectVerification {
  verification_id: string
  status: string
  claim: string
  effect_detected: boolean
  data_source: string
  resolution_m: number | null
}

export interface S2Screening {
  max_cloud_pct: number
  min_clear_fraction: number
  min_scenes: number
  max_scenes: number
  scenes_opened_per_composite: number | null
  /** A pair. Reading this as two scalars yields zeros -- see the C# DTO note. */
  ndvi_clip: number[] | null
  effect_min_ndvi: number
  alpha: number
  tile_policy: string
  thresholds_pre_registered: boolean
  thresholds_unchanged_since_run1: boolean
  why_unchanged: string
}

export interface NdviBlock {
  VerificationId: string | null
  Question: string | null
  DataSource: string | null
  Before: number | null
  After: number | null
  ControlBefore: number | null
  ControlAfter: number | null
  ControlName: string | null
  DeltaTreatment: number | null
  DeltaControl: number | null
  DeltaDid: number | null
  CohenD: number | null
  PValue: number | null
  NPxTreatment: number | null
  NPxControl: number | null
  EffectDetected: boolean | null
  Claim: string | null
  /** Null when the artifact omitted the floor. Never defaulted to a plausible value. */
  EffectMinNdvi: number | null
  Alpha: number | null
  Status: string | null
  Caveat: string | null
  EffectSizeInterpretation: string | null
  NotClaimed: string[]
  ThresholdsKnown: boolean
  SignificanceWithoutMagnitude: boolean
  MeetsPreRegisteredRule: boolean
}

export interface AssetRecord {
  asset_id: string
  project_id: string
  site_id: string | null
  owner_id: string | null
  ngo_id: string | null
  location: GeoLocation | null
  readiness: string
  readiness_reason: string
  state: string
  state_reason: string
  status: string
  trees_target: number
  trees_claimed: number
  trees_observed: number | null
  trees_observed_reason: string
  verification_status: string
  verification_detail: string
  surplus_trees: number
  surplus_meaning: string
  tradable: boolean
  tradable_reason: string
  price: number | null
  price_currency: string | null
  monetary_fields: string
  no_certification: boolean
  tier: string
  rung: number
  rung_label: string
  confidence: number | null
  confidence_reason: string
  assumption_id: string
  provenance: Record<string, string>
}

export interface IndependentCheck {
  Status: string | null
  Claim: string | null
  EffectDetected: boolean | null
  DeltaNdviDid: number | null
  PValue: number | null
  CohenD: number | null
  DataSource: string | null
}

export interface MarketplaceListing {
  ListingId: string
  CompanyId: string
  CompanyDisplay: string
  EmissionsTco2eYr: number
  EmissionsIsGross: boolean
  EmissionsIsNet: boolean
  EmissionsBasis: string
  ReductionTco2eYr: number
  ReductionBasis: string
  ResidualTco2eYr: number
  ResidualBasisVariant: string
  NetStatus: string
  TreesRequired: number
  TreesRegistered: number
  TreesVerified: number | null
  TreesVerifiedReason: string
  GapTrees: number
  GapMeaning: string
  Readiness: string
  LifecycleState: string
  Status: string
  Tradable: boolean
  Price: number | null
  PriceCurrency: string | null
  PriceDisplay: string
  ActionsAvailable: string[]
  ActionsWithheldReason: string
  AssetId: string
  ProjectId: string
  VerificationStatus: string
  VerificationDetail: string
  IndependentCheck: IndependentCheck | null
  AssumptionId: string
  Tier: string
  Rung: number
  RungLabel: string
  Confidence: number | null
  ConfidenceReason: string
  Provenance: Record<string, string> | null
}

export interface MarketplaceView {
  IsAFinancialMarket: boolean
  WhatThisIs: string
  WhatThisIsNot: string[]
  ReadinessRule: string
  SurplusRule: string
  VerifiedAssetCount: number
  TradableAssetCount: number
  AssetsWithAPrice: number
  Reconciliation: string
  Confidence: number | null
  Listings: MarketplaceListing[]
}

export interface NgoProject {
  ProjectId: string
  NgoId: string
  CompanyId: string | null
  Title: string
  Location: GeoLocation | null
  RestorationType: string
  Species: string[]
  TargetTrees: number | null
  TargetTreesReason: string | null
  RegisteredTrees: number | null
  ObservedTrees: number | null
  ObservedTreesReason: string | null
  VerificationStatus: string
  VerificationDetail: string
  FundingStatus: string
  FundingAmount: number | null
  FundingCurrency: string | null
  FundingNote: string
  AssumptionId: string | null
  Tier: string
  Rung: number
  RungLabel: string
  Confidence: number | null
  Provenance: Record<string, string> | null
}

export interface NgoView {
  ExternalApiCalls: number
  ExternalApiPolicy: string
  Organisations: { NgoId: string; Name: string; Focus: string; Regions: string[]; IsRealOrganisation: boolean; Statement: string }[]
  Projects: NgoProject[]
  WhatThisIsNot: string[]
}

export interface ArtifactContract {
  producer: string
  stage: string
  role: string
  media_type: string
  top_level_keys: string[]
  key_types: Record<string, string>
  columns: string[]
  nullable_keys: string[]
  bytes: number
  sha256: string
}

export interface NullSlotFinding {
  Path: string
  Message: string
}

export interface ProvenanceRow {
  Path: string
  Contract: ArtifactContract
  LiveSha256: string
  Bytes: number
  Status: string
  MatchesDeclaredFingerprint: boolean
  Note: string
  ContractProblems: number
  NullSlotViolations: number
  NullSlotFindings: NullSlotFinding[] | null
}

export interface ProvenanceView {
  RepoRoot: string
  ContractVersion: string
  ContractPath: string
  ConsumerMayRecompute: boolean
  Policy: string[]
  Rows: ProvenanceRow[]
  TotalArtifacts: number
  Verified: number
  Drifted: number
  NullSlotsPopulated: number
  Missing: number
}

export interface AcceptanceResults {
  suite: string
  n: number
  n_pass: number
  n_fail: number
  results: { id: string; title: string; verdict: string; detail: string | null }[]
  policy: string
}

export interface StickyStatus {
  Confidence: number | null
  ConfidenceLabel: string
  Reconciliation: string
  NetStatus: string
  IndependentSources: number
  EvidenceSlotsTotal: number
  BannedState: string
  TradingEnabled: boolean
  PriceProduced: boolean
}

export interface ChainView {
  Facility: {
    FacilityName: string
    IsAnonymisedOperator: boolean
    BboxWgs84: number[]
    /**
     * Always null as a number. No stage emits a facility area as one, so there is
     * nothing to read. S5 records the figure only as prose, quoted verbatim in
     * AreaKm2Reason rather than parsed into a value here.
     */
    AreaKm2: number | null
    AreaKm2Reason: string
    /** [lat, lon] as S4 recorded them; null if it recorded none. */
    MetPointLat: number | null
    MetPointLon: number | null
  }
  Measure: {
    BottomUpKgPerH: number
    BottomUpSigmaKgPerH: number
    RelativeSigma: number
    GrossTco2eYr: number
    IsGross: boolean
    IsNet: boolean
    NetStatus: string
    NetBlockedOn: string[]
    NetBlockedReason: string
    Basis: string
    R4: number
    Confidence: number | null
    ConfidenceLabel: string
    ConfidenceTerms: ConfidenceTerms | null
  }
  VerifySatellite: {
    PlumeDetected: boolean
    PlumeDetectedEvidence: string
    Attribution: string
    EmissionQuantified: boolean
    FluxKgPerH: number | null
    UpperBound95KgPerH: number | null
    ConstraintType: string
    ConstraintBasis: string
    ConstraintNote: string
    AttributionStatus: string
    FacilityNdvi: NdviBlock | null
  }
  Reconcile: {
    Reconciliation: string
    Reason: string
    IndependentSources: number
    EvidenceSlotsTotal: number
    Chi2Degenerate: boolean
    CovarianceRank: number
    DecisionOutcome: string
    DecisionReason: string
    HumanReview: boolean
    AutoExecutionPermitted: boolean
    ExperimentC: NotComputableBlock | null
    RankingStability: NotComputableBlock | null
    Ctxv: CtxvStatus | null
    Refusals: Refusal[]
  }
  Reduce: {
    Actions: ReductionAction[]
    CatalogueSize: number
    Applicable: number
    Blocked: number
    Residual: ResidualBlock
    BasisResidualTco2eYr: number
    BasisDefinition: string
    Refusals: Refusal[]
  }
  Restore: {
    Company: { company_id: string; display_name: string; is_anonymised: boolean; why_anonymised: string } | null
    Scenario: Scenario | null
    RequiredTrees: RequiredTrees | null
    ResidualIn: {
      basis_variant: string
      residual_tco2e_yr: number
      is_net: boolean
      net_status: string
      net_blocked_on: string[]
      note: string
    } | null
    Sites: { site_id: string; name: string; bbox_wgs84: number[]; area_m2: number | null; land_state: string | null }[]
    Projects: RestorationProject[]
    RegistryRows: TreeRegistryRow[]
    Totals: RegistryTotals | null
    RegistryHardRule: string
    Rung: number
    RungLabel: string
    ConfidenceReason: string
  }
  VerifyRestoration: {
    VerProject: NdviBlock | null
    VerFacility: NdviBlock | null
    Screening: S2Screening | null
    TreesObserved: number | null
    TreesObservedReason: string
  }
  AssetMarketplace: {
    Assets: AssetRecord[]
    TwoAxes: {
      readiness: string[]
      lifecycle: string[]
      orthogonality_note: string
      banned_state: string
      banned_state_reason: string
    } | null
    ReadinessGate: {
      rule: string
      self_report_can_advance_readiness: boolean
      verification_result_seen: { status: string | null; effect_detected: boolean | null; claim: string | null; reason: string | null }
    } | null
    NAssets: number
    LifecycleTransitionsDeclared: { from: string; to: string; precondition: string; executed: boolean }[]
    VerifiedAssetCount: number
    TradableAssetCount: number
    AssetsWithAPrice: number
    Refusals: Refusal[]
  }
  StickyStatus: StickyStatus
}

export interface TwoAxes {
  readiness: string[]
  lifecycle: string[]
  orthogonality_note: string
  banned_state: string
  banned_state_reason: string
}

export interface AssetRegistry {
  module: string
  spec_stage: string
  plan_stage: string
  two_axes: TwoAxes | null
  readiness_gate: ChainView['AssetMarketplace']['ReadinessGate']
  assets: AssetRecord[]
  n_assets: number
  lifecycle_events: Record<string, unknown>[]
  refusals: Refusal[]
  lifecycle_transitions_declared: { from: string; to: string; precondition: string; executed: boolean }[]
}

// ===========================================================================
// Map. Data discovery, not calculation.
//
// `IsACalculationSurface` is false and there is no parameter anywhere in this shape
// that could name a site: the map shows the five footprints the pipeline recorded.
// The refusal for anything else arrives in the payload rather than being written
// here, so its wording and its reason are reviewed server-side.
// ===========================================================================

export interface MapFact {
  Label: string
  Value: string
  Basis: string
}

export interface MapEntity {
  EntityId: string
  Kind: 'measured_facility' | 'restoration_site' | 'environmental_asset'
  Label: string
  /** [west, south, east, north] in WGS84 degrees, copied from the artifact. */
  BboxWgs84: number[]
  ControlBboxWgs84: number[] | null
  AreaM2: number | null
  LandState: string | null
  /** A declared demonstration parcel, not a real project site. */
  IsIllustrative: boolean
  Route: string
  Facts: MapFact[]
  NotClaims: string[]
  Tier: string
  Rung: number
  RungLabel: string
  Confidence: number | null
  Provenance: string
  SourceArtifacts: string[]
}

export interface MapImagery {
  Provider: string
  TileUrlTemplate: string
  Attribution: string
  RequiresNetwork: boolean
  Policy: string
  FailureNotice: string
}

export interface MapWithheld {
  EntityId: string
  Label: string
  /** Why it was not plotted, naming the artifact key that holds no footprint. */
  Reason: string
}

export interface MapView {
  IsACalculationSurface: boolean
  WhatThisIs: string
  WhatThisIsNot: string[]
  EntityCount: number
  Entities: MapEntity[]
  /**
   * Regions this system holds a record for but did not plot, because the artifact
   * records no footprint for them. Rendered rather than hidden: a pin that is absent
   * for want of data and a pin that was never considered look identical otherwise.
   */
  Withheld: MapWithheld[]
  NoDataOutcome: string
  NoDataStatus: string
  NoDataHeadline: string
  NoDataHeadlineEn: string
  NoDataReason: string
  NoDataWhatWouldBeNeeded: string[]
  NoEstimateStatement: string
  NoEstimateStatementEn: string
  Imagery: MapImagery
}