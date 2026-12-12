# Where things live

Status as of 12 Dec 2026. "Now" is what is deployed; "Should be" is the recommended layout.

## Map

| Thing | Now | Should be | Why |
| --- | --- | --- | --- |
| Source code, docs, evidence | GitHub (`syehsyoh-dokling/mita-ungkot`) | same | versioned, public for the hackathon |
| Web app + API + MCP | BoxLite box `mita-ungkot` (1 vCPU, 2 GiB, 8 GB disk, sleeps when idle) | same | pay only while awake |
| Public name, TLS, edge | Cloudflare Worker `mitaungkot-proxy` on `mitaungkot.muwahid.org` | same | BoxLite custom domains need a paid plan |
| Accounts, missions, trip logs, advice archive, API keys, settings | SQLite file on the box disk | **Postgres** once there is more than one writer or more than demo traffic; SQLite on the box stays as a cache | one disk is one failure; SQLite is fine for one process only |
| Current data packs (about 3 MB: last days of SST, chlorophyll, forecasts) | box disk, refreshed every 6 h from NOAA ERDDAP / Open-Meteo | same | small, rebuilt from sources |
| Long history (20 years) | not stored yet | **object storage** (Parquet/Zarr) + a small table of derived statistics in the database | see below |
| Language model (wording only) | external provider chosen by root in the admin screen; key encrypted in the database | same; optional small open model served from a GPU Space | the box has no GPU |
| Engines (route, fuel, habitat, checks) | in the repo (deterministic code) | same | they are code, not weights |
| Model weights, if any | none in the repo | **Hugging Face Hub** (model repo, private or public) | weights are large and versioned; BoxLite is only the runtime |
| APK | GitHub Release asset | same, plus the web download page | |
| MCP listing | Wellknown (`mita-ungkot`, live, unverified) | claim it with the owner account | |
| Sandbox cross-check | Sandcovery trial key | same | |
| Secrets | `.env` (laptop, git-ignored), `state/secret` on the box | a secret manager if more than one person deploys | |
| Backups | none | nightly SQLite `.backup` copied to private object storage | the only copy of accounts and the archive is one disk |

## Twenty years of reference data

Goal: the engines compare today with a long baseline (is this SST or chlorophyll unusual for this cell and week?).
Do not copy the source archives; copy **only the variables the calculation uses, for the region, at the resolution it uses**.

1. Variables: SST, chlorophyll-a, sea-surface height / currents, wind, wave height and period, rain. Add a variable only when an engine reads it.
2. Region: the active pack's bounding box (Aceh now); one folder per region.
3. Resolution: the pack's own grid (about 0.05 degrees) at daily steps. Weekly means are enough for chlorophyll (cloud gaps).
4. Two layers:
   * **Raw series** as Zarr or Parquet, one file per variable and year, in object storage. For the Aceh box (about 200 x 200 cells) one variable for twenty years is roughly 0.3 to 0.6 GB compressed, so a handful of variables is a few GB.
   * **Derived statistics** in the database: per cell, per day of year, per variable, the mean, standard deviation and 10/50/90 percentiles. That is about 366 x cells x variables rows (tens of MB) and is all the engines need at request time.
5. Provenance: keep the source URL, fetch time and SHA-256 for every file (the `MarineSnapshot` table already does this for current data), so any number can be traced.
6. Rebuild, do not edit: statistics are recomputed from the raw layer by a script, so a bug fix does not need a new download.

Sources and what to check first:

* BMKG (open data, marine weather, wave and wind forecasts): archive depth is short for forecasts, so a long baseline needs the reanalysis below. Check the terms of use and required attribution before redistributing.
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

* Single box, single disk, no backup: add the nightly backup before real users.
* In-memory rate limiting resets on restart and is per process.
* The 20-year layer is designed above but not built.
