# inc-10: Real incident

- Signal: mart_revenue is empty for run_20261211_1600 and run_20261211_2000 but every task is green.
- Confidence: **HIGH**
- Domain: schema or data contract
- Severity: high (Revenue is missing for two runs on Friday 2026-12-11 (254 shipments with NULL hub, fct_revenue and mart_revenue empty for both runs), while every task reports success, so the gap is silent. Scope is confirmed only for these two runs.)

Since the 16:00 run on 2026-12-11, the shipments source has sent origin_hub instead of hub, and the loader ignores it as an unmapped column. The hub value is NULL for every shipment in the 16:00 and 20:00 runs, so fct_revenue joins nothing and writes 0 rows, and mart_revenue is empty for both runs even though all tasks show success.

## Root cause
The shipments source began sending column origin_hub instead of hub; load_shipments.py keeps only COLUMNS including hub, so raw_shipments.hub is NULL for all rows of run_20261211_1600 and run_20261211_2000.

Component: `ingest_shipments`, time: 2026-12-11 16:00:26 UTC

## Causal chain
1. 2026-12-11 16:00:26 `ingest_shipments` Source sends origin_hub; loader ignores it as an unmapped column [E21]
2. 2026-12-11 16:01:17 `raw_shipments` 132 shipments loaded for run_20261211_1600, all with hub NULL [E26, E25]
3. 2026-12-11 16:05:51 `stg_shipments` stg_shipments copies NULL hub from raw_shipments: 132 rows, 0 distinct hubs [E04, E08]
4. 2026-12-11 16:09:17 `fct_revenue` fct_revenue joins rates on zone = hub, matches nothing, writes 0 rows [E04, E10]
5. 2026-12-11 16:10:27 `mart_revenue` mart_revenue runs successfully with 0 rows, so the run is empty [E04, E06]

## Evidence for each claim
- The shipments source sent column origin_hub in the 16:00 and 20:00 batches, and the loader does not map it, so hub is dropped. [E21: "source sent unmapped column 'origin_hub', ignored"]
- All 254 shipment rows in the two bad runs (132 and 122) have hub NULL, and no other rows have NULL hub. [E60, E25: "actual value = 254 -> passed"]
- The 12:00 run loaded 125 shipments with zero NULL hubs, so the loss starts with the 16:00 batch. [E25: "run_20261211_1200 | 125 | 0"]
- fct_revenue and mart_revenue wrote 0 rows in run_20261211_1600 while every task reported success. [E04: "mart_revenue | success | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | Every run with the origin_hub warning has hub NULL for all its raw_shipments rows, and runs without the warning keep hub populated. | == 0 | Binder Error: Table "l" does not have a column named "run_id | error |
| P02 | S3 | Among rows of the two bad runs, zero rows have a non-null hub, consistent with the loader dropping a renamed column. | == 0 | 0 | passed |
| P03 | S3 | Good runs earlier on the same day have every fct_revenue row joined to a rate zone equal to its hub, so the join on zone = hub works when hub is populated. | > 0 | 125 | passed |
| P04 | S3 | Rows in raw_shipments for the bad runs have booked_at and shipment_id populated, so only the hub field is lost and the rest of the payload arrived intact. | == 0 | 0 | passed |
| P05 | S3 | Every ingest_shipments run from 2026-12-10 onward that logged the origin_hub warning has hub NULL, and no run without the warning has hub NULL, so the warning is the single signal of the rename. | == 0 | 0 | passed |
| P06 | S3 | Average weight_kg and distinct service count in the two bad runs fall within the range of good runs from the prior week, so the shipment payload itself looks normal apart from hub. | between [3, 10] | 3 | passed |
| P07 | S3 | Every run that logged the origin_hub warning has hub NULL on all of its raw_shipments rows, and no run without the warning has any NULL hub. | == 0 | 0 | passed |
| P08 | S3 | The earliest booked_at in the first bad run is after 16:00 on 2026-12-11 and comes from the same loader batch that logged the origin_hub warning, so the hub loss starts exactly at the 16:00 ingest. | == 0 | 0 | passed |
| P09 | S3 | Scan feeds loaded in the same 16:00 window keep hub populated in raw_scans, so the hub loss is specific to the shipments source and not a warehouse-wide hub failure. | == 0 | 0 | passed |
| P10 | S3 | Across all runs, the number of raw_shipments rows with NULL hub equals exactly the sum of rows_written for the two runs whose ingest logged the origin_hub warning, so no other run loses hub. | == 0 | 0 | passed |
| P11 | S3 | Shipments ingest runs before 16:00 on 2026-12-11 logged zero unmapped-column warnings, so the rename first appears at the 16:00 batch. | == 0 | 0 | passed |
| P12 | S3 | The number of origin_hub warnings in ingest_shipments logs across all runs equals exactly 2, both from the bad runs, with no warning from any other run. | == 0 | Binder Error: Referenced column "run_id" not found in FROM c | error |
| P13 | S3 | The ingest_shipments log lines containing origin_hub number exactly 2 across the whole logs table, one per bad run. | == 2 | 2 | passed |
| P14 | S3 | Every shipments row in the two bad runs has NULL hub, and the total count of NULL-hub rows across raw_shipments equals the sum of rows_written for those two runs (132 + 122 = 254). | == 254 | 254 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 12 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S1
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Commit 0fc52e8 only added a comment to stg_shipments.sql; raw_shipments already had hub NULL before staging ran (E25, E42).
- S2: Predictions P08 and P13 failed for S2, and the scan feeds kept hub populated in the same window. Not fully excluded, because the raw partner payload is not visible.

## Missing evidence
- The raw partner payload for the 16:00 batch, to confirm that origin_hub holds the hub values and that hub was renamed rather than dropped.
- A partner schema change notice or contract for shipments-db / the partner feed.
- Git history of load_shipments.py COLUMNS (only the initial import is visible).
- Monitoring that alerts on zero rows: all tasks reported success, so the gap was not caught by job state.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
