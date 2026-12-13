# Where things live

Status as of 13 Dec 2026. The whole system on one page: [ARCHITECTURE.md](ARCHITECTURE.md). "Now" is what is deployed; "Should be" is the recommended layout.

## Map

| Thing | Now | Should be | Why |
| --- | --- | --- | --- |
| Source code, docs, evidence | GitHub (`syehsyoh-dokling/mita-ungkot`) | same | versioned, public |
| Web app + API + MCP | BoxLite box `mita-ungkot` (1 vCPU, 2 GiB, 8 GB disk, sleeps when idle) | same | pay only while awake |
| Public name, TLS, edge | Cloudflare Worker `mitaungkot-proxy` on `mitaungkot.muwahid.org` | same | BoxLite custom domains need a paid plan |
| Accounts, missions, trip logs, advice archive, API keys, settings | SQLite file on the box disk | **Postgres** once there is more than one writer or more than demo traffic; SQLite on the box stays as a cache | one disk is one failure; SQLite is fine for one process only |
| Current data packs (about 3 MB: last days of SST, chlorophyll, forecasts) | box disk, refreshed every 6 h from NOAA ERDDAP / Open-Meteo | same | small, rebuilt from sources |
| Long history (20+ years) | **built**: raw yearly NetCDF under `state/baseline` on the box disk (about 17 MB for Aceh) + weekly statistics in the database | same until a region needs more than a few GB, then raw years move to object storage | see below |
| Language model (wording only) | external provider chosen by root in the admin screen; key encrypted in the database | same; optional small open model served from a GPU Space | the box has no GPU |
| Engines (route, fuel, habitat, checks) | in the repo (deterministic code) | same | they are code, not weights |
| On-phone model weights | GitHub Release assets (Qwen2.5 0.5B and 1.5B, copied from Hugging Face by a workflow, SHA-256 checked) | same | free hosting up to 2 GB per file; the phone downloads them once |
| APK | GitHub Release asset | same, plus the web front page and download page | |
| MCP listing | Wellknown (`mita-ungkot`, live) | same | lets other agents find `/mcp` |
| Sandbox cross-check | Sandcovery | same | third, independent check of distance and fuel |
| Secrets | `.env` (laptop, git-ignored), `state/secret` on the box | a secret manager if more than one person deploys | |
| Backups | **built**: nightly verified, compressed SQLite backup on the box (14 kept) + `deploy/boxlite/pull_backup.py` copies one off the box | also push the pulled copy to private object storage | an on-box copy survives mistakes and bad deploys, not the loss of the disk |

## Twenty years of reference data

Goal: the engines compare today with a long baseline (is this SST or chlorophyll unusual for this cell and week?).
Do not copy the source archives; copy **only the variables the calculation uses, for the region, at the resolution it uses**.

What is built (`api/src/mitaungkot/baseline.py`, endpoints `/api/v1/baseline`, admin `/admin/baseline`, MCP tool `baseline_lookup`):

1. Variables now: SST (NOAA OISST v2.1, daily from 1981), chlorophyll-a (Aqua MODIS 8-day from 2003, two ERDDAP datasets joined at March 2022), sea level anomaly (altimetry, only from 2017 in this source, so about 10 years). Wind, waves and rain are not in yet: add a variable only when an engine reads it.
2. Region: the pack's bounding box (Aceh now), at 0.25 degrees (the 4 km chlorophyll grid is thinned to match). Measured size for Aceh: 8.9 MB (SST, 24 years) + 1.8 MB (chlorophyll) + 6.7 MB (sea level) of raw files. This is far smaller than a 0.05-degree daily copy would be (hundreds of MB per variable), and is enough for a "what is normal this week" reference.
3. Two layers:
   * **Raw**: one compressed NetCDF per variable and year under `baseline_dir` (`state/baseline` on the box). Safe to lose; re-downloadable.
   * **Statistics** in the database (`baseline_stats`, `baseline_meta`): per cell and per week of the year, mean, standard deviation, 10/50/90th percentile and sample count, smoothed over the neighbouring weeks. Calculations read these with no network.
