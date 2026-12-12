# Audit of the earlier prototype (MITAUNGKOT V3 "Cloud-Edge")

Before writing this project, an earlier prototype with the same name was reviewed to decide what
to keep, what to change and what to drop. Everything in this repository was then written fresh;
nothing was copied. This page records what the review found, so the design choices are traceable.

The prototype is about 1,300 lines of Python plus a PWA and an Android SDK source. It is an honest
research build: it labels its own limits clearly. That honesty is the part worth keeping.

## What was worth keeping (as ideas)

| Idea in the prototype | How it is carried over |
|---|---|
| An agent whose model is explanation-only and "cannot change decisions" | Generalised into the verification harness: the wording (template or LLM) is **re-checked against the evidence** and replaced if it fails. |
| Never fall back to demo data when a source fails ("NO_DEMO_FALLBACK") | Kept as a rule: failures are reported, never papered over. |
| Provenance for every ingested file (source URL, SHA-256, fetch time) | Every pack layer and every marine snapshot carries URL, SHA-256 and time. |
| Allow-listed connector with a response size cap | Kept for the BMKG connector. |
| Offline mission package with a SHA-256 | Kept; the hash is computed over a canonical JSON form so it can be re-verified. |
| MCP server on the official SDK | Kept; now exposes the real engine (`plan_trip`, `route_between`, ...). |
| Offline-first PWA with a service worker | Kept; adds a trip-event queue with idempotent sync. |

## Gaps and weaknesses found

| # | Finding in the prototype | Consequence | What this project does instead |
|---|---|---|---|
| 1 | All fishing zones and scores are **synthetic**: four hard-coded zones and "fixed example scores + distance penalty". | The product can never give real advice. | A deterministic engine over real layers: habitat suitability from SST, chlorophyll and depth plus thermal-front detection. |
| 2 | The agent has only two outcomes, `ABSTAIN_INSUFFICIENT_EVIDENCE` and `REVIEW_REQUIRED`; `evaluate_constraints` always returns `allowed: False` and always appends "not validated". | It cannot say GO or NO-GO, so it cannot help a fisher decide. | A real decision (GO / NO-GO / refusal) with blockers and caveats, produced by the engine and verified by the harness. |
| 3 | Distance is the sum of straight segments; fuel uses a flat 25 % reserve; no currents, no land. | Routes can cross land; fuel is optimistic or pessimistic at random. | Dijkstra route around land on the bathymetry grid, current-aware fuel with a reserve, wave penalty. |
| 4 | Official warnings are stored raw; `forecast_validity` is hard-coded to `NOT_PARSED` and freshness is "6 hours or not". | A stored warning never influences a decision. | Warnings are entered with an explicit validity window and act as a blocker while valid. Data freshness is a per-layer policy (fresh / aging / degraded / stale). |
| 5 | The whole database is **one JSON row** (`app_state`) rewritten on every change under one global lock; users live inside it. | No migrations, no per-record queries, lost-update risk, does not scale beyond a demo. | Proper tables (users, missions, trip logs, snapshots, activity) with SQLAlchemy 2; SQLite by default, any URL supported. |
| 6 | Login verifies a password but **issues no token**; every API endpoint is open. | "Accounts" protect nothing. | JWT-authenticated account routes, scrypt password hashing, per-user missions and trips. |
| 7 | `server.py` monkey-patches `legacy_server` (`old.read_db = repo.read_db`) and subclasses its handler; `toolkit` imports `km_between` from `legacy_server`, which in turn is imported lazily by `repository`. | A tangle of cross-imports and hidden state; hard to test or change. | FastAPI app with routers, dependency injection and a pure engine package that knows nothing about HTTP. |
| 8 | Dead or stub features: connectors for `nasa`, `kkp`, `gebco` are listed as data sources but always raise "no operational connector"; three README generations; four start scripts; an Android SDK archive and source that are not wired to the server. | Misleading surface area. | Only what works is exposed. Limits are documented rather than shown as buttons. |
| 9 | The BMKG connector depends on a host that now sits behind Cloudflare and rejects automated requests. | The only "official" source fails silently in practice. | The failure is reported as it is, with no bypass attempt, and warnings can be entered manually with a validity window. |
| 10 | About 150 lines of tests, mostly smoke tests. | Little protection when changing the code. | Tests for the engine, the harness (wrong answers caught, retry with feedback, refusal after bounded retries, a crashing model treated as a failed attempt), the API and a real MCP stdio round trip, plus web unit tests. |

## Decision

The prototype was **not developed further**. Its safety posture was kept; its data model, API,
agent and server were replaced, because the core gap (no real advice) could not be fixed
without changing all of them.
