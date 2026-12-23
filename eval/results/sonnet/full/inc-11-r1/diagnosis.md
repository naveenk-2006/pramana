# inc-11: Real incident

- Signal: mart_revenue has no rows for run_20261215_1600. Last good run is run_20261215_0400.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (The revenue mart has had no new run since run_20261215_0400, and both partner ingests have kept failing across several retries and scheduled runs. Nothing has been lost yet, but the data stays stale until the key is rotated.)
- Proposed, not applied: Issue a replacement key for sa-partner (k-51f0 expired 2026-12-15 07:25:00) and backfill the failed windows

The service account key k-51f0 for sa-partner was valid only until 2026-12-15 07:25:00 and was not replaced. After that time partner-api rejected sa-partner with invalid_grant, so ingest_rates and ingest_customs, which both use sa-partner, failed. fct_revenue and mart_revenue were then upstream_failed. Jobs on sa-ingest kept succeeding.

## Root cause
Service account key k-51f0 for sa-partner reached its validBeforeTime of 2026-12-15 07:25:00 and no replacement key was issued, so partner-api no longer accepts the account.

Component: `sa-partner`, time: 2026-12-15 07:25:00 UTC

## Causal chain
1. 2026-12-15 07:25:00 `sa-partner` Key k-51f0 reached its validBeforeTime and expired [E04]
2. 2026-12-15 08:02:34 `ingest_rates` partner-api rejected the sa-partner credential with invalid_grant, and ingest_customs failed the same way [E10]
3. 2026-12-15 16:48:00 `mart_revenue` fct_revenue and mart_revenue were upstream_failed for run_20261215_1600, and the monitor raised the alert [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 563 minutes before the alert
- ingest_rates and ingest_customs failed 9 times each from 08:02 to 16:12, so mart_revenue and fct_revenue have no data for run_20261215_1600. The last good run is run_20261215_0400.

## Evidence for each claim
- Key k-51f0 for sa-partner was valid only until 2026-12-15 07:25:00, and the audit log shows no later key creation for sa-partner. [E04: "2026-12-15 07:25:00"]
- No sa-partner job succeeded after the key expired (0 successes after the expiry time). [E07: "actual value = 0"]
- The failure is specific to sa-partner, because 18 sa-ingest runs succeeded after the expiry time. [E08: "actual value = 18"]
- No sa-partner job failed up to the expiry time (0 failures), so the failures begin only after the key expired. [E09: "actual value = 0"]
- ingest_rates logged 9 errors, all invalid_grant from partner-api, starting at 08:02:34. [E10: "ingest_rates | ERROR | 9"]
- The downstream revenue tables did not run because of the upstream failure: fct_revenue and mart_revenue were upstream_failed. [E03: "mart_revenue upstream_failed x1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ingest_customs or ingest_rates run using sa-partner succeeded after the key expiry at 2026-12-15 07:25. | == 0 | 0 | passed |
| P02 | S1 | Jobs using the other account sa-ingest kept succeeding after the key expiry, so the failure is specific to sa-partner. | > 0 | 18 | passed |
| P03 | S1 | No sa-partner job failed before the key expiry at 2026-12-15 07:25, so the failures start only after the key's validBeforeTime. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: expiry
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The log errors are invalid_grant rejections, not timeouts. ingest_customs also failed, and the 07:13 commit only changed the rates timeout. The S2 prediction of successful sa-partner runs after 07:25 failed (0 successes).
- S0: The data is missing: mart_revenue has no run_20261215_1600 and the jobs are still failing, so this is not a false alarm.

## Missing evidence
- Whether a rotation job or reminder exists for sa-partner keys
- Whether partner-api logs show the key id k-51f0 being rejected

## Assumptions, not proven
- The invalid_grant rejection from partner-api is caused by the expired key k-51f0, because no other credential change appears in the audit log
- No new sa-partner key has been issued, because the audit log shows none after 2026-09-16

## Proposed change (NOT APPLIED)
**Issue a replacement key for sa-partner (k-51f0 expired 2026-12-15 07:25:00) and backfill the failed windows** (permission_change)

Key k-51f0 reached its validBeforeTime (2026-12-15 07:25:00, created 2026-09-16 with a 90-day lifetime) and no replacement was issued, so partner-api answers 401 invalid_grant for sa-partner. Only ingest_rates and ingest_customs use sa-partner. Both failed 9 times each from 08:01 to 16:12 and succeeded in every run before expiry. Jobs on sa-ingest, sa-transform and sa-export kept succeeding. A new valid key removes the cause. No code or SQL change is needed.

1. The owner of sa-partner creates a new key for sa-partner, with a validBeforeTime set on purpose and recorded. Do not paste the key into tickets, chat or the repo.
2. Store the new key where ingest_rates and ingest_customs read their partner-api credential, replacing the k-51f0 value. Do not widen the roles of sa-partner. Keep exactly the rights it had before.
3. Before backfilling, confirm that partner-api accepts the new key by triggering a single ingest_rates run and checking that it succeeds with rows_written > 0.
4. Backfill the failed windows in order (see data_repair).
5. After the backfill works, disable and then delete the expired key k-51f0.
6. Add an owner and a renewal date for sa-partner keys, for example a reminder about 14 days before validBeforeTime, so this does not repeat.

Stored data: Rebuild in dependency order, one window at a time, oldest first. 1) ingest_rates and ingest_customs for the windows of 2026-12-15 08:00, 12:00 and 16:00 (run_20261215_0800, run_20261215_1200, run_20261215_1600). 2) fct_revenue for the same three windows. 3) mart_revenue for the same three windows; the finance_report consumer then picks up the data. Check whether sa-partner jobs also failed in any window after 2026-12-15 16:00 (today is 2026-12-23) and add those windows to the same order. Do not rebuild run_20261215_0000 or run_20261215_0400, which succeeded. The run ids for 0800 and 1200 are inferred from the failed attempts and should be confirmed in the scheduler.

### Risks
- The new key is not accepted by partner-api, for example if the key must also be registered on the partner side, and the backfill fails again. Mitigation: Run one ingest_rates test run first. If it still returns 401, escalate to the partner-api owner before starting the backfill.
- Backfilling out of order, or running fct_revenue before both ingests finish, would build revenue from partial data. Mitigation: Follow the order in data_repair and check raw_rates and raw_customs row counts per window before starting fct_revenue.
- Deleting k-51f0 too early or giving sa-partner extra roles while fixing this. Mitigation: Disable k-51f0 only after jobs succeed with the new key. Grant no new roles.
- The partner API may serve only recent data, so older windows may not be fetchable. Mitigation: If a window returns less data than expected, compare it with the last good run run_20261215_0400 and escalate to the partner.

### Validation
- A test ingest_rates run with sa-partner finishes with state = success and rows_written > 0, with no 401 invalid_grant in its log.
- SELECT task, state, COUNT(*) FROM job_runs WHERE task IN ('ingest_rates','ingest_customs') AND started_at > <time of the key change> GROUP BY task, state: expect only success rows and 0 failed.
- mart_revenue and fct_revenue each have rows for run_20261215_0800, run_20261215_1200 and run_20261215_1600, so the count of rows for run_20261215_1600 is > 0 (it is 0 now).
- The freshness alert for mart_revenue clears on the next monitor cycle.

### Rollback
- If the new key is rejected or causes unexpected access, disable the new key. Do not re-enable k-51f0, because it is expired and would not work anyway.
- If a rebuilt window contains wrong or partial data, delete that window from fct_revenue and mart_revenue and rebuild it from raw_rates and raw_customs once these are complete.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
