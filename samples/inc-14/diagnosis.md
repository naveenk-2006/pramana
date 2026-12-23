# inc-14: Not enough evidence

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: medium (The customer-facing portal has been stale for more than 4 hours, but upstream data is intact and fresh and nothing is lost, so the backlog can be exported once the task works again.)

The export_tracking_portal task failed on all 3 attempts for run_20261218_2000 (20:10 to 20:20 UTC) after 95 straight successes, so the portal still shows the 16:10 export. All upstream ingest, staging, fact and mart tasks succeeded and the data is fresh to 19:59. Logs and commits are empty, so the reason for the failure cannot be determined from the available evidence.

## Causal chain
1. 2026-12-18 20:10:57 `export_tracking_portal` First export attempt for run_20261218_2000 failed with 0 rows written [E06]
2. 2026-12-18 20:20:57 `export_tracking_portal` Third and final attempt failed, so no export succeeded after 16:10 [E06]
3. 2026-12-18 20:48:00 `export_tracking_portal` Support desk reported portal data older than 4 hours [E01]

## Evidence for each claim
- All three attempts of export_tracking_portal for run_20261218_2000 failed with 0 rows written, while the earlier runs wrote 5 rows each. [E15: "failed | 3 | 40 | 40 | 0 | 0"]
- The last successful export started at 16:10:28, 278 minutes before the signal at 20:48. [E21: "278"]
- Upstream data is fresh: the newest scan in the raw, staging and fact tables is 19:59, so the staleness comes from the export step and not from ingestion. [E03: "2026-12-18 19:59:00"]
- Every other task in run_20261218_2000, including mart_hub_sla and mart_revenue, succeeded, and the failure is limited to the export task. [E14: "mart_revenue | run_20261218_2000 | success | 5"]
- No failed job run exists outside the sa-export account, which fits an export-specific problem but does not show its cause. [E20: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Some dependency service shows an error rate above 0.01 in the window just before the failed export runs (19:30 onward on 2026-12-18). | > 0.01 | 0.006 | failed |
| P02 | S1 | Every failed job run belongs to sa-export, and no other service account has any failed run, which points to an access problem specific to the export account rather than a platform-wide outage. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [ ] At least two sealed predictions came true: 1 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A dependency outage would show elevated error rates or latency near 20:00. The maximum error rate was 0.006, and the dependency metrics at 20:00 were normal. The prediction failed and the rival passed.
- S0: Not a false alarm: the export has failed since 20:10 and the portal is serving the 16:10 snapshot, 278 minutes old at the time of the signal.

## Missing evidence
- Application logs for export_tracking_portal attempts at 20:10, 20:15 and 20:20 (the logs table is empty)
- Git or deploy history for the export job and its config (git_commits is empty)
- IAM or credential audit for sa-export, including key or token expiry around 20:10
- Health and error responses from the portal or export destination, since service_metrics does not cover it

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
