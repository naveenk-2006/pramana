# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (mart_revenue is tier 1 and feeds the daily finance report. It has had no new rows since run_20261210_0800, so three runs are missing and the 300 minute freshness SLA is breached.)
- Proposed, not applied: Collect the missing evidence before changing anything

Every ingest_rates and ingest_customs attempt has failed since 12:01:50 on 2026-12-10, in the 12:00, 16:00 and 20:00 runs. Both tasks run as sa-partner, and jobs on all other service accounts kept succeeding. fct_revenue and mart_revenue were then skipped as upstream_failed. The logs are unavailable, so the reason sa-partner calls to the partner API fail is not visible, and the origin cannot be named. A credential or access problem on sa-partner fits best but is not proven.

## Causal chain
1. 2026-12-10 12:01:50 `ingest_rates` First failed ingest_rates attempt under sa-partner, 3 attempts, after a success at 08:01:50 [E04]
2. 2026-12-10 12:09:27 `fct_revenue` fct_revenue is skipped as upstream_failed, and so is mart_revenue [E13]
3. 2026-12-10 20:48:00 `mart_revenue` The monitor raises an alert because mart_revenue has no rows for run_20261210_2000 [E01]

## Evidence for each claim
- Only sa-partner jobs fail, 18 of them. Jobs on sa-ingest, sa-export and sa-transform keep running. [E13: "sa-partner | failed | 18"]
- sa-partner had no earlier failures. The first one is at 12:01:50, right after clean runs at 08:01:50 and 08:02:05. [E14, E17: "sa-partner | 2026-12-10 12:01:50"]
- No failed ingest_rates attempt ran for 240 seconds or more (the count is 0). The failures last 32 to 42 seconds, so the lowered timeout in 4b5323e was never reached. [E09, E24: "ingest_rates | failed | 9 | 36.7 | 32 | 42"]
- partner-api metrics look normal after 12:00, with an average error rate of 0.0034, so there is no sign of a partner-side outage. [E10: "partner-api | asia-south1 | after | 3 | 0.0034"]
- The downstream tables stay skipped in every later run, and the newest mart_revenue run has 5 hubs and 100255.0 revenue_inr. Tier 1 mart_hub_sla is unaffected. [E29, E28: "run_20261210_2000 | mart_revenue | upstream_failed | 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | No failed ingest_rates attempt ran for 240 seconds or longer, so the lowered timeout was never reached and the failure comes from the partner side. | == 0 | 0 | passed |
| P02 | S3 | Before 2026-12-10 12:00 every sa-partner run succeeded in the whole history, so the failures begin as a sudden cutoff for this account. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [ ] At least two sealed predictions came true: 1 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The timeout change was never reached. No failed ingest_rates attempt lasted 240s, and ingest_customs, whose timeout was not changed, fails too (E09, E07).
- S2: Not confirmed. partner-api metrics show no degradation (E10), but they do not rule out a rejection that is specific to this account.

## Missing evidence
- Task and application logs with the error text of the failed ingest attempts (HTTP status or exception)
- Audit events for sa-partner: key or credential expiry, rotation, IAM changes
- Partner API side logs or status for calls from sa-partner after 12:00
- Network or firewall changes between the ingest workers and partner-api

## Assumptions, not proven
- The failures are caused by access or connectivity of sa-partner to partner-api. This is inferred only from the fact that all failing jobs share this account and this source.
- Similar failure durations are taken to mean the calls fail after doing about the same work, not at once.

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Task and application logs with the error text of the failed ingest attempts (HTTP status or exception)
2. Audit events for sa-partner: key or credential expiry, rotation, IAM changes
3. Partner API side logs or status for calls from sa-partner after 12:00
4. Network or firewall changes between the ingest workers and partner-api

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
