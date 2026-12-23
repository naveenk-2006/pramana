# final-09: Real incident

- Signal: scan_events is 225 in run_20261217_1200, one week earlier it was 191. Handheld usage did not change.
- Confidence: **LOW**
- Domain: data quality or source data
- Severity: high (mart_hub_sla.scan_events is overstated for the maa hub from run_20261216_0000 onward; the data is complete and nothing is lost, but the SLA figure is inflated.)
- Proposed, not applied: Quarantine and reload the duplicated maa scan windows after the maa owner resends them

The maa scan feed has delivered every scan twice since run_20261216_0000, with identical scanned_at values in each pair. The loader wrote both copies as delivered, so stg_scans and mart_hub_sla count them twice, while the other four feeds stay clean. The origin is a change in what the maa source sends; the source-side cause is not visible in the data.

## Root cause
The maa feed began delivering each scan as two identical rows (feed maa, run_20261216_0000: 92 rows, 46 distinct scan_ids), while non-maa feeds stayed clean.

Component: `raw_scans`, time: 2026-12-16 00:01:20 UTC

## Causal chain
1. 2026-12-16 00:01:20 `raw_scans` ingest_scans_maa starts and the maa feed for run_20261216_0000 is loaded with 92 rows for 46 distinct scan_ids. [E30]
2. 2026-12-16 00:01:46 `raw_scans` The maa load finishes and records rows_written=92, so the loader wrote the duplicated rows as received. [E39]
3. 2026-12-17 12:05:20 `stg_scans` stg_scans carries the maa duplicates through, giving 225 rows for run_20261217_1200 against 191 distinct scan_ids. [E06]
4. None `mart_hub_sla` mart_hub_sla counts the duplicated rows and raises the scan_events signal. [E01]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 2206 minutes before the alert
- mart_hub_sla.scan_events for maa is overstated: 225 reported in run_20261217_1200 against 191 distinct scans. shipments_tracked and the non-maa hubs are not affected.

