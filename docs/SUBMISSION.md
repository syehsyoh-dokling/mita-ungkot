# Submission form text

Ready-to-paste text for the event's submission form (limits from the platform's submission guidelines).

## Project title (≤ 80 characters)

Mita Ungkot: verified, offline fishing-trip advisor for small-scale fishers

## Short description (≤ 280 characters)

Public sea data turned into a verified go-or-postpone answer for small-scale fishers. A server agent plans and checks the trip; a phone agent the fisher chooses answers offline at sea. One self-updating MCP server gives any agent the same tools.

## Long description (≥ 100 words)

**The idea: public data, turned into an AI answer that reaches the last person who needs it.** Governments and
space agencies already publish what a fisher needs to know: satellite sea temperature and chlorophyll (NASA,
NOAA), depth, sea level, wave and wind forecasts, cyclone alerts, official warnings and the registers of landing
sites. Almost none of it reaches a small boat before dawn. Mita Ungkot is the agent that carries it there.

Small-scale fishers decide every morning whether to go out, where, and how far, with a phone that loses signal
a few kilometres from shore. A wrong guess costs fuel, a day's income or a life.

**What makes it different**

1. **Two agents working as a pair: one on the server, one the fisher chooses for the phone.** The server agent
   has the live data and the heavy tools: it finds fish habitat within the boat's reach, routes around land,
   checks the sea along the route against the boat's limits, and gives a seven-day go or postpone outlook with
   the reason in numbers. The phone agent is a small language model the fisher picks by what the phone can run
   (Qwen2.5 0.5B or 1.5B; the app checks RAM, storage and CPU first). It answers at sea with no signal, from the
   plan and sea conditions the server agent prepared before leaving. Ashore they sync again. Neither works alone
   as well as the two together.
2. **The model never gets the last word.** A deterministic engine decides; a language model only words the
   answer. A harness checks the wording against the evidence, and independent engines re-derive the key figures:
   pyproj (distance, bearing), Skyfield (sun and moon), pint (fuel) and a Sandcovery sandbox (route length and
   fuel, in code that shares nothing with the engine). A "go" that any of them contradicts is refused, and every
   refusal says why.
3. **An MCP server that stays current by itself.** The same engine is public as 9 MCP tools (listed on
   Wellknown, no key). Its data packs are rebuilt from the official sources every six hours, with source URL,
   fetch time and SHA-256 per layer, so any other agent that calls it plans on today's sea, not on a snapshot
   from the day it was built. New coasts are added as data packs, without changing the tools.
4. **Built for the place it is used.** Offline compass to the landing site and the fish points, sea conditions
   saved for the trip, Indonesian and English, landing sites checked to be on navigable water, and the fisher,
   not the agent, makes the final decision after reading each caveat.
5. **Wide by design.** One engine, many coasts: 16 coasts in six countries and 347 landing sites today, all from
   public sources. The same pattern (public data, verified agent, offline companion, open MCP) fits other
   services people need where signal is poor.

Everything is live: the web app, the Android app with its models, the MCP endpoint and the public repository,
and the running site can be proven byte-identical to the code.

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

## Who uses it, who pays, and why it wins

**The fisher never pays.** The app and the MCP server are free and open (MIT), because the data is public and the
person who needs the answer is the one least able to pay for it.

| Who pays | For what | Why they would |
|---|---|---|
| Fisheries agencies and local governments | a country or province workspace: their own landing sites, languages, official warnings, and the anonymous trip statistics (where boats went, what they caught, how much fuel) | safer trips and fuel saved are their own targets; today they publish the data but cannot deliver it to a boat |
| Cooperatives, NGOs and development programmes | a pilot for their members with catch logging and calibration | a measurable result per trip: fuel, hours at sea, catch |
| Insurers and lenders to small boats | the verified record: was the trip advised, were the limits respected | cheaper risk assessment for boats that have no paperwork |
| Developers of other agents | the hosted MCP and API with a key and a rate tier | today's sea, a safe route and a go or postpone answer, without building a data pipeline |

**Against what exists.** Weather apps show the sea but do not decide. Fishing-ground maps show a zone but not whether
this boat can reach it and come back on its fuel, around land, in tomorrow's waves. Chat assistants answer fluently
and cannot be checked. Mita Ungkot is the only one of the four that gives one answer, shows the numbers behind it,
has independent engines confirm them, refuses when they disagree, and still answers when the signal is gone.

**Path to scale.** One engine already serves 16 coasts in six countries from public sources; a new coast is a data
pack, not new code. The step after the hackathon is a cooperative pilot with logged catches (docs/ADOPTION.md), which
is also what turns the habitat score from a model into a measured one.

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
| Slides (PDF) | [submission/Mita-Ungkot-slides.pdf](submission/Mita-Ungkot-slides.pdf) (11 slides, 16:9; source [submission/slides.html](submission/slides.html)) |
| Cover image (16:9) | [submission/cover.png](submission/cover.png) (1920 × 1080) |
| Demo video | still to record: MP4 or WebM, up to 5 minutes and 300 MB, uploaded (a link cannot replace it) |

Screens in the slides are from the live site on 13 Dec 2026 (Lampulo, Aceh; position set to the harbour) in
`submission/shots/`.
