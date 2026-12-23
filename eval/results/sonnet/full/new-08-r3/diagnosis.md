# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (Revenue marts have had no new rows for three consecutive 4-hourly runs (12:00, 16:00, 20:00) and the failure is still ongoing, but the other marts and other accounts are healthy.)

Every sa-partner task (ingest_rates and ingest_customs) has failed on all 3 attempts in each run since run_20261210_1200. Because of this fct_revenue and mart_revenue are skipped as upstream_failed, so mart_revenue has no rows for run_20261210_2000. The failures are specific to the sa-partner account and are not explained by the 240s timeout change or by a partner-api outage, but no log or error text is available to show why the account's calls fail.

## Causal chain
1. 2026-12-10 12:01:50 `ingest_rates` First failed sa-partner ingest; last success was at 08:01:50, and ingest_customs failed from the same run. [E14]
2. 2026-12-10 20:09:39 `mart_revenue` mart_revenue is skipped as upstream_failed in run_20261210_2000 because its inputs never loaded, so it writes no rows. [E04]

## Evidence for each claim
- ingest_rates and ingest_customs under sa-partner both failed for the first time at the 12:00 run, with 9 failed attempts each, after succeeding up to the 08:00 run. [E14: "2026-12-10 08:02:05"]
- The 240s timeout change cannot be the cause: the failed ingest_rates attempts ran only 32 seconds at minimum, and ingest_customs, whose timeout stayed at 300s, fails in the same runs. [E11, E08: "actual value = 32"]
- The partner-api service itself looks healthy: the maximum error_rate from 12:00 onward is 0.0036, in line with earlier days. [E22: "actual value = 0.0036"]
- No task under any other service account has failed since 08:30; the failure is limited to sa-partner. [E21: "actual value = 0"]
- fct_revenue and mart_revenue are upstream_failed in the 12:00, 16:00 and 20:00 runs, so the last good revenue run remains the 08:00 one. [E20: "run_20261210_1200 | mart_revenue | upstream_failed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the 240s timeout caused the failures, every failed ingest_rates attempt would have run at least 240 seconds before dying. | >= 240 | 32 | failed |
| P02 | S3 | Failures are specific to the sa-partner account: no task under any other service account has failed since 2026-12-10 08:30, apart from tasks skipped as upstream_failed. | == 0 | 0 | passed |
| P03 | S3 | The partner-api service metrics show no outage after the first failed run: the maximum error_rate from 2026-12-10 12:00 onward stays below 0.01, in line with earlier days. | < 0.01 | 0.0036 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Prediction failed: the shortest failed ingest_rates attempt lasted 32s, far below the 240s timeout, and ingest_customs with an unchanged 300s timeout fails too.
- S2: Partner-api error_rate and latency stayed normal after 12:00 (max error_rate 0.0036), so a service outage is not supported.

## Missing evidence
- Task error messages or logs for the failed ingest_rates and ingest_customs attempts (the logs table is empty)
- IAM, credential or access-change history for sa-partner between 08:00 and 12:00 on 2026-12-10
- Partner API access or auth logs for the sa-partner account

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
