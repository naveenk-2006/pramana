# final-04: Not enough evidence

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261215_2000.
- Confidence: **INSUFFICIENT**
- Domain: infrastructure or configuration
- Severity: high (mart_hub_sla is a tier 1 mart with a 300 minute freshness SLA. It has had no new rows since run_20261214_1600, and the tracking portal export is blocked as well.)
- Proposed, not applied: Collect the missing evidence before changing anything

fct_shipment_events has failed on all 3 attempts in every run since run_20261214_2000. The last success was run_20261214_1600. mart_hub_sla and export_tracking_portal are skipped as upstream_failed. The SQL, the data and the repo were all checked and none explains the failure. No logs are available, so the actual error is unknown.

## Causal chain
1. 2026-12-14 20:06:04 `fct_shipment_events` First failed attempt of fct_shipment_events, right after the last success at run_20261214_1600. Every later run also fails on all 3 attempts. [E07]
2. 2026-12-14 20:09:54 `mart_hub_sla` mart_hub_sla is skipped as upstream_failed because its upstream task fct_shipment_events failed. [E19]
3. 2026-12-15 20:48:00 `mart_hub_sla` The monitor raises the stale-dashboard alert for run_20261215_2000. [E01]

## Evidence for each claim
- fct_shipment_events failed 21 times, all on sa-transform, starting at run_20261214_2000. It had 89 successes before that. [E19, E45: "fct_shipment_events | failed | 21"]
- The fct_shipment_events join, rebuilt on a private copy for run_20261215_2000, returns 189 rows, one per scan. The SQL and the shipment keys are therefore not at fault, and S1 failed. [E37: "actual value = 189"]
- No commit touched the job SQL, jobs.yaml, lineage, catalog or shipment ingestion between the last success and the first failure. A code or config change (S2) is ruled out. [E53: "actual value = 0"]
- Every task other than fct_shipment_events and its two downstream tasks succeeded after 2026-12-14 20:00, so the fault is confined to this task. [E54: "actual value = 0"]
- mart_hub_sla is tier 1 and must be fresh within 300 minutes. It is now stale, and export_tracking_portal is also skipped. [E24, E19: "sla: fresh within 300 minutes"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the shipment data is at fault, the fct_shipment_events join for run_20261215_2000 will not return one row per scan (189 scans) because of duplicate or missing index keys. | != 189 | 189 | failed |
| P02 | S3 | No commit between the last successful fct_shipment_events run (2026-12-14 16:06) and the first failure (2026-12-14 20:06) touches the job's SQL, jobs.yaml, lineage, catalog or the shipment index, so the fault is outside the repo. | == 0 | 0 | passed |
| P03 | S3 | Since 2026-12-14 20:00 every task other than fct_shipment_events and its downstream tasks (mart_hub_sla, export_tracking_portal) succeeded, so the fault is confined to the fct_shipment_events task. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Source data is not at fault. The raw_shipments index has 9928 rows for 9928 distinct ids and no nulls. The join on a private copy returned 189 rows, equal to the scan count.
- S2: No commit in the window between the last success and the first failure touches the job, its SQL or its config. The two commits in that window only changed comments.
- S0: Data is genuinely missing: fct_shipment_events and mart_hub_sla have nothing after run_20261214_1600, and the failures repeat in every run.

## Missing evidence
- Task logs or error messages for the fct_shipment_events attempts (the logs table has 0 rows).
- Scheduler, worker or IAM audit events around 2026-12-14 16:06 to 20:06.
- Permissions on the warehouse target table for sa-transform, or the worker state for e2-standard-4.
- Table DDL or constraints on fct_shipment_events.

## Assumptions, not proven
- The failure is a runtime or environment fault specific to this task. This is inferred only because the SQL, data and repo were all ruled out.
- The private-copy join result represents what the production task would run.

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Task logs or error messages for the fct_shipment_events attempts (the logs table has 0 rows).
2. Scheduler, worker or IAM audit events around 2026-12-14 16:06 to 20:06.
3. Permissions on the warehouse target table for sa-transform, or the worker state for e2-standard-4.
4. Table DDL or constraints on fct_shipment_events.

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
