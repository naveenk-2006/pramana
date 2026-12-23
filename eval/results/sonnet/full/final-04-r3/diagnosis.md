# final-04: Not enough evidence

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261215_2000.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: high (Tier 1 mart_hub_sla has had no new run since run_20261214_1600, well past its 300 minute SLA, and the operations dashboard and customer tracking portal feed are stale.)
- Proposed, not applied: Collect the missing evidence before changing anything

fct_shipment_events has failed on all 3 attempts in every run since run_20261214_2000, which blocks mart_hub_sla and export_tracking_portal. The input data, SQL, config, commits and dependency metrics show no difference between the good and failing runs, and the logs table is empty, so the reason for the failure cannot be determined from the available evidence. The engineer needs the task's error output from the scheduler or warehouse.

## Causal chain
1. 2026-12-14 20:06:04 `fct_shipment_events` First failed attempt of fct_shipment_events in run_20261214_2000, followed by failures in every later run [E04]
2. 2026-12-14 20:09:54 `mart_hub_sla` mart_hub_sla is marked upstream_failed because its input fct_shipment_events failed [E34]
3. 2026-12-15 20:48:00 `mart_hub_sla` data-monitor raises the stale-dashboard alert for run_20261215_2000 [E01]

## Evidence for each claim
- fct_shipment_events failed 21 times, 3 attempts in each run since run_20261214_2000, and all other task failures are upstream_failed consequences. [E34: "fct_shipment_events | failed | 21"]
- The last good run run_20261214_1600 wrote 206 rows, so the failure starts exactly at the next run. [E04: "success | 206 | 1"]
- In the first failing run, stg_scans and the other ingest and staging tasks succeeded, so the failure is local to fct_shipment_events. [E09: "stg_scans | success | 1 | 189"]
- Running the fct_shipment_events join on the failing run's inputs gives 189 rows with no null service or key columns and no duplicate scan_ids, so the input data and SQL look valid. [E43: "run_20261214_2000 | 189 | 189 | 0 | 0"]
- The only commit touching sql/fct_shipment_events.sql is the initial import, and the commits near the first failure only add comments, so no change explains it. [E21: "initial platform import"]
- Null status rows are not the trigger: 3489 of the 14512 rows already in fct_shipment_events have null status and came from successful runs. [E51: "14512 | 3489"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [ ] At least two sealed predictions came true: 0 passed, 0 failed for S2
- [ ] No sealed prediction failed: 0 failed, 0 lost against a rival
- [ ] The main rival explanation was refuted: refuted: none; still open: S0, S1
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The join to raw_shipments_index returns all 189 scans for the failing run with no orphans and no shipment having more than one service, and raw_shipments_index.sql has never changed.
- S0: Data is missing and late: mart_hub_sla has no run since run_20261214_1600 and the task keeps failing, so this is not a false alarm.

## Missing evidence
- Task error output or logs for fct_shipment_events (the logs table is empty)
- Scheduler or warehouse audit events around 2026-12-14 20:00, including permission or quota changes on the target table
- Target table schema or DDL for fct_shipment_events and the exact error message of the failing query

## Assumptions, not proven
- The failure lies in the task's execution or write to the target, since inputs and SQL produce valid output.
- sa-transform permissions are unchanged because fct_revenue under the same account and worker still succeeds.

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Task error output or logs for fct_shipment_events (the logs table is empty)
2. Scheduler or warehouse audit events around 2026-12-14 20:00, including permission or quota changes on the target table
3. Target table schema or DDL for fct_shipment_events and the exact error message of the failing query

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