## Evidence for each claim
- Every maa duplicate is an exact full-row pair from run_20261216_0000 onward. [E14, E38: "run_20261216_0000 | 46 | 46"]
- The non-maa feeds have zero duplicate scan_id rows in run_20261217_1200. [E12: "run_20261217_1200 | blr | 37 | 37 | 0"]
- In run_20261217_1200, all 34 duplicated maa scan_ids have identical scanned_at in both rows. [E52, E53: "pairs_same_time"]
- The loader wrote the rows it received: job_runs rows_written equals the raw maa row count in run_20261216_1200. [E39: "run_20261216_1200 | ingest_scans_maa | success | 90 | 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In run_20261217_1200, the number of duplicate scan_id rows in stg_scans is greater than zero, and those duplicates come from the same feed loaded twice. | > 0 | 34 | passed |
| P02 | S3 | In raw_scans for run_20261217_1200, the feed maa has duplicate scan_id rows, and the non-maa feeds have none, so a loader re-run for all feeds is not the cause. | == 0 | 0 | passed |
| P03 | S3 | In raw_scans for run_20261217_1200 and feed maa, the duplicated scan_id values also appear in the run_20261216_1200 maa rows, so the maa feed is replaying earlier scans. | > 0 | 0 | failed |
| P04 | S1 | In stg_scans for run_20261217_1200, all maa duplicate rows are exact full-row copies of another row in the same run, so the extra 34 rows are repeats of scans already loaded in that run. | > 0 | 34 | passed |
| P05 | S1 | In raw_scans for run_20261217_1200, the maa duplicate rows are all exact copies of another maa row in the same run, so the duplication happens inside one ingest attempt rather than across runs. | > 0 | 34 | passed |
| P06 | S1 | Before run_20261215, no maa run in raw_scans has duplicate scan_id rows, so the duplication began after the 2026-12-14 load_scans.py commit window. | == 0 | 0 | passed |
| P07 | S1 | From run_20261215 onward, the non-maa feeds in raw_scans have zero duplicate scan_id rows in total, so a loader-wide change after the commit is not the cause. | == 0 | 0 | passed |
| P08 | S1 | In raw_scans, every maa row in run_20261216_0000 through run_20261217_1200 has a scan_id that appears exactly twice in that same run, so each scan was written twice by the maa source file. | == 0 | 0 | passed |
| P09 | S1 | In stg_scans for run_20261216_1200 and feed maa, the duplicate scan_id count equals the duplicate count in raw_scans for the same run, so staging passes the source duplicates through unchanged. | == 0 | -1 | failed |
| P10 | S1 | In run_20261216_1200, the maa rows in stg_scans number 44 fewer than raw_scans, meaning staging drops one copy of each duplicated scan. The raw maa row count is 90 and the staged count is 46. | == 44 | 2 | failed |
| P11 | S1 | In run_20261216_1200, the maa rows_written recorded in job_runs equals the raw_scans maa row count of 90, so the loader wrote the duplicated rows itself and did not receive fewer rows than it reported. | == 0 | 0 | passed |
| P12 | S1 | In run_20261216_0000, the non-maa feeds in raw_scans have zero duplicate scan_id rows, so the duplication is limited to the maa feed's own source file and not a loader-wide change at that run. | == 0 | 0 | passed |
| P13 | S1 | In raw_scans, the maa duplicate pairs in run_20261216_0000 through run_20261217_1200 have a scanned_at value that also appears on exactly one other row in the same run, so the source file repeated whole records rather than a loader retry. | > 0 | 105 | passed |
| P14 | S1 | In raw_scans for run_20261217_1200 and feed maa, every duplicated scan_id has both of its rows with the same scanned_at value, so the repeated records are identical copies from the source window file. | > 0 | 34 | passed |
| P15 | S1 | In raw_scans for run_20261216_0000 and feed maa, the number of duplicated scan_id values equals 46, all of which belong to scans that also appear as a pair in run_20261216_0000 with an identical scanned_at. | == 46 | 46 | passed |
| P16 | S1 | In raw_scans, the maa feed has exactly twice the distinct scan count in run_20261216_0000 as the number of distinct scan_ids, meaning every scan is delivered as two identical rows. The maa row count equals 2 times the distinct scan count. | == 0 | 0 | passed |
| P17 | S1 | In raw_scans for run_20261217_1200 and feed maa, the number of duplicated scan_id values with identical scanned_at in both rows equals 34, the full duplicate count for that run. | == 34 | 34 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 13 passed, 2 failed for S1
- [ ] No sealed prediction failed: 2 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3, S4; still open: S0
- [x] The event that started it is known: origin: source_data
- [ ] The cause comes before its effects: time of the cause is not proven
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Distinct scans in run_20261217_1200 match the baseline Thursday (191), so no real extra scans arrived.
- S3: The maa duplicates do not replay scan_ids from the prior run (P03 failed), and the duplicates sit inside one run.
- S4: Commit c4859d4 only adds a comment line, and non-maa feeds are clean in run_20261216_0000.

## Missing evidence
- The maa landing window files for 2026-12-16 00:00, to confirm whether the source itself sent each row twice.
- A source-side change log for the maa feed from 2026-12-15 to 2026-12-16.

## Assumptions, not proven
- The duplicates are source-side rather than introduced by an unlogged loader or transport step.

## Proposed change (NOT APPLIED)
**Quarantine and reload the duplicated maa scan windows after the maa owner resends them** (data_correction)

The maa source has delivered every scan twice since run_20261216_0000. The loader wrote both copies, so stg_scans and mart_hub_sla double-count maa. Replacing those windows with a single copy per scan removes the cause in our data. The loader already deletes by run_id and feed before appending, so a clean resend replaces the bad rows.

1. Back up the current maa rows for the affected windows before touching them, e.g. CREATE TABLE raw_scans_maa_dup_backup AS SELECT * FROM raw_scans WHERE feed = 'maa' AND run_id >= 'run_20261216_0000'.
2. Ask the maa feed owner to resend the files for run_20261216_0000, run_20261216_0400, run_20261216_0800, run_20261216_1200, run_20261216_1600, run_20261216_2000, run_20261217_0000, run_20261217_0400, run_20261217_0800 and run_20261217_1200, each with every scan once. Ask them to find out what changed on the maa export side on 2026-12-16 around 00:01 UTC.
3. When the corrected files are in gs://parcel-landing/scans/maa/, re-run ingest_scans_maa for each of those windows in chronological order. Each run replaces that window's maa rows.
4. Rebuild stg_scans for the same windows, then mart_hub_sla and fct_shipment_events, then refresh customer_tracking_portal, export_tracking_portal and operations_dashboard.
5. Follow-up, as a separate change for review: add a check at the entry of load() that fails the load when a feed has COUNT(*) different from COUNT(DISTINCT scan_id). Confirm the scan key name in the handheld JSON first. Other feeds show 0 extra rows, so the check should not block them.

Stored data: Rebuild maa raw_scans for run_20261216_0000 through run_20261217_1200 (10 windows) in chronological order, then stg_scans for the same windows, then mart_hub_sla and fct_shipment_events for the same windows. Leave blr, bom, del and hyd untouched.

### Risks
- The maa owner cannot resend, or resends the same duplicated file, so the reload restores the duplicates. Mitigation: Check each resent file for extra_rows = 0 before the reload. If the resend is still duplicated, stop and escalate. Do not dedupe in SQL, because that would hide the source fault.
- Reloading maa windows while the pipeline is running could give mart_hub_sla a partial view for those hours. Mitigation: Run the reloads in one batch, then rebuild the downstream marts after all 10 windows are done.
- A resend could contain legitimate repeated scan_ids (e.g. a rescan), and a de-dup would remove real events. Mitigation: Compare scan_id and scanned_at in the resend. Only accept it as clean if the per-window count equals the distinct count, as the non-maa feeds do.

### Validation
- SELECT COUNT(*) - COUNT(DISTINCT scan_id) FROM raw_scans WHERE feed = 'maa' AND run_id >= 'run_20261216_0000' should return 0 after the reload. It returns 381 now.
- SELECT COUNT(*) FROM stg_scans WHERE run_id = 'run_20261217_1200' should return 191 after the rebuild. It returns 225 now, equal to 191 distinct scans plus 34 duplicate rows.
- SELECT scan_events FROM mart_hub_sla for maa in run_20261217_1200 should return 191, not 225. The non-maa hubs must not change.

### Rollback
- If a reload is wrong, restore the maa rows for that window from raw_scans_maa_dup_backup with DELETE and INSERT for that run_id and feed, then rebuild stg_scans and mart_hub_sla. Do this before the next scheduled run.
- Keep raw_scans_maa_dup_backup until the owner confirms the corrected feed and the downstream marts match the expected counts.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
