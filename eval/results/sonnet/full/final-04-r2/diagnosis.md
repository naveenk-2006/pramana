# final-04: Not enough evidence

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261215_2000.
- Confidence: **INSUFFICIENT**
- Domain: other
- Severity: high (mart_hub_sla is a tier 1 mart with a 300 minute freshness SLA. Its operations dashboard has had no new rows since run_20261214_1600, so it has been stale for more than a day.)
- Proposed, not applied: Collect the missing evidence before changing anything

fct_shipment_events has failed on all 3 attempts in every run since run_20261214_2000. mart_hub_sla and export_tracking_portal were then skipped as upstream_failed. The model SQL runs fine on the current data when rebuilt on a copy. No code, config, data or service metric change explains the failure, and the logs are empty, so the real cause of the job failure is not established.

## Causal chain
1. 2026-12-14 20:06:04 `fct_shipment_events` First failed attempt of the task. It failed in every later run as well. [E32]
2. 2026-12-14 20:09:54 `mart_hub_sla` mart_hub_sla was skipped as upstream_failed because its upstream fct_shipment_events failed. This repeated every run. [E32]
3. 2026-12-15 20:48:00 `mart_hub_sla` The monitor raised the stale dashboard alert. [E01]

## Evidence for each claim
- fct_shipment_events failed on all 3 attempts in every run from run_20261214_2000 to run_20261215_2000, while the run before it, run_20261214_1600, succeeded. [E05: "run_20261214_2000 | failed | 3"]
- Rebuilding the fct_shipment_events query for run_20261215_2000 on a copy returned all 189 staged rows without error. The model SQL and the current data are therefore not what breaks the job. [E26: "actual value = 189"]
- The failed attempts last about as long as the successful ones, so they do not look like a timeout. This points away from a resource or deadline problem but does not explain the failure. [E40: "failed | 21 | 148 | 186 | 169.3"]
- The commits near the first failure change only comments. No commit touches the fct_shipment_events model or its config. [E38: "+-- reviewed 23"]
- Service metrics for shipments-db, cloud-storage, partner-api and bigquery look normal after 2026-12-14 20:00. This does not support a dependency outage. [E18: "shipments-db | asia-south1 | after | 0.0012"]
- mart_hub_sla and export_tracking_portal were skipped as upstream_failed, and fct_shipment_events is upstream of both, so the failure reaches the dashboard and the tracking portal. [E08: "downstream of fct_shipment_events: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Rebuilding the fct_shipment_events query for run_20261215_2000 on the current data runs without error and returns all 189 staged rows, so the SQL and data are not what makes the job fail. | == 189 | 189 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [ ] At least two sealed predictions came true: 1 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Raw scan feeds look normal on both sides of the first failure. Every staged scan matches a shipment, and the rebuilt model query returns all rows, so a data shape change is not the cause.
- S2: S2 passed one check, because the SQL is fine and the data is not the problem. No infrastructure or cloud evidence supports it directly, so it stays the least bad suspect but is not confirmed.
- S0: Not nothing: fct_shipment_events has no data since run_20261214_1600, and mart_hub_sla is stale.

## Missing evidence
- Task logs for fct_shipment_events. The logs table is empty, so there is no error message.
- Scheduler or worker events and audit events around 2026-12-14 20:00
- The exact definition of raw_shipments_index and the database objects the task reads or writes
- A rerun of fct_shipment_events on its own, to see whether it still fails

## Assumptions, not proven
- The failure started with the run_20261214_2000 attempt at 2026-12-14 20:06:04, the first failed attempt in job_runs.
- The failure is on the task or its environment side, because the SQL and the inputs look fine.

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Task logs for fct_shipment_events. The logs table is empty, so there is no error message.
2. Scheduler or worker events and audit events around 2026-12-14 20:00
3. The exact definition of raw_shipments_index and the database objects the task reads or writes
4. A rerun of fct_shipment_events on its own, to see whether it still fails

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
