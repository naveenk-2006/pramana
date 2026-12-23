# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: critical (No scan events have reached raw_scans, stg_scans, fct_shipment_events or mart_hub_sla since run_20261216_1200, so the operations dashboard shows no scans for five hubs.)

Scan files for all five hubs have been treated as empty since run_20261216_1200, so no scan events reached the warehouse. Commit 72abb83 changed the landing path in load_scans.py from feed to feed[:2], which points lookups at two-letter folders while the hubs deliver under their full feed names. Fixing the path and re-running the scan ingest and downstream tasks for the affected windows should restore the data.

## Root cause
Commit 72abb83 changed the landing path from scans/{feed}/ to scans/{feed[:2]}/, so each hub file is looked up under a two-letter folder and reported as 'not found, treated as empty file'.

Component: `ingestion.load_scans`, time: 2026-12-16 11:31:00 UTC

## Causal chain
1. 2026-12-16 11:31:00 `ingestion.load_scans` Commit 72abb83 'load_scans: short feed folder' changes the landing path to use feed[:2]. [E15]
2. 2026-12-16 12:00:39 `ingest_scans_blr` First post-commit scan ingest reports the BLR landing file as not found and treats it as empty. [E21]
3. 2026-12-16 12:01:25 `ingest_scans_blr` BLR scan ingest finishes with rows_written=0. [E21]
4. 2026-12-17 12:00:39 `ingest_scans_blr` Scan ingest for run_20261217_1200 again treats the BLR file as not found, and all five hub ingests write 0 rows. [E09]
5. 2026-12-17 12:05:40 `stg_scans` stg_scans finishes with rows_written=0 because no scan rows were loaded. [E09]
6. 2026-12-17 12:10:06 `mart_hub_sla` mart_hub_sla finishes with rows_written=0 and no scan events reach the operations dashboard. [E09]

## Evidence for each claim
- The 2026-12-16 0800 run has scan rows under the full feed names for all five hubs. [E27: "run_20261216_0800 | maa | 39"]
- All five scan ingests on run_20261217_1200 wrote 0 rows. [E08: "run_20261217_1200 | ingest_scans_blr | 0 | success"]
- The 2026-12-16 12:00 run is the first post-commit run with missing scan files. [E21: "2026-12-16 12:00:39 | INFO | ingest_scans_blr"]
- The scan row count for feeds blr, bom, del, hyd and maa from run_20261216_1200 through run_20261217_1200 is zero. [E31: "scan_rows_after_1216_1200"]
- The 2026-12-16 0800 run had 5 distinct scan feeds loaded. [E30: "actual value = 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Scan rows for runs after the commit 72abb83 (2026-12-16 11:31) are zero, and runs before it still have rows. | == 0 | 0 | passed |
| P02 | S2 | Runs whose scan ingest happened before commit 72abb83 (run_20261216_0800 and earlier) have scan rows, and no run from run_20261216_1200 onward has any scan rows. | == 3 | 3 | passed |
| P03 | S2 | The first run with no scan rows is run_20261216_1200, and it is the first ingest after commit 72abb83 (2026-12-16 11:31), so the cutoff falls between 0800 and 1200. | == 0 | 0 | passed |
| P04 | S2 | Scan ingest for run_20261216_1200 onward finds no files under the 2-letter folders, and the 2026-12-16 0800 run was the last one that read them successfully. | == 0 | 0 | passed |
| P05 | S2 | Every feed-level scan load after run_20261216_1200 wrote zero rows, and the feeds that loaded before it wrote rows under their full names. | == 0 | 0 | passed |
| P06 | S2 | The 2026-12-16 0800 run has scan rows for all five feeds (blr, bom, del, hyd, maa), so the claim about pre-commit scan loads has evidence. | == 5 | 5 | passed |
| P07 | S2 | Every feed-level scan load from run_20261216_1200 through run_20261217_1200 wrote zero rows, so the count of scan rows in that window is zero. | == 0 | 0 | passed (not counted) |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 6 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0; still open: S1
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: ingestion.load_scans -> ingest_scans_blr

## Ruled out
- S0: Failed predictions P01, P02 and P03: scan rows stopped at a specific point, and runs before the commit still had rows, which a source-side outage alone would not explain.

## Missing evidence
- Direct listing of gs://parcel-landing/scans/ to confirm that files exist under the full feed names
- Lineage or code showing ingest_scans_* tasks call ingestion.load_scans directly (lineage returned none)
- The 12-16 and 12-17 landing files for each hub

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
