# Test evidence

Everything under `2026-12-12/` was produced on **12 Dec 2026** against the code in this commit. Nothing is
carried over from an earlier day. Only the final run is kept; how the code got here is in
[ENGINEERING_LOG.md](ENGINEERING_LOG.md).

| File | What it shows |
|---|---|
| `2026-12-12/pytest.txt` | 73 API tests (engine, harness, cross-check, connectors, MCP, accounts and roles) |
| `2026-12-12/ruff.txt`, `web-types.txt` | lint clean; TypeScript type check clean |
| `2026-12-12/web-tests.txt` | 11 web tests (geometry, offline queue, i18n parity) |
| `2026-12-12/scenarios.md` / `.json` | 9 fixed inference scenarios through the full pipeline: request, answer or refusal, engine evidence, independent cross-check receipts, orchestrator trace |
| `2026-12-12/screens/` | the three role logins in the built web app, run locally on 12 Dec |
| `run_scenarios.py` | re-runs the scenarios: `uv run --project api python evidence/run_scenarios.py evidence/<date>` |

## Training

No model is trained in this project. The engine is deterministic (habitat suitability from SST,
chlorophyll and depth, thermal fronts, current-aware routing and fuel). The language model, when one is
configured, only words an answer the engine has already decided, and the harness re-checks every number
and claim. "Inference" in these files therefore means the engine plus the verified wording; it runs
without any language model (template wording) in the scenarios.

## Data used on the day

The Aceh pack was refreshed on 12 Dec 2026 by the connectors (NOAA CoastWatch ERDDAP, Open-Meteo); its
manifest records source URL, SHA-256 and fetch time for every layer. Scenario S9 builds a second region
(Andaman) live from the same sources in a temporary folder.

## What is not here, on purpose

The ground-truth catch data used to compare the answers by hand is kept outside this repository and is
never read by the app. Its method and limits are in [../docs/VALIDATION.md](../docs/VALIDATION.md). No
hit/miss result is claimed in these files.

## Reading the scenarios

S1 to S4 and S9 are "go" answers with an independent confirmation of distance, bearing, sun and moon, and
fuel. S3 and S5 to S8 are deliberate no-go cases (unsafe weather and fuel range, outside the region,
unknown vessel, stale data, an official warning). S8 uses a warning entered as test input, not a real one.
