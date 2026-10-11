# EcoBrain 813 — Investor Deck Brief
### Complete source material for building a presentation
**Verified:** 7 October 2026 · 14/14 artifact hashes MATCH · 54/54 C# tests · 12/12 acceptance tests · Build 0 warnings / 0 errors

---

## 0. READ THIS FIRST — hard constraints on the deck

You are writing an **investor presentation**, but you are describing a system whose entire value proposition is that it refuses to say things it cannot prove. If the deck overclaims, the deck *is* the defect.

**The deck MUST NOT say, imply, or visually suggest:**

| Forbidden | Why |
|---|---|
| "certified" / "certification achieved" / "verified carbon credits" | `certified` is a **deliberately unreachable state** in the system. AT-06 tests this. |
| "tradable" / "tokenized" / "we sell carbon credits" / any price | `tradable = false`, `price = null` **on every asset, always.** AT-05. |
| "blockchain" / "NFT" / "token" | Explicitly out of scope by product decision. |
| "we measured X tonnes of methane" | The satellite flux CI **[0, 6,910] kg/h spans zero.** The emission is **unresolved**, not measured. |
| "we detected methane, therefore Y tonnes" | `plume_detected = true` ≠ `emission_quantified = true`. AT-09. |
| "the trees were observed / counted" | `trees_observed = null`, permanently. Sentinel-2 at 10 m cannot resolve stems. AT-04. |
| "Sentinel-2 proved stored carbon" | Sentinel-2 found **NO_DETECTABLE_CHANGE**. It proves nothing was stored. |
| "net emissions are X" | `net_status = BLOCKED` on M1–M4. Only gross figures exist. |
| "we offset" / "climate positive" / "carbon neutral" | No path in the system produces a net or offset figure. |
| Any market-size, TAM, regulatory, or customer number **you invent** | If you need an external figure, insert `[SOURCE NEEDED]` and source it yourself. Do not fabricate. |

**The deck SHOULD lean into this:** the refusal *is* the product. A tool that reports "certified" when the evidence says "unknown" creates legal and regulatory liability for its buyer. This one cannot.

---

## 1. Elevator pitch (30 seconds)

> **EcoBrain builds the evidence layer for carbon and methane claims — software that can only publish what it can defend, including the answer "insufficient evidence."**
>
> It is a frozen scientific pipeline wrapped in a read-only API. Every number on screen carries its tier, its rung, its confidence, and the artifact it came from. If the evidence does not support a claim, the system refuses rather than estimating — and that refusal is a tested, hash-verified, auditable output.

**One-line variant:** *The verification layer for carbon claims that can't be faked — because it refuses when it can't prove.*

---

## 2. The problem

### 2.1 What's broken
Carbon and methane claims are sold on numbers that **cannot be independently re-derived.** A buyer, an auditor, or a regulator who asks *"show me how you got that"* typically gets a spreadsheet, a narrative, or a certificate — not a reproducible computation with provenance.

Three failure modes, all present in real projects:

1. **Precision without basis** — a figure is published to two decimal places with no source, or a display layer quietly re-types a number that no artifact contains.
2. **Detection laundered into quantity** — a satellite sees a plume; downstream that becomes "X tonnes." Detection is not quantification.
3. **Claim laundered into measurement** — a party reports planted trees; downstream that becomes "carbon removed." A self-report at RUNG-1 is not an observation.

> **[SOURCE NEEDED — insert 1–2 externally sourced statistics here: e.g. carbon-market integrity reports, ICVCM/VCMI guidance, EU CSRD/Article 6 status. Source them; do not invent them.]**

### 2.2 Why the current tools can't fix it
Existing dashboards are **display layers over assumptions.** They show a number confidently and hide the assumptions beneath it. The result looks credible precisely because nothing on screen admits uncertainty — which is exactly what makes it dangerous in diligence.

### 2.3 The insight
**The differentiator is not a better estimate. It's a system that structurally cannot produce an estimate it can't defend.**

---

## 3. The solution

### 3.1 What EcoBrain 813 is
A **governed evidence pipeline** in three layers:

```
┌────────────────────────────────────────────────────────────┐
│  React client          │  3,046 lines   │  displays only   │
├────────────────────────────────────────────────────────────┤
│  .NET 8 REST API       │  5,102 lines   │  composes only   │  ← read-only
├────────────────────────────────────────────────────────────┤
│  Immutable artifacts   │  14 contracted │  14/14 hashes    │  ← the source
├────────────────────────────────────────────────────────────┤
│  Python S0–S7          │  5,700 lines   │  the ONLY place  │  ← the science
│  (frozen)              │  18 modules    │  anything is computed
└────────────────────────────────────────────────────────────┘
```

