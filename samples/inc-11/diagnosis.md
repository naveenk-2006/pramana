# inc-11: Real incident

- Signal: mart_revenue has no rows for run_20261215_1600. Last good run is run_20261215_0400.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (Revenue data has been stale since run_20261215_0400, and every sa-partner run since then has failed. It will keep failing until the key is rotated.)

The service account key k-51f0 for sa-partner had validBeforeTime 2026-12-15 07:25:00. After that time, ingest_rates and ingest_customs got HTTP 401 invalid_grant from partner-api. fct_revenue and mart_revenue were skipped as upstream_failed, so mart_revenue has no rows for run_20261215_1600 and the last good run is run_20261215_0400.

## Root cause
The service account key k-51f0 for sa-partner reached its validBeforeTime of 2026-12-15 07:25:00 and was not rotated, so partner-api rejects it with invalid_grant.

Component: `sa-partner`, time: 2026-12-15 07:25:00 UTC

## Causal chain
1. 2026-12-15 07:25:00 `sa-partner` Service account key k-51f0 reached its validBeforeTime and expired. [E08]
2. 2026-12-15 08:01:50 `ingest_rates` The first failed sa-partner run for ingest_rates, which succeeded every time before the expiry. [E07]
3. 2026-12-15 16:02:57 `ingest_rates` partner-api returned 401 invalid_grant for ingest_rates in run_20261215_1600. ingest_customs failed the same way. [E05]
4. 2026-12-15 16:09:29 `fct_revenue` fct_revenue was skipped because an upstream task did not succeed. [E05]
5. 2026-12-15 16:10:05 `mart_revenue` mart_revenue was skipped as upstream_failed, so run_20261215_1600 has no rows. [E04]

## Evidence for each claim
- The audit log shows sa-partner key k-51f0 with a validBeforeTime of 2026-12-15 07:25:00. This is a fixed-lifetime key created on 2026-09-16. [E08: "k-51f0"]
- ingest_rates and ingest_customs last succeeded at 2026-12-15 04:01:50 and 04:02:05, and have failed 9 times each since 08:01:50. No sa-partner job succeeded after the key expiry and none failed before it. [E07, E09: "2026-12-15 04:01:50"]
- Every failure from the partner tasks is HTTP 401 invalid_grant from partner-api, and none are timeouts. [E05, E10: "HTTP 401 Unauthorized from partner-api: invalid_grant"]
- fct_revenue and mart_revenue were not run in run_20261215_1600 because their upstream tasks failed. The latest run in mart_revenue is run_20261215_0400. [E04, E03: "run_20261215_0400"]
- The failure is limited to sa-partner. No sa-ingest task failed after 07:25, and sa-ingest uses a different key, k-9c27, valid until 2027-02-23. [E11, E08: "k-9c27"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No sa-partner job succeeded at or after the key expiry 2026-12-15 07:25:00, and none failed before it. | == 0 | 0 | passed |
| P02 | S1 | Every error from ingest_rates and ingest_customs since the timeout commit is a 401 invalid_grant, with no timeout errors. | == 0 | 0 | passed |
| P03 | S1 | Tasks using sa-ingest, whose key was not expired, keep succeeding after 07:25, so the failure is limited to sa-partner. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: expiry
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit e6b2697 lowered the rates timeout to 240s. Since that commit, every ERROR from the partner tasks is a 401, with no timeout errors (P02 failed for S2). The failures also start at the key expiry time and not at the commit time.

## Missing evidence
- Whether a replacement sa-partner key exists or was planned, because the audit log only shows the creation of k-51f0.
- Any alert or reminder about the key expiry. This would show why the key was not rotated.
- Confirmation that partner-api accepts a newly issued key.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
