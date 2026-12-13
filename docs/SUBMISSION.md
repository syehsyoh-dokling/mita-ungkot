# Submission form text

Ready-to-paste text for the event's submission form (limits from the platform's submission guidelines).

## Project title (≤ 80 characters)

Mita Ungkot: verified, offline fishing-trip advisor for small-scale fishers

## Short description (≤ 280 characters)

A fishing-trip agent that says go or postpone with the reason in numbers, finds fish within the boat's reach,
routes around land and checks the sea. Every number is verified by independent engines. Works offline on
Android with an on-phone model.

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
engines (pyproj geodesy, Skyfield ephemeris, pint units and a Sandcovery sandbox) re-derive distance, bearing,
sun and fuel. A "go" that any of them contradicts is refused.

At sea the Android app keeps working without signal. It has a compass that points to the landing site on land
and to the next fish point at sea, the sea conditions within 100 km, the saved plan, and an on-phone language
model. On first start the app checks the phone and offers only the model it can run.

The same engine is a public MCP server (9 tools, listed on Wellknown), so any agent can plan a verified trip.
It covers 16 coasts in six countries, with 347 landing sites from KKP (Indonesia) and OpenStreetMap.

## Track

Track 01: Specialized AI Agents.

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

## Still to attach by hand

- Video: MP4 or WebM, up to 5 minutes and 300 MB, a demo or pitch (a link cannot replace the upload).
- Slides: PDF up to 50 MB, if the form asks for them.
- Cover image (optional, 16:9).
