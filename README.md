# Mita Ungkot

**A verified, offline-capable fishing-trip advisor for small-scale fishers**, first for Aceh and now for 16 coasts in
Indonesia, India, Sri Lanka, Thailand, Vietnam and the Philippines.
Built for the lablab.ai *AGENT STACK 48 – AI Agents & Tools* hackathon (submitted to Track 01: Specialized AI Agents; its MCP server and API also serve Track 02, and it answers the Human+Tech Week brief. The mapping of every brief item to code and proof is in [docs/SUBMISSION.md](docs/SUBMISSION.md)).

*Mita Ungkot* means "searching for the shoal" in Acehnese. A fisher asks where to go, and the
system answers with a **GO / NO-GO decision, a target zone, a route around land and a sea-state check**,
plus a fuel and logistics checklist — and refuses honestly when the data does not support an answer.

| | |
|---|---|
| Live app | <https://mitaungkot.muwahid.org> (front page with sign-in and downloads; "Coba tanpa akun" / "Try without an account" opens the app at `/dashboard` without signing up) |
| Android app | [mita-ungkot-debug.apk](https://github.com/syehsyoh-dokling/mita-ungkot/releases/latest/download/mita-ungkot-debug.apk) and the two on-phone models, in [GitHub Releases](https://github.com/syehsyoh-dokling/mita-ungkot/releases) |
| Remote MCP server | `https://mitaungkot.muwahid.org/mcp` (no key), listed on Wellknown as `mita-ungkot` |
| API reference | <https://mitaungkot.muwahid.org/docs> |
| Slides and cover | [docs/submission/Mita-Ungkot-slides.pdf](docs/submission/Mita-Ungkot-slides.pdf), [cover.png](docs/submission/cover.png) |
| Independent review | [docs/REVIEW.md](docs/REVIEW.md): what reviewers found on 13 Dec, what was fixed the same day, what comes next |
| Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): what runs where, every provider, where data is stored, MCP, request flow |
| Proof the site is this code | `python deploy/build_info.py verify` compares the running site with a commit, byte for byte |

## Why it is different

**Public data, turned into an AI answer that reaches the last person who needs it.** Space agencies and governments
publish what a fisher needs (satellite sea temperature and chlorophyll, depth, forecasts, cyclone alerts, official
warnings, landing-site registers); almost none of it reaches a small boat before dawn.

- **Two agents as a pair.** A server agent with live data and heavy tools plans and verifies the trip. A phone agent,
  a small model the fisher chooses by what the phone can run, answers at sea without signal from what the server
  agent prepared. Ashore they sync again.
- **The model never gets the last word.** A deterministic engine decides, the model only words it, a harness and
  independent engines check it, and a contradicted "go" is refused.
- **An MCP server that stays current by itself.** The 9 tools read data packs rebuilt from the official sources every
  six hours, so other agents plan on today's sea. New coasts arrive as data packs, without changing the tools.
- **Wide by design.** One engine, 16 coasts in six countries, all from public sources; the pattern carries to other
  services needed where signal is poor.

## The idea: the model never gets the last word

Most "AI advisors" let a language model write a confident answer from whatever it was given.
Here the numbers come from a deterministic engine, and every answer is **checked against that
evidence before it is shown**:

```
request ─▶ evidence engine ─▶ wording (template or optional LLM) ─▶ harness checks ─▶ answer | refusal
           habitat, fronts,        words the result,                  decision, zone, distance,
           route, fuel, sea,       never decides it                   fuel, species/gear, caveats,
           sky, data freshness                                        every number in the text, schema
                                                                      (up to 2 retries)
```

- If an optional LLM's wording fails a check, the **verified template answer is used instead**
  (`model: "template_fallback"`).
- If the data is too old, the system says so. A layer past its hard age limit is a **blocker**, not
  a footnote. Between "aging" and the limit it is **degraded**: the answer carries low confidence
  and a mandatory caveat.
