# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (Partner ingestion (ingest_rates and ingest_customs) has failed on every attempt since the 12:00 run, so fct_revenue and mart_revenue are skipped and mart_revenue has no rows for the 20:00 run.)

Partner ingestion (ingest_rates and ingest_customs, both sa-partner) has failed on every attempt since the 2026-12-10 12:01:50 run, while the 08:00 run was the last with successful partner tasks. Because those failures are upstream, fct_revenue and mart_revenue were skipped in the 20:00 run and mart_revenue has no rows. The most likely cause is a revoked or rejected sa-partner access after 08:00, but no log, auth record or change record confirms why.

## Causal chain
1. 2026-12-10 08:01:50 `ingest_rates` Last successful partner ingest: 2 sa-partner tasks succeeded in the 08:00 run. [E16]
2. 2026-12-10 12:01:50 `ingest_rates` First sa-partner failure on attempt 1, with attempts 2 and 3 failing on the same account. [E16, E21]
3. 2026-12-10 20:09:39 `mart_revenue` mart_revenue skipped as upstream_failed, leaving no rows for run_20261210_2000. [E04]

## Evidence for each claim
- All six sa-partner ingest tasks failed on every attempt in each run from 12:00 through 20:00 on 2026-12-10. [E16, E21: "run_20261210_2000 | 2026-12-10 20:01:50 | 0 | 6"]
- sa-ingest tasks kept succeeding with rows in the 20:00 run, so the fault is limited to sa-partner. [E18: "run_20261210_2000 | 330"]
- Failed rates attempts lasted 32 to 42 seconds, far below the 240s rates timeout, so the timeout change is not the cause. [E09, E11: "ingest_rates | failed | 9 | 2026-12-10 12:01:50 | 2026-12-10 20:11:50 | 32 | 42"]
- The only partner-api reading between 11:00 and 13:00 shows an error_rate of 0.0036, so no error spike is shown. [E22: "2026-12-10 12:00:00 | partner-api | asia-south1 | 0.0036"]
- The 20:00 mart_revenue has 0 rows because it was upstream_failed, and the last good run at 08:00 had 124 fct rows. [E04, E05: "run_20261210_0800 | 124 | 100255.34359999998"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | If the 240s timeout is guilty, failed ingest_rates attempts should run for at least 240 seconds. | >= 9 | 0 | failed |
| P02 | S1 | If the sa-partner credential is the cause, no sa-ingest task should fail after 12:00 on 2026-12-10. | == 0 | 0 | passed |
| P03 | S3 | If sa-partner access was revoked after the 08:00 run, the partner tasks in the 12:00 run and later runs should all fail, and the 08:00 run should be the last with successful partner tasks. | == 0 | 0 | passed |
| P04 | S3 | If the sa-partner credential was revoked, the ingest_shipments and ingest_scans tasks in the 20:00 run should still succeed with nonzero rows, so the only failing tasks are the sa-partner ones. | == 6 | 6 | passed |
| P05 | S3 | If the sa-partner credential was revoked after 08:00, every sa-partner failed attempt should end within 60 seconds of starting, well under either configured timeout. | == 18 | 18 | passed |
| P06 | S3 | If the partner outage is the cause rather than the credential, partner error_rate in service_metrics should be elevated after 12:00; if the credential was revoked and the partner API is healthy, error_rate should stay at baseline. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S1
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Failed rates attempts lasted 32 to 42 seconds, far below the 240s timeout, and customs fails with an unchanged 300s timeout, so commit d35b985 does not explain the failures.

## Missing evidence
- Task log or auth error text from the sa-partner calls (logs table is empty), to confirm a 401/403 or revoked credential.
- IAM or key audit for sa-partner between 08:00 and 12:00 on 2026-12-10, to show what changed.
- Partner-side status or incident record for 2026-12-10 12:00 UTC.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
