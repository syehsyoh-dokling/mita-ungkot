# Validation against reported catches (hold-out ground truth)

The app's own checks (harness and cross-check receipts) prove that an answer is consistent with the engine
and that independent engines confirm the arithmetic. They do not prove that fish are where the habitat model
says. For that the project compares its answers with reported catch locations that the system never sees.

## Hold-out rule

The ground-truth (GT) data is kept **outside this repository** and outside every artefact built from it:
not in the data packs, not in the Docker image, not in the BoxLite bundle, not in the Android app, and not
available to the engine, the harness, the orchestrator or any language model. It is opened by a person after
the app has answered. This repository contains no GT rows.

## Source

IOTC (Indian Ocean Tuna Commission) public-domain geo-referenced catch and effort data: reported catch of
skipjack, yellowfin, bigeye, swordfish, sailfish, striped, blue and black marlin per 1 or 5 degree cell, month,
fleet and gear, 2000-2024, for the Aceh, Andaman, Sri Lanka and South Java boxes. Source and terms:
<https://iotc.org/data/datasets> (public domain with acknowledgement).

## Method (manual)

1. Ask the app for a trip and note the recommended zone (lat, lon), species and month, before looking at GT.
2. Look up the same cell, species and month in GT.
3. Score as a **hit** (records in the 1 degree cell), a **regional hit** (5 degree cell only) or a **miss**, and
   note the cell's rank among the region's cells for that species.
4. Publish hits and misses together.

## Limits

- Records are reported totals per cell, not GPS points. "Reported landings from this cell" is the right wording.
- A hit is evidence; a miss is weak evidence (small-scale fishing is under-reported, and a 5 degree cell is about
  550 km wide).
- Species outside the table (kawakawa, mackerels, scads, sardinella) have no GT here, and the Pacific regions
  need WCPFC data that is released after a registration form.

## Replay of past days (13 Dec 2026)

The app was asked through its API, with data packs holding only what was observable on each day, about 120 events at
18 ports in nine countries. Answers were saved before they were compared with NOAA IBTrACS storm tracks, GBIF and OBIS
dated records and IOTC monthly catch cells. No ground-truth rows are kept in this repository.

| Question | Result |
|---|---|
| Days with a tropical storm within 300 km answered "postpone" | 20 of 23 (before the live cyclone rule) |
| Comparison days with the sea within the boat's limit answered "go" | 6 of 7 (small sample) |
| A suggested place within 25 km of a dated fish record | 52 %, random points 50 % |
| Habitat-score rank at places where fish were recorded (50 = random) | mean 53 |

**Reading:** the safety decision holds up on this sample; the fishing places are **not** shown to be better than chance.
The public records are weak for this purpose (many are market or landing sites; monthly cells are about 110 km wide), so
the next step is a field trial with GPS-logged catches. Waves and wind came from reanalysis, which is more accurate
than a forecast made the day before.
