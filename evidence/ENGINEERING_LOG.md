# Engineering log (12 Dec 2026)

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

## Known limits at this version

- The Android APK on the GitHub release was built before step 10; it is rebuilt after the web app is final.
- Interface languages today: Indonesian and English.
- Non-Aceh region packs use profiles that are not yet validated with local fishers.
- The AI provider test sends one short message to the chosen provider; no catch or user data is sent.
