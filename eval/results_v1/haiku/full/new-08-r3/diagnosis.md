# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (Every sa-partner ingest attempt has failed since 2026-12-10 12:01:50, so raw_rates and raw_customs have no rows for runs 1200, 1600 and 2000, and mart_revenue has no rows for those runs.)

mart_revenue has no rows for run_20261210_1200, run_20261210_1600 or run_20261210_2000 because the chain stops at the ingest tasks. Every sa-partner task (ingest_rates and ingest_customs) has failed on every attempt since 12:01 on Dec 10, while the 0800 run succeeded and no other service account failed. The likely cause is a broken sa-partner credential or partner-API access, but no error message was available to confirm it.

## Lead, not proven
sa-partner ingest tasks (ingest_rates, ingest_customs) began failing on every attempt; the last successful sa-partner run was run_20261210_0800 (ingest_rates 08:01:50, ingest_customs 08:02:05).

## Causal chain
1. 2026-12-10 12:01:50 `ingest_rates` ingest_rates attempt 1 for run_20261210_1200 fails after 32 seconds with 0 rows written [E18, E24]
2. 2026-12-10 12:02:05 `ingest_customs` ingest_customs attempt 1 for run_20261210_1200 fails with 0 rows written, so the partner feed is down for both tasks [E18]
3. 2026-12-10 12:09:57 `mart_revenue` mart_revenue for run_20261210_1200 is upstream_failed with 0 rows written [E33]
4. 2026-12-10 20:09:39 `mart_revenue` mart_revenue for run_20261210_2000 is upstream_failed, which is the state behind the signal [E33, E01]

## Evidence for each claim
- All 18 sa-partner attempts since 2026-12-03 failed, and all of them started on 2026-12-10 from 12:01:50 onward. [E34, E29: "failed_sa_partner"]
- The run_20261210_1200 ingest_rates attempt 1 failed with 0 rows written. [E18: "run_20261210_1200 | ingest_rates | sa-partner | failed | 1 | 0"]
- fct_revenue and mart_revenue are upstream_failed for run_20261210_1200 and run_20261210_2000, with 0 rows written. [E33: "run_20261210_2000 | mart_revenue | upstream_failed | 0"]
- The timeout change in d35b985 is not the cause: failed ingest_rates attempts lasted 32-42 seconds, far below the 240s timeout. [E21, E24, E25: "rates: lower timeout to 240s"]
- Among failed attempts since 2026-12-10 08:00, only sa-partner appears, with 18 failures. [E31: "sa-partner | 18"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If fct_revenue is the broken link, fct_revenue has zero rows for run_20261210_2000 and the 0800 run's fct_revenue rows are still present. | == 0 | 0 | passed |
| P02 | S4 | If raw_rates is the first failed link, raw_rates has zero rows for run_20261210_2000, while the same query returns rows for run_20261210_0800. | == 0 | 0 | passed |
| P03 | S4 | If only the rates feed fails, ingest_customs succeeded with rows for run_20261210_1200, 1600 and 2000. | == 3 | 0 | failed |
| P04 | S6 | If the 240s timeout is the cause, failed ingest_rates attempts after 12:00 on Dec 10 run for at least 240 seconds each. | == 9 | 0 | failed |
| P05 | S7 | If sa-partner credentials stopped working after 08:02, every sa-partner ingest task fails in runs 1200, 1600 and 2000, and no sa-partner task succeeds after 08:02 on Dec 10. | == 0 | 0 | passed |
| P06 | S7 | If the sa-partner credential broke, sa-partner tasks in the Dec 3 Thursday runs all succeed, and the failed count across all sa-partner runs since Dec 3 is only the Dec 10 1200, 1600 and 2000 attempts (18 rows). | == 18 | 18 | passed |
| P07 | S7 | If the fault is limited to the sa-partner credential, zero sa-ingest or sa-transform or sa-export tasks failed after 08:00 on Dec 10. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S7
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3, S4, S6; still open: S0, S1, S5
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S6: The rates timeout was lowered to 240s in d35b985, but failed attempts ran 32-42 seconds, so the timeout was never reached (P04 failed).
- S5: A partner-wide outage predicted only ingest_rates failing; ingest_customs also failed, so this was folded into the sa-partner fault (P03 failed).
- S4: A rates-only failure was contradicted by customs also failing (P03 failed) and by S7 winning P07.
- S2: fct_revenue had zero rows for run_20261210_2000 (S1 P01 passed), and S2 failed that prediction.
- S3: fct_shipment_events had 211 rows for run_20261210_2000, so an empty events input was ruled out (P02 rival failed).

## Missing evidence
- The actual error message from ingest_rates and ingest_customs (logs table is empty)
- Whether the sa-partner credential or the partner API endpoint changed at around 12:00 on Dec 10
- Access logs or IAM audit for sa-partner
- Partner API status page or contact confirming an outage or key rotation
- check not met: The event that started it is known

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
