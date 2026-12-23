# inc-02: Real incident

- Signal: stg_scans was skipped in run_20261210_1600, hub dashboard is stale.
- Confidence: **MEDIUM**
- Domain: cloud service
- Severity: high (All five scan feeds loaded 0 rows in run_20261210_1600, and no scan feed succeeded for the rest of 2026-12-10, so stg_scans and mart_hub_sla stayed stale.)

The stg_scans skip is real. All five ingest_scans feeds (blr, del, bom, maa, hyd) got 503 Service Unavailable from storage.googleapis.com in asia-south1 on every attempt in run_20261210_1600, so stg_scans was skipped and the hub dashboard went stale. No scan feed succeeded for the rest of 2026-12-10, while ingest_rates and ingest_customs succeeded in the same window.

## Root cause
Storage read errors (503 backendError) from storage.googleapis.com in asia-south1 on the gs://parcel-landing/scans feeds, failing all 3 attempts for ingest_scans_blr, ingest_scans_del, ingest_scans_bom, ingest_scans_maa and ingest_scans_hyd

Component: `raw_scans`, time: 2026-12-10 16:01:30 UTC

## Causal chain
1. 2026-12-10 16:01:30 `raw_scans` ingest_scans_bom attempt 1 fails with a 503 storage read error, and the other scan feeds fail the same way [E04]
2. 2026-12-10 16:05:20 `stg_scans` stg_scans is skipped because no scan feed succeeded upstream [E04]
3. 2026-12-10 16:06:33 `mart_hub_sla` mart_hub_sla is skipped because its upstream did not succeed [E04, E29]
4. 2026-12-10 16:48:00 `stg_scans` Signal SIG-4247 is raised for the stg_scans skip and the stale hub dashboard [E01]

## Evidence for each claim
- All five scan feeds failed all three attempts in run_20261210_1600, giving 15 failed attempts in total. [E11: "run_20261210_1600 | 15"]
- No ingest_scans feed succeeded after 16:30 on 2026-12-10. [E17: "(no rows)"]
- ingest_rates and ingest_customs succeeded in the same window, so the failures are specific to the scan feeds. [E06: "ingest_rates | sa-partner | 2026-12-10 16:01:50"]
- The 2026-12-10 15:05 commit has the subject 'fix docstring in load_scans' and lists only ingestion/load_scans.py as changed. [E08: "fix docstring in load_scans"]
- No 503 error appears on any feed from 2026-12-03 through 16:00 on 2026-12-10, so scan ingestion was healthy before the outage. [E22: "(no rows)"]
- stg_scans in run_20261210_1600 is upstream_failed with 0 rows, after a 194-row success in run_20261210_1200. [E33: "run_20261210_1600 | stg_scans | upstream_failed | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | After the 16:00 outage window, stg_scans succeeds again in a later run on 2026-12-10, showing the failure was transient. | > 0 | 0 | failed |
| P02 | S1 | Every ingest_scans feed hit 503 errors in run_20261210_1600, and no ingest_scans feed succeeded on any attempt in that run. | == 0 | 0 | passed |
| P03 | S1 | Scan ingestion stays failed for the rest of 2026-12-10, so no ingest_scans feed succeeds in any run after run_20261210_1600. | == 0 | 0 | passed |
| P04 | S1 | The 503 storage errors on 2026-12-10 appear only on ingest_scans feeds, and no non-scan task (ingest_shipments, ingest_rates, ingest_customs) logs a 503 in the same window. | == 0 | 0 | passed |
| P05 | S1 | No 503 errors from storage.googleapis.com appear in the logs between 2026-12-03 00:00:00 and 2026-12-10 15:59:59, so the first 503 on scan feeds is at 16:01:30 on 2026-12-10. | == 0 | 0 | passed |
| P06 | S1 | Among the 2026-12-10 16:00-18:00 log lines, every 503 message names an ingest_scans component, and none names a component that reads a different storage prefix. | == 0 | 0 | passed |
| P07 | S1 | Every ingest_scans job in 2026-12-10 runs under the same service account sa-ingest, so no credential or account change accompanies the 16:00 failures. | == 1 | 1 | passed |
| P08 | S1 | stg_scans has no successful run in any 2026-12-10 run after 16:00, and its last successful run before the outage is run_20261210_1200, so the hub dashboard inherits the 12:05 data. | between ['2026-12-10 12:00:00', '2026-12-10 12:59:59'] | could not convert string to float: '2026-12-10 12:05:20' | error |
| P09 | S1 | The 503 failures continue into the next scheduled scan run after the outage: run_20261210_1600 is the last scan run of the day with zero successes, so the 20:00 run on 2026-12-10 has no successful ingest_scans feed. | == 0 | 0 | passed |
| P10 | S1 | stg_scans has no successful run between 2026-12-10 16:00 and 2026-12-11 00:00, so the dashboard stays stale through the end of the 12-10 day. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 8 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: cloud_service
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The 15:05 commit only changes a docstring in load_scans.py, and S2 failed predictions P02 through P10 while S1 passed them.

## Missing evidence
- Google Cloud status or incident record for storage.googleapis.com in asia-south1 on 2026-12-10
- Whether the scan files exist in gs://parcel-landing/scans for the 16:00 window
- Records for stg_scans runs between 2026-12-10 20:00 and 2026-12-11 12:00, which returned no rows, so recovery after that is unknown
- Diff of the 15:05 commit, since only the subject and file list were checked

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
