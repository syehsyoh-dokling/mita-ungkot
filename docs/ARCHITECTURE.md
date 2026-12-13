# System architecture

One page for the whole system: what runs where, which provider serves each part, where data is stored,
and how a fishing-trip question becomes a verified answer. Status: 13 Dec 2026, commit on `main`.
Detail pages: [INFRASTRUCTURE.md](INFRASTRUCTURE.md) (hosting, history data, backups),
[INTEGRATIONS.md](INTEGRATIONS.md) (registry and sandbox), [PUBLIC_API.md](PUBLIC_API.md) (API),
[APK_BUILD.md](APK_BUILD.md) (Android).

## At a glance

```mermaid
flowchart LR
  subgraph Clients
    PWA["Web app (React PWA)<br/>browser"]
    APK["Android app<br/>Capacitor, same web app"]
    AGENT["AI agents<br/>MCP clients"]
  end

  subgraph Edge["Cloudflare"]
    W["Worker mitaungkot-proxy<br/>mitaungkot.muwahid.org, TLS"]
  end

  subgraph Box["BoxLite box mita-ungkot (1 vCPU, 2 GiB, 8 GB)"]
    API["FastAPI app<br/>REST /api/v1 + web app"]
    MCP["MCP server<br/>streamable HTTP /mcp"]
    ENG["Engine<br/>habitat, route, fuel, sea state, hazards"]
    H["Harness<br/>checks every number"]
    DB[("SQLite<br/>/app/state/mitaungkot.sqlite")]
    PK[("Data packs<br/>/app/state/packs")]
    BL[("Long history<br/>/app/state/baseline")]
  end

  subgraph Sources["Data sources"]
    CW["NOAA CoastWatch ERDDAP<br/>SST, chlorophyll-a, sea level"]
    OM["Open-Meteo<br/>marine + weather forecast"]
    ET["NOAA NCEI ETOPO 2022<br/>depth, coastline"]
    KKP["KKP PIPP<br/>fishing ports, Indonesia"]
    OSM["OpenStreetMap / Overpass<br/>ports elsewhere"]
    BMKG["BMKG<br/>official marine warnings"]
    GD["GDACS<br/>tropical cyclones"]
  end

  subgraph Outside["Outside services"]
    NIM["NVIDIA NIM<br/>wording model"]
    WK["Wellknown<br/>MCP registry"]
    SC["Sandcovery<br/>isolated sandbox check"]
  end

  PWA --> W
  APK --> W
  AGENT --> W
  W --> API
  W --> MCP
  API --> ENG --> PK
  MCP --> ENG
  ENG --> BL
  API --> H
  API --> DB
  H --> NIM
  H --> SC
  API --> WK
  CW --> PK
  OM --> PK
  ET --> PK
  KKP --> PK
  OSM --> PK
  BMKG --> DB
  GD --> API
```

## Where everything runs and is stored

| Part | Provider / place | Details |
| --- | --- | --- |
| Source code and docs | **GitHub** `syehsyoh-dokling/mita-ungkot` | MIT licence. `deploy/build_info.py verify` proves the running site is byte-identical to a commit. |
| Application server | **BoxLite** box `mita-ungkot` | One Python process (FastAPI + Uvicorn) serves the REST API, the built web app and the remote MCP endpoint. 1 vCPU, 2 GiB RAM, 8 GB disk; sleeps when idle. |
| Public address, TLS | **Cloudflare** Worker `mitaungkot-proxy` | `https://mitaungkot.muwahid.org` forwards to the box. Cloudflare also blocks scripted clients without a browser signature (error 1010). |
| Database | **SQLite** (WAL mode) on the box disk, `/app/state/mitaungkot.sqlite` | Accounts and roles, missions, trip logs, advice archive, API keys, encrypted provider keys, admin settings, BMKG snapshots, baseline statistics. Any SQLAlchemy URL works through `MITA_DATABASE_URL` (Postgres when there is more than one writer). |
| Backups | box disk + `deploy/boxlite/pull_backup.py` | Nightly verified, compressed SQLite copy, 14 kept on the box; the script copies one off the box. |
| Data packs (current sea) | box disk, `/app/state/packs` | One pack per region (16 in the repository: Indonesia, India, Sri Lanka, Philippines, Thailand, Vietnam; the box may hold more built on demand). Refreshed every 6 h. |
| Long history (20+ years) | box disk, `/app/state/baseline` + statistics in SQLite | Raw yearly NetCDF per variable; per-cell, per-week mean, spread and percentiles in the database. Refreshed weekly. |
| Offline mission packages | box disk, `/app/state/packages`; device storage | JSON with a SHA-256 over a canonical form, re-checked on the phone. |
| MCP server | same box: **streamable HTTP at `/mcp`**; also `mita-mcp` over stdio | 9 tools on the same engine as the app. Server card at `/.well-known/mcp.json`. |
| MCP listing | **Wellknown** registry, entry `mita-ungkot` | Lets other agents find the server. |
| Wording model | **NVIDIA NIM** (OpenAI-compatible API) | Model `nvidia/nemotron-3.5-bolt-e4b`, then `nvidia/nemotron-3-ultra-550b-a55b` as fallback. It words the answer only; it never supplies a number. Root can switch to another provider in the admin screen. |
| Independent sandbox check | **Sandcovery** | A fresh sandbox re-derives route length and fuel with code that shares nothing with the engine. |
| Android app | **GitHub Releases** (APK and the two on-phone model files) | Capacitor wrapper around the same web app, package `org.muwahid.mitaungkot`; MediaPipe LLM Inference runs Qwen2.5 0.5B or 1.5B (Apache-2.0) on the phone for questions asked without signal. |
| Secrets | `.env` on the developer machine (git-ignored) → `/app/state/outside.env` on the box (mode 600) | Model, registry and sandbox keys. The session signing key is generated on the box (`/app/state/secret`). Provider keys chosen in the admin screen are stored encrypted in the database. |