- A manually entered **official warning** (with an explicit validity window) blocks a trip.
- A **live tropical cyclone** within 200 km blocks a trip; one 200–400 km away is a warning. It is checked for today and
  tomorrow, the only days the live feed can speak for (GDACS feed, European Union, CC BY 4.0). The REST API and the MCP tools
  apply the same check and the same official warnings.
- Fuel aboard never decides go or no-go (a full tank is assumed); it is a checklist item before leaving.

## What is in the box

| Part | What it does |
|---|---|
| **Engine** (`api/src/mitaungkot/engine`) | Habitat suitability (SST, chlorophyll, depth, thermal fronts), Dijkstra route around land on the bathymetry grid, current-aware fuel with reserve, wave-limit check per vessel, moon/sun, data-freshness policy. |
| **Harness** (`api/src/mitaungkot/harness`) | The verification loop described above, including a check that a "go" never rests on a number an independent engine contradicts. |
| **Independent engines** (`api/src/mitaungkot/engines`) | Second opinions, recorded as receipts in `evidence.verification`: route length and bearing against a WGS84 geodesic (pyproj / GeographicLib), sunrise, sunset and moon illumination against the JPL DE421 ephemeris (Skyfield), and the fuel figure rebuilt from hours and burn rates with unit checking (pint). A check that cannot run is reported as unavailable, never skipped silently. |
| **Orchestrator** (`api/src/mitaungkot/orchestrator`) | A fixed sequence (data freshness, official warnings, engine evidence, cross-check, wording and verification, template fallback) that returns a per-step `trace` with tool, status and time. Deterministic by design: the language model words an answer, it never picks tools or numbers. |
| **REST API** (`/api/v1`, OpenAPI at `/docs`) | Advice, evidence, route, sky, distance; accounts (JWT); missions with offline packages; idempotent trip sync; marine snapshots and official warnings. |
| **MCP server** (`mita-mcp` over stdio, and `/mcp` over streamable HTTP) | Tools `plan_trip`, `fish_points` (predicted fish aggregation points), `risk_points` (waves, wind, current, cyclones), `landing_sites` (KKP in Indonesia, OpenStreetMap elsewhere), `baseline_lookup`, `data_freshness`, `route_between`, `distance_and_bearing`, `list_regions`; resources `mitaungkot://vessels`, `mitaungkot://species`. Any MCP client or agent can plan a trip. |
| **Data connectors** (`api/src/mitaungkot/connectors`) | Official sources -> data pack -> database provenance. NOAA ERDDAP (sea temperature, chlorophyll, sea level and currents, ETOPO depth) and Open-Meteo (waves, current, wind, rain) for 16 prepared coasts in Indonesia, India, Sri Lanka, Thailand, Vietnam and the Philippines, with other points built on demand. A scheduled job refreshes every installed pack (default every 6 h in Docker) and records source URL, SHA-256 and time range per layer; a failed layer keeps its previous file. |
| **Android app** (`mobile/`) | The web app wrapped with Capacitor, plus a native plugin (`LocalModelPlugin.java`) that checks the phone and runs an on-phone language model offline. Saved plans, sea conditions and the compass work without signal; advice calls the server when online. See below. |
| **Web app** (`web/`) | React + TypeScript PWA, Indonesian and English. Front page with downloads, seven-day outlook, sea map from the pack's land polygons, a route page per fish point, an offline compass, sea conditions within 100 km, a seven-day plan with boat and logistics checks, offline package and trip-event queue, sync when back online. |
| **Data packs** (`data/packs/`) | One per region (16 committed): NetCDF/GeoJSON layers with a manifest recording the source URL and SHA-256 of every file. |

In the app: a seven-day go / postpone outlook with the main cause of each "postpone" and its numbers, fishing
places within the boat's reach, a route page per place (distance, time, fuel, sea on the way), a trip map with
places to avoid, plans with up to five points, an offline compass that points to the landing site on land and to
the next point at sea, every sea figure within 100 km of the landing site, a gear and logistics checklist and
questions in plain words (answered on the phone when there is no signal).

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Node 22+.

