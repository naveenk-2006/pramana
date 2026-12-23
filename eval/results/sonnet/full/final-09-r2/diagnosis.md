# final-09: Real incident

- Signal: scan_events is 225 in run_20261217_1200, one week earlier it was 191. Handheld usage did not change.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (Hub MAA scan counts on the hub operations dashboard are inflated by about 2x on every run since 2026-12-16 00:00. Other hubs are correct, and no data is lost.)
- Proposed, not applied: Ask the MAA scan feed owner to stop sending each scan twice and to resend runs 2026-12-16 00:00 to 2026-12-17 12:00

From run_20261216_0000 the MAA scan feed delivers every scan twice (same scan_id, shipment and timestamp). Our loader ran once per job and deletes then appends, and the staging and fact SQL have no dedup step. The doubled rows therefore reach fct_shipment_events and inflate count(*) in mart_hub_sla for hub MAA only.

## Root cause
The MAA scan source file (gs://parcel-landing/scans/maa) began containing each scan twice from the 2026-12-16 00:00 run. rows_written was 92 for 46 distinct scan_ids, and nothing on our side changed that could cause it.

Component: `raw_scans`, time: 2026-12-16 00:01:46 UTC

## Causal chain
1. 2026-12-16 00:01:46 `ingest_scans_maa` The job loaded 92 rows in a single attempt, but the source file held each scan twice [E16]
2. 2026-12-16 00:01:46 `raw_scans` raw_scans for run_20261216_0000 holds 92 rows with only 46 distinct scan_ids [E09]
3. 2026-12-16 00:01:46 `fct_shipment_events` The duplicates pass through stg_scans, which has no dedup, into the fact table, for MAA only [E08]
4. 2026-12-17 12:48:00 `mart_hub_sla` count(*) over the duplicated rows inflates scan_events and the monitor alerts [E01]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 2206 minutes before the alert
- Hub MAA scan_events in mart_hub_sla are about doubled in 10 runs from run_20261216_0000 to run_20261217_1200 (34 duplicates in run_20261217_1200, 225 reported against 191 true). 3590 rows against 3213 distinct ids sit in fct_shipment_events. Other hubs are unaffected.

## Evidence for each claim
- raw_scans for feed maa has 3656 rows but only 3275 distinct scan_ids, while the other feeds have none. [E05: "maa | 3656 | 3275"]
- Duplicates in the maa feed exist in 10 runs, from run_20261216_0000 to run_20261217_1200, and none before. [E11: "run_20261216_0000 | run_20261217_1200 | 10"]
- In the signal run run_20261217_1200, maa has 68 rows for 34 distinct scan_ids, which is 34 duplicates. Removing them from the 225 gives the 191 seen one week earlier. [E09, E01: "run_20261217_1200 | 68 | 34 | 34"]
- The ingest_scans_maa jobs since 2026-12-16 all ran on attempt 1, so a loader retry did not append the rows twice. [E17: "actual value = 1"]
- No other feed has a duplicate scan_id within a run since run_20261216_0000, so the problem is specific to the maa source and not to shared staging code. [E18: "actual value = 0"]
- fct_shipment_events carries the duplicates only for MAA, with 3590 rows against 3213 distinct ids, while the other hubs are equal. [E08: "MAA | 3590 | 3213"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Before run_20261216_0000 the maa feed has no duplicate scan_ids within a run, so the duplicates begin with the source's delivery and not before. | == 0 | 0 | passed |
| P02 | S1 | The duplicates are already present in raw_scans, before staging SQL runs. Every duplicated maa scan_id appears exactly twice with identical shipment_id and scanned_at, so it is an exact re-send. | == 0 | 0 | passed |
| P03 | S1 | Every ingest_scans_maa job run since 2026-12-16 ran on attempt 1 only, so a retry of our loader did not append the rows twice and the doubled rows came from the source file. | == 1 | 1 | passed |
| P04 | S1 | Since run_20261216_0000 no feed other than maa has any duplicate scan_id within a run, so the problem is specific to the maa source and not to shared staging code. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The recent stg_scans.sql commit b2483da only adds a comment line, and the duplicates are already in raw_scans before staging. Other feeds are clean through the same SQL, so a shared code change would have affected them too (P04 failed for S2).
- S0: MAA scan_events are really overstated: 34 of 68 rows in the signal run are duplicates. This is not normal variation.

## Missing evidence
- The MAA source file or the partner's explanation of why it started sending each scan twice
- Whether the revenue marts are touched; fct_revenue was not checked

## Assumptions, not proven
- The duplicates come from the source file, because the loader ran once and raw_scans already shows the exact doubled rows
- The scan_id is the correct unique key for a scan event

## Proposed change (NOT APPLIED)
**Ask the MAA scan feed owner to stop sending each scan twice and to resend runs 2026-12-16 00:00 to 2026-12-17 12:00** (escalate)

raw_scans is already doubled for MAA (92 rows, 46 distinct scan_ids in run_20261216_0000), before any of our logic. The loader (load_scans.py) deletes then appends once per run_id and feed, and no commit on our side changed. Fixing the source file removes the cause, and a rerun of the loader replaces the doubled rows cleanly because it deletes by run_id and feed before appending.

1. Contact the owner of the MAA hub scan export (the team that writes gs://parcel-landing/scans/maa). Tell them that since the 2026-12-16 00:00 window every scan appears twice, with the same scan_id, shipment and timestamp. Example: run_20261216_0000 has 92 rows for 46 distinct scan_ids.
2. Ask them to find and fix the cause of the double export, then to rewrite the window files for the 10 runs from run_20261216_0000 to run_20261217_1200 with one row per scan_id.
3. Until they confirm, treat MAA scan_events in mart_hub_sla for these runs as overstated (for example 225 reported against 191 true in run_20261217_1200), and tell the operations_dashboard and customer_tracking_portal owners.
4. When corrected files are in place, rerun ingest_scans for feed maa for each affected run_id, oldest first. The DELETE by run_id and feed makes the rerun safe to repeat.
5. After the reload, rebuild downstream for each run in the same order: stg_scans, then fct_shipment_events, then mart_hub_sla, then export_tracking_portal.
6. Agree with the owner on one new check at the entry of the pipeline (for example, count of rows against count of distinct scan_id per file) so a repeat is caught on the first run, not after 2206 minutes.

Stored data: Rebuild only feed maa / hub MAA, for the 10 runs from run_20261216_0000 to run_20261217_1200, oldest to newest. For each run, in this order: 1) reload raw_scans via ingest_scans (delete then append) from the corrected file, 2) rebuild stg_scans, 3) rebuild fct_shipment_events, 4) rebuild mart_hub_sla, 5) re-export with export_tracking_portal. Do not rebuild other hubs, they are unaffected. Do not start until the corrected files exist, otherwise the rebuild would load the doubled rows again.

