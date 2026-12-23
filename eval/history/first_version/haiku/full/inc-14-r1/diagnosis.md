# inc-14: Not enough evidence

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (Customer-facing tracking data has not updated since the 16:10:28 export, about 4.6 hours before the 20:48 signal, and every export attempt since 20:10:57 has failed.)

The export_tracking_portal task has not succeeded under service account sa-export since 16:10:28 UTC. Its three attempts from 20:10:57 to 20:20:57 all failed with zero rows written, while upstream ingest and transform jobs kept succeeding. The data shows that the account stopped working but not why, because no logs or credential history are available.

## Causal chain
1. 2026-12-18 16:10:28 `sa-export` Last successful export_tracking_portal run under sa-export, after 95 earlier successes. [E06]
2. 2026-12-18 20:10:57 `export_tracking_portal` First failed export attempt under sa-export, with zero rows written. [E11]
3. 2026-12-18 20:48:00 `export_tracking_portal` Support signal raised that the tracking portal shows data older than 4 hours. [E01]

## Evidence for each claim
- sa-export had 95 successful runs before the failures began. [E06: "success | sa-export | 95"]
- All three export_tracking_portal attempts under sa-export since 20:10:57 failed with zero rows written. [E11: "2026-12-18 20:10:57 | failed | 0 | 1"]
- No other sa-export task succeeded after 16:11, and other service accounts kept succeeding through 20:10. [E13, E04: "sa-transform | success | 12"]
- Upstream pipeline stages ran normally: the latest scan event is 19:59:00 and mart_revenue succeeded at 20:10:36. [E15, E04: "2026-12-18 19:59:00"]
- No log entries, credential, IAM or rotation event are available to explain why sa-export stopped working. [E02, E14: "logs (0 rows)"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If sa-export lost access after 16:11, no export_tracking_portal run under sa-export has succeeded since 16:11. | == 0 | 0 | passed |
| P02 | S1 | If the sa-export account is the cause, no other task using sa-export has succeeded since 16:11 either, so the fault is not limited to export_tracking_portal. | == 0 | 0 | passed |
| P03 | S1 | If the sa-export account is the cause, every sa-export run after 16:11 fails, so no sa-export run after that time has rows_written above zero. | == 0 | 0 | passed |
| P04 | S3 | If S3 (a config or code change in export_tracking_portal) is the cause, then the export task's last successful run before 16:11 used the same attempt number 1 pattern as the failures, so the attempt count increased only after the first failure at 20:10:57. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [ ] No sealed prediction failed: 0 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S3
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: The portal is stale: the last export under sa-export was at 16:10:28 and all later attempts failed, so this is not a false alarm.
- S2: Its predictions P02 and P03 failed; other sa-export tasks and sa-export runs after 16:11 did not behave as a config or code change in export_tracking_portal would predict.
- S3: No git commits or config history are available (git_commits has 0 rows), and P04 tested only the attempt count, which does not discriminate between causes.

## Missing evidence
- Error messages or stack traces for the three failed sa-export attempts (logs table is empty).
- Credential, key or IAM audit history for sa-export, showing expiry, rotation or revocation time.
- Change or config history for export_tracking_portal and its service account binding (git_commits is empty).
- Whether any other process uses sa-export and what changed in its environment between 16:10 and 20:10.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
