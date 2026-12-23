# inc-14: Not enough evidence

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **INSUFFICIENT**
- Domain: other
- Severity: high (The customer-facing tracking portal has shown data older than 4 hours since the 16:11 UTC export, and the export has failed on every attempt since 20:10 UTC.)

The export_tracking_portal job has failed on all three attempts since 2026-12-18 20:10:57 UTC, so the portal is still serving the export from 16:11:08 UTC. Upstream scan ingestion and transforms completed normally around 20:00 to 20:10 UTC, so the stale data is caused by the export job, not by late source data. The logs, git history and config available here do not show why the export job fails, so the root cause is still open.

## Causal chain
1. 2026-12-18 20:10:57 `export_tracking_portal` First attempt of run_20261218_2000 fails with 0 rows written [E06]
2. 2026-12-18 20:21:37 `export_tracking_portal` Third attempt fails, the last run of the 20:00 window, with the job's total of 3 failed runs for the day [E04]
3. 2026-12-18 20:48:00 `export_tracking_portal` Support desk raises SIG-9998: the portal shows data older than 4 hours [E01]

## Evidence for each claim
- The export job failed on all three attempts of run_20261218_2000 starting at 20:10:57 UTC on 2026-12-18. [E06: "run_20261218_2000 | sa-export | 2026-12-18 20:10:57"]
- The last successful export run ended at 16:11:08 UTC on 2026-12-18. [E04: "2026-12-18 16:11:08"]
- On the earlier Friday 2026-12-11 the export job had 0 failed runs and its last success ended at 20:10:47 UTC. [E08: "2026-12-11 | 2026-12-11 20:10:47 | 0"]
- The scan ingest jobs for all hubs succeeded around 20:00 to 20:02 UTC on 2026-12-18, so upstream data was not late. [E11: "ingest_scans_blr | sa-ingest | success | 3 | 2026-12-18 20:00:35"]
- A search of the job_runs data for sa-export, expire, credential, token, permission and denied found no matches, so no credential or permission failure is recorded in the available data. [E14: "no match for sa-export"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the export job is the failing piece, then at 16:11 UTC on 2026-12-18 the portal's export job was still succeeding, and all three failed runs are the 20:10-20:20 attempts, so the failed-run count for 2026-12-18 with state 'failed' equals 3. | == 3 | 3 | passed |
| P02 | S1 | If the export job's failures since 20:10 UTC are the cause, then no other task on 2026-12-18 after 20:10 UTC shows a failed state, so the count of failed runs across all tasks started after 20:00 UTC equals 3. | == 3 | 3 | passed |
| P03 | S1 | If the export job's failures are caused by its own account sa-export losing access after 16:11 UTC, then every run of the export job after 16:11 on 2026-12-18 uses sa-export and fails, so the count of failed runs by sa-export with started_at after 16:11 equals 3. | == 3 | 3 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Scan lag was ruled out: scan feeds were current to about 19:48 to 19:59 UTC on 2026-12-18, the ingest and transform jobs succeeded around 20:00 to 20:10 UTC, and the scan-lag predictions P01, P02 and P03 all failed.

## Missing evidence
- Application or job error logs for export_tracking_portal, since the logs table is empty
- Config, credential or IAM change history for the sa-export service account
- The export job's own error message or exit code for the failed runs
- Git history for the export job, since git_commits is empty
- The portal's own serving or cache logs, to confirm what customers see

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
