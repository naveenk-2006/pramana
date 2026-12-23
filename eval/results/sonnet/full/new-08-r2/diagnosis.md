# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (mart_revenue has had no new rows since run_20261210_0800, so three consecutive runs (12:00, 16:00, 20:00) are missing and revenue data is stale. All retries failed.)

Since the 12:00 run on 2026-12-10, every ingest_rates and ingest_customs attempt (both run as sa-partner) has failed. fct_revenue and mart_revenue were therefore skipped as upstream_failed. The data is stale and the revenue marts are missing, but the available evidence does not show why the partner ingests fail. There are no logs, no relevant commit, and the partner-api metrics look healthy.

## Causal chain
1. 2026-12-10 12:01:50 `ingest_rates` First failed attempt of the partner ingest in run_20261210_1200. It was followed by failures of all retries and of ingest_customs. [E14]
2. 2026-12-10 20:09:39 `mart_revenue` mart_revenue was skipped in run_20261210_2000 because the upstream revenue chain failed. [E03]
3. 2026-12-10 20:48:00 `mart_revenue` The monitor raised the signal that there are no rows for run_20261210_2000. [E01]

## Evidence for each claim
- All 18 failed runs since 08:15 on 2026-12-10 belong to sa-partner. The sa-ingest, sa-transform (apart from upstream_failed skips) and sa-export accounts have only successful runs. [E20: "sa-partner | failed | 18"]
- The failed partner attempts lasted at most 55 seconds, far below the 240 second timeout set in commit d35b985, so the timeout change did not cause the failures. [E26, E11: "ingest_customs | failed | 32.0 | 55.0 | 9"]
- The partner-api error rate stayed low after 12:00. The maximum was 0.0036, so the API itself looks healthy. [E24: "actual value = 0.0036"]
- The last raw rates load was run_20261210_0800 with 15 rows. No later runs wrote raw_rates rows. [E16: "run_20261210_0800 | 15 | 3"]
- The logs table has 0 rows, so the actual error behind the partner ingest failures cannot be read. [E28: "0 | NULL | NULL"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the 240s timeout caused the failures, failed partner ingest attempts would have run for about 240s or more before ending. | >= 240 | 55.0 | failed |
| P02 | S3 | Partner-api error rate stays normal (below 0.01) after 12:00 on 2026-12-10, so the API itself is healthy and the failures are specific to the sa-partner identity. | < 0.01 | 0.0036 | passed |
| P03 | S3 | Since 12:00 on 2026-12-10, every failed job_run belongs to sa-partner, and no other service account has a failed run. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The failed attempts ended after at most 55s, far below 240s, so the timeout cannot be the cause (prediction P01 failed).
- S2: Partner-api error rate and latency stayed normal after 12:00 and no other service account failed, so a general partner API outage is not supported.

## Missing evidence
- Application logs or error messages from ingest_rates and ingest_customs for the 12:00 run (the logs table is empty)
- Partner API access logs or auth audit events for sa-partner between 08:02 and 12:01 on 2026-12-10
- Credential expiry or rotation records and IAM change history for sa-partner
- Any partner-side notice about API changes at around 12:00

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
