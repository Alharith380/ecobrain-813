# EcoBrain 813 — PoC

Satellite-based methane detection, reconciliation, restoration planning and
independent verification — with a strict separation of concerns: **Python owns
every number, C# owns presentation and enforcement, React owns the UI.**

Built for the Arab Youth Space Hackathon — 813 Challenge (UAE Space Agency × Space42).

## Repository layout

| Path | What it is |
|---|---|
| `docs/` | All project documents. `POC_SPEC.md` is the single source of truth; `APP_PLAN.md` the application design record; `S*.md` the stage results; `PITCH_DECK_BRIEF.md` the investor material. |
| `scientific/` | 14 Python modules — stages S1–S7. Owns every threshold, equation and assumption. See `scientific/README.md`. |
| `app/src/` | C# / .NET 8 backend (5 projects, 14 read-only endpoints, guardrail middleware). |
| `app/web/` | React 18 + Vite + TypeScript frontend. |
| `contracts/` | `artifact_contracts.json` — SHA-256 manifest every artifact is verified against on startup. |
| `data/` | Scientific artifacts (~2.6 GB). **Not committed** — regenerate with the pipeline below. |
| `813-hyperspectral-hackathon/` | The official hackathon starter notebooks. |

## Running

```powershell
# API — .NET 8 on http://localhost:5199
dotnet run --project app\src\EcoBrain.Api

# Web — vite on http://localhost:5173 (proxies /api → :5199)
npm --prefix app\web install
npm --prefix app\web run dev
```

## Regenerating `data/`

`data/` is excluded from git. To rebuild it, run the stages in numeric order —
see the runbook in [`scientific/README.md`](scientific/README.md) — then
`python scientific/make_contracts.py` and `dotnet build app\EcoBrain.sln`.

## Tests

```powershell
dotnet test app\EcoBrain.sln        # 54 guardrail / aggregation / source-scan tests
```
