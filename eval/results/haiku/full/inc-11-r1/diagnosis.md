# inc-11: Real incident

- Signal: mart_revenue has no rows for run_20261215_1600. Last good run is run_20261215_0400.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (Partner-fed rates and customs have not loaded since the 08:00 run, so fct_revenue and mart_revenue have produced no good run since run_20261215_0400 at 04:10:20. Revenue reporting has been stale for about 12 hours at the time of the signal.)

The sa-partner service account's partner-api key k-51f0 reached its validBeforeTime at 07:25 UTC, and the audit log shows no replacement key for sa-partner. From 08:01:50 every ingest_rates and ingest_customs run failed, with partner-api rejecting the token as invalid_grant, so fct_revenue and mart_revenue were skipped or upstream_failed for run_20261215_1600. Replacing the partner credential and re-running the failed partner ingests should restore the mart.

## Root cause
partner-api key k-51f0 for sa-partner reached validBeforeTime 2026-12-15 07:25:00 and was not replaced, so partner-api rejects its token with invalid_grant

Component: `sa-partner`, time: 2026-12-15 07:25:00 UTC

## Causal chain
1. 2026-12-15 07:25:00 `sa-partner` key k-51f0 reaches validBeforeTime; audit log shows no later sa-partner key [E18]
2. 2026-12-15 08:01:50 `ingest_rates` first failed sa-partner run for ingest_rates [E10]
3. 2026-12-15 08:02:34 `ingest_rates` partner-api answers the sa-partner token with HTTP 401 invalid_grant [E09]
4. 2026-12-15 16:09:29 `fct_revenue` fct_revenue skipped because the upstream partner ingest did not succeed [E09]
5. 2026-12-15 16:10:05 `mart_revenue` mart_revenue skipped, so run_20261215_1600 writes no rows [E09]

## Evidence for each claim
- All 18 failed runs since 08:01:50 on 2026-12-15 use sa-partner, and no other account has a failed run in that window. [E10, E14: "sa-partner | failed | 18"]
- sa-partner had 186 successful ingest runs before the failures, the last at 04:02:05. [E10: "sa-partner | success | 186"]
- The failures carry HTTP 401 invalid_grant from partner-api, not timeouts or row-level errors. [E09: "HTTP 401 Unauthorized from partner-api: invalid_grant"]
- The audit log lists sa-partner key k-51f0 with validBeforeTime 2026-12-15 07:25:00, and no later sa-partner key appears in the audit rows. [E18: ""validBeforeTime": "2026-12-15 07:25:00""]
- No mart_revenue run has succeeded since run_20261215_0400, and the last successful mart_revenue run started at 2026-12-15 04:10:20. [E26, E01: "2026-12-15 04:10:20"]
- Commit e6b2697 at 07:13 lowered ingest_rates timeout to 240 seconds, but the failures are 401 errors, not timeouts. [E20, E09: "timeout_seconds: 240"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Since 2026-12-15 08:00, no job outside sa-partner has state failed in job_runs. | == 0 | 0 | passed |
| P02 | S2 | Partner rows written by ingest_rates in the failing window (since 2026-12-15 08:00) are zero, while earlier partner runs wrote rows, so the source did not return changed data but returned no data at all. | == 0 | 0 | passed |
| P03 | S1 | No sa-partner job failed before the key k-51f0 validBeforeTime of 2026-12-15 07:25:00, so every sa-partner failure falls after the key expired. | == 0 | 0 | passed |
| P04 | S1 | No failed ingest_rates or ingest_customs run since 2026-12-15 08:00 lasted 240 seconds or more, so the failures were not timeouts and ended well before the timeout limit. | == 0 | 0 | passed |
| P05 | S1 | No sa-partner task succeeded after the key k-51f0 validBeforeTime of 2026-12-15 07:25:00, so the partner account stayed broken from the expiry onward. | == 0 | 0 | passed |
| P06 | S1 | Every mart_revenue run from 2026-12-15 08:00 onward has state upstream_failed or no success, so no mart_revenue run succeeded after run_20261215_0400. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0
- [x] The event that started it is known: origin: expiry
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Source data changed format or returned unusable rows. Rival predictions P05 and P06 failed (E22, E25), and the logs show an auth rejection, not bad rows.
- S3: The 07:13 timeout change caused the failures. Rival prediction P04 failed (E21): failed partner runs did not last 240 seconds or more.

## Missing evidence
- Key listing or secret store showing that k-51f0 is the key sa-partner used at runtime
- Any key rotation for sa-partner after 07:25 outside the 3-row audit_events table
- Partner-side confirmation that the token was revoked or expired
- Lineage output for the component chain from ingest_rates to mart_revenue

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
