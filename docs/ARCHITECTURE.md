# Architecture

Mita Ungkot is one Python process (FastAPI) that serves a REST API and a built React app, plus a
separate stdio MCP server that reuses the same engine. State lives in SQLite (or any SQLAlchemy URL).

```
                 ┌──────────────── web/ (React PWA) ─────────────────┐
                 │ plan · result · data · missions · navigate · acct │
                 │ service worker · offline package · trip queue     │
                 └───────────────────────┬───────────────────────────┘
                                         │ /api/v1
┌────────────────────────────────────────▼────────────────────────────────────────┐
│ web_api   routes_public · routes_account · routes_marine · deps · service        │
│     │                                                                            │
│     ├─▶ harness  ── verify(answer, evidence) ── loop (1 try + retries) ── models │
│     │        ▲                                                                   │
│     └─▶ engine ─┴─ advisor ─ habitat ─ fronts ─ route ─ fuel ─ seastate ─ sky    │
│              pack (NetCDF / GeoJSON / JSON, manifest, ages)                      │
│     db (SQLAlchemy 2) · security (scrypt, JWT) · marine (BMKG, snapshots)        │
└──────────────────────────────────────────────────────────────────────────────────┘
        ▲
        └── mcp_server (stdio): plan_trip · data_freshness · route_between · distance_and_bearing
```

## Request flow

1. **Request** (`AdviceRequest`): origin, vessel, departure time, language, optional pack.
2. **Evidence** (`engine/advisor.build_evidence`): the engine computes everything the answer may
   say — layer freshness, candidate zones per species, route, distance, fuel, sea state along the
   route, sunrise/moon, any active official warning. It also produces the trip-level **blockers**
   and the **confidence**.
   **Cross-check** (`engines/crosscheck`): for each feasible zone, independent public engines
   re-derive the figures (geodesic length and bearing via pyproj, sun and moon via Skyfield and the
   JPL DE421 ephemeris, fuel rebuilt from hours and burn rates with pint). Each comparison is a
   receipt in `evidence.verification` with both readings, the tolerance, the difference and a status
   (agree, disagree, unavailable). Tolerances are loose enough for the engine's spherical geometry
   (0.7 % on distance) and tight enough to catch a real error. The orchestrator
   (`orchestrator/pipeline.py`) runs these steps in a fixed order and returns a `trace`.
3. **Wording**: a model turns the evidence into an `Answer` (decision, zone, steps, species, gear,
   caveats). The default is a deterministic template model. If `MITA_LLM_*` is set, an
   OpenAI-compatible model is used instead.
4. **Verification** (`harness/checks`): the answer is checked against the evidence — decision
   matches blockers, no-go reasons are given, zone exists and is feasible, distance and fuel
   match, species and gear come from the zone, required caveats are present, **every number in
   the text is one the evidence contains**, no receipt for the chosen zone is a "disagree", and the
   schema is valid.
5. **Loop** (`harness/loop`): on failure the model gets the failures as feedback and retries, up
   to a bounded number of times. A model that crashes counts as a failed attempt. If every attempt
   fails the user gets an honest refusal listing the failed checks, never the model's text.
6. **Fallback** (`web_api/service`): if the configured LLM never passes, the verified template
   answer is returned with `model: "template_fallback"`.

## The engine

| Module | Responsibility |
|---|---|
| `pack` | Loads a data pack (manifest, NetCDF, GeoJSON); exposes layers, their end times and ages. |
| `habitat` | Species suitability: trapezoid membership of SST, chlorophyll and depth, blended with a front-affinity term (cube-root blend); picks the best zones per species. |
| `fronts` | Thermal front detection from SST gradient and distance to the front. |
| `route` | Dijkstra over the bathymetry grid so routes go around land; cached shortest-path tree per start (bounded at 8) so repeated requests are fast. |
| `fuel` | Fuel for the round trip, current-aware, with a wave penalty and a reserve. |
| `seastate` | Waves and wind along the route at the departure time against the vessel's limits (with a margin). |
| `sky` | Sunrise, sunset and moon phase for the departure. |
| `advisor` | Orchestrates the above into the evidence object and the blockers. |

### Data freshness policy

Each time-varying layer has three thresholds (days since the layer's last time step):
`sst` 2 / 4 / 4 and `chlorophyll` 16 / 30 / 90.

| State | Rule | Effect |
|---|---|---|
| fresh | age ≤ first threshold | none |
| aging | ≤ second | confidence lowered |
| degraded | ≤ third (hard limit) | low confidence and a **mandatory caveat** |
| stale | beyond the hard limit | **blocker**: no advice |

The chlorophyll "degraded" band exists because the upstream NOAA feed stopped on 3 Nov 2026: without it
every request would be refused, and with a silent fallback the system would lie. Instead the answer is
given with low confidence and the reason in plain words.

## API

Versioned under `/api/v1`; full schema at `/docs` (OpenAPI).

- **Public:** `health`, `packs`, `packs/{name}`, `basemap`, `reference`, `advice`, `evidence`,
  `route`, `sky`, `distance`.
- **Accounts:** `auth/register`, `auth/login`, `auth/me` (JWT HS256, scrypt password hashes);
  missions (CRUD, `plan`, offline `package` build and fetch); `trips/batch` (idempotent by client event id).
- **Marine:** `marine/snapshots`, `marine/bmkg/sync` (reports the Cloudflare block as it is),
  `marine/warnings` (manual official warnings with a validity window).

## Persistence

Tables: `User`, `Mission`, `TripLog`, `MarineSnapshot` (source URL, SHA-256, fetch time), `Activity`.
SQLite in WAL mode by default; any SQLAlchemy URL via `MITA_DATABASE_URL`. Offline mission packages are
JSON files whose SHA-256 is computed over a canonical form so it can be re-verified on the device.

## Offline behaviour (web app)

- The service worker caches the app shell; the offline package and the trip-event queue are kept in
  `localStorage`.
- Navigation uses the device GPS: bearing and distance to the zone, drawn on an SVG sea map from the pack's land polygons.
- Arrival and catch events are queued locally and sent in a batch when the network returns. Each event has a
  client id, so re-sending is harmless (the server reports `duplicates`).

## MCP server

`mita-mcp` uses the official MCP SDK over stdio. Tools: `plan_trip` (the full verified pipeline),
`data_freshness`, `route_between`, `distance_and_bearing`. Resources: `mitaungkot://vessels`,
`mitaungkot://species`. A test spawns the real process and talks to it over stdio.

## Security notes

- Passwords: scrypt with a per-user salt. Tokens: JWT with an expiry; the signing key comes from
  `MITA_SECRET_KEY` (the container generates a random one when unset).
- The static file route serves only the built web app, never source, the database or `.env`.
- CORS origins are configurable. There is no rate limiting and no role model; this is a hackathon build.
