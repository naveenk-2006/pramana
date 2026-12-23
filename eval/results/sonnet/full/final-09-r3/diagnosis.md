# final-09: Real incident

- Signal: scan_events is 225 in run_20261217_1200, one week earlier it was 191. Handheld usage did not change.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (The hub operations dashboard overstates scan_events for MAA, and the doubling has persisted since 2026-12-16 00:00. Only one of five hubs is affected, shipments_tracked is correct, and all jobs succeeded.)
- Proposed, not applied: Ask the maa feed owner to stop sending each scan row twice and to resend the affected windows, then rebuild maa downstream

Since run_20261216_0000 the maa landing feed delivers every scan row twice. The loader appends what it reads, so the copies pass through raw_scans, stg_scans and fct_shipment_events. count(*) in mart_hub_sla then doubles MAA scan_events while shipments_tracked stays flat. Other hubs are clean and no code or config change explains it.

## Root cause
The maa landing file (gs://parcel-landing/scans/maa) started delivering each scan row twice from run_20261216_0000. The copies are exact duplicates and already present in ingest_scans_maa rows_written (92 vs about 45 before).

Component: `raw_scans`, time: 2026-12-16 00:01:20 UTC

## Causal chain
1. 2026-12-16 00:01:20 `ingest_scans_maa` The maa load wrote 92 rows, about double the previous runs, with the duplicated scans already in the landing data [E22]
2. 2026-12-16 00:05:20 `stg_scans` stg_scans passed the copies through (258 rows) because it only filters TEST status and has no dedup [E22, E08]
3. 2026-12-16 00:06:23 `fct_shipment_events` fct_shipment_events kept the duplicate MAA rows (258 rows written) [E22]
4. 2026-12-16 00:09:45 `mart_hub_sla` mart_hub_sla counts rows with count(*), so MAA scan_events was inflated while distinct shipments were unchanged [E22, E06]
5. 2026-12-17 12:48:00 `mart_hub_sla` The data monitor flagged scan_events of 225 against 191 a week earlier [E01]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 2206 minutes before the alert
- MAA scan_events in mart_hub_sla is doubled in every run since run_20261216_0000. fct_shipment_events holds 377 extra MAA rows, 754 rows for 377 distinct scan_ids. The other four hubs and shipments_tracked are unaffected.

## Evidence for each claim
- In raw_scans the maa feed holds exactly twice as many rows as distinct scan_ids, starting at run_20261216_0000 (92 rows, 46 distinct). [E09: "run_20261216_0000 | 92 | 46"]
- In fct_shipment_events since run_20261216_0000, MAA has 754 rows for 377 distinct scan_ids, while BLR, BOM, DEL and HYD have 0 extra rows. [E23: "MAA | 754 | 377 | 377"]
- The duplicates are exact copies: 381 scan_ids are repeated, none with differing values and none across runs, so the doubling happens within a single load. [E18: "381 | 0 | 0"]
- Real growth is ruled out: the average distinct maa scans per run since 2026-12-16 is 38.1, in the normal range. [E20: "actual value = 38.1"]
- The ingest job's rows_written equals the raw_scans row count for maa since run_20261216_0000 (difference 0), so the doubling came in with the landing file and not from our SQL. [E21: "actual value = 0"]
- shipments_tracked stayed flat while scan_events rose: run_20261217_1200 shows 225 scan events for 186 shipments, against 191 and 185 on 2026-12-10. [E04: "run_20261217_1200 | 225 | 186 | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | Distinct maa scan_ids per run since run_20261216_0000 are at the normal level (about 25 to 45), so the extra rows are copies and not real growth. | between [25, 45] | 38.1 | passed |
| P02 | S3 | For maa runs since run_20261216_0000, the ingest job's rows_written equals the row count in raw_scans, so the doubled rows came in with the landing file and were not created later by our SQL. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S1
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Real business growth at MAA is ruled out: distinct maa scan_ids per run average 38.1, in the normal range, and the rest of the rows are exact copies (E20, E18).
- S1: A lost dedup step in staging or fct is ruled out. stg_scans.sql never had dedup, no commit changed ingestion or SQL logic (c4859d4 only added a comment), and the doubling is already in raw_scans and in ingest rows_written (E13, E21).

## Missing evidence
- The contents of the raw gs://parcel-landing/scans/maa/*.json files, to confirm the source wrote duplicates
- Any notice or change on the maa hub or partner side around 2026-12-16 00:00

## Assumptions, not proven
- The duplicate rows come from the landing file, since rows_written already includes them and the loader delete-then-append logic is idempotent
- The count(*) in mart_hub_sla is the intended logic and only the input data is wrong

## Proposed change (NOT APPLIED)
**Ask the maa feed owner to stop sending each scan row twice and to resend the affected windows, then rebuild maa downstream** (escalate)

raw_scans is already doubled before any of our logic: the maa file in gs://parcel-landing/scans/maa has delivered every scan row twice since run_20261216_0000 (ingest_scans_maa wrote 92 rows against about 45 before). The other four hubs are clean and no code or config change matches that time. The fix is at the source. Replaying a dedup of the maa rows on the private copy left zero repeated scan_ids (predict P03 passed), so correct input is enough to restore the marts.

1. Contact the owner of the maa hub scan export (the team that writes gs://parcel-landing/scans/maa). Tell them that since run_20261216_0000 (2026-12-16 00:01:20) each scan row appears twice in the file, and ask them to find and fix the cause on their side.
2. Ask them to resend corrected maa files for every window from run_20261216_0000 to the latest run, with each scan_id once.
3. Until the corrected files arrive, treat MAA scan_events in mart_hub_sla and the MAA rows of fct_shipment_events as unreliable for runs since run_20261216_0000, and tell operations_dashboard and customer_tracking_portal users.
4. Once the files are replaced, re-run the maa load (load_scans, feed maa) for each affected run_id, oldest first. The loader deletes by run_id and feed before appending, so a rerun does not add more copies.
5. After each maa reload, rebuild stg_scans, then fct_shipment_events, then mart_hub_sla for the same run_id before moving to the next run.
6. Do not change stg_scans.sql, load_scans.py or mart_hub_sla.sql for this incident. A dedup or an entry check on raw_scans can be a separate follow-up decision.

Stored data: Rebuild only the maa feed, for every run_id from run_20261216_0000 to the latest run, oldest first. For each run: 1) reload raw_scans for feed maa from the corrected file, 2) rebuild stg_scans, 3) rebuild fct_shipment_events, 4) rebuild mart_hub_sla. The other four hubs need no rebuild. The 377 extra MAA rows in fct_shipment_events (754 rows for 377 distinct scan_ids) must be gone after the rebuild.

