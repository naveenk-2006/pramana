# final-09: Real incident

- Signal: scan_events is 225 in run_20261217_1200, one week earlier it was 191. Handheld usage did not change.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (MAA scan_events in mart_hub_sla is roughly double the true value for every run since 2026-12-16 00:00. Other hubs are unaffected and all runs complete on schedule.)
- Proposed, not applied: Drop duplicate scan_ids in the scan loader before append, and rebuild the MAA windows since run_20261216_0000

The MAA landing data has contained every scan twice since the 2026-12-15 20:00 window. The loader appends the file without dedup, so raw_scans, stg_scans and mart_hub_sla double the MAA counts. Collapsing duplicates brings MAA back to about 34 per run.

## Root cause
The MAA source file began sending each scan twice in the window feeding run_20261216_0000. The ingest task appends the file unchanged, so the duplicates reach raw_scans.

Component: `cloud-storage`, time: 2026-12-16 00:01:20 UTC

## Causal chain
1. 2026-12-15 20:02:00 `cloud-storage` first MAA scans in the window loaded by run_20261216_0000 already show each scan_id twice (92 rows, 46 distinct) [E38]
2. 2026-12-16 00:01:20 `ingest_scans_maa` ingest run starts and appends the duplicated rows unchanged, finishing with 92 rows [E35]
3. 2026-12-16 00:01:46 `raw_scans` raw_scans stores every MAA scan_id twice from this run onward, while other feeds stay clean [E28]
4. 2026-12-17 12:01:20 `mart_hub_sla` MAA scan_events in run_20261217_1200 reaches 68 while other hubs stay flat [E11]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, mart_hub_sla, operations_dashboard, stg_scans
- Started 2206 minutes before the alert
- MAA scan_events in mart_hub_sla is about double the true value for each run from run_20261216_0000 through run_20261217_1200 (10 runs). Other hubs are not affected.

