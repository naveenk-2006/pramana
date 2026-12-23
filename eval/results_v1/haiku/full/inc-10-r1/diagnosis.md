# inc-10: Real incident

- Signal: mart_revenue is empty for run_20261211_1600 and run_20261211_2000 but every task is green.
- Confidence: **MEDIUM**
- Domain: schema or data contract
- Severity: high (mart_revenue wrote 0 rows for run_20261211_1600 and run_20261211_2000, so revenue for those shipments is missing from the revenue mart, while the tracking export still ran on both runs.)

Starting with run_20261211_1600, the partner shipments feed sent a column named origin_hub instead of hub. The ingest step ignored it and loaded every shipment with a NULL hub, so fct_revenue and mart_revenue came out empty on run_20261211_1600 and run_20261211_2000 while every task still reported success. Earlier Friday runs at the same hours were populated, so the empty output is specific to the rename.

## Root cause
The source sent unmapped column 'origin_hub' instead of 'hub'; the ingest ignored it, so raw_shipments.hub was NULL for every row from run_20261211_1600.

Component: `ingest_shipments`, time: 2026-12-11 16:00:26 UTC

## Causal chain
1. 2026-12-11 16:00:26 `ingest_shipments` Source sends origin_hub, which is not in the loader's COLUMNS list, so it is ignored. [E06]
2. 2026-12-11 16:00:26 `raw_shipments` All 132 shipments in run_20261211_1600 are loaded with NULL hub. [E18]
3. 2026-12-11 16:05:51 `stg_shipments` stg_shipments passes the 132 NULL-hub rows through. [E36]
4. 2026-12-11 16:09:17 `fct_revenue` fct_revenue joins stg_shipments on zone = hub, matches nothing, and writes 0 rows. [E37, E40]
5. 2026-12-11 16:10:27 `mart_revenue` mart_revenue is built from the empty fct_revenue and writes 0 rows, while the task is still green. [E04]

## Evidence for each claim
- The ingest logged that the source sent unmapped column 'origin_hub' at 2026-12-11 16:00:26, and the first such warning is on that run. [E06, E14: "source sent unmapped column 'origin_hub', ignored"]
- All 132 shipments in run_20261211_1600 have NULL hub. [E18: "run_20261211_1600 | 132 | 132"]
- Joining stg_shipments to raw_rates on zone = hub returns zero rows on run_20261211_1600. [E37: "actual value = 0 -> passed"]
- On run_20261211_1600, mart_revenue wrote 0 rows and the ingest_shipments task reported success on its first attempt. [E04, E34: "mart_revenue | sa-transform | success | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No 'unmapped column' warnings appear in the logs before 2026-12-11, so the origin_hub rename started on that date. | == 0 | 0 | passed |
| P02 | S1 | On run_20261211_1600 and run_20261211_2000, stg_shipments has zero rows with a non-null hub that matches a raw_rates zone for that run, so the join returns nothing. | == 0 | 0 | passed |
| P03 | S1 | On the earlier Fridays 2026-12-04, 2026-11-27 and 2026-11-20 at 16:00 and 20:00, fct_revenue has zero rows in no run, so no earlier run had the same empty output. | == 0 | None | failed |
| P04 | S1 | The earlier Friday runs at 16:00 and 20:00 (2026-11-27 and 2026-12-04) each produced fct_revenue rows, so the empty output is specific to the rename runs. | > 0 | 495 | passed |
| P05 | S1 | The commit 0fc52e8 only changed a comment, so raw_shipments.hub for run_20261211_1600 is already NULL before stg_shipments runs, meaning the loss is at ingestion, not in the SQL. | == 132 | 132 | passed |
| P06 | S1 | Across all runs before 2026-12-11 16:00, raw_shipments has zero NULL hub values, so the NULL hub starts exactly at the first failing run. | == 0 | 0 | passed |
| P07 | S1 | On run_20261211_1600 and run_20261211_2000, mart_revenue has zero billed_shipments and zero revenue, so the output is empty on both failing runs. | == 0 | 0 | passed |
| P08 | S1 | On run_20261211_1600, stg_shipments has 132 rows, all with NULL hub, so the NULL comes from raw_shipments and passes through unchanged. | == 132 | 132 | passed |
| P09 | S1 | On run_20261211_1600, joining stg_shipments to raw_rates on zone = hub returns zero rows, because every hub is NULL. | == 0 | 0 | passed |
| P10 | S1 | On run_20261211_1600, fct_revenue has zero rows, matching the empty output that the signal reports. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 9 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The join check with non-null hubs failed (E37 shows S2 failed), and the rate zones were the same five per run on failing and healthy runs (E11).
- S3: Commit 0fc52e8 only added a comment to stg_shipments.sql (E24), and raw_shipments.hub was already NULL before stg_shipments ran (E28 passed, S3 failed).

## Missing evidence
- A partner-side change record showing when origin_hub replaced hub.
- Whether origin_hub is still sent after 2026-12-11 20:00, since no later run is in the data.
- Whether the 2026-12-11 20:10 mart_revenue run was re-run or backfilled.
- Ingest column mapping or an alert that flags an unmapped column as an error.
- A lineage edge from ingest_shipments to raw_shipments; the lineage tool returned none and the logs search for raw_shipments returned no match (E39, E41).

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
