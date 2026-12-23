# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **HIGH**
- Domain: application code
- Severity: high (No new scan data has landed since run_20261216_0800, so the operations dashboard shows no scan events. Airflow reports success, so the scheduler gives no warning.)
- Proposed, not applied: Revert feed truncation in load_scans path so scans are read from scans/{feed}/

Commit dc72483 (2026-12-16 11:31) changed the scan loader to read scans/{feed[:2]}/..., which cuts the 3-letter feed names (blr, bom, del, hyd, maa) to 2 letters. From run_20261216_1200 on, the ingest_scans_* tasks do not find their files, treat them as empty, write 0 rows and still report success. stg_scans, fct_shipment_events and mart_hub_sla therefore get no new scans.

## Root cause
Commit dc72483 'load_scans: short feed folder' changed the read path in the scan loader to scans/{feed[:2]}/{window}.json. The feeds blr, bom, del, hyd and maa now map to bl, bo, de, hy and ma, which are not found and are treated as empty files. ingest_scans_blr is the first task named in the logs, and the other four scan tasks behave the same way.

Component: `ingest_scans_blr`, time: 2026-12-16 11:31:00 UTC

## Causal chain
1. 2026-12-16 11:31:00 `ingest_scans_blr` Commit dc72483 truncates the feed to 2 characters in the scan loader path, which all ingest_scans_* tasks use [E10]
2. 2026-12-16 12:00:39 `ingest_scans_blr` The first run after the commit looks for the 2-letter folder, does not find the file and treats it as empty [E08]
3. 2026-12-16 12:01:25 `ingest_scans_blr` The task finishes with 0 rows written and reports success [E08]
4. 2026-12-16 12:05:56 `stg_scans` stg_scans runs on the empty input and writes 0 rows [E08]
5. 2026-12-17 12:48:00 `mart_hub_sla` mart_hub_sla, downstream of ingest_scans_blr, stays at run_20261216_0800, and the dashboard shows no scan events [E21]

## Dependencies and impact
- First affected: `ingest_scans_blr`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, raw_scans, stg_scans
- Started 1517 minutes before the alert
- All five scan ingest tasks (blr, bom, del, hyd, maa) have written 0 rows since run_20261216_1200, 7 of 10 runs in the window. stg_scans, fct_shipment_events and mart_hub_sla have no scans after run_20261216_0800, so the operations dashboard shows no scan events. Shipment, customs, rates and revenue ingests are not affected.

