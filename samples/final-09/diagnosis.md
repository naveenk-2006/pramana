# final-09: Real incident

- Signal: scan_events is 225 in run_20261217_1200, one week earlier it was 191. Handheld usage did not change.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (The hub operations dashboard overcounts scan_events for the MAA hub, roughly doubling it from run_20261216_0000 onward. No data is missing and no job failed. The wrong figures are in a reporting mart.)
- Proposed, not applied: Ask the maa scan feed owner to stop sending every scan twice, then rebuild the maa windows from run_20261216_0000

From run_20261216_0000 the maa scan feed delivers every scan twice with identical rows. ingest_scans_maa wrote 92 rows where about 34 to 42 were normal, and raw_scans holds 381 duplicated scan_ids. Nothing filters them out downstream, so count(*) in mart_hub_sla inflates scan_events for the MAA hub. No other feed has duplicates and the loader code only had comment changes, so the cause is on the source side.

## Root cause
The maa partner scan feed began delivering every scan twice, with identical rows, in the run_20261216_0000 load. rows_written rose to 92 from about 34 to 42 per run. Nothing in our code or config changed this.

Component: `ingest_scans_maa`, time: 2026-12-16 00:01:46 UTC

## Causal chain
1. 2026-12-16 00:01:46 `ingest_scans_maa` The maa feed load wrote 92 rows, about double the earlier runs, on attempt 1 with no error [E25]
2. 2026-12-16 00:01:46 `raw_scans` raw_scans for run_20261216_0000 holds 92 rows but only 46 distinct scan_ids, and every later maa run is doubled too [E17, E16]
3. 2026-12-17 12:00:00 `mart_hub_sla` mart_hub_sla uses count(*) over the duplicated rows, so scan_events for run_20261217_1200 reached 225 with 186 shipments tracked [E27]

## Dependencies and impact
- First affected: `ingest_scans_maa`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, raw_scans, stg_scans
- Started 2206 minutes before the alert
- mart_hub_sla.scan_events is inflated for the MAA hub in every run since run_20261216_0000, for example 68 scan events against 33 shipments in run_20261217_1200, and the hub total was 225 against 191 a week earlier. fct_shipment_events carries 34 duplicate rows for that run.

## Evidence for each claim
- Duplicates are limited to the maa feed: 381 scan_ids appear twice and all 381 are identical rows. [E14: "381 | 381"]
- Since run_20261216_0000 no other feed has any duplicated scan_id, so the shared loader is not the cause. [E24: "actual value = 0"]
- The surplus of rows over distinct scan_ids in fct_shipment_events for run_20261217_1200 is 34, which matches the maa duplicates carried through staging into the mart. [E23: "actual value = 34"]
- The MAA hub in run_20261217_1200 shows 68 scan_events against 33 shipments_tracked, while the other hubs show roughly one scan per shipment. [E28: "MAA | 68 | 33"]
- The overcount is compared with the same weekday and hour: last Thursday run_20261210_1200 had 191 scan_events, and this Thursday's run had 225. [E27: "run_20261210_1200 | 191 | 185"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | In fct_shipment_events for run_20261217_1200 the surplus of rows over distinct scan_ids is non-zero and comes only from hub maa-feed scans, so the mart overcount is the maa duplicates. | between [25, 34] | 34 | passed |
| P02 | S2 | Since run_20261216_0000, no feed other than maa has any duplicated scan_id in raw_scans, so the duplication is specific to the maa source and not the shared loader. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The loader deletes by run_id and feed before appending. Its only recent commit added a comment. Every job ran once on attempt 1, and the other feeds that share the loader have zero duplicates, so the prediction that they would be duplicated failed.

## Missing evidence
- The raw maa landing files in gs://parcel-landing/scans/maa, to confirm the duplicates are already in the source file
- Any notice from the maa hub or partner about a change in how they export scans

## Assumptions, not proven
- The duplication is in the maa source file, because our loader and job config did not change and no other feed is affected
- The mart should count distinct scans, since handheld usage did not change

