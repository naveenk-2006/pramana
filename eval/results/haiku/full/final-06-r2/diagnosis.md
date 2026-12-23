# final-06: Real incident

- Signal: Operations dashboard shows old numbers. No failed task in Airflow.
- Confidence: **LOW**
- Domain: data quality or source data
- Severity: high (mart_hub_sla is tier 1 with a 300-minute freshness SLA, used by the operations dashboard and customer tracking portal, and the scan counts were low for about 20 hours.)
- Proposed, not applied: Ask the scan partner owner to confirm and resend the 2026-12-06 04:00 scan feeds

The scan feeds delivered far fewer scan events starting with the 2026-12-06 04:00 file drop, and every hub was affected. Raw, staging, fact and mart layers all carry the low counts, so the pipeline ran successfully on short input. Volume returned to normal at run_20261207_0400, and the underlying partner or landing-side cause is not confirmed.

## Root cause
Scan ingest jobs for run_20261206_0800 logged 6 to 7 rows per feed at the 04:00 window, and the run ended with 67 rows in total across all feeds.

Component: `raw_scans`, time: 2026-12-06 04:01:29 UTC

## Causal chain
1. 2026-12-06 04:01:29 `raw_scans` Scan ingest jobs for run_20261206_0800 logged 6 to 7 rows per feed, far below the normal volume. [E52]
2. 2026-12-06 08:01:36 `raw_scans` The 08:00 run holds 67 scan rows in total. [E64]
3. 2026-12-06 08:00:00 `stg_scans` stg_scans carried the same low counts forward for run_20261206_0800. [E10]
4. 2026-12-06 08:00:00 `fct_shipment_events` fct_shipment_events held the same count for run_20261206_0800, matching raw_scans. [E10]
5. 2026-12-06 08:00:00 `mart_hub_sla` mart_hub_sla reported the reduced scan_events for run_20261206_0800. [E08]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 5086 minutes before the alert
- About 20 hours of mart_hub_sla and fct_shipment_events from run_20261206_0800 to run_20261207_0000 carried roughly one third of normal scan volume, about 67 rows per run against 200, and the dashboard showed stale numbers.

