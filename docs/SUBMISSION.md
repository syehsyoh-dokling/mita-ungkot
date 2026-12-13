# Submission form text

Ready-to-paste text for the event's submission form (limits from the platform's submission guidelines).

## Project title (≤ 80 characters)

Mita Ungkot: verified, offline fishing-trip advisor for small-scale fishers

## Short description (≤ 280 characters)

A fishing-trip agent for small-scale fishers: go or postpone with the reason in numbers, fish within the
boat's reach, a route around land, the sea checked. Key figures re-derived by independent engines. Works offline
on Android with an on-phone model.

## Long description (≥ 100 words)

Small-scale fishers decide every morning whether to go out, where, and how far, often with a phone that loses
signal a few kilometres from shore. A wrong guess costs fuel, a day's income or a life.

Mita Ungkot answers that question as an agent whose numbers can be trusted. A deterministic engine reads
satellite sea temperature and chlorophyll, depth, sea level, and wave, wind and rain forecasts. From these it
finds fish habitat within the boat's reach, routes around land and shallows, and checks the sea along the route
against the boat's limits. It then gives a seven-day go or postpone outlook. Every postponed day says why, with
data: no fish place within reach, a hazard on every route, a cyclone within 200 km, or an official warning.
Risks off the route come back as warnings with distance and direction.

A language model only words the answer. A harness checks every number against the evidence, and independent
engines re-derive the key figures: pyproj geodesy (distance, bearing), Skyfield ephemeris (sun and moon), pint
units (fuel), and a Sandcovery sandbox (route length and fuel, in code that shares nothing with the engine). A
"go" that any of them contradicts is refused.

At sea the Android app keeps working without signal. It has a compass that points to the landing site on land
and to the next fish point at sea, the sea conditions within 100 km, the saved plan, and an on-phone language
model. On first start the app checks the phone and offers only the model it can run.

The same engine is a public MCP server (9 tools, listed on Wellknown), so any agent can plan a verified trip.
It covers 16 coasts in six countries, with 347 landing sites from KKP (Indonesia) and OpenStreetMap.

## Track

Select **Track 01: Specialized AI Agents** in the form (one track per submission; both compete for the same
prizes). The project also delivers Track 02 and the Human+Tech Week brief; say so in the long description:

| Brief item | Where it is met | Proof |
|---|---|---|
| Track 01: agent for a defined industry, depth and reliability over generality | Fishing-trip advisor for small-scale fishers: plan, verify, refuse when unsafe | `evidence/2026-12-13/scenarios.md` (go answers cross-checked, 5 deliberate no-go cases) |
| Track 02: MCP server / API that extends agents | 9 MCP tools + 2 resources at `/mcp` (no key), REST API with keys, `.well-known` cards, `llms.txt` | `evidence/2026-12-13/live-mcp.json` (an MCP client calling the live server) |
| Track 02: show use by an agent | Same live MCP call log; stdio round trip in the test suite | `api/tests` (MCP tests), README "As an MCP server" |
| Reason → Connect → Act → Prove | Engine decides, connectors fetch live sources, plan + navigation, harness and independent cross-check return receipts | docs/ARCHITECTURE.md request flow |
| Human+Tech: defined human need | Daily go / no-go decision of small-scale fishers, often without signal at sea | README intro |
| Human+Tech: preserves human agency | Advice only; the fisher reads and ticks each caveat and decides; the decision is stored | docs/ADOPTION.md "Human oversight built in" |
| Human+Tech: trust, accountability, consent | Every number re-derived by independent engines, refusals explain why, every advice archived | docs/ARCHITECTURE.md, docs/AUDIT.md |
| Human+Tech: improvement over existing approaches | One verified answer with fuel, route around land, sea along the route and a 7-day reason, offline at sea | docs/VALIDATION.md (honest limits included) |
| Human+Tech: realistic adoption path | Cooperative pilot, ground-truth logging, calibration, per-country superadmin | docs/ADOPTION.md |
| Sponsor: Wellknown | Listed live as `mita-ungkot`; the app also discovers tools through Wellknown | docs/INTEGRATIONS.md, `evidence/2026-12-12/live-wellknown.json` |
| Sponsor: Sandcovery | Cross-check figures re-derived in a real Sandcovery sandbox | `evidence/2026-12-12/live-sandcovery.json` |
| Sponsor: BoxLite | The live demo runs on BoxLite Cloud; `deploy/build_info.py verify` proves it equals the repo | deploy/boxlite/, docs/INFRASTRUCTURE.md |

## Tags

AI agents, MCP, fisheries, maritime safety, offline-first, on-device AI, verification, climate and ocean data,
Human+Tech, Android.

## Technologies (tools, models, APIs)

FastAPI, Python 3.12, SQLAlchemy, SQLite, React, TypeScript, Vite, PWA, Capacitor (Android), MediaPipe LLM
Inference, Qwen2.5 0.5B / 1.5B Instruct (LiteRT), NVIDIA NIM (Nemotron 3.5 Bolt, Nemotron 3 Ultra), Model
Context Protocol (MCP), Wellknown, Sandcovery, BoxLite, Cloudflare Workers, GitHub Actions, NOAA CoastWatch
ERDDAP, NASA MUR SST, Aqua MODIS, NOAA ETOPO 2022, Open-Meteo, GDACS, BMKG, KKP PIPP, OpenStreetMap, OBIS,
Natural Earth, pyproj, Skyfield, pint, xarray, NumPy.

## Links

| Field | Value |
|---|---|
| Public repository | https://github.com/syehsyoh-dokling/mita-ungkot |
| Live demo | https://mitaungkot.muwahid.org (platform: BoxLite, behind Cloudflare) |
| Android APK | https://github.com/syehsyoh-dokling/mita-ungkot/releases/latest/download/mita-ungkot-debug.apk |
| MCP endpoint | https://mitaungkot.muwahid.org/mcp |

## Files to upload

| Form field | File |
|---|---|
| Slides (PDF) | [submission/Mita-Ungkot-slides.pdf](submission/Mita-Ungkot-slides.pdf) (10 slides, 16:9; source [submission/slides.html](submission/slides.html)) |
| Cover image (16:9) | [submission/cover.png](submission/cover.png) (1920 × 1080) |
| Demo video | still to record: MP4 or WebM, up to 5 minutes and 300 MB, uploaded (a link cannot replace it) |

Screens in the slides are from the live site on 13 Dec 2026 (Lampulo, Aceh; position set to the harbour) in
`submission/shots/`.