### Risks
- The owner may resend files that are still duplicated, and the rebuild would reproduce the same doubled counts. Mitigation: Check the raw_scans maa feed for repeated scan_ids right after each reload and before rebuilding stg_scans.
- Rebuilding runs out of order leaves fct_shipment_events and mart_hub_sla inconsistent with raw_scans for some windows. Mitigation: Go oldest to newest, and finish raw_scans, stg_scans, fct_shipment_events, mart_hub_sla for one run before starting the next.
- While the feed is not fixed, new runs keep adding doubled maa rows, and the dashboard and customer portal keep showing inflated MAA scan_events. Mitigation: Mark MAA figures as unreliable to consumers until the first clean reload, and repeat the rebuild for runs created in the meantime.
- The loader only deletes by run_id and feed, so a reload for a wrong run_id leaves the doubled rows in place. Mitigation: Use the run_ids from job_runs for ingest_scans_maa and compare rows_written afterwards.

### Validation
- SELECT count(*) - count(DISTINCT scan_id) FROM raw_scans WHERE feed = 'maa' returns 0.
- job_runs rows_written for ingest_scans_maa on the reloaded runs is back to about 45, not 92.
- SELECT count(*) - count(DISTINCT scan_id) FROM fct_shipment_events WHERE hub = 'MAA' returns 0, and the 377 extra MAA rows are gone.
- mart_hub_sla MAA scan_events for the rebuilt runs is about half the doubled value (the 225 flagged in run_20261217_1200 should fall back toward the 191 level of a week earlier), and shipments_tracked is unchanged.
- The other four hubs show the same scan_events and shipments_tracked as before the rebuild.

### Rollback
- Nothing in our systems is changed by this proposal. If a corrected resend turns out to be wrong, reload the previous maa file for that run_id, rebuild the downstream tables for that run, and ask the owner again.

### Replayed on a private copy
- After removing exact duplicate rows from raw_scans, the maa feed has no repeated scan_id Expected == 0, got 0: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
