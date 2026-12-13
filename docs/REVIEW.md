# Independent review of this build (13 Dec 2026)

Before submission the code was read by independent reviewers (backend; web and Android; documents against code)
with one instruction: find what is wrong. This page records what they found, what was fixed the same day, and
what a production release still needs.

## Found and fixed

| Finding | Risk | Fix |
|---|---|---|
| Any signed-up user could register an official warning, start a BMKG fetch or build a region | one account could stop every trip in a region, or spend the data quota | administrators only (`AdminDep`); test added |
| A warning stored with a time that has no zone broke every advice call for that region | one bad row, advice down | warning times must carry a zone; an unreadable stored row is skipped |
| The `as_of` test clock was accepted from anyone | moving the clock switched off the data-age, warning and cyclone checks | ignored unless the server sets `MITA_ALLOW_AS_OF` (tests only); test added |
| Warnings were checked at "now" only | a warning starting tomorrow did not stop tomorrow's trip; the outlook applied a warning to today only | checked over the trip (departure + 18 h) and per day of the outlook; test added |
| MCP `plan_trip` and `risk_points` skipped the cyclone and warning checks | an agent could get a "go" the app would refuse | same inputs as the REST API; test added |
| Departure time without a zone was read as server-local time | sea state checked for the wrong hours | read as UTC |
| First web visit was not usable offline (script and styles not stored) | blank page at sea after one visit | the service worker stores them on install; a missing script no longer comes back as HTML |
| Saved sea conditions could read "Today" days later, with no notice | a stale forecast shown as current | a saved-copy notice when older than 3 h; "Today" only on the real date |
| Sign-in state was read once, at start | an app opened at sea could not sync ashore until restarted | read again when the signal returns |
| Android: no location permission, API calls refused (two CORS headers from app and proxy), a new signing key per build, two downloads of one model could run together | no GPS, no data, updates not installable, failed checksums | permissions added, native HTTP, signing key kept, one download per file |
| A phone that cannot run a model was stopped at the phone check; web requests had no time limit; request text fields had no length cap; device backup could carry the sign-in token; a rejected token was kept | no compass or saved plans on low-end phones, endless spinners, oversized prompts, token exposure | the app continues without a model, requests end after 90 s, fields are bounded, `allowBackup` is off, a rejected token is dropped |
| Documents claimed more than the code in five places | a reader misled | corrected (landing-site sources, Natural Earth and OBIS in the Aceh pack only, cyclone 200–400 km band, runtime state location, baseline variables) |

## Next for a production release

**Safety logic**

- The wave and wind **forecast has no age limit** of its own (sea temperature and chlorophyll do). If refresh failed
  for days, an old forecast would still be used. The six-hourly refresh makes this unlikely, not impossible.
- When the **cyclone feed is down** the answer does not lose confidence; the outage is only in the trace.
- Sea state is sampled at **route waypoints**; a long straight leg is judged at its ends.
- The harness checks distances and fuel in the wording; wave and wind figures in free text are not checked. The
  `/ask` answer check is lighter than the advice check (numbers must appear in the outlook, banned phrases).

**Security and abuse**

- Rate limiting is per IP in memory and trusts `X-Forwarded-For` (needed behind the hosting proxy); `/mcp`,
  `/regions/at`, login and sign-up are not rate-limited.
- No token revocation or password change. The APK is debug-signed, not a store release build.
- Internal error text can appear in a response trace.

**Android and offline**

- Model download cannot resume and stops when the app is put in the background; a loaded model is not released
  under memory pressure; the phone check uses total, not free, RAM.
- Not tested on a range of real phones. No component, service-worker or Java tests; the 38 web tests cover logic.

**Evidence**

- No field trial. Habitat envelopes outside Aceh are not validated with local fishers. See VALIDATION.md.