**The architectural rule that makes it defensible:** there is **no scientific equation anywhere in the API or the UI.** A number is computed once, in Python, written to an immutable artifact, hashed into a contract manifest, and copied to the screen. If a stage doesn't produce a value, the screen shows `not available` — it never invents one.

### 3.2 The four properties an investor should care about

| Property | What it means | How it's enforced |
|---|---|---|
| **Reproducible** | Same inputs → same outputs, byte-for-byte | SHA-256 on 14 artifacts; drift is detected and reported |
| **Traceable** | Every figure resolves to the artifact and stage that produced it | AT-07 asset → project → assumption → residual |
| **Refusing** | Unsupported claims are blocked, not estimated | 6 guardrails, 12 acceptance tests, 54 unit tests |
| **Honest about null** | A missing value is never rendered as zero | `null` never coerced; `null_leaves` enforced at read time |

### 3.3 Why it's hard to replicate
Not the code — the **governance artifacts:**
1. A **frozen spec** (`POC_SPEC.md`) that pins every threshold, assumption and refusal rule before the data is seen.
2. **Pre-registered thresholds** — cloud cover, clear fraction, scene counts, NDVI clipping, effect size, alpha. Changing one after seeing the result would be visible in the spec diff.
3. A **contract manifest** — 14 artifacts with declared keys, types, null-locks and hashes. Add a value that isn't declared and the API refuses to serve it.
4. **A test suite that fails when science leaks into the UI** — including a source-code scanner that rejects unexplained numeric literals. Re-injecting a hard-coded value breaks 3 tests on sight.

*Anyone can ship a dashboard. This is the part that survives an audit.*

---

## 4. The proof — what is live today

### 4.1 The case: Al Qusais Landfill, UAE
An anonymised facility operator (`COMP-A`). A real CDM PDD-derived bottom-up inventory. Real Sentinel-2 and EMIT granules on disk.

### 4.2 The findings, exactly as the system reports them

#### Emission — **UNRESOLVED**
| | |
|---|---|
| Top-down satellite flux | `2,917.6 ± 2,037.1 kg/h` |
| 95% confidence interval | **`[0, 6,910] kg/h` — spans zero** |
| Bottom-up inventory | `1,295.27 ± 571.68 kg/h` |
| Independent sources | **1 of 5** |
| Confidence | **23.21% — LOW** |

The system says: *one source of five; fewer than two independent values, so no agreement test exists to pass or fail; the satellite flux interval spans zero and cannot discriminate between the central case and the high-tonnage case. **This is an absence of discriminating power, not agreement and not conflict.***

#### Mitigation — **BLOCKED**
| | |
|---|---|
| Decision | **`insufficient_evidence`** |
| Residual | **`302,238 tCO₂e/yr`** (gross `306,358`) |
| Net status | **`BLOCKED`** on M1–M4 |
| Refusals logged | **6** |
| Human review | Required — `auto_execution_permitted: false` |

#### Restoration — sized, labelled, and explicitly **not observed**
| | |
|---|---|
| Trees to deliver | **34,346** |
| Trees to plant (incl. 70% survival) | **49,065** (+14,720) |
| Area | 412,143 m² |
| Sensitivity range | 34,821 – 77,102 |
| Party-reported planting | 8,100 at **RUNG-1 — a claim, not a measurement** |
| **Gap** | **40,965 trees** |
| **`trees_observed`** | **`null` — permanently, by rule** |

#### Satellite verification — **negative, and closed**
| Test | Verdict | DiD | p |
|---|---|---|---|
| Facility | **`NO_DETECTABLE_CHANGE`** | −0.002656 | 8.31e-37 |
| Project site | **`NO_DETECTABLE_CHANGE`** | +0.002877 | 3.63e-57 |

Thresholds were **pre-registered and never adjusted**: max cloud 8.0%, min clear fraction 0.90, 3–10 scenes, NDVI clip (0.02, 0.85), min effect 0.01, alpha 0.05.

**Why p is tiny yet there is no change** — this is the intellectual core of the product:
> With ~30,000–40,000 valid 10 m pixels, a difference-in-difference of 0.00266 becomes "statistically significant" while being scientifically meaningless. **The governing trap is sample size, not threshold choice.** Raising the alpha or relaxing a threshold to get a positive result would have been easy — and would have been wrong. The thresholds stood.

