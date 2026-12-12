# Outside services: Wellknown and Sandcovery

Both are optional, off by default, and neither can change a go/no-go on its own authority. They map to the
event's flow **Reason → Connect → Act → Prove**; every trace step in an answer carries its `phase`.

| Phase | Step in the trace | Service |
| --- | --- | --- |
| Reason | `data_freshness`, `official_warnings`, `engine_evidence` | local engine |
| Connect | `registry_discovery` | **Wellknown** |
| Act | `wording_and_verification` | wording model + harness |
| Prove | `cross_check`, `sandbox_verify` | pyproj, Skyfield, pint, **Sandcovery** |

## Wellknown (registry of agents and MCP servers)

* **Find.** `MITA_WELLKNOWN_DISCOVERY=true` adds a lookup per data need (marine forecast, sea surface
  temperature, chlorophyll) using `GET /api/v1/search?status=live`. Results are cached for ten minutes and run in
  parallel, so a trip question waits on the registry at most once per window. The result is returned as
  `registry` next to the answer and is **never placed in the evidence the wording model sees**: text from a
  third-party registry must not be able to steer an answer. A discovered tool would still have to pass the same
  engine and harness checks before any of its numbers reached a fisher; today none are used.
* **Publish.** Root can list our own MCP server (`/mcp`) from the admin screen ("Layanan luar"). The manifest is
  built from the real MCP tools (a test checks that every advertised skill exists). The registry records it as
  unverified until the owner claims it.
* Key: `WELLKNOWN_API_KEY` (read scope is enough for discovery).

## Sandcovery (isolated sandboxes)

* `MITA_SANDBOX_VERIFY=true` adds a third, independent cross-check. A self-contained, standard-library-only
  script runs in a fresh sandbox, re-derives the route length (Vincenty on WGS84) and the fuel figure from the
  vessel's burn rates, and the results are written as receipts that name the sandbox id and the hash of its output.
  The engine is spherical, the second engine is pyproj, the third shares no code or process with either.
* A disagreement is handled like any other: the harness refuses a "go" that rests on it.
* No key, no credit, no capacity or a script failure is reported as `unavailable` in the trace and the answer is
  unchanged. The sandbox is destroyed in a `finally` block; Sandcovery also destroys it at its TTL (120 s).
* Key: `SANDCOVERY_API_KEY` (an `ak_…` key from the Sandcovery dashboard).

## Tests

`api/tests/test_integrations.py` runs the sandbox script on this machine's Python (agreement with the engine),
checks that a contradicting sandbox blocks a "go", that a missing key or registry outage leaves the answer
unchanged, and that the sandbox is destroyed after a failed command. `evidence/live_wellknown.py` runs the real
registry through the real pipeline (output in `evidence/2026-12-12/live-wellknown.json`).

Live result (12 Dec 2026): a real sandbox on provider `ec2` re-derived 10 of 10 figures in agreement with the engine; combined with the two local engines 45 of 45 receipts agree (`evidence/live_sandcovery.py`, `evidence/2026-12-12/live-sandcovery.json`).
