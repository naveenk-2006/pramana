# final-09: Real incident

- Signal: scan_events is 225 in run_20261217_1200, one week earlier it was 191. Handheld usage did not change.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (One hub (MAA) has scan_events roughly doubled in mart_hub_sla. The other hubs and the rest of the pipeline run complete, and the export job succeeded.)
- Proposed, not applied: Quarantine duplicated MAA scan windows from run_20261216_0000 and rebuild downstream

The MAA scan feed has delivered every scan twice since run_20261216_0000. Each duplicate has the same scan_id, shipment and timestamp, so the copies are exact. The duplicates pass through fct_shipment_events into mart_hub_sla and inflate MAA scan_events, while shipments_tracked stays close to normal.

## Root cause
The MAA scan feed delivers each scan twice inside one run from run_20261216_0000 onward. Our ingest loads both copies with attempt 1 and success, and no code or config change on our side explains it.

Component: `ingest_scans_maa`, time: 2026-12-16 00:01:20 UTC

## Causal chain
1. 2026-12-16 00:01:20 `ingest_scans_maa` MAA scan feed starts delivering each scan twice within one run [E20]
2. 2026-12-16 00:01:46 `raw_scans` raw_scans holds 92 MAA rows for 46 distinct scan_ids in run_20261216_0000 [E19]
3. 2026-12-17 12:06:13 `fct_shipment_events` fct_shipment_events keeps the repeated MAA rows, with 34 repeats in run_20261217_1200 [E12, E06]
4. 2026-12-17 12:09:41 `mart_hub_sla` mart_hub_sla counts the duplicated rows, giving MAA scan_events of 68 [E05, E06]
5. 2026-12-17 12:48:00 `mart_hub_sla` data-monitor raises SIG-4780 on scan_events 225 for run_20261217_1200 [E01]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 2206 minutes before the alert
- MAA scan_events is 68 in run_20261217_1200 against 37 a week earlier. Since run_20261216_0000, all 10 MAA runs have exactly half their raw rows repeated (E42). The non-MAA feeds are clean (E33).

