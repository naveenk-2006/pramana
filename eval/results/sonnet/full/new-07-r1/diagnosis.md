# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (One of five hubs is affected, but the wrong timestamps flow into customer-facing tracking portals, the operations dashboard and the hub SLA mart, and the problem is still ongoing.)
- Proposed, not applied: Ask the hyd scan feed owner to fix the +5.5 h scanned_at shift and resend 10 runs

From the 2026-12-08 08:00 run onward, the hyd scan feed delivers scanned_at values about 5.5 hours ahead of real time. raw_scans is already wrong, so the future-dated scans pass unchanged through stg_scans into fct_shipment_events. No other feed is affected, and no code or config change preceded the shift.

## Root cause
The hyd source began sending scanned_at about 5.5 h ahead of true UTC (an IST-sized offset) from run_20261208_0800. The offset is constant, only hyd is affected, and there was no change on our side before the shift.

Component: `raw_scans (hyd feed, ingest_scans_hyd)`, time: 2026-12-08 08:00:20 UTC

## Causal chain
1. 2026-12-08 08:00:20 `raw_scans` First hyd run with every scan dated after the run start; the 04:00 run still had 0 future scans [E09]
2. 2026-12-08 08:05:00 `stg_scans` Staging only filters TEST rows and passes scanned_at through unchanged [E05]
3. 2026-12-09 20:48:00 `fct_shipment_events` The monitor flags future-dated scans; all of them are HYD [E22]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_maa, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 2207 minutes before the alert
- 377 of 3236 hyd scans in fct_shipment_events are future-dated, in 10 hyd runs from 2026-12-08 08:00 to 2026-12-09 20:00. Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla and operations_dashboard. The other four hubs are clean.

