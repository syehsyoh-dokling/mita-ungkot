# Test evidence

The newest run is in `2026-12-13/`, produced on **13 Dec 2026** against the code in this commit. `2026-12-12/`
is kept for comparison (73 API tests and 11 web tests then). How the code got here is in
[ENGINEERING_LOG.md](ENGINEERING_LOG.md).

| File (2026-12-13) | What it shows |
|---|---|
| `pytest.txt` | the API test suite (engine, harness, cross-check, connectors, outlook and no-go reasons, sea conditions, MCP, accounts and roles, archive and keys) |
| `ruff.txt`, `web-types.txt` | lint clean; TypeScript type check clean (an empty file means no errors) |
| `web-tests.txt` | 38 web tests in 9 files (geometry, offline queue, i18n parity, boat, departure point, gear, outlook, region, trip) |
| `scenarios.md` / `.json` | 9 fixed scenarios through the full pipeline: request, answer or refusal, engine evidence, independent cross-check receipts, orchestrator trace |
| `live-mcp.json` | an MCP client (as an agent would) calling the live server: tool list, `list_regions`, `data_freshness`, `landing_sites`, `plan_trip`; made by `../live_mcp.py` |
| `../run_scenarios.py` | re-runs the scenarios: from `api/`, `.venv/Scripts/python ../evidence/run_scenarios.py ../evidence/<date>` |

Run the API tests and the scenarios from the `api/` folder. From the repository root the app reads the
developer's `.env`, so a real wording model and real rate limits take part and the results are no longer
deterministic.

Live checks of the deployed site (not files here): `python deploy/build_info.py verify` (the running site is
byte-identical to a commit) and the online smoke test of 31 requests. Both passed on 13 Dec 2026.

## Training

No model is trained in this project. The engine is deterministic (habitat suitability from SST,
chlorophyll and depth, thermal fronts, current-aware routing and fuel). The language model, when one is
configured, only words an answer the engine has already decided, and the harness re-checks every number
and claim. "Inference" in these files therefore means the engine plus the verified wording; the scenarios
run without any language model (template wording).

The Android app can carry an on-phone model (Qwen2.5 0.5B or 1.5B Instruct, Apache-2.0, unmodified) for
questions asked without signal. It is downloaded as published by litert-community; nothing is fine-tuned.

## Data used on the day

The committed packs were refreshed by the connectors (NOAA CoastWatch ERDDAP, Open-Meteo); each manifest
records source URL, SHA-256 and fetch time for every layer. Scenario S9 builds a second region (Andaman)
live from the same sources in a temporary folder; when a live source refuses (for example an Open-Meteo rate
limit), the scenario is recorded as "not run" with the reason instead of being dropped.

## What is not here, on purpose

The ground-truth catch data used to compare the answers by hand is kept outside this repository and is
never read by the app. Its method, limits and the replay result are in [../docs/VALIDATION.md](../docs/VALIDATION.md).

## Reading the scenarios (13 Dec 2026 run)

S1 to S3 are "go" answers with an independent confirmation of distance, bearing, sun and moon, and fuel. S4
(skipjack only) is a no-go on the day's weather at the skipjack places. S5 to S8 are deliberate no-go cases
(outside the region, unknown vessel, stale data, an official warning); S8 uses a warning entered as test input,
not a real one. S9 did not run on this day: Open-Meteo refused the live forecast download with a rate limit, and
the run records that instead of hiding it (the 12 Dec run in `2026-12-12/` shows S9 built and answered).