## Evidence for each claim
- MAA scan_events in run_20261217_1200 is 68, against 37 in run_20261210_1200 one week earlier. [E05: "run_20261217_1200 | MAA | 68 | 33"]
- Every MAA run from run_20261216_0000 to run_20261217_1200 has exactly half its raw rows repeated, and the MAA runs before that have none. [E42, E19: "run_20261216_0000 | MAA | 92 | 46 | 46"]
- The non-MAA feeds in run_20261216_0000 have zero repeated scan_ids, so the duplication is confined to the MAA feed. [E33: "run_20261216_0000 | blr | 44 | 44 | 0"]
- Repeated copies share the same scanned_at and shipment_id, so they are exact double-writes. [E29: "1192699123 | 2 | 1 | 1 | 1 | 1"]
- No ingestion commit landed between 2026-12-15 and 2026-12-16, and the last load_scans.py change (c4859d4) was a comment-only edit on 2026-12-14. [E54, E60: "+# todo 13: add metrics"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the MAA extra rows come from a repeated feed, raw_scans for MAA on 2026-12-17 holds more rows than distinct scan_ids, with repeats sharing scan_id across feeds. | > 0 | 34 | passed |
| P02 | S1 | The MAA repeat is confined to the 2026-12-17 run: the 2026-12-16 MAA raw rows have no repeated scan_ids. | == 0 | 45 | failed |
| P03 | S2 | If the MAA duplicates come from a repeated source resend that began on 2026-12-16, the MAA raw_scans rows from 2026-12-15 runs have no repeated scan_ids while the 2026-12-16 runs do. | == 0 | 0 | passed |
| P04 | S2 | If the duplicates are a repeated source window, every scan_id in the 2026-12-16 00:00 MAA run also appears in the 2026-12-15 20:00 MAA run. | == 0 | 0 | passed |
| P05 | S2 | If the MAA 12-16 00:00 run writes each scan twice from one source window, every repeated scan_id in that run has the same shipment_id and scanned_at across its two copies, so no repeated scan_id has more than one distinct scanned_at. | == 0 | 0 | passed |
| P06 | S2 | If the duplicates are confined to the MAA feed, the 2026-12-16 00:00 run's non-MAA feeds have zero repeated scan_ids while its MAA feed has repeats. | == 0 | 0 | passed |
| P07 | S2 | If the MAA feed started writing each scan twice at 2026-12-16 00:00, no TEST-status MAA rows exist in any run before 2026-12-16 00:00, while TEST rows appear in the 2026-12-16 00:00 run and later. | == 0 | 58 | failed |
| P08 | S2 | If the MAA repeats come from a source that resends each scan within the same window, every MAA run from 2026-12-16 00:00 onward has repeated_rows equal to half its row count, and no run before has any. | between [10, 11] | 10 | passed |
| P09 | S2 | If the MAA feed's own rows double-count repeats (not the mart), the mart's scan_events for MAA on 12-17 12:00 equals the distinct scan count in fct_shipment_events plus its repeated_rows, so scan_events minus distinct scan_ids equals 34. | == 34 | 34 | passed |
| P10 | S2 | If the MAA duplicates are a source resend that began with the 2026-12-16 00:00 run, the MAA rows of 2026-12-16 00:00 have a first_scan time earlier than the 2026-12-15 20:00 run's last_scan time, which is an overlap in source windows. | > 0 | 0 | failed |
| P11 | S2 | If the MAA repeats are an exact double-write inside the 12-16 00:00 run, the rows of that run whose scan_id is repeated have the same status in both copies, so no repeated scan_id has two different statuses. | == 0 | 0 | passed |
| P12 | S2 | If the loader double-appends, the 12-16 00:00 MAA run's scan rows are each duplicated with identical row content in every feed status, so the repeat count per status equals exactly half the status row count. | == 0 | 0 | passed |
| P13 | S2 | No commit touching the ingestion code landed between 2026-12-15 00:00 and 2026-12-16 00:00, so the MAA doubling is not caused by a code change on our side. | == 0 | 0 | passed |
| P14 | S2 | The MAA shipments_tracked in mart_hub_sla stays flat across the change: on 2026-12-17 12:00 it equals the distinct shipment count of MAA in fct_shipment_events, while scan_events is inflated. | == 0 | 0 | passed |
| P15 | S3 | Across all non-MAA hubs, no scan_id repeats in any run from 2026-12-16 00:00 to 2026-12-17 12:00, so the duplication is specific to the MAA feed. | == 0 | 0 | passed |
| P16 | S3 | Since 2026-12-16 00:00, no MAA scan_id appears more than twice in any single run, which fits a feed that writes each scan exactly two times rather than a retry loop or fan-out. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Predicted the repeats were confined to run_20261217_1200, but run_20261216_0000 has 45 repeats (P02 failed).
- S2: The mart_hub_sla SQL has no join, so a join fan-out cannot create the duplicates (E09). Its later passed predictions are attributed to the source-duplicate mechanism now stated in S3.

## Missing evidence
- The raw MAA landing files from gs://parcel-landing/scans/maa, to see whether the source file really contains each scan twice
- Source-system or MAA feed change logs for 2026-12-15 20:00 to 2026-12-16 00:00
- Whether MAA stg_scans and mart_revenue MAA counts were also affected

## Assumptions, not proven
- The source, not our loader, writes each scan twice. Our loader is inferred from the code and the single successful attempt, not proven from the landing files.
- The TEST status rows are unrelated to the change, since they also appear before 2026-12-16 (E36).

## Proposed change (NOT APPLIED)
**Quarantine duplicated MAA scan windows from run_20261216_0000 and rebuild downstream** (data_correction)

The MAA feed delivers each scan twice in one run from run_20261216_0000 onward; raw_scans already holds the duplicates (92 rows for 46 scan_ids), so the duplicates pass through fct_shipment_events into mart_hub_sla and inflate MAA scan_events. Removing the repeated rows at the source of the bad windows removes the cause in our data.

1. Pause ingest_scans_maa so no further duplicated MAA windows land in raw_scans.
2. Quarantine the 10 MAA runs from run_20261216_0000 onward: move their raw_scans rows to a quarantine table, keeping them for audit.
3. Ask the MAA feed owner to re-send the 10 affected windows, one copy per scan_id, and confirm that raw row count equals distinct scan_id count for each run.
4. Load the corrected windows, then rebuild stg_scans, fct_shipment_events, and mart_hub_sla for the affected runs, in that order.
5. Re-run the data-monitor check for SIG-4780 after the rebuild.

Stored data: Rebuild stg_scans, fct_shipment_events and mart_hub_sla for all 10 MAA runs from run_20261216_0000 onward, after the source is re-sent or the duplicate copies are removed. Non-MAA feeds are clean and need no rebuild.

### Risks
- Deduplicating by scan_id alone could drop genuine repeat scans of the same shipment at different timestamps. Mitigation: Dedupe on the exact match of scan_id, shipment, and timestamp, since the diagnosis found the copies are exact.
- Quarantining the windows reduces MAA scan_events in the interim, so SLA reports for those runs will look low until the rebuild completes. Mitigation: Mark the affected runs in the dashboard as pending re-send until the rebuild is finished.
- The feed owner may not be able to re-send quickly, delaying the rebuild. Mitigation: Keep the quarantined rows, so the dedupe can be applied to the existing data as a fallback.

### Validation
- SELECT COUNT(*) - COUNT(DISTINCT scan_id) FROM raw_scans WHERE source = 'MAA' AND run_id >= 'run_20261216_0000'; expect 0.
- SELECT scan_events FROM mart_hub_sla WHERE run_id = 'run_20261217_1200' AND source = 'MAA'; expect 37, matching the value from a week earlier.
- SIG-4780 clears on the next data-monitor run for run_20261217_1200.

### Rollback
- If the rebuilt MAA counts look wrong, restore the quarantined rows to raw_scans and re-run the rebuild. Do this only if the source re-send was verified as the duplicate-free version.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