## Evidence for each claim
- Commit dc72483 at 2026-12-16 11:31 changed the loader path from {feed} to {feed[:2]}. [E10: "load_scans: short feed folder"]
- The shortest feed name in raw_scans is 3 characters long, so truncating to 2 characters changes the folder for every hub. [E13: "actual value = 3"]
- The logs report the 2-letter paths as not found and treated as empty, starting with the 12:00 run on 2026-12-16. [E08: "gs://parcel-landing/scans/hy/2026121612.json not found, treated as empty file"]
- No run after the commit wrote rows and no run before it wrote 0 rows, with no exceptions on either side. [E17: "actual value = 0 -> passed"]
- None of the not-found log lines names an original full hub folder, which contradicts the rival idea that the source stopped sending the original files. [E20: "actual value = 0 -> passed"]
- Shipment, customs and rates ingests kept writing rows after the commit, so only the scan loader is affected. [E18: "actual value = 0 -> passed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Every feed name in raw_scans is longer than 2 characters, so feed[:2] changes the folder for all five hubs and none of the paths can match the old folders | >= 3 | 3 | passed |
| P02 | S2 | Since 2026-12-15 every ingest_scans_* run started after the 11:31 commit dc72483 wrote 0 rows and every run started before it wrote rows, so there are no exceptions on either side of the commit time | == 0 | 0 | passed |
| P03 | S2 | The other ingest jobs that read different sources (ingest_shipments, ingest_customs, ingest_rates) kept writing rows after the commit, so only the scan loader is affected | == 0 | 0 | passed |
| P04 | S2 | None of the 'not found, treated as empty file' log lines names a full 3-letter hub folder (blr, bom, del, hyd, maa); every missing path uses the truncated 2-letter folder | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The source did not stop. The not-found paths all use the truncated 2-letter folders and none uses a full 3-letter folder (P04 failed for S1). The zero-row cutoff also matches the commit time exactly.
- S0: Data is really missing: the scan ingests wrote 0 rows from run_20261216_1200 on, and the downstream scan tables stop at run_20261216_0800 while other tables have 2026-12-17 12:00 data.

## Missing evidence
- Listing of gs://parcel-landing/scans/ to confirm the files still exist under the 3-letter folders
- The source of ingestion.common gcs.read_json, which turns a missing file into an empty file; the repo search found no match for 'treated as empty'
- Whether the missed windows from 2026-12-16 12:00 on can be backfilled once the path is fixed
- A repo link from load_scans.py to the ingest_scans_* task names; the config search found only the 'ingest_scans' job key

## Assumptions, not proven
- The landing files are still written under the full 3-letter hub folders, as before the commit
- The feed value passed to load() is the 3-letter name seen in raw_scans.feed
- The ingest_scans_* tasks call the load() function in ingestion/load_scans.py

## Proposed change (NOT APPLIED)
**Revert feed truncation in load_scans path so scans are read from scans/{feed}/** (code_change)

Commit dc72483 changed the read path to scans/{feed[:2]}/..., so blr, bom, del, hyd and maa map to bl, bo, de, hy and ma. Those folders do not exist, the files are treated as empty and 0 rows are written. Restoring {feed} gives back the original path that worked up to run_20261216_0800. The other lines of the file are unchanged, and the commit changed nothing else.

```diff
--- a/repo/ingestion/load_scans.py
+++ b/repo/ingestion/load_scans.py
@@ -4,7 +4,7 @@
 
 @with_retry(attempts=3)
 def load(feed, run_id, window):
-    rows = gcs.read_json(f"gs://parcel-landing/scans/{feed[:2]}/{window}.json")
+    rows = gcs.read_json(f"gs://parcel-landing/scans/{feed}/{window}.json")
     warehouse.execute("DELETE FROM raw_scans WHERE run_id = ? AND feed = ?", run_id, feed)
     warehouse.append("raw_scans", rows, run_id=run_id, feed=feed)
 
```


Stored data: Rebuild every window from run_20261216_1200 up to the latest run, oldest first. Per run, in this order: (1) ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd and ingest_scans_maa (raw_scans), (2) stg_scans, (3) fct_shipment_events, (4) mart_hub_sla. Finish all runs for one stage before moving to the next stage only if the DAG allows it. Otherwise run each window end to end. The loader deletes by run_id and feed before it appends, so rerunning a window does not create duplicates. Windows before run_20261216_1200 are correct and must not be touched.

### Risks
- Landing files for the oldest affected windows (about 7 days old today) may have been removed by bucket retention, so those windows would reload as empty. Mitigation: Before the backfill, list gs://parcel-landing/scans/blr/2026121612.json and the other feeds for the oldest windows. If files are missing, escalate to the hub or feed owners for a resend rather than backfilling empty data.
- The loader still treats a missing file as empty and reports success, so a wrong path could fail silently again. This change does not address that. Mitigation: Check row counts per feed after the backfill. Consider a separate follow-up to make a missing file an error. It is left out here to keep the change minimal.
- Backfilling out of order or only partly could leave fct_shipment_events and mart_hub_sla inconsistent with stg_scans. Mitigation: Rebuild in the order above and recheck the downstream tables after the last window.

### Validation
- SELECT feed, COUNT(*) FROM raw_scans WHERE run_id = 'run_20261216_1200' GROUP BY feed returns all five feeds (blr, bom, del, hyd, maa) with n > 0, in the range of earlier runs (about 20 to 46 per feed).
- Task log for ingest_scans_blr shows no 'not found, treated as empty file' line and rows_written > 0 for the first rerun window.
- SELECT MAX(run_id) FROM stg_scans equals the latest run, not run_20261216_0800.
- mart_hub_sla has rows after run_20261216_0800 and the operations dashboard shows scan events again.

### Rollback
- If the rerun fails or writes rows for the wrong feed, revert this edit and stop the backfill. Rerunning a window replaces its rows, so partial loads can be repaired.
- Do not restore the feed[:2] version, since it is the cause of the incident.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