```powershell
# 1. build the web app (served by the API)
npm --prefix web ci
npm --prefix web run build

# 2. run API + web on http://127.0.0.1:8000
uv run --project api mita-api
```

Open <http://127.0.0.1:8000> for the app and <http://127.0.0.1:8000/docs> for the API.

### With Docker

```powershell
docker compose up --build
```

The app is on <http://localhost:8000>. Accounts and offline packages persist in the
`mita-state` volume. Set `MITA_SECRET_KEY` for stable logins across restarts (otherwise a random
key is generated at start).

### As an MCP server

```powershell
uv run --project api mita-mcp
```

Example client configuration:

```json
{
  "mcpServers": {
    "mita-ungkot": {
      "command": "uv",
      "args": ["run", "--project", "C:/path/to/mita-ungkot/api", "mita-mcp"]
    }
  }
}
```

A remote client can use the same tools at `https://<your-host>/mcp` (streamable HTTP, stateless).

The live server needs no key: `https://mitaungkot.muwahid.org/mcp`. Discovery for agents and registries: `/.well-known/mcp.json` (server card), `/.well-known/agent-card.json` (agent card), `/.well-known/api-catalog` (RFC 9727 API catalog pointing at `/openapi.json` and `/docs`) and `/llms.txt`.

### Android

```powershell
$env:VITE_API_BASE = "https://<your-host>"        # server the app calls when online
npm --prefix web run build -- --outDir dist-android
cd mobile; npm ci; npx cap sync android
# build in a Linux container (no local Android SDK needed):
docker run --rm -v "${PWD}:/work" -v mita-gradle:/root/.gradle -v mita-androidsdk:/sdk eclipse-temurin:21-jdk sh /work/build-apk.sh
```

The debug APK lands in `mobile/out/`. The app calls the API through Capacitor's native HTTP (`CapacitorHttp`), so it does not depend on CORS; the debug signing key is kept in the `mita-android` Docker volume so each build can update the one before.
Offline, the app serves the deterministic engine result from the downloaded package; the verified wording comes
from templates. The Android app can also carry its own language model for questions asked without signal
(MediaPipe LLM Inference, plugin `LocalModelPlugin.java`). On first start it checks the phone and offers only what
the phone can run:

| Model | File (GitHub release) | Size | Needs |
|---|---|---|---|
| Small: Qwen2.5 0.5B Instruct, q8 | `mita-small-qwen2.5-0.5b-q8.task` | 547 MB | Android 10 64-bit, RAM 4 GB, 1.5 GB free |
| Large: Qwen2.5 1.5B Instruct, q8 | `mita-large-qwen2.5-1.5b-q8.task` | 1.6 GB | Android 10 64-bit, RAM 6 GB, 3.2 GB free |

Both are Apache-2.0 (from the litert-community repos on Hugging Face), copied into the release by
`.github/workflows/models.yml` and checked against their SHA-256 on the phone. A phone below the small model's needs
is told the minimum specification. The model only words answers; whether to sail is always the engine's decision.

### Hosting

`compose.laptop.yml` runs the image with a Cloudflare tunnel. `deploy/boxlite/publish.py` puts the same
app on a BoxLite Cloud box that sleeps when idle and wakes on the next request.

### Tests

```powershell
uv run --project api pytest        # engine, harness, API, MCP (including a real stdio round trip)
uv run --project api ruff check api
npm --prefix web test              # geo, offline queue, i18n, boat, departure, gear, outlook, region, trip
```

## Configuration

All settings are environment variables with the `MITA_` prefix; see [.env.example](.env.example).
The optional LLM is any OpenAI-compatible endpoint (`MITA_LLM_BASE_URL`, `MITA_LLM_API_KEY`,
`MITA_LLM_MODEL`). Without it the verified template wording is used.

Optional outside services (Wellknown registry, Sandcovery sandbox) are described in [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md):
`MITA_WELLKNOWN_DISCOVERY`, `MITA_SANDBOX_VERIFY`, `WELLKNOWN_API_KEY`, `SANDCOVERY_API_KEY`.