## Evidence for each claim
- In run_20261217_1200 the MAA feed has 68 rows but only 34 distinct scan_ids. [E18: "run_20261217_1200 | 68 | 34"]
- The duplicate ratio is exactly 2.0 for every MAA run from run_20261216_0000 onward, and 1.0 for run_20261215_2000. [E31: "run_20261216_0000 | 92 | 46 | 2.0"]
- The duplicated MAA rows are present at ingest time: run_20261216_0000 has no scanned_at after its 00:01:20 start. [E37: "actual value = 0"]
- Collapsing the duplicate MAA rows brings run_20261217_1200 back to 34 scan events. [E14: "actual value = 34"]
- The loader deletes and re-appends each feed with no dedup step. [E27: "DELETE FROM raw_scans WHERE run_id = ? AND feed = ?"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Duplicate scan_id rows in raw_scans for run_20261217_1200 are all from the maa feed; the other feeds have no duplicates. | == 0 | 0 | passed |
| P02 | S1 | If the duplicate maa rows are collapsed to one row per scan_id, maa scan_events for run_20261217_1200 falls back to about the previous week's level (37). | between [34, 40] | 34 | passed |
| P03 | S1 | Within run_20261217_1200, every maa scan_id that appears twice in raw_scans has an identical row (same hub, status, scanned_at), so the duplicates are exact copies rather than conflicting updates. | == 0 | 0 | passed |
| P04 | S1 | In run_20261216_0000 through run_20261217_1200, stg_scans holds the same duplicated scan_ids as raw_scans for the maa feed, so the staging layer passes the duplicates through unchanged rather than creating them. | > 0 | 377 | passed |
| P05 | S1 | In run_20261216_0000, every maa scan_id that appears twice has exactly two copies, and no scan_id appears three or more times, so the doubling is uniform. | == 0 | 0 | passed |
| P06 | S1 | For run_20261216_0000, the maa rows with duplicated scan_ids have scanned_at values that fall within the window before the 00:01:20 ingest start, so the duplicated data already existed at the moment the ingest ran. | == 0 | 0 | passed |
| P07 | S1 | For run_20261216_0400, the maa rows have scanned_at values only in the window 2026-12-16 00:00 to 04:00, and every scan_id appears exactly twice, so the doubling is uniform across this run. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S3
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Real volume growth was rejected: the rival failed every prediction, and the MAA duplicates are exact copies of the same scan_id rows, with no duplicates in other feeds.

## Missing evidence
- The MAA landing file contents or the sender's change log, to confirm the duplication is on the sending side. The log search found no MAA landing-path entries.
- Diff of commit c4859d4 (load_scans.py small cleanup, 2026-12-14 22:57) to confirm it did not add duplication for MAA.

## Assumptions, not proven
- The landing file for the 2026-12-15 20:00 window already contained each scan twice. This is inferred from the loader doing no dedup and from the scanned_at windows, since the file itself was not readable.
- The load_scans.py cleanup commit did not change MAA behaviour. It was not diffed.

## Proposed change (NOT APPLIED)
**Drop duplicate scan_ids in the scan loader before append, and rebuild the MAA windows since run_20261216_0000** (code_change)

The MAA file sends every scan twice and the loader appends it unchanged, so raw_scans, stg_scans and mart_hub_sla double MAA. Removing repeated scan_ids before the append stops new duplicates at the entry of the pipeline. Replay: distinct MAA scans in run_20261217_1200 give 34, the expected value.

```diff
--- a/repo/ingestion/load_scans.py
+++ b/repo/ingestion/load_scans.py
@@ -6,6 +6,8 @@
 def load(feed, run_id, window):
     rows = gcs.read_json(f"gs://parcel-landing/scans/{feed}/{window}.json")
     warehouse.execute("DELETE FROM raw_scans WHERE run_id = ? AND feed = ?", run_id, feed)
+    seen = set()
+    rows = [r for r in rows if not (r["scan_id"] in seen or seen.add(r["scan_id"]))]
     warehouse.append("raw_scans", rows, run_id=run_id, feed=feed)
 
 # todo 22: add metrics
```


Stored data: Rebuild in this order for MAA runs run_20261216_0000 through run_20261217_1200 (10 runs): 1) raw_scans, keeping one row per scan_id per run; 2) stg_scans; 3) fct_shipment_events; 4) mart_hub_sla; 5) the customer_tracking_portal and operations_dashboard exports. Other hubs are not affected and need no rebuild.

### Risks
- If any other feed sends several legitimate rows with the same scan_id (for example status updates), the dedup drops real data for that feed. Mitigation: Before merging, confirm that BLR, BOM, DEL and HYD have rows equal to distinct scan_ids per run. If they do not, limit the dedup to feed 'maa'.
- The rebuild from raw_scans changes historic MAA counts in the portal and dashboard exports, which may already have been shared. Mitigation: Announce the corrected window to the operations dashboard owners before the export rebuild, and keep the pre-fix export files.
- The source may keep sending duplicates, so the fix hides a problem the MAA owner still needs to resolve. Mitigation: Ask the MAA file owner to confirm whether the duplication is intended and to fix the sender.

### Validation
- After the change, rerun ingest for run_20261217_1200. SELECT COUNT(*) FROM raw_scans WHERE feed='maa' AND run_id='run_20261217_1200' should give 34, and COUNT(DISTINCT scan_id) should give 34.
- For run_20261216_0000, rows should equal distinct scans at 46 after the rebuild.
- mart_hub_sla MAA scan_events for run_20261217_1200 should be about 34, not 68.
- For BLR, BOM, DEL and HYD, rows should equal distinct scan_ids in every run, so the dedup changes nothing for them.

### Rollback
- Revert the two added lines in load_scans.py if the other feeds show rows above distinct scan_ids, or if the MAA count falls below distinct scan_ids in any run.
- Restore the raw_scans and downstream tables from the pre-rebuild snapshot if the corrected counts are wrong.

### Replayed on a private copy
- After collapsing duplicate MAA scan_ids in run_20261217_1200, the row count is about 34 Expected == 34, got 34: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
