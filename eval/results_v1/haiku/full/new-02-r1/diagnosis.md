# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **MEDIUM**
- Domain: application code
- Severity: high (Scan rows have been missing for all five hub feeds since the 2026-12-16 12:00 window, so the operations dashboard shows no scan events and mart_hub_sla is empty for the latest run.)

Since the 2026-12-16 12:00 window, the ingest_scans_* tasks have been looking for scan files in two-letter landing folders, which commit 72abb83 introduced. The files are reported as 'not found' and treated as empty, so raw_scans, stg_scans, fct_shipment_events and mart_hub_sla receive no scan rows. Airflow reports success because the missing file is treated as empty rather than as an error.

## Root cause
load_scans.py read path changed from gs://parcel-landing/scans/{feed}/ to gs://parcel-landing/scans/{feed[:2]}/ in commit 72abb83 (Fatima Sheikh, 2026-12-16 11:31:00).

Component: `ingest_scans_*`, time: 2026-12-16 11:31:00 UTC

## Causal chain
1. 2026-12-16 11:31:00 `ingest_scans_*` Commit 72abb83 changes the scan read path to feed[:2] (two-letter folders). [E27]
2. 2026-12-16 12:00:39 `ingest_scans_*` ingest_scans_blr logs the landing file as not found and treats it as empty; the same happens for the other four scan feeds. [E08]
3. 2026-12-16 12:00:39 `raw_scans` run_20261216_1200 writes zero raw_scans rows, while run_20261216_0800 had 211. [E21, E42]
4. 2026-12-17 12:09:54 `mart_hub_sla` mart_hub_sla for run_20261217_1200 writes 0 rows, because no scans reached upstream. [E05]
5. 2026-12-17 12:48:00 `mart_hub_sla` Support-desk signal: no scan events on the operations dashboard in run_20261217_1200. [E01]

## Evidence for each claim
- Commit 72abb83 changed the scan read path from /scans/{feed}/ to /scans/{feed[:2]}/. [E27: "gs://parcel-landing/scans/{feed[:2]}/{window}.json"]
- All five scan feeds log 'not found, treated as empty' from the 12:00 window of 2026-12-16 onward. [E08, E18: "not found, treated as empty file"]
- Run_20261216_0800 had 211 raw_scans rows, and run_20261216_1200 has 0 rows. [E21, E42: "run_20261216_1200 | ingest_scans_blr | 0 | 0"]
- The per-feed raw_scans rows for run_20261216_0800 match each scan task's rows_written. [E42, E43: "blr | 43"]
- Run_20261217_1200 mart_hub_sla wrote 0 rows, while ingest_shipments wrote 116 rows in the same run. [E05: "ingest_shipments | success | 116 | 1"]
- No raw_scans rows exist for any run from run_20261216_1200 onward. [E44: "scan_rows_after_commit"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Scan feeds stopped landing at the source from 2026-12-16 12:00 onward. The run_20261216_1200 run has no raw_scans rows, even though the earlier run_20261216_0800 has 211. | == 0 | 0 | passed |
| P02 | S2 | The loader is reading files that exist: a stored run for 2026-12-16 16:00 should show scan rows from the same feeds the loader reports as missing, which would falsify S1. | == 0 | 0 | passed |
| P03 | S3 | The commit 72abb83 at 2026-12-16 11:31 changed the scan read path. Every scan feed's ingest task logs 'not found, treated as empty' on the first run after the commit (run_20261216_1200), and every feed was present on the run before it (run_20261216_0800). Feeds that do not use load_scans have no such log lines. | == 5 | 5 | passed |
| P04 | S3 | Before 2026-12-16 11:31 the loader read the full feed-name folder (/scans/bl/ was never used; the earlier code was /scans/blr/). Scan rows for run_20261216_0800 were written from the feed-name folders, and the loader's path change at 72abb83 is the reason the 12:00 window is empty. Test: the pre-commit scan rows for run_20261216_0800 carry feed values that are the full names blr, bom, del, hyd, maa, and the first post-commit run has zero rows for those same feeds. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S1; still open: S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: ingest_scans_* -> raw_scans

## Ruled out
- S0: Its prediction that raw_scans has rows for run_20261216_1200 failed (actual 0).
- S1: Source stopped landing files cannot explain why the gap starts at the first window after commit 72abb83; the path change explains the onset directly.
- S2: Logs show 'not found' for every scan feed, so the files were never read and no rows were dropped after reading.

## Missing evidence
- Bucket listing for gs://parcel-landing/scans, so the actual folder names are inferred rather than seen.
- Lineage edge from ingest_scans_* to raw_scans: lineage returns no edges for ingest_scans_*, so the link rests on matching row counts and log lines.
- Diff of commit e07b325 (2026-12-16 16:27), which also touches load_scans.py and was not read.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
