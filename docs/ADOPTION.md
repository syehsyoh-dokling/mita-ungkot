# Adoption pathway

Who can use Mita Ungkot after the hackathon, what they need, and what is not yet proven. Written 12 Dec 2026.

## Who it is for

| Who | How they use it | What they need |
|---|---|---|
| Small-scale fishers (perahu, 5 GT class) | Android app or the web app: plan a trip, save the plan, compass and on-phone answers offline at sea, log catch, sync ashore | A phone with GPS (Android 10 64-bit, 4 GB RAM for the on-phone model); coverage only while preparing |
| Fishing cooperatives and port offices | Same app on shared devices; the superadmin role for a country sees the archive of advice given | A person to act as country superadmin |
| Developers and other agents | REST API with a key, or the MCP endpoint (`/mcp`, listed on Wellknown) | Nothing for read-only MCP; a free key for higher limits |

## Human oversight built in

- The system only advises. Before navigation opens, the fisher reads each caveat, ticks it, and decides to go or stay.
  That decision is stored with the plan hash and the caveats acknowledged, and synced as a trip event.
- A plan that failed a safety check cannot be started from the app.
- Every answer carries its evidence, the checks that passed, and an independent cross-check with receipts. A refusal explains why.
- Every advice given is archived (summary, outcome, caller), so a mistake can be traced afterwards.

## Steps to real use

1. **Pilot with one cooperative** (Aceh pack exists): 5–10 boats for a season, advice compared with what skippers decide and what the sea did.
2. **Record ground truth.** The app already logs catch and arrivals; add a one-tap "sea was rougher / calmer than advised" at sync time.
3. **Calibrate** the habitat envelopes and the season rule using those records. Until then both are conservative and unvalidated.
4. **Validate the other regions.** Packs exist for 16 coasts; each needs its species and vessel profiles checked with local fishers, then a country superadmin.
5. **Local official sources.** Warnings from the national weather service are not fetched automatically; they can be added as a connector once a permitted feed exists.

## What is not proven

- No field trial yet; no in-situ wave record near Aceh; margins (waves 0.7, wind 0.95 of the vessel limit) were set on reanalysis, see VALIDATION.md.
- Habitat envelopes for some species are starter values.
- The long-history baseline is context plus one rule (a forecast above the 90th percentile of past years for that place and week, and already near the vessel limit, is shown as a warning). It was not tuned against outcomes.
- The hosted instance is a free-tier box that sleeps when idle and wakes in seconds.

## Costs

Hosting is free-tier; data sources are keyless public archives (NOAA ERDDAP, Open-Meteo for non-commercial use, attribution kept in the API). A wording model is optional; without one, a deterministic template writes the answer.
