# Engineering log (12–13 Dec 2026)

Short history of the changes that led to the final tested version. Times are local (WIB).

| Step | Change | Why |
|---|---|---|
| 1 | Application rewritten during the hackathon window: FastAPI engine, verification harness, React PWA, MCP server | core product |
| 2 | Connectors for satellite and forecast data (ERDDAP, Open-Meteo), per-layer provenance, 6-hourly refresh, seven Asia-Pacific regions | the data pack must not go stale; every layer records URL, SHA-256, time |
| 3 | Remote MCP over HTTP on the same server | reviewers can call the tools without installing anything |
| 4 | Hosting: laptop container behind a tunnel, plus a BoxLite microVM that wakes on request | the laptop cannot be on 24/7 |
| 5 | Android wrapper (Capacitor) building a debug APK | a phone install path for the end-user role |
| 6 | Independent cross-check engines (pyproj geodesy, Skyfield sun and moon, pint fuel) and a deterministic orchestrator with a trace; the harness rejects a "go" that an independent engine contradicts | confirm the engine's arithmetic with trusted libraries, not the engine itself |
| 7 | Hold-out ground-truth protocol: catch records stored outside the repository, manual comparison only | validate where fish are reported without leaking the answers to the system |
| 8 | Repository tidy: removed an unused Hugging Face script, corrected the provenance note | accuracy of the submission |
| 9 | One failing test found on the fresh run: the degraded-chlorophyll case relied on the bundled pack being old. Fixed by ageing a copy of the pack inside the test | the pack is now refreshed daily, so a test must not depend on its date |
| 10 | Account hierarchy: root (provider and key, countries, superadmins), superadmin (one country: interface languages and default, users, activity), end user (fishing app). Role stored on the user, sign-up always creates an end user, API keys encrypted at rest and never returned | per-country administration and a platform owner; the end-user role is the one packaged for Android |
| 11 | Final run: every test, the 9 scenarios and the three role logins repeated on the final code (files next to this one) | only the final tested version is kept |

## 13 Dec 2026

| Step | Change | Why |
|---|---|---|
| 12 | Seven-day outlook with the main cause of each no-go and its numbers; go days carry warnings (risks off the route, a rough season, a distant cyclone) | a fisher must see why, with data |
| 13 | Go / no-go rests on weather, a reachable fish place and real threats only; fuel aboard became a checklist item, a rough season and risks off the route became warnings, a cyclone blocks within 200 km | field logic from the owner: fuel is filled before leaving, distant hazards are warnings |
| 14 | A start on land gets no advice until a landing site is picked; notes for being away from the landing site or at it | nobody sails from a road |
| 15 | Route page per fish point, seven-day plan with boat and logistics checks, offline compass, sea conditions within 100 km (`/api/v1/conditions`) | trip preparation and navigation without signal |
| 16 | Android 1.2: phone check on first start and an on-phone model (MediaPipe LLM Inference, Qwen2.5 0.5B / 1.5B) for questions without signal; models in GitHub Releases with SHA-256 | answers at sea, only on phones that can run them |
| 17 | Landing sites more than 10 km from navigable water are left out (KKP lists CP. Argawana at an inland address) | a picked landing site must be on the water |
| 18 | Website opens on the front page with the APK and model downloads | visitors find the Android app |
| 19 | Blank screen on the first start of Android 1.2.1 fixed (the native bridge returns a listener handle, not a promise); a crash guard now shows a message instead of a blank page. Android 1.2.2 | found when the owner installed the APK on a phone |
| 20 | Full architecture page, docs brought up to date, fresh evidence in `2026-12-13/` | the submission must describe what is built |
| 21 | Independent review against the event brief: the MCP tools now apply the same cyclone and official-warning checks as the REST API (test added); `/` is the front page and `/dashboard` the app; Android 1.2.3 asks for location permission (1.2.2 could not use GPS); a slow first GPS fix is no longer called "not allowed"; docs corrected where they claimed more than the code (landing-site sources, Natural Earth and OBIS in the Aceh pack only, cyclone 200–400 km warning band) | claims must match the code |
| 22 | Android 1.2.4: API calls go through Capacitor's native HTTP (the BoxLite proxy adds its own CORS header next to the app's, two values the WebView refuses, so the app showed no landing site, sync or advice); the debug signing key is kept in a Docker volume so updates install over the previous version | found when the owner installed the APK on a phone |
| 23 | Second independent review (backend, web, Android). Fixed: only administrators register warnings or build regions; warning times need a zone and a bad row is skipped; the `as_of` test clock is ignored on a public server; warnings are checked over the trip and per outlook day; first web visit works offline; stale saved sea conditions say so; sign-in re-read when signal returns; one model download per file. Android 1.2.5. Open items listed in docs/REVIEW.md | production readiness, honestly stated |
| 24 | A phone that cannot run a model continues to the compass, sea page and saved plans; web requests end after 90 s instead of spinning; request text fields are length-limited; the submission states who pays and how it compares. Android 1.2.6 | reach on low-end phones, robustness |

## Known limits at this version

- The APK is debug-signed (sideloading). The on-phone model was checked in the build and with a simulated
  phone check; its speed depends on the phone.
- Interface languages today: Indonesian and English.
- Non-Aceh region packs use profiles that are not yet validated with local fishers.
- The AI provider test sends one short message to the chosen provider; no catch or user data is sent.
