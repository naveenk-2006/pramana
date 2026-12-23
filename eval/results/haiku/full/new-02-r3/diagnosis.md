# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **MEDIUM**
- Domain: application code
- Severity: high (Scan data is missing for all five hubs in every run since 2026-12-16 12:00, so scan-based SLA figures are zero for those runs.)

Commit 72abb83 was deployed on 2026-12-16 at 11:33, and after it load_scans.py reads scan files from gs://parcel-landing/scans/{feed[:2]}/ (for example bl/). Those files are reported as not found, so each scan ingest task succeeds with rows_written=0. As a result, raw_scans, stg_scans and mart_hub_sla have 0 rows for run_20261217_1200.

## Root cause
Commit 72abb83 'load_scans: short feed folder' changed the read path to gs://parcel-landing/scans/{feed[:2]}/{window}.json, so the loader looks in two-letter folders (bl, bo, de, hy, ma) where the files are not found and treated as empty

Component: `load_scans.py (ingestion)`, time: 2026-12-16 11:33:00 UTC

## Causal chain
1. 2026-12-16 11:33:00 `load_scans.py` Commit 72abb83 deployed, changing the scan read path to scans/{feed[:2]}/ [E17]
2. 2026-12-16 12:00:39 `ingest_scans_blr` First scan landing file reported as not found and treated as empty [E26]
3. 2026-12-17 12:02:27 `ingest_scans_hyd` Scan ingest task finishes with rows_written=0 for run_20261217_1200 [E08]
4. 2026-12-17 12:05:40 `stg_scans` Staging of scans finishes with rows_written=0, so no scan rows reach downstream [E08]
5. 2026-12-17 12:10:06 `mart_hub_sla` mart_hub_sla completes for run_20261217_1200 with rows_written=0 [E06]
6. 2026-12-17 12:48:00 `support-desk` Signal raised: no scan events on the operations dashboard in run_20261217_1200 [E01]

## Evidence for each claim
- Since commit 72abb83, the scan loader reads from the two-letter folder path scans/{feed[:2]}/. [E13: "scans/{feed[:2]}/{window}.json"]
- The first scan landing file reported as not found, for all five hubs, is at 2026-12-16 12:00:39. [E12: "2026-12-16 12:00:39"]
- run_20261217_1200 has 0 raw_scans rows and 0 stg_scans rows. [E05: "raw_scans | 0 | 0"]
- mart_hub_sla has no row for run_20261217_1200 scan events. [E05: "mart_hub_sla | 0 | NULL"]
- Shipment ingest for run_20261217_1200 still delivered 116 rows, so the upstream loss is specific to scans. [E06: "ingest_shipments | success | 1 | 116"]
- Before 2026-12-16 11:30, all 45 scan ingest task runs wrote rows, and none wrote zero rows. [E29: "45 | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | If the 72abb83 change to scans/{feed[:2]}/ caused the gap, then the number of distinct scan landing paths logged as 'not found' from 2026-12-16 12:00 onward should be 5 hubs x runs, and the logs before 12:00 on 2026-12-16 should show no 'not found' lines at all. | == 0 | 0 | passed |
| P02 | S3 | If the 72abb83 change to scans/{feed[:2]}/ caused the gap, then the number of raw_scans rows for the feed names with a full-length folder in the landing path should be zero from 2026-12-16 12:00 onward, while the same hub feeds had rows in the 2026-12-15 runs. | == 0 | 0 | passed |
| P03 | S3 | If load_scans.py feeds the ingest_scans tasks and raw_scans, then raw_scans should hold no rows for feeds blr, bom, del, hyd and maa in run_20261216_1200 through run_20261217_1200, which is the same window where the ingest tasks wrote 0 rows. | == 0 | 0 | passed |
| P04 | S3 | If the 72abb83 change caused the gap, then scan ingest tasks logged with rows_written greater than zero from 2026-12-15 00:00 to 2026-12-16 11:30, and zero rows from 2026-12-16 12:00 onward, so the count of successful scan task runs with rows above zero before the change should equal the number of task runs in that window. | > 0 | 45 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 6 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S4; still open: S0, S1, S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: load_scans.py -> ingest_scans_blr

## Ruled out
- S4: Three predictions failed for S4: the gap begins exactly at the loader change and is not related to the source feed, and raw_scans has zero rows for the affected feeds and runs.
- None: mart_hub_sla has no upstream scan rows to count for run_20261217_1200 (raw_scans and stg_scans are 0), so the mart SQL is not what removed the scans.

## Missing evidence
- Confirm that the scan files still exist under the old full-feed folder (scans/blr/ and so on) in gs://parcel-landing, since no log line shows the old path being read.
- Confirm that re-running ingest_scans_* against the restored path recovers the rows.
- Lineage for ingest_scans_blr returned nothing, so the link from load_scans.py to the ingest tasks rests on logs and job_runs, not on a documented lineage edge.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
