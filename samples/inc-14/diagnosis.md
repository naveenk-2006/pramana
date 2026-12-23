# inc-14: Not enough evidence

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: medium (The customer tracking portal has been stale for about 277 minutes. The upstream marts are complete, so only the export is affected and nothing is corrupted. It stays stale until the export is fixed.)
- Proposed, not applied: Collect the missing evidence before changing anything

export_tracking_portal failed 3 times in run_20261218_2000 and wrote 0 rows, so the portal kept the 16:00 data. All upstream tasks and marts for that run succeeded and look normal, so the fault is in the export step. The cause cannot be proven because logs, git history, config and audit events are not available. An expired or revoked sa-export credential, as in PI-112, is plausible but not confirmed.

## Causal chain
1. 2026-12-18 20:10:57 `export_tracking_portal` The first export attempt of run_20261218_2000 failed and wrote 0 rows. [E04]
2. 2026-12-18 20:20:57 `export_tracking_portal` The third and last retry failed too, so the portal was not refreshed. [E04]
3. 2026-12-18 20:48:00 `export_tracking_portal` Support desk reported that the portal data is older than 4 hours. [E01]

## Evidence for each claim
- All 3 attempts of export_tracking_portal in run_20261218_2000 failed with 0 rows written, while all upstream tasks of that run succeeded. [E04: "failed | 0 | 3"]
- The only non-successful job runs in the whole history are these 3 export attempts under sa-export, which points to the export step and not to ingest or transform. [E18: "export_tracking_portal | sa-export | failed | 3"]
- The 20:00 marts hold valid values: 5 hubs and no null or non-positive revenue or counts. The export rejecting bad data was tested as S2 and ruled out. [E13, E14: "run_20261218_2000 | 5 | 0 | 0"]
- The last successful export ended at 16:11:08, so the portal was 277 minutes stale when the signal was raised. [E22: "2026-12-18 16:11:08 | 2026-12-18 20:21:37 | 277"]
- A past incident, PI-112, had the same symptom (stale tracking portal) and was caused by an expired service account key. This is a hint only and is not evidence for this case. [E12: "The service account key had expired"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | If the 20:00 mart output is what the export rejects, run_20261218_2000 mart_revenue or mart_hub_sla will contain null or non-positive values that earlier runs lack. | > 0 | 0 | failed |
| P02 | S1 | If sa-export lost access or its credential expired, only sa-export tasks fail from 2026-12-18 16:00 onward, and every task under the other service accounts (sa-ingest, sa-partner, sa-transform) still succeeds. | == 0 | 0 | passed |
| P03 | S1 | The failures are tied to the account and not to the data: all 3 failed export attempts in run_20261218_2000 wrote 0 rows, and no export attempt by sa-export has succeeded since 16:11. | == 0 | 0 | passed |

## Why this confidence
- [ ] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The 20:00 mart_revenue and mart_hub_sla rows have no nulls or non-positive values, so the prediction that the data is bad failed (E14).
- S0: Nothing is normal here. The export wrote 0 rows in 3 attempts and the portal was 277 minutes stale, which is a real harm.

## Missing evidence
- Export task logs with the actual error, for example an authentication error or a portal timeout
- Audit or IAM events for sa-export and the expiry date of its key
- Portal or export endpoint status around 20:10
- Git or config history for the export job

## Assumptions, not proven
- The failure is in the export step or its access to the portal, because upstream succeeded and the marts look valid.
- The portal shows the output of the last successful export, from 16:11.

Evidence sources that were not available: logs, change history (git), code or SQL files, configuration files, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Export task logs with the actual error, for example an authentication error or a portal timeout
2. Audit or IAM events for sa-export and the expiry date of its key
3. Portal or export endpoint status around 20:10
4. Git or config history for the export job

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
