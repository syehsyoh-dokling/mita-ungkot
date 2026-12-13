| Scenario | Harness | Decision | Cross-check | Zone | No-go reasons |
|---|---|---|---|---|---|
| S1 Lampulo, 5 GT boat, now (English) | answered | go | confirmed | kembung-3 | - |
| S2 Lampulo, 5 GT boat, now (Indonesian) | answered | go | confirmed | kembung-3 | - |
| S3 Meulaboh, 20 GT boat, purse seine | answered | go | confirmed | kembung-1 | - |
| S4 Skipjack only, hand line | answered | no_go | none | - | unsafe_weather |
| S5 Origin outside the region (must be no-go) | answered | no_go | none | - | origin_outside_region |
| S6 Unknown vessel (must be no-go) | answered | no_go | none | - | unknown_vessel |
| S7 Data too old: 8 days from now (must be no-go on stale SST) | answered | no_go | none | - | data_stale |
| S8 Official warning active (test input, must be no-go) | answered | no_go | none | - | unsafe_weather, official_warning |
| S9 Phuket, region built live by the connector (profiles unvalidated) | not run: core layers failed: marine_forecast: Open-Meteo rate limit: gave up after several back-offs | - | - | - | - |