## Data sources

| Layer | Provider | Dataset / endpoint | Used for |
| --- | --- | --- | --- |
| Sea surface temperature | **NASA JPL PO.DAAC (MUR)**, served by **NOAA CoastWatch ERDDAP** | `jplMURSST41` | fish habitat, thermal fronts |
| Chlorophyll-a (daily, monthly) | **NASA OBPG Aqua MODIS**, served by **NOAA CoastWatch ERDDAP** | `erdMH1chla1day_R2022NRT`, `erdMH1chlamday_R2022NRT` | fish habitat (food) |
| Sea level and currents | **NOAA CoastWatch / NESDIS STAR** | `nesdisSSH1day` | eddies, current along the route |
| Waves, wind, rain forecast | **Open-Meteo** | `marine-api.open-meteo.com/v1/marine`, `api.open-meteo.com/v1/forecast` | go / no-go, hazards, 7-day outlook |
| Depth and coastline | **NOAA NCEI ETOPO 2022** | `ETOPO_2022_v1_15s` | routes around land and shallows, map |
| Fishing ports (Indonesia) | **KKP**, Pusat Informasi Pelabuhan Perikanan | `pipp.kkp.go.id` | landing sites (TPI) to start from |
| Fishing ports (elsewhere) | **OpenStreetMap** contributors (ODbL) | Overpass API | landing sites |
| Official marine warnings | **BMKG** | allow-listed BMKG products, snapshots with URL and SHA-256 | an active warning stops a trip |
| Tropical cyclones | **GDACS** | `gdacs.org/xml/rss_tc_7d.xml` | within 200 km: no-go; 200–400 km: warning; today and tomorrow, REST and MCP alike |
| Long history | **NOAA OISST v2.1**, **Aqua MODIS**, altimetry, **ERA5 / ECMWF** reanalysis via **Open-Meteo** | yearly files | "is this unusual for this week?" |
| Sun and moon | **JPL DE421** ephemeris via Skyfield | bundled | sunrise, sunset, moon phase |
| Land polygons | **ETOPO 2022** (every pack); **Natural Earth** 10 m (Aceh pack) | from the bathymetry grid | map, compass on land or at sea |
| Species records | **OBIS** | occurrence API | Aceh pack: which species live in the region (other packs: profiles not yet validated) |
| On-phone model | **Qwen2.5 0.5B / 1.5B Instruct** (Apache-2.0), LiteRT conversion by **litert-community** on **Hugging Face** | copied to GitHub Releases by `.github/workflows/models.yml` | offline answers on the phone |

Each pack's `manifest.json` records every layer's provider, dataset, URL, time range and age, and every
answer carries those ages.

## Request flow: a trip question

```mermaid
sequenceDiagram
  participant U as Fisher (app)
  participant A as API
  participant E as Engine
  participant X as Cross-checks
  participant M as Wording model
  participant V as Harness
  U->>A: position or TPI, boat, day, target fish
  A->>E: build evidence from the region's pack
  E-->>A: fish places, routes, fuel, sea on the route, hazards, blockers
  A->>X: re-derive distance, bearing, sun, fuel (pyproj, Skyfield, pint, Sandcovery)
  X-->>A: receipts: agree / disagree / unavailable
  A->>M: evidence only
  M-->>A: worded answer
  A->>V: check every number, the decision, the reasons, the schema
  V-->>A: pass, or feedback and retry
  A-->>U: verified answer + evidence + trace
```

1. **Evidence.** The engine (`engine/advisor.py`) reads only the pack: layer ages, fish places per species,
   a water route to each, fuel, the forecast along the route against the boat's limits, hazards within the
   radius, sun and moon. It sets the blockers and the confidence.
2. **Go or not.** A day is a go when at least one fish place is within the boat's reach (full tank) and the
   sea along its route stays within the boat's limits, with no active official warning and no tropical
   cyclone within 200 km. Fuel aboard is never a reason; it is a checklist item before leaving. A
   start on land gets no advice until the fisher picks a landing site. Risks off the route
   (strong current, high waves within 60 km, a sea rougher than usual for the season, a distant cyclone)
   come back as warnings with distance and direction.
3. **Cross-check.** Independent code re-derives the figures; a "disagree" on the chosen place blocks a go.
4. **Wording.** The model turns the evidence into the answer. With no model, or if it times out (40 s) or
   fails, the deterministic template words it instead (`template_fallback`).