4. Provenance: every raw year records its steps, size and SHA-256 in the metadata, with the provider, licence and dataset ids; a lookup returns them.
5. Rebuild, do not edit: statistics are recomputed from the raw years, so a fix needs no new download. A weekly job refreshes the current year (`MITA_BASELINE_REFRESH_INTERVAL_SEC`).
6. Use: every advice answer carries `baseline` (the usual range at the origin for the departure week), kept outside the verified evidence; the public endpoint and the MCP tool also take an observed value and return its z-score and whether it is below, within or above the usual range. A coastal cell with too little data borrows the nearest valid cell within 0.5 degree and says so (`nearest_valid_cell`).
7. The engines use the baseline in one place: a forecast of waves or wind above the 90th percentile of past years for that place and week, and already near the vessel limit, makes the zone "rough for the season": a warning shown with the advice, not a no-go, since the sea is still within the boat's limits. Sea and chlorophyll temperature comparisons are shown as context only. The rule is conservative and not tuned on field outcomes.

Sources and what to check first:

* NASA Earthdata / OB.DAAC (chlorophyll, SST), Copernicus Marine (SLA, currents, waves reanalysis), NOAA ERDDAP (no login): free, need an account for some, and each states its own licence.
* ERA5 (wind, waves) through the Copernicus climate store covers 1940 onward.

Sizing and hosting choices (these cost money or need a card on file, so they are your call):

* The box has 8 GB of disk, shared with the virtualenv, the database and the packs. Raw history does not belong there.
* Cloudflare R2 (10 GB free tier, no egress fees) or a Hugging Face dataset repo (free, private option, versioned) both fit a few GB. R2 is better for read-heavy access from the box; a HF dataset is better for sharing the dataset itself.
* The derived statistics table is small enough for the box database or a free Postgres tier.

## Models

* The only "model" at request time is the wording model. It is an outside API (provider, base URL and model are set by root and the key is stored encrypted). The numbers never come from it: engines compute, independent engines re-derive, the harness checks.
* If a model of our own is trained (for example a habitat model or a small language model), its weights go to Hugging Face, and the box downloads a pinned revision at start. BoxLite does not train or host GPU models.
* Anything a model produces is a candidate until the same engine and harness checks pass.

## Known gaps

* Single box, single disk: backups exist and can be pulled off the box, but nothing pulls them automatically yet. Run `deploy/boxlite/pull_backup.py` from a machine you keep (needs the root login in the environment), or schedule it.
* Restore: stop the app, then `mita-admin restore FILE` (verifies the copy first), then start it.
* In-memory rate limiting resets on restart and is per process.
* Baseline: sea level covers about 10 years only (the satellite record available here); wind, rain and wave history come from ERA5 and ECMWF reanalysis through Open-Meteo on a 1-degree point grid (non-commercial use, attribution kept in the API), so they are coarser than the satellite layers.

## Wording model (production)
- NVIDIA NIM (OpenAI-compatible): `nvidia/nemotron-3.5-bolt-e4b` first, chosen on 12 Dec 2026 by running the real harness on the same trip in Indonesian and English (fast, valid after one retry in both languages). When it errors, `nvidia/nemotron-3-ultra-550b-a55b` is tried next (`MITA_LLM_FALLBACK_MODELS`).
- Each call has a 40 s limit. After a model error the deterministic template words the answer for the rest of that request, so a slow provider never holds the fisher up.
- The model only words the answer. If its output fails any of the checks, the verified template wording is shown instead.
- The key lives in the git-ignored `.env`, is copied to the box as `/app/state/outside.env` (mode 600) at deploy, and is never in the repository or the bundle.
- Free-tier limits of the NIM account apply; the template path keeps the service working if the model is unreachable.