#### Assets — 2 registered, deliberately unbankable
```
ENV-AD5581   readiness: estimated   rung: 1   tradable: false   price: null
ENV-AD868A   readiness: estimated   rung: 1   tradable: false   price: null
```
`certified` is **not a reachable state** — blocked by name as undefined, not merely unset.

### 4.3 **Reframe this for the deck**

> **Do not present these results as a weak outcome. Present them as the product working.**
>
> On a live, real-data case, the system produced a defensible refusal at every stage where the evidence was thin, published the refusal with full provenance, and **could not be talked into a better-sounding number** — by design, by tests, by hashes, and by a frozen spec.
>
> **The pitch:** most tools give you a number you have to defend. EcoBrain gives you a number *and* the proof it survived — or tells you plainly there isn't one. In a market moving toward auditability, the second thing is worth more than the first.

---

## 5. Proof of engineering quality

| Metric | Value |
|---|---|
| Build with `TreatWarningsAsErrors` | **0 warnings, 0 errors** |
| C# test suite | **54/54 PASS** (6 suites) |
| Acceptance tests | **12/12 PASS** |
| Artifact hash integrity | **14/14 MATCH, 0 drift** |
| API routes | **16/16 HTTP 200** |
| TypeScript | `tsc --noEmit` **exit 0** |
| Frontend bundle | `vite build` — **43 modules, no warnings** |
| Codebase | 18 Python (5,700 L) · 25 C# (5,102 L) · 11 TS/TSX (3,046 L) · 463 files on disk |
| Zero runtime dependencies in the map | hand-rolled Web Mercator, Esri `<img>` tiles, **0 npm map libs** |

### What the 6 test suites protect
| Suite | Count | Guards |
|---|---|---|
| `GuardrailTests` | 14 | refusal rules and DTO integrity |
| `MapTests` | 14 | map is not a calculation surface; footprints come from artifacts |
| `SourceScanTests` | 8 | no HTTP in the app layer; composers never write |
| `NoHardCodedScienceTests` | 11 | **no hard-coded scientific values** + a general numeric-literal scan |
| `AggregationTests` | 4 | parts must sum to the whole they were apportioned from |
| `MapWithholdingTests` | 3 | only data-backed regions are drawn, and omissions are reported |

### The anti-drift demonstration (good for a live demo)
1. Re-insert a forbidden literal (`3.32`) into the display layer → **3 tests fail immediately.**
2. Insert a *different*, unlisted number (`2.96`) → the general scanner still fails it → **the check isn't a memorised denylist.**
3. Restore the file → hash returns to baseline, 54/54 green.

**Soundbite:** *"We can prove the number on this slide didn't get typed in."*

---

## 6. Product surface — what you can click in the demo

**One screen, seven sections**, every figure carrying tier · rung · confidence · provenance.

| Route | What it shows |
|---|---|
| `/chain` | Full chain: facility → measurement → reconciliation → reduce → restore → verify → assets |
| `/map` | **5 data-backed entities only.** Clicking anywhere with no recorded evidence returns `NO_DATA` / `NOT_COMPUTABLE` with a reason — **and creates no estimate.** |
| `/marketplace` | 2 listings, `tradable: false`, `price: null` — a registry, not a store |
| `/ngo` | NGO project registry only. No API. |
| `/assets` | Asset records with full traceability |
| `/provenance` | Contract manifest, hashes, stage provenance |

**Demo beats (≈5 minutes):**
1. **The refusal** — show `insufficient_evidence` with its full written reason. *(30 s)*
2. **The map refusal** — click a random coordinate → `NO_DATA`, no number created. *(30 s)*
3. **The negative satellite result** — `NO_DETECTABLE_CHANGE` with untouched thresholds. *(45 s)*
4. **The anti-drift test** — re-inject a hard-coded value, watch 3 tests fail, restore, all green. *(60 s)* ← *strongest moment in the deck*
5. **The null discipline** — `trees_observed: null` everywhere; `price: null` everywhere; `certified` unreachable. *(30 s)*
6. **The hash manifest** — 14/14 MATCH. *(30 s)*

---

## 7. Honest limitations (state these in the deck)

Investors test for this. Volunteering them builds more credibility than hiding them.