## Evidence for each claim
- Only the hyd feed has future-dated scans: 377 of 3236 in stg_scans, and none for the other four feeds. [E04: "hyd | 3236 | 377"]
- The shift starts exactly at the 2026-12-08 08:00 run. The 04:00 run had 0 future scans, while all 42 hyd scans of the 08:00 run are in the future. [E09: "run_20261208_0800 | 2026-12-08 08:00:20 | 42 | 42 | 3.52"]
- In raw_scans, before any of our logic, the hyd scan-to-run offset rises by a constant 5.48 hours after that run. [E17: "actual value = 5.48"]
- No other feed has any scan dated after its run start in raw_scans, so the fault is isolated to the hyd source. [E18: "actual value = 0"]
- No commit touching ingestion/ or sql/stg_scans.sql landed between the last good run and the first bad run, so our code did not cause the shift. [E13: "actual value = 0 -> passed"]
- The bad data reaches customer-facing and operational consumers downstream of fct_shipment_events. [E20: "customer_tracking_portal"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No commit touching ingestion/ or sql/stg_scans.sql landed between the last good hyd run (2026-12-08 04:00) and the first bad run (2026-12-08 08:00), so the shift was not caused by our code. | == 0 | 0 | passed |
| P02 | S1 | In raw_scans the hyd feed's scan-to-run-start offset rises by a constant of about 5.5 hours (between 5.0 and 6.2) from the 2026-12-08 08:00 run onward, compared with earlier runs since 2026-12-01. | between [5.0, 6.2] | 5.48 | passed |
| P03 | S1 | No other feed (blr, bom, del, maa) has any scan dated after its run start in raw_scans, so the fault is isolated to the hyd source. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: No ingestion or stg_scans commit landed before the first bad run (P01 passed, S2 failed). The later load_scans.py and partner_api.py commits only add comments, and load_scans.py does not touch timestamps.
- S0: Data is wrong: 377 hyd scans in fct_shipment_events are dated after the run that loaded them, and the problem persists in every run since 2026-12-08 08:00.

## Missing evidence
- The raw hyd landing files in gs://parcel-landing/scans/hyd to confirm the producer's timestamp format or timezone
- Any notice from the hyd hub or scanner vendor about a clock or timezone change
- Why the source shifted; this is not visible in the available data

## Assumptions, not proven
- The 5.5 h offset is an IST-versus-UTC timezone mix-up at the source; this is inferred from the size of the shift, not proven
- load_scans.py does not alter scanned_at, based on the 13-line file read

## Proposed change (NOT APPLIED)
**Ask the hyd scan feed owner to fix the +5.5 h scanned_at shift and resend 10 runs** (escalate)

raw_scans is already wrong at load. load_scans.py appends the rows from gs://parcel-landing/scans/hyd/ unchanged, stg_scans.sql only filters TEST rows, and fct_shipment_events.sql only joins to shipments. Nothing in our code touches scanned_at, so a code change here would only hide a source clock problem. The shift is constant, affects only hyd and starts at run_20261208_0800. The fix has to come from the hyd source, followed by a rebuild of the stored windows.

1. Contact the owner of the hyd handheld scan export, which is the team that produces the files in gs://parcel-landing/scans/hyd/. Tell them that scanned_at has been about 5.5 h ahead of true UTC since run_20261208_0800 (2026-12-08 08:00), and that the 04:00 run was still correct. Ask them to check the timezone or clock handling in the exporter, since the offset is IST-sized. Ask whether scanned_at is now local time labelled as UTC.
2. Ask the owner to confirm the cause, fix it at source, and say from which run the feed is correct again.
3. Ask the owner to resend corrected files for the 10 hyd windows, from 2026-12-08 08:00 to 2026-12-09 20:00 (runs every 4 h). Until they confirm, do not edit raw_scans by hand and do not add a -5.5 h shift in our code.
4. Until the fix is confirmed, tell the consumers of customer_tracking_portal, export_tracking_portal, mart_hub_sla and operations_dashboard that HYD scan times since 2026-12-08 08:00 are about 5.5 h too late. Every hyd row in these 10 runs is shifted, not only the 377 rows that are in the future.
5. After the corrected files arrive, re-run ingest_scans_hyd for each of the 10 windows, oldest first. load_scans.py deletes by run_id and feed before appending, so a re-run replaces the old rows and does not duplicate them. Then rebuild downstream as described in data_repair.
6. Suggest to the platform team a separate follow-up: an entry check on raw_scans that flags any scanned_at later than the run start, so the next shift is caught at ingest. This is not part of this change.

Stored data: Rebuild only hub/feed hyd for the 10 runs from run_20261208_0800 to run_20261209_2000, oldest first, after the owner has fixed the source and resent the files. For each run, in this order: 1) raw_scans (re-run ingest_scans_hyd, which deletes and reloads that run_id and feed), 2) stg_scans for the run_id, 3) fct_shipment_events for the run_id. After all 10 runs are rebuilt, rebuild mart_hub_sla for the affected period, then refresh customer_tracking_portal, export_tracking_portal and operations_dashboard. Other feeds and runs do not need a rebuild.

### Risks
- If the source fixes the clock only going forward and does not resend history, the 10 windows stay wrong and mart_hub_sla for HYD stays inaccurate. Mitigation: Get written confirmation of the first correct run and of the resend. If a resend is impossible, agree with the engineer and the owner on a separate, explicit, documented correction of those 10 windows.
- Shifting scanned_at by -5.5 h in stg_scans would be wrong if the source later fixes itself, because it would then move correct data 5.5 h too early. Mitigation: Do not add a compensating shift in our code. Fix the data at source.
- Rebuilding fct_shipment_events and mart_hub_sla out of order could leave HYD SLA figures based on the old shifted scans. Mitigation: Follow the order raw_scans, stg_scans, fct_shipment_events, then mart_hub_sla, and refresh the consumers last.

### Validation
- After the rebuild: SELECT COUNT(*) FROM raw_scans WHERE feed = 'hyd' AND scanned_at > run start time, over the 10 rebuilt runs. Expect 0 (was 377 future-dated rows in fct_shipment_events).
- Row count for HYD in fct_shipment_events over the 10 runs should still be 3236, with the same scan_ids and only scanned_at changed.
- For a sample of scan_ids, scanned_at in the rebuilt rows should be 5.5 h earlier than the old values.
- The future-scan monitor on fct_shipment_events should report 0 future-dated scans for HYD, and the new hyd runs after the fix should also show 0.

### Rollback
- This proposal changes no code or config. If the resent files turn out to be wrong or incomplete, re-run ingest_scans_hyd for the affected run_id with the previous file, which restores the earlier state, and then rebuild downstream again in the same order.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