## Proposed change (NOT APPLIED)
**Ask the maa scan feed owner to stop sending every scan twice, then rebuild the maa windows from run_20261216_0000** (escalate)

raw_scans is already wrong at the entry of the pipeline: from run_20261216_0000 the maa feed delivers every scan twice with identical rows (92 rows for 46 distinct scan_ids). No other feed has duplicates and load_scans.py only had comment changes, so nothing in our code or config caused it. The replay on the private copy shows that removing the duplicates gives 34 rows for the MAA hub in run_20261217_1200, where mart_hub_sla currently shows 68. A fix on our side would only hide the source problem, and the loader would keep writing the duplicated file.

1. Contact the owner of the maa partner scan feed. Tell them that since run_20261216_0000 every scan in gs://parcel-landing/scans/maa/<window>.json appears twice with identical rows. Give examples: run_20261216_0000 has 92 rows for 46 distinct scan_ids, and 381 scan_ids are duplicated in raw_scans.
2. Ask the owner to find why the file now holds each scan twice, for example a double export or a retry in their job, to fix it, and to resend corrected files for every window from run_20261216_0000 to the latest run.
3. Until the owner confirms, tell the hub operations dashboard owners that scan_events for the MAA hub is about double since 2026-12-16. Do not rely on mart_hub_sla.scan_events for MAA. Shipments tracked is not affected.
4. Once the corrected files are in the landing bucket, rebuild the affected windows as described in data_repair. load_scans.py deletes by run_id and feed before it appends, so re-running a window replaces the rows and does not add to them.

Stored data: Rebuild only the maa windows, in chronological order from run_20261216_0000 to the latest maa run, and only after the corrected source files are in place. For each window, rebuild in this order: 1) raw_scans for feed 'maa' via ingest_scans_maa, 2) stg_scans, 3) fct_shipment_events, 4) mart_hub_sla. Do not rebuild the other feeds, because they have no duplicates. If the owner cannot resend the files, quarantine the maa windows from run_20261216_0000 onward and keep mart_hub_sla for MAA marked as unreliable until they are rebuilt.

### Risks
- The partner resends files that still hold duplicates, and the rebuild would reload them with the same inflated counts. Mitigation: Check each corrected file before the rebuild, then run the validation query on raw_scans right after loading each window and stop if it is above 0.
- Rebuilding windows out of order, or rebuilding mart_hub_sla before fct_shipment_events, leaves stale or mixed values on the operations dashboard and customer_tracking_portal. Mitigation: Follow the order raw_scans, stg_scans, fct_shipment_events, mart_hub_sla for each window, and go window by window in time order.
- The partner may have a real reason for the change, for example a scan of each item at two points. Then the rows are not true duplicates. Mitigation: Ask the owner to confirm that the rows are identical copies. The raw_scans data shows identical rows with the same scan_id, which supports a duplicate.

### Validation
- After the rebuild, run: SELECT count(*) - count(DISTINCT scan_id) FROM raw_scans WHERE feed = 'maa' AND run_id = 'run_20261217_1200'. Expect 0.
- Run: SELECT scan_events FROM mart_hub_sla WHERE run_id = 'run_20261217_1200' AND upper(hub) = 'MAA'. Expect about 34 instead of 68, close to the shipments tracked for that hub.
- Run: SELECT count(*) FROM raw_scans WHERE feed = 'maa' AND run_id = 'run_20261216_0000'. Expect 46 instead of 92.
- For the next maa run, rows_written in ingest_scans_maa should be back in the normal range of about 34 to 42.

### Rollback
- No change is made in our repository, so there is nothing to revert in code.
- If a rebuilt window looks worse than before, for example rows are missing, reload that window from the previous source file with the same loader. This restores the earlier state, including the duplicates, so use it only for a short time while the owner investigates.

### Replayed on a private copy
- After removing the duplicated maa scans, mart_hub_sla for run_20261217_1200 at the MAA hub should show 34 scan events instead of 68. Expected == 34, got 34: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
