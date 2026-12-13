# Public API, MCP and archive

Base URL: `https://mitaungkot.muwahid.org` (served from a BoxLite Cloud box behind a Cloudflare Worker; the box sleeps
when idle and wakes on the next request, so the first call after a quiet spell can take a few seconds).

Interactive reference: `/docs` (OpenAPI), machine-readable: `/openapi.json`.

## Calling the API as an outside party

The mobile app is treated like any other external client: it only uses the endpoints below.

| Caller | How | Limit |
| --- | --- | --- |
| Anonymous | nothing | 30 requests / minute / address |
| Signed-in person | `Authorization: Bearer <token>` | 90 / minute |
| Developer or app | `X-API-Key: mk_...` | set per key (default 120 / minute) |

Responses carry `X-RateLimit-Limit` and `X-RateLimit-Remaining`; over the limit you get `429` with `Retry-After`.
CORS is open (`*`) because credentials travel in headers, never cookies. On the hosted instance the BoxLite proxy answers CORS (it echoes the caller's origin), so the app's own header is switched off there.

```
curl -X POST https://mitaungkot.muwahid.org/api/v1/advice \
  -H "X-API-Key: mk_..." -H "content-type: application/json" \
  -d '{"origin":{"lat":5.578,"lon":95.323},"vessel":"perahu_5gt","lang":"en"}'
```

Public endpoints: `GET /api/v1/health`, `/packs`, `/packs/{name}`, `/packs/{name}/reference`, `/packs/{name}/basemap`,
`/conditions`, `/sky`, `/distance`; `POST /advice`, `/evidence`, `/outlook`, `/trip-plan`, `/ask`, `/route`, `/regions/at`.
Every `advice` response includes `archive_id`, the id of the stored record.

### Keys

Keys are issued by the root account only: `POST /api/v1/admin/api-keys {"name": "...", "rate_per_min": 120}`. The full key is
shown once; only its SHA-256 hash is stored. `GET /admin/api-keys` lists prefix, calls and last use;
`DELETE /admin/api-keys/{id}` revokes.

## MCP

Remote MCP (streamable HTTP) at `https://mitaungkot.muwahid.org/mcp` with the same tools as the local `mita-mcp`
(`plan_trip`, `data_freshness`, `route_between`, `distance_and_bearing`, ...).

```
claude mcp add --transport http mita-ungkot https://mitaungkot.muwahid.org/mcp
```

Checked against the live URL (initialize, tools/list, tools/call `plan_trip`); MCP answers are archived with source `mcp`.

## History, context and the archive

Every advice answer (web, API key, MCP, saved-mission replan) is archived with: the request (position rounded to about
100 m), the decision, the verification status and receipt counts, the age and status of each data layer, a SHA-256 of
the evidence, and the full outcome (compressed) so any answer can be re-opened and re-checked.

* A person: `GET /history`, `GET /history/{id}` (full outcome), `POST /history/{id}/context` and
  `POST /history/mission/{mission_id}/context` (a note and tags: what they knew that the data did not), `DELETE /history/context/{note_id}`.
  Only the owner can read their entries.
* Administrators: `GET /admin/archive/stats?days=30` (by source, decision, zone, verification, stale layers, per day),
  `GET /admin/archive`, `GET /admin/archive/export.jsonl[?full=true]` for analysis offline. A superadmin sees only their country.

The archive lives in the box's SQLite file on its persistent disk, so it survives idle stops and redeploys.

## Baseline ("what is normal here this week")

`GET /api/v1/baseline` lists what is stored. `GET /api/v1/baseline/{pack}/{variable}?lat=&lon=&on=YYYY-MM-DD[&value=]`
(`variable`: `sst`, `chlorophyll`, `sea_level`, `wind`, `wave_height`, `rain`) returns the usual range for the cell and week (mean, 10/50/90th percentile,
years covered, sample count, source and licence); with `value` it also returns the z-score and `below_normal` / `normal` /
`above_normal`. The MCP tool `baseline_lookup` does the same. See `INFRASTRUCTURE.md` for how it is built.

## Backups (root)

`GET/POST /api/v1/admin/backups`, `GET /api/v1/admin/backups/{name}`: list, take one now, download one. The box also takes
one every day and keeps 14. `deploy/boxlite/pull_backup.py` copies the newest off the box.

## Rules worth knowing

- Times must carry a zone (`Z` or an offset). A departure time without one is read as UTC; a warning without one is refused.
- `as_of` (a test clock) is ignored on a public server; it is honoured only when the operator sets `MITA_ALLOW_AS_OF`.
- Registering an official warning, a BMKG fetch and building a region need an administrator account.
- An official warning stops a trip when it is in force at any time between departure and 18 hours later.
