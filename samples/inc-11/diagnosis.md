# inc-11: Real incident

- Signal: mart_revenue has no rows for run_20261215_1600. Last good run is run_20261215_0400.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (Revenue tables have had no refresh since run_20261215_0400. Three consecutive runs (08:00, 12:00, 16:00) were blocked, and nothing recovers until the sa-partner key is replaced.)
- Proposed, not applied: Issue a new key for sa-partner to replace expired key k-51f0, then rebuild the blocked revenue windows

The service account key k-51f0 for sa-partner had a validBeforeTime of 2026-12-15 07:25:00. Every ingest_customs and ingest_rates run after that failed with HTTP 401 invalid_grant from partner-api. So raw_customs and raw_rates got no new data, and fct_revenue and mart_revenue were upstream_failed. Jobs on sa-ingest and sa-transform are unaffected. The 07:13 timeout commit touched only rates and cannot explain the customs failures.

## Root cause
Service account key k-51f0 for sa-partner reached its validBeforeTime of 2026-12-15 07:25:00 and was not rotated, so partner-api rejects the grant

Component: `sa-partner`, time: 2026-12-15 07:25:00 UTC

## Causal chain
1. 2026-12-15 07:25:00 `sa-partner` Key k-51f0 reached its validBeforeTime and expired [E04]
2. 2026-12-15 08:01:50 `ingest_rates` First ingest_rates run on sa-partner after the expiry failed; ingest_customs failed the same way from 08:02:05 [E05]
3. 2026-12-15 08:09:23 `fct_revenue` fct_revenue became upstream_failed because raw_rates and raw_customs were not refreshed; mart_revenue followed [E05]
4. 2026-12-15 16:48:00 `mart_revenue` The monitor alerted that mart_revenue had no rows for run_20261215_1600 [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 563 minutes before the alert
- raw_customs, raw_rates, fct_revenue and mart_revenue have had no data since run_20261215_0400. The runs at 08:00, 12:00 and 16:00 were all blocked, and the alert was raised at 16:48. Scans, shipments and hub SLA tables are unaffected.

## Evidence for each claim
- The sa-partner key k-51f0 had a validBeforeTime of 2026-12-15 07:25:00. The first failures started at 08:01:50, after that time. [E04, E05: "ingest_rates | sa-partner | failed | 2026-12-15 08:01:50"]
- ingest_customs and ingest_rates both fail with HTTP 401 invalid_grant from partner-api, which points to an identity problem, not a timeout. [E03: "HTTP 401 Unauthorized from partner-api: invalid_grant"]
- No ingest_customs run started after the expiry succeeded, and no sa-partner job failed before it. Both predictions passed with a value of 0. [E09, E10: "actual value = 0 -> passed"]
- Commit 95e9dbd changed only ingest_rates timeout_seconds from 300 to 240. It does not touch ingest_customs or authentication, so it cannot explain the customs failures. [E08: "+  timeout_seconds: 240"]
- Jobs on other accounts kept succeeding through 16:00. sa-ingest and sa-transform are unaffected, which confines the fault to sa-partner. [E05: "ingest_shipments | sa-ingest | success"]
- Each of ingest_customs and ingest_rates failed 9 times, and fct_revenue and mart_revenue were each upstream_failed 3 times. [E05: "mart_revenue | sa-transform | upstream_failed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ingest_customs run started after the sa-partner key expiry (2026-12-15 07:25:00) succeeded. The timeout commit only touched rates, so it cannot explain customs failing. | == 0 | 0 | passed |
| P02 | S1 | No sa-partner job failed before the key expiry, so the failures begin only after 2026-12-15 07:25:00. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: expiry
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The only recent commit (95e9dbd) changes the rates timeout from 300 to 240 and does not affect authentication. The customs job, which that commit does not touch, also fails with an invalid_grant auth error. The prediction that no customs run succeeds after the expiry passed, and the rival's contrary expectation failed.

## Missing evidence
- partner-api server-side auth logs confirming the rejected key id
- Whether a rotation for k-51f0 was planned or ticketed
- Whether the 07:13 timeout change had any effect on ingest_rates beyond the auth failure

## Assumptions, not proven
- The invalid_grant responses come from the expired key k-51f0 and not from a separate revocation
- No newer sa-partner key exists, since the audit log shows only one create event for sa-partner

## Proposed change (NOT APPLIED)
**Issue a new key for sa-partner to replace expired key k-51f0, then rebuild the blocked revenue windows** (escalate)

Key k-51f0 reached its validBeforeTime (2026-12-15 07:25:00). Since then every ingest_customs and ingest_rates run, both on sa-partner, has failed with 401 invalid_grant, while sa-ingest and sa-transform jobs succeed. A new valid key for sa-partner removes the cause. No code or SQL change is involved: the 07:13 timeout commit touched only rates and does not explain the customs failures.

1. Owner of sa-partner (identity/platform admin): confirm in the audit events and the IAM console that k-51f0 has validBeforeTime 2026-12-15 07:25:00 and that no other key on sa-partner is valid.
2. Owner: create a new key for sa-partner with the same roles it had. Do not add any role. Store it only in the secret manager version used by ingest_rates and ingest_customs. Never paste it into a ticket, chat or the repo.
3. Engineer: point ingest_rates and ingest_customs at the new secret version if the version is pinned, and confirm that partner-api accepts the new key.
4. Owner: disable and then delete k-51f0 once the new key works.
5. Owner: set a rotation reminder or expiry alert for sa-partner keys, at least 14 days before validBeforeTime, so this does not recur.
6. Engineer: after the new key works, run the data repair below.

Stored data: Rebuild in this order for each blocked window, oldest first: run_20261215_0800, run_20261215_1200, run_20261215_1600, and any later run that failed before the key was replaced. For each window: 1) re-run ingest_rates and ingest_customs to refill raw_rates and raw_customs (backfill the partner data for that window); 2) rebuild fct_revenue; 3) rebuild mart_revenue; 4) refresh finance_report. Do not rebuild run_20261215_0400 or earlier, and do not touch scans, shipments or hub SLA tables, which are unaffected.

### Risks
- Partner data for the missed windows may not be backfillable if partner-api only serves the current window, which would leave gaps in raw_rates and raw_customs. Mitigation: Check partner-api backfill support with a test call for run_20261215_0800 before the bulk rebuild. If it is not supported, ask the partner for an export.
- Rebuilding windows out of order or in parallel could make fct_revenue or mart_revenue double-count or read half-filled raw tables. Mitigation: Rebuild one window at a time, oldest first, and wait for raw_rates and raw_customs to finish before starting fct_revenue.
- The new key might be created with broader rights than the old one. Mitigation: The owner copies exactly the roles of the expired key and adds none.

### Validation
- After the new key is in place, a manual ingest_rates and ingest_customs run finishes with status success and no 401 invalid_grant in the logs.
- SELECT COUNT(*) FROM mart_revenue WHERE run_id = 'run_20261215_1600' returns a value greater than 0 (it is 0 now).
- SELECT COUNT(*) FROM raw_rates and raw_customs for runs 0800, 1200 and 1600 on 2026-12-15 are each greater than 0.
- The next scheduled run has fct_revenue and mart_revenue in success, and the freshness monitor on mart_revenue stops alerting.

### Rollback
- If the new key is rejected, or the new secret version breaks sa-ingest or sa-transform jobs, repoint ingest_rates and ingest_customs to the previous secret version and ask the owner to re-issue the key. The expired k-51f0 cannot be reused.
- If a window rebuild produces wrong or duplicate rows in fct_revenue or mart_revenue, delete the rebuilt window and redo it from raw_rates and raw_customs.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