1. **The emission is unresolved, not quantified.** CI `[0, 6,910] kg/h`. One independent source of five.
2. **Verification returned a negative result.** No detectable vegetation change — correctly, for a bare-sand facility.
3. **Assets are `estimated`/`draft`, non-tradable, priceless.** `readiness = verified` is unreachable by design; no positive independent check exists yet.
4. **The 813 data adapter is a stub** — real 813 data does not exist in this build (AT-01).
5. **Marketplace is a prototype registry.** No trading, no certification, no price — deliberately.
6. **One open records question could void part of the chain** (see §9, M8).

**How to frame it:** *"Every one of these is the system telling the truth under load. That's the behaviour we're selling."*

---

## 8. Market & business model

> **`[SOURCE NEEDED]`** — Insert externally sourced market/TAM/regulatory data here. Do not invent numbers. Suggested topics: voluntary carbon market integrity initiatives, methane measurement regulations, Article 6 / CSRD / SEC climate disclosure requirements, ESG assurance market.

### Plausible revenue models — **present as options, not as decided strategy**
| Option | Description | Note |
|---|---|---|
| **A. Verification/SaaS** | Licence the governed pipeline + evidence API to project developers, auditors, registries | Most aligned with the product as built |
| **B. Diligence tooling** | Sell evidence-layer checks to buyers, funds, insurers doing carbon-asset diligence | Matches the "defensible number" value |
| **C. Assurance services** | Human-in-loop review on top of `human_review: true` refusals | Requires staffing; pairs with M8 |
| **D. Carbon credit sales** | — | **Not available today. `tradable = false`, `price = null`, `certified` unreachable.** Would require a positive independent check the system does not have. |

**Recommended framing:** *Options A–C are the near-term thesis. Option D is what the current evidence explicitly does not support — and the fact that we can't accidentally wander into it is a feature.*

---

## 9. Roadmap

### Near-term (the two things blocking more)
| # | Item | Type | Impact |
|---|---|---|---|
| **M8** | **Al Qusais operational status 2023–24** — the missing methane-capture record | **Records question, not code** | **Highest-value open item.** Could void the facility chain and change the S3 conclusion. A positive record could also unlock the independent-check path. |
| **Earthdata OAuth** | Authorised access to `EMITL2BCH4PLM.002` / Tanager | Credentials/access | Unblocks CTX-V scoring and a second independent measurement source — directly addresses "1 of 5" |

**Connect these to the story:** the path from *"1 of 5 sources, unresolved"* to *"2+ independent sources, resolved"* runs through M8 and Earthdata. **That is the demo-to-product gap, and it's mostly paperwork and access, not research.**

### Structural next steps
- Second independent measurement source → enables a real agreement test
- Second observation window for S7 → would test the verification logic against a site with actual change
- `readiness = verified` → only reachable once a positive independent check exists

### Explicitly NOT being built (scope discipline)
Damage measurement · optimal site/species selection · conversational assistant · volunteer network · anti-fraud ledger · public transparency portal · government APIs · digital twin · multi-agent system · feedback loops · environmental shares.

---

## 10. Slide-by-slide outline (14 slides)

| # | Title | Content | Visual |
|---|---|---|---|
| 1 | **Title** | EcoBrain 813 — *The evidence layer for carbon claims* · PoC · Oct 2026 | Dark, minimal |
| 2 | **The problem** | Claims that can't be re-derived; 3 failure modes | 3 icons: precision / detection / claim |
| 3 | **Why current tools fail** | Dashboards over assumptions show confidence, hide basis | Split: "what they show" vs "what's underneath" |
| 4 | **The insight** | *A number you can defend beats a number you have to.* | Large type, single sentence |
| 5 | **What we built** | The 4-layer architecture diagram | Layer stack diagram (§3.1) |
| 6 | **The rule** | No science in the UI. Computed once → hashed → copied. | Flow: compute → artifact → hash → display |
| 7 | **Live result: emission** | CI `[0, 6,910]` spans zero · 1 of 5 sources · 23.21% | **Interval plot with the zero line highlighted** |
| 8 | **Live result: mitigation** | `insufficient_evidence` · 302,238 tCO₂e · BLOCKED · 6 refusals | Decision card, verbatim reason text |
| 9 | **Live result: verification** | Both `NO_DETECTABLE_CHANGE` · thresholds untouched | Two verdict chips + threshold table |
| 10 | **Live result: assets** | 2 assets · `estimated` · non-tradable · priceless · `trees_observed: null` | Asset cards with null chips |
| 11 | **Why you can trust it** | 54/54 · 12/12 · 14/14 hashes · 0 warnings | Metric strip — **the strongest visual** |
| 12 | **Demo: the anti-drift test** | Inject → 3 tests fail → restore → green | Before/after screenshot or GIF |
| 13 | **Honest limitations** | The 6 items in §7, listed plainly | Checklist — reads as confidence |
| 14 | **Roadmap & the ask** | M8 + Earthdata = the gap to "resolved" · revenue options A–C · `[THE ASK]` | Two-column: blocking items / business model |