## Evidence for each claim
- The 2026-12-06 08:00 run has 67 raw scan rows, while run_20261207_1200 returns to 200. [E64: "run_20261207_1200 | 200"]
- The count stays low from 2026-12-06 08:00 through 2026-12-07 00:00 and recovers at run_20261207_0400 with 105 rows. [E33, E62: "run_20261207_0400 | 105"]
- raw_scans, stg_scans, fct_shipment_events and mart_hub_sla hold identical per-run counts, so the drop was already present when the data arrived. [E10: "run_20261206_0800 | 67 | 65"]
- The ingestion code change 61ece6b only added comment lines, so no change on our side explains the drop. [E15: "+# todo 3: add tracing"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | If a scan feed stopped delivering, raw_scans rows for the latest run_id will be lower than the average of the previous four runs. | >= 180 | 199 | passed |
| P02 | S3 | If the partner sent fewer scans from 2026-12-06 08:00, the average raw_scans per run for the 4 runs before run_20261206_0800 should be much higher than for the 4 runs from run_20261206_0800 onward, and the pre-drop average should be near 200. | between [180, 220] | 158.0 | failed |
| P03 | S4 | If ingestion truncates pulls with a fixed row or time cap, the per-run scan count for every run from run_20261206_0800 onward should sit at or below a common ceiling of about 70, while runs before it sit near 200. | <= 80 | 71 | passed |
| P04 | S4 | If a page-size or page-count setting caps each pull, the number of pages fetched per feed from run_20261206_0800 onward should equal a fixed value, and the logged rows_written for every feed should be the same ceiling, not partner-driven. | == 0 | 12 | failed |
| P05 | S3 | If the partner returned fewer scan events from 2026-12-06 08:00, the raw_scans rows for run_20261206_0800 should match the feed-level counts from the partner's own logs, and the same feed's counts in run_20261206_0400 should be near 20 per feed, i.e. the drop is partner-side, not in our pull. | between [8, 16] | 6 | failed |
| P06 | S4 | If ingestion requests a fixed time window per run and the window for run_20261206_0800 is narrower than earlier runs, the scanned_at span of raw_scans for run_20261206_0800 should be under 4 hours, while run_20261206_0400 spans about 4 hours and the 0800 run starts at 04:00 or later. | < 4 | 4 | failed |
| P07 | S3 | If the source sent fewer scan events starting with the 2026-12-06 04:00 file drop, the total raw_scans rows for run_20261206_0800 should be under 25 percent of the total for run_20261205_2000, which was normal. | < 40 | 35.0 | passed |
| P08 | S3 | If the partner sent fewer scan events for the 2026-12-06 08:00 run, the sum of raw_scans rows for run_20261206_0800 across all feeds should be lower than the sum for run_20261206_0400 by at least 40 rows, but the mart_hub_sla row count per hub should remain 5 for both runs. | >= 40 | -34 | failed |
| P09 | S4 | If a common cap truncates each feed's pull, the maximum per-feed count in every run from 2026-12-06 08:00 through 2026-12-07 00:00 should be at or below 16 rows, the same ceiling for all feeds. | <= 16 | 16 | passed |
| P10 | S4 | If a per-feed ceiling of about 16 rows caused the drop, the logged rows_written for every ingest_scans job in the 2026-12-06 08:00 run should be 16 or lower, and the maximum per-feed count in the 2026-12-06 04:00 run should be above 16 because that run was not capped. | == 0 | Binder Error: Referenced column "run_id" not found in FROM c | error |
| P11 | S4 | If a per-feed cap limited the scans pulled from 2026-12-06 08:00 to 2026-12-07 00:00, the number of ingest_scans jobs whose logged rows_written exceeds 16 across that whole window should be zero, while the 2026-12-06 04:00 run logged at least one job above 16. | == 0 | 0 | passed |
| P12 | S4 | If a per-feed cap ended at 2026-12-07 00:00, the maximum rows_written logged by any ingest_scans job in the 2026-12-07 04:00 window should exceed 16, and the first job above 16 should appear after 2026-12-07 03:50. | > 0 | 5 | passed |
| P13 | S4 | If a config or deployment change in the ingestion path caused the cap, the Composer log should show a Deployed or config-change line for an ingestion file or jobs.yaml between 2026-12-06 04:00 and 2026-12-06 08:00. | > 0 | 0 | failed |
| P14 | S4 | If the cap came from a per-feed row limit in the ingestion path, the ingest_scans rows_written values logged for run_20261206_0800 should be identical to the raw_scans counts for that run, with no feed reading above 16 in any log line between 2026-12-06 08:00 and 2026-12-07 00:30. | == 1 | 0 | failed |
| P15 | S3 | If the partner's scan files were short from 2026-12-06 04:00, the number of raw_scans rows for run_20261206_0800 with scanned_at before 2026-12-06 04:00 should be zero, and the 0400 run should show scanned_at values from the prior window only. | == 0 | 0 | passed |
| P16 | S3 | If the partner's scan files were short from the 2026-12-06 04:00 drop, the 2026-12-06 04:00 run should show the same low per-feed counts (6 to 7 rows) as the logged rows_written, and the 0800 run should be 12 to 16 per feed, so the sum of per-feed counts for run_20261206_0400 should be between 30 and 40. | between [30, 40] | 33 | passed |
| P17 | S3 | If the partner's scan files were short for the 2026-12-06 04:00 to 2026-12-07 00:00 window, the mart_hub_sla scan_events for run_20261206_0800 should be less than 40 percent of the same run's value on the prior Wednesday run_20261202_0800. | < 40 | 34.0 | passed |
| P18 | S3 | If the partner's scan files were short from the 2026-12-06 04:00 drop, the per-feed raw_scans counts for run_20261207_0400 should be above the 2026-12-06 0800 counts for every feed, and the 0400 run on 2026-12-07 should total at least 100 rows. | >= 100 | 105 | passed |
| P19 | S3 | If the partner's scan files were short from the 2026-12-06 04:00 drop, the logged rows_written for the 2026-12-06 04:00 ingest jobs should be 6 or 7 per feed, while the 2026-12-06 08:00 ingest jobs log 12 to 16 per feed. | >= 4 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 3 failed for S3
- [ ] No sealed prediction failed: 3 failed, 5 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S4; still open: S0, S2
- [x] The event that started it is known: origin: source_data
- [ ] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S4: Its per-feed cap prediction failed (P04: 12 rows, not a fixed ceiling; P06: window span was 3.8 hours, not narrower; P13 and P14: no deploy or cap setting found), and the 04:00 run's low counts exist before any ingest cap could apply.

## Missing evidence
- Per-file row counts or sizes in gs://parcel-landing/scans for the 2026-12-06 04:00 window, to confirm a short source drop.
- Partner-side counts for the same window, which were not available.
- Any change record or incident notice from the scan source around 2026-12-06 04:00.

## Assumptions, not proven
- The partner or landing-side scan feed sent fewer events, since no change on our side was found. This is inferred, not proven.
- Recovery at run_20261207_0400 reflects the source returning to normal.

## Proposed change (NOT APPLIED)
**Ask the scan partner owner to confirm and resend the 2026-12-06 04:00 scan feeds** (escalate)

raw_scans received 6 to 7 rows per feed for run_20261206_0800 while normal volume is about 200 rows per run. The pipeline ran successfully on that short input, so the cause is in the delivered files, not in our SQL. The diagnosis confidence is LOW and the partner or landing-side cause is not confirmed, so the owner has to confirm it.

1. Send the scan-feed owner the file-level evidence: ingest_scans_blr logged rows_written=6 at 2026-12-06 04:01:29, and run_20261206_0800 holds 67 rows in total across all feeds.
2. Ask the owner whether the 04:00 drop was truncated, partially uploaded, or sent with a different partition or date filter, and to confirm the root cause.
3. Ask the owner to resend the complete files for the 2026-12-06 04:00 drop for all five hubs, and to confirm the row count per feed before resending.
4. Ask the owner to confirm whether the drops from 2026-12-06 08:00 through 2026-12-07 00:00 were also short, since the diagnosis says volume returned to normal only at run_20261207_0400.

Stored data: Quarantine raw_scans rows for run_20261206_0800 through run_20261207_0000 until the owner confirms the resend. After the resend is loaded, rebuild in this order: raw_scans, stg_scans, fct_shipment_events, mart_hub_sla. Do not rebuild until the full resend is confirmed.

### Risks
- The diagnosis confidence is LOW, so the short volume may have a cause other than the partner (for example a landing-side change, or real business demand). Mitigation: Ask the owner to confirm the cause in writing before the rebuild. If the owner says the low volume was real, leave the data as it is and document it.
- Quarantining the windows removes them from the dashboard and customer_tracking_portal, and those consumers may read stale numbers meanwhile. Mitigation: Tell the operations dashboard and portal owners about the quarantine and the expected restore time before it starts.

### Validation
- After the resend is loaded, run: SELECT run_id, COUNT(*) FROM raw_scans WHERE run_id = 'run_20261206_0800' GROUP BY run_id. Expect about 200 rows, not 67. Confirm the column name run_id first, since it is inferred from the diagnosis quote.
- Compare per-feed counts for ingest_scans_blr, bom, del, hyd, maa on run_20261206_0800 with the same feeds on run_20261207_0400. Expect no feed below about 40 rows.

### Rollback
- If the resend is rejected or the cause is confirmed as real business volume, restore the quarantined windows from the pre-quarantine snapshot and close the incident with no data change.
- If the rebuild produces wrong counts, restore the previous mart_hub_sla and fct_shipment_events partitions and rebuild again from the confirmed raw_scans.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