5. **Verification.** Every number in the text must exist in the evidence; the decision must match the
   blockers; species and gear must belong to the place. Failures go back to the model as feedback; if no
   attempt passes, the verified template answer is returned, never unchecked model text.

The 7-day outlook (`/api/v1/outlook`) runs the same engine once per day and adds, per day, the main cause
of a no-go with its numbers (`why`) and the warnings of a go day. `/api/v1/conditions` returns every forecast
figure at the landing site every three hours (waves, wind, gusts, current, rain, thunderstorms), the worst of each
within 100 km with distance and direction, and the latest satellite observation. Landing sites whose listed
position is more than 10 km from navigable water are left out everywhere (`engine/route.py: usable_ports`).

## Without signal: the phone on its own

```mermaid
flowchart LR
  subgraph Phone["Android phone, offline"]
    UI["App (same web build)"]
    ST[("Saved on the phone<br/>plan, mission package,<br/>sea conditions, compass targets")]
    GPS["GPS + compass sensor"]
    LM["On-phone model<br/>MediaPipe LLM Inference<br/>Qwen2.5 0.5B or 1.5B"]
  end
  UI --> ST
  UI --> GPS
  UI -->|question| LM
  ST -->|facts| LM
```

On first start the app reads RAM, free space, Android version and processor type. It offers both models, only
the small one, or says the phone is not supported and names the minimum (Android 10 64-bit, 4 GB RAM, 1.5 GB
free). A model is downloaded once and checked against its SHA-256. It answers questions only from the facts saved
on the phone; whether to sail was decided by the engine before leaving.

## Software layout

| Folder | Content |
| --- | --- |
| `api/src/mitaungkot/engine` | pack loading, habitat, fronts, route (Dijkstra on the depth grid), fuel, sea state, hazards, sky, advisor |
| `api/src/mitaungkot/harness` | model adapters (template, OpenAI-compatible), checks, retry loop |
| `api/src/mitaungkot/engines` | independent cross-check engines |
| `api/src/mitaungkot/orchestrator` | fixed pipeline and trace |
| `api/src/mitaungkot/web_api` | REST routes, accounts and roles, outlook, ask, discovery, admin |
| `api/src/mitaungkot/connectors` | ERDDAP, Open-Meteo, pack builder, on-demand regions |
| `api/src/mitaungkot/marine` | BMKG warnings, GDACS cyclones |
| `api/src/mitaungkot/integrations` | Wellknown, Sandcovery |
| `api/src/mitaungkot/mcp_server.py` | MCP tools |
| `web/` | React + TypeScript PWA (Indonesian and English) |
| `mobile/` | Capacitor Android project |
| `deploy/` | BoxLite publish, build proof, backup pull, landing-site import |
| `data/packs/` | committed region packs (read-only inputs) |

## MCP tools

`plan_trip` (the full verified pipeline), `fish_points`, `risk_points`, `landing_sites`, `route_between`,
`distance_and_bearing`, `data_freshness`, `baseline_lookup`, `list_regions`. Remote at
`https://mitaungkot.muwahid.org/mcp` (streamable HTTP) or local with `mita-mcp` (stdio).

## Web and Android app

- Pages: Front page (downloads), Home (7-day sea forecast, AI advice, safe route), Find fish, Map (fish points,
  a route page per point, offline mode), Sea navigation (compass), Sea conditions, Plan (next 7 days, boat
  fitness and logistics checks), Gear list, Navigate, History, Download, On-phone AI model, Settings, Account,
  Admin.
- Offline: the service worker caches the app; a saved mission package (route, map, evidence) works
  without signal; the compass keeps its landing site and targets on the phone; the last sea conditions are kept;
  GPS navigation uses the shipped coastline; trip events queue and sync later.
- Android: the same web build inside Capacitor; it calls the public API over HTTPS. On first start it checks RAM, free space, Android version and ABI and offers only the models the phone can run (or states the minimum: Android 10 64-bit, RAM 4 GB, 1.5 GB free).

## Accounts and roles

| Role | Can |
| --- | --- |
| root | choose the wording model provider and key, manage countries and their admins, see platform totals |
| superadmin | per country: interface languages, users, activity, data freshness |
| end user | the fishing app |

Passwords use scrypt; sessions use signed JWT; provider keys are encrypted at rest.

## Security

- Secrets never enter the repository or the web bundle.
- The static route serves only the built web app (and the files under `/.well-known`), never source, the
  database or environment files.
- Per-IP rate limiting in memory; CORS origins are configurable.
- Text from the registry or a model is never placed in the evidence and cannot change a decision.

## Known limits

- One box and one disk: backups exist and can be pulled off the box, but not automatically.
- SQLite suits one process; move to Postgres for more than one writer.
- The wording model is an outside API; when it is slow or down the template answer is shown.
- The on-phone model's speed depends on the phone; it was checked in the build and with a simulated phone check,
  not yet across many devices. The APK is debug-signed (sideloading, not the Play Store).
- Fish places are predictions from satellite habitat, not a promise of a catch.