*Optional:* insert a "market" slide between 3 and 4 **only if you source the figures.**

---

## 11. Anticipated investor questions

**Q: So did you find methane or not?**
> A plume was detected in-AOI — that's real. The flux interval `[0, 6,910] kg/h` spans zero, and we have one independent source of five. So: **detected, not quantified, unresolved.** The system publishes that wording verbatim.

**Q: Why show a negative result? Isn't that bad for the pitch?**
> It's the entire product. Anyone can print a positive number. We can prove this one didn't move when the evidence didn't move — pre-registered thresholds, frozen spec, hash-verified artifacts, tests that fail if a value is typed in by hand.

**Q: Where's the revenue?**
> Three viable models — verification SaaS, diligence tooling, assurance services. Credit *sales* are deliberately unavailable: `tradable = false`, `certified` unreachable. We'd rather you hear that from us than discover it in diligence.

**Q: What's your moat?**
> Not the code. The governance layer: frozen spec, pre-registered thresholds, contract manifest, and a test suite that detects a number entering the UI without a source. That's what survives an audit.

**Q: What could invalidate this?**
> M8 — an unreviewed operational record for the facility for 2023–24. It's a records question, it's flagged in the spec as the highest-value open item, and it's the first thing we'd resolve. Second: Earthdata access, to get a second independent measurement source.

**Q: How much did you estimate to get here?**
> 5,700 lines of scientific Python, 5,102 of C#, 3,046 of TypeScript, 463 files, 66 passing tests, 14 hash-locked artifacts — over a frozen specification that forbids re-litigating the science once the data is seen.

**Q: Can the team be talked into a higher number?**
> No — and that's testable live. We'll re-insert a value on stage and show three tests fail.

---

## 12. Design guidance

- **Palette:** dark, near-black backgrounds; single accent (teal/cyan) for data; amber for refusals; muted grey for provenance. This is an instrument, not a brochure.
- **Typography:** monospace for every figure (it signals "read from a file"). Proportional type for prose.
- **Never** use stock imagery of forests, globes, or handshakes — it undercuts a product whose thesis is "no unsourced imagery."
- **Preferred visuals:** interval plots with a visible zero line, verdict chips, contract/hash tables, layer diagrams, before/after test output.
- Every figure on a slide should carry a small provenance tag: `S4 · RUNG-3 · 23.21%`.
- **Tone:** precise, unadorned, slightly austere. Write like the product reads.

---

## 13. Fill-in placeholders

The deck author must supply these; they are not in the system and must not be guessed:

```
[THE ASK]              funding amount, instrument, runway use
[TAM / MARKET SIZE]    [SOURCE NEEDED]
[REGULATORY ANGLE]     [SOURCE NEEDED]
[TEAM]                 names, prior work
[CUSTOMER / PILOT]     named if any; otherwise state "none yet" honestly
[COMPETITORS]          [SOURCE NEEDED] — describe category, not named rivals, if unsourced
```

---

## 14. One-paragraph summary (use as the deck's closing or abstract)

> **EcoBrain 813 is a governed evidence pipeline for carbon and methane claims.** A frozen scientific pipeline computes each figure once and writes it to an immutable, SHA-256-contracted artifact; a read-only .NET API composes those artifacts; a React client displays them with their tier, rung, confidence and provenance. Where the evidence does not support a claim, the system refuses — publishing the refusal as a first-class, tested, hash-verified output rather than estimating a number it cannot defend. On a live real-data case it reported an emission as **unresolved** (CI `[0, 6,910] kg/h`, one independent source of five), mitigation as **`insufficient_evidence`** and **`BLOCKED`**, satellite verification as **`NO_DETECTABLE_CHANGE`** against pre-registered thresholds it never adjusted, and its two assets as **`estimated`, non-tradable and priceless** — with `trees_observed` null everywhere. The build carries **0 warnings, 54/54 unit tests, 12/12 acceptance tests and 14/14 matching artifact hashes**, and includes source scanners that fail the build if a scientific value is typed into the display layer instead of read from an artifact. **The refusal is the product.**
