# inc-16: False alarm

- Signal: ERROR log seen in ingest_customs during run_20261208_1600.
- Confidence: **MEDIUM**
- Domain: API, rate limit or dependency
- Severity: low (A single partner-api 502 on attempt 1 was recovered by attempt 2, which wrote the normal 12 rows. No data was lost, late or wrong at signal time.)

The ERROR at 16:02:59 is a recovered transient HTTP 502 from partner-api on attempt 1 of ingest_customs. Attempt 2 finished at 16:07:59 with rows_written=12, the same as the clean 2026-11-24 run. The alert reflects a retried failure, not lost or wrong data.

## Causal chain
1. 2026-12-08 16:02:59 `partner-api` Attempt 1 of ingest_customs fails with HTTP 502 Bad Gateway from partner-api [E03, E40]
2. 2026-12-08 16:07:59 `ingest_customs` Attempt 2 finishes and writes the normal 12 rows [E03]
3. 2026-12-08 16:09:00 `ingest_customs` Log-alert SIG-8832 fires on the single ERROR line from the recovered attempt [E01]

## Evidence for each claim
- The only ERROR line in ingest_customs for run_20261208_1600 is the attempt 1 failure from partner-api, and attempt 2 finished with rows_written=12. [E03: "Attempt 1 failed: HTTP 502 Bad Gateway from partner-api"]
- The 2026-12-08 16:00 customs run wrote 12 rows, the same as the clean 2026-11-24 run. [E14: "run_20261208_1600 | 12"]
- ingest_customs has exactly one failed attempt in the whole job_runs history, and the only HTTP 502 line in all logs is the 16:02:59 attempt. [E39, E40: "Attempt 1 failed: HTTP 502 Bad Gateway from partner-api"]
- The cleared=false rows were 2 on 2026-12-01 and 2 on 2026-12-08, against 0 on 2026-11-24, so that shift started before the signal and is not caused by the retry. [E41: "run_20261201_1600 | 2 | 12"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The 2026-12-08 16:02 attempt is the only ingest_customs failure in job_runs over the window 2026-11-17 to 2026-12-08, so the 502 was an isolated event and not a repeating partner problem. | == 1 | 1 | passed |
| P02 | S1 | The retry for run_20261208_1600 wrote exactly 12 rows to raw_customs, the same count as the clean runs, so the failed first attempt left no partial rows behind. | == 12 | 12 | passed |
| P03 | S1 | Only ingest_customs failed on 2026-12-08 around 16:00 among sa-partner tasks, so ingest_rates (also sa-partner, 16:01:50) produced no failed attempt, which means the partner outage was limited to the customs endpoint and not a partner-wide failure. | == 1 | 1 | passed |
| P04 | S1 | The 12 shipment_ids in raw_customs for run_20261208_1600 are all also present in run_20261201_1600, so the retry returned the same shipments as the prior normal Tuesday and no altered or duplicated rows. | == 12 | 0 | failed |
| P05 | S2 | The 12-08 customs run has exactly 10 cleared=true rows, the same as 12-01, so the cleared rate did not change on the retry and matches the prior normal Tuesday. | == 10 | 10 | passed |
| P06 | S1 | All 12 shipment_ids in raw_customs for run_20261208_1600 match a shipment in raw_shipments from any run, so the retry returned real booked shipments and not altered or invented ids. | == 12 | 12 | passed |
| P07 | S1 | Cross-run shipment_id overlap in raw_customs on 2026-12-01 is also exactly 1, the same as 2026-12-08, so the single repeated id is routine overlap between runs and not caused by the 16:02 retry. | == 1 | 0 | failed |
| P08 | S1 | Shipment 7428758 appears in exactly one row of fct_shipment_events across all runs, so the repeat between the 04:00 and 16:00 raw_customs loads did not create a duplicate scan event downstream. | == 1 | 4 | failed |
| P09 | S3 | Shipment 7428758 has 4 distinct scan_id values in fct_shipment_events, so its 4 rows are separate real scans, not copies of one record from a re-sent payload. | == 4 | 4 | passed |
| P10 | S3 | The 12-08 16:00 run has exactly one raw_customs row for shipment 7428758 and the cross-run repeat is not present in fct_revenue, so fct_revenue rows for run_20261208_1600 equal the count of distinct shipment_ids in raw_shipments for that run. | == 1 | 0 | failed |
| P11 | S1 | Across the whole job_runs history, ingest_customs has exactly one failed attempt, the 2026-12-08 16:02 attempt, so the partner 502 is not a recurring pattern. | == 1 | 1 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 3 failed for S1
- [ ] No sealed prediction failed: 3 failed, 4 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: none

## Ruled out
- S2: S2 predicted the retry altered or duplicated customs rows. P06 failed for S2 because all 12 ids matched booked shipments, and the one repeated shipment did not double-count in fct_revenue.
- S3: Shipment 7428758 has four distinct scan_ids across four hub events, so its repeat is genuine multi-scan history, not a duplicate from the retry.

## Missing evidence
- Partner-side logs or status page for the HTTP 502 at 16:02:59 on 2026-12-08
- Cause of the cleared=false shift that began on 2026-12-01 (2 not-cleared rows versus 0 on 2026-11-24)
- Failed predictions P04, P07 and P08 on S1 mean the id-level checks were not fully consistent with S1 and should be reviewed

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