## Accounts: three roles

| Role | Signs in at | Can do |
|---|---|---|
| **root** | `/admin` | choose the AI provider from a list (OpenAI, Anthropic, Google, Mistral, Groq, OpenRouter, Together, DeepSeek, xAI, NVIDIA, Ollama, any OpenAI-compatible), paste the key, test the connection and save it (encrypted, never shown again); create countries and their superadmins; see platform totals |
| **superadmin** | `/admin` | for their own country only: which interface languages are shown (Indonesian and English today) and the default; their end users; activity and data freshness |
| **end user** | the regular app | the fishing app (the one packaged as the Android APK); no admin access |

Sign-up always creates an end user. The root account cannot be created through the API:
`MITA_ROOT_PASSWORD=... mita-admin create-root EMAIL NAME`. For a local demonstration,
`mita-admin seed-demo` creates one account per role with random passwords written to the git-ignored
`data/demo-accounts.txt`. The provider chosen by root overrides the environment variables; the model still
only words answers the engine decided and the harness re-checks.

## Data and honest limits

- **Sources:** NOAA NCEI ETOPO 2022 (bathymetry, and land for every pack), NASA JPL MUR SST and NOAA
  CoastWatch/NESDIS (chlorophyll) via NOAA CoastWatch, Open-Meteo (marine and weather forecast),
  KKP PIPP (Indonesian landing sites) and OpenStreetMap (landing sites elsewhere). The Aceh pack also carries
  Natural Earth land polygons and OBIS species occurrences, used to set up its species profiles.
  Each layer's provider, dataset URL, fetch time and SHA-256 are in `manifest.json`; the server refreshes
  the packs every six hours.
- **Landing sites are checked against the sea.** A listed landing site more than 10 km from navigable water
  (an office address, or a lake port) is not offered as a start point; KKP's CP. Argawana is one.
- **Data ages are enforced, not hidden.** Sea temperature from the MUR analysis lags real time by a
  few days; when a required layer passes its limit the engine refuses to advise and says why. The
  connector re-fetches every six hours, but it cannot make the upstream newer than it is. Chlorophyll
  is now read from the Aqua MODIS 1-day product; gaps are filled from the eight-day mean, then from the monthly composite.
- **Other regions are environment-only.** Species and vessel profiles for the non-Aceh regions are
  starter values copied from Aceh; their manifest says `profile_status: unvalidated`.
- **On-phone model.** Its speed depends on the phone; it has been checked in the build and in a simulated
  phone check, not yet on a wide range of devices.
- **Fish places are not yet shown to beat chance.** A replay against public catch and occurrence records is in
  [docs/VALIDATION.md](docs/VALIDATION.md); the safety decision held up, the places did not beat random ones.
- **BMKG official warnings are not fetched automatically.** The BMKG maritime site blocks
  automated requests (Cloudflare), and this project does not try to get around that. Warnings are
  entered manually with a validity window (`POST /api/v1/marine/warnings`), and the BMKG sync
  endpoint reports the block as it is.
- **Not a safety certificate.** This is a decision aid built in 48 hours. It does not replace
  the weather service, a harbour master, or the skipper's judgement.

## Repository layout

```
api/    FastAPI app, engine, verification harness, MCP server, tests (uv, Python 3.12)
web/    React + TypeScript PWA (Vite)
mobile/ Capacitor wrapper and APK build script
deploy/ BoxLite deployment script
data/   data packs (read-only inputs); runtime state (database, packages) goes to git-ignored data/ locally, /app/state in Docker
```

## Hackathon note

Written during the hackathon window (11–13 Dec 2026) by a single participant. The application code in
this repository was rewritten for the event (see [docs/AUDIT.md](docs/AUDIT.md) for how an earlier
prototype with the same name informed the design). The committed Aceh pack was first built on 12 Dec
2026 with a pack-building tool from an earlier private project that is not part of this repository;
the connectors in `api/src/mitaungkot/connectors` re-fetch and rebuild packs from the public sources
and are what keeps a deployment current.
