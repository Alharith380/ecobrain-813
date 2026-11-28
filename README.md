# EcoBrain 813

[![CI](https://github.com/Alharith380/ecobrain-813/actions/workflows/ci.yml/badge.svg)](https://github.com/Alharith380/ecobrain-813/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A proof of concept that follows a methane emission from the moment a satellite
sees it to the moment someone checks — with independent imagery — whether the
promised planting actually happened. It was built for the Arab Youth Space
Hackathon, the 813 Challenge, an initiative of the UAE Space Agency and Space42.

The point of the project is not to produce numbers. It is to produce numbers
you can trust: every figure here is computed once, kept where it was computed,
and carries its provenance. Where the data cannot support a figure, the field
stays null and says why, instead of being filled with something plausible.


## How it is put together

Three languages live in this repository, and the line between them is
deliberate.

**Python** does the science. The fourteen modules in `scientific/` run the
stages S1 through S7 — inspecting the raw files, building the emission chains,
reconciling them against each other, reducing to a residual, writing the
restoration plan, and verifying it against Sentinel-2 imagery. Every
threshold, equation and assumption lives there and nowhere else.
`scientific/README.md` explains the rules the pipeline follows, including why
some fields will stay null forever rather than be filled in.

**C#** serves what Python decided. `app/src/` is a .NET 8 API with fourteen
read-only endpoints — there is no write verb anywhere, and no Swagger, because
a browsable write API would imply one exists. Responses pass through guardrail
middleware, and on startup the store verifies every artifact against
`contracts/artifact_contracts.json`, so a renamed key fails loudly instead of
silently deserialising to a default. The fifty-four tests include one that
scans the C# source for scientific constants: if a threshold gets copied out of
the ledger into the application, the build fails.

**React** is the interface. `app/web/` is React, Vite and TypeScript — a map,
a single screen that walks through the findings, and pages for the
marketplace, the NGO projects and the provenance of every number on screen.

The documents are in `docs/`. `POC_SPEC.md` is the frozen specification and
wins any argument; around it sit the stage records from `S1_DECISION.md` to
`S7_RESULT.md`, the application plan, and the pitch deck brief. The folder
`813-hyperspectral-hackathon/` is the starter material the challenge shipped
with.


## Running it

```powershell
dotnet run --project app\src\EcoBrain.Api     # API on http://localhost:5199

npm --prefix app\web install
npm --prefix app\web run dev                  # UI on http://localhost:5173
```

Open http://localhost:5173 with the API running. The two ports come from
checked-in config, so nothing needs to be set by hand. The tests are one
command (they run against the real artifacts in `data/`, so they need the pipeline output and are not run in CI, which only builds the solution and the web client):

```powershell
dotnet test app\EcoBrain.sln
```


## About data/

The artifacts the API serves live in `data/` — around 2.6 GB, mostly `.npz`
and `.tif` — and the folder is deliberately not in git. A fresh clone will
build and start, but the app will find nothing to serve until the artifacts
exist. To regenerate them, run the stages in the order written down in
[`scientific/README.md`](scientific/README.md), then `python
scientific/make_contracts.py` to refresh the contract manifest, then build the
solution.

One file in there is worth knowing about: `data/s6/assumption_ledger.json` is
the only place the planting assumptions — sequestration rate, survival rate,
service life — are allowed to live. A test enforces this by reading the ledger
and then scanning every C# file for those numbers, because the moment the
display copy becomes the source, nobody can tell which one is right.


## License

The code in this repository is released under the MIT license — see [LICENSE](LICENSE). The folder `813-hyperspectral-hackathon/` is starter material supplied by the 813 Challenge organisers and is **not** covered by this license; refer to the organisers for its terms.