### Risks
- The owner resends files that are still doubled, and the reload writes the duplicates again into raw_scans and every table after it. Mitigation: Before reloading, check the corrected file has equal row count and distinct scan_id count. After the reload, run the raw_scans check in the validation list.
- The rebuild runs out of order and mart_hub_sla or the portal export is built from old fct_shipment_events rows. Mitigation: Follow the order raw_scans, stg_scans, fct_shipment_events, mart_hub_sla, export_tracking_portal per run, oldest run first.
- Until the fix arrives, the operations_dashboard and customer_tracking_portal keep showing doubled MAA numbers, and new MAA runs keep adding more. Mitigation: Tell the dashboard and portal owners now, and ask the feed owner for a date. No change on our side is proposed in the meantime.

### Validation
- SELECT count(*), count(DISTINCT scan_id) FROM raw_scans WHERE feed = 'maa' AND run_id = 'run_20261216_0000' should return 46 and 46 (now 92 and 46).
- SELECT count(*) - count(DISTINCT scan_id) FROM fct_shipment_events WHERE hub = 'MAA' should return 0 (now 3590 rows against 3213 distinct ids, a difference of 377).
- mart_hub_sla scan_events for hub MAA in run_20261217_1200 should equal 191 (now 225).
- The next MAA run after the fix should load with rows_written equal to its distinct scan_id count, and the scan_events monitor should stay quiet.

### Rollback
- There is no change on our side to undo. If a reloaded run turns out wrong (still doubled or incomplete), rerun ingest_scans for that run_id and feed with the correct file, then rebuild downstream in the same order.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
