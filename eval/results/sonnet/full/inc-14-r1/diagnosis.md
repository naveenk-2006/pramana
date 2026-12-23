# inc-14: Not enough evidence

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: medium (The customer tracking portal is stale, with no new export since the 16:10 run. Upstream data is complete and unaffected, so a successful rerun should restore the portal.)
- Proposed, not applied: Collect the missing evidence before changing anything

export_tracking_portal failed on all 3 attempts in run_20261218_2000 and wrote 0 rows, so the portal kept the 16:00 data. Every upstream table for that run looks normal and no other service account has a failure. The reason the export fails cannot be established, because logs, git history, config and audit events are not available. An expired sa-export key (as in PI-112) fits the pattern but is not proven.

## Causal chain
1. 2026-12-18 20:10:57 `export_tracking_portal` First attempt of run_20261218_2000 failed with 0 rows written [E04]
2. 2026-12-18 20:20:57 `export_tracking_portal` Third and last attempt failed too, so no export was published for this run [E04]
3. 2026-12-18 20:48:00 `export_tracking_portal` Support desk reported the portal data as older than 4 hours [E01]

## Evidence for each claim
- The second attempt of run_20261218_2000 also failed and wrote 0 rows, after a fixed 5 minute retry gap. [E04: "failed | 0 | 2"]
- Upstream data for the 20:00 run is normal: mart_hub_sla shows 198 scan events across 5 hubs, in line with earlier runs and the prior Fridays. [E07: "run_20261218_2000 | 5 | 198 | 190 | 36 | 33"]
- The prediction on the mart_hub_sla scan_events total for the 20:00 run passed with 198, and S1 (bad upstream data) failed. [E09: "actual value = 198"]
- All other tasks, under sa-ingest, sa-partner and sa-transform, succeeded in the 20:00 run, so only the export step is failing. [E13: "sa-ingest | ingest_scans_blr | success"]
- No non-sa-export job has failed in the whole period, and the export has a clean switch point, with every attempt from 17:00 failing and every earlier one succeeding. [E20, E19: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | The 20:00 run's mart_hub_sla output is normal in volume (about 190 to 200 scan events, as on earlier Fridays), so the export failure is not caused by missing upstream data. | between [150, 230] | 198 | passed |
| P02 | S3 | Every export_tracking_portal attempt started after 16:30 on 2026-12-18 failed with 0 rows, while every export attempt before that succeeded with 5 rows, so there is a single clean switch point with no partial failures. | == 0 | 0 | passed |
| P03 | S3 | Jobs on other service accounts (sa-ingest, sa-partner, sa-transform) have zero failures in the whole period, so the failure is limited to sa-export. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Upstream marts, facts, scans and customs for run_20261218_2000 are normal in volume and nulls, so a data fault does not explain the failure (P01 failed for S1).
- S0: Nothing is normal here. The export failed on 3 attempts and the portal is stale, so this is not a false alarm.

## Missing evidence
- Error message or logs of export_tracking_portal for the three failed attempts at 20:10, 20:15 and 20:20
- Audit events or key-expiry information for sa-export
- Config or deployment changes to the export job or the portal destination around 16:10 to 20:10
- Health of the portal destination

## Assumptions, not proven
- The portal staleness is caused by the failed export and not by a separate portal-side fault.
- The identical 40 second duration of failed and successful attempts does not by itself rule out a credential problem.

Evidence sources that were not available: logs, change history (git), code or SQL files, configuration files, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Error message or logs of export_tracking_portal for the three failed attempts at 20:10, 20:15 and 20:20
2. Audit events or key-expiry information for sa-export
3. Config or deployment changes to the export job or the portal destination around 16:10 to 20:10
4. Health of the portal destination

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
