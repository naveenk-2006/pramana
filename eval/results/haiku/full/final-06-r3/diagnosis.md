# final-06: Not enough evidence

- Signal: Operations dashboard shows old numbers. No failed task in Airflow.
- Confidence: **INSUFFICIENT**
- Domain: other
- Severity: high (The operations dashboard and the tracking portal export have shown data from 2026-12-07 20:09:59 onward, and no pipeline task has started since 2026-12-07 20:11:21. The cause of the stop is not identified, so the outage may continue.)
- Proposed, not applied: Collect the missing evidence before changing anything

The Composer scheduler stopped creating DAG runs after the 2026-12-07 20:00 cycle. The scheduler process stayed alive and kept parsing DAG files, and the repo has no pause or schedule setting, so the stop is not explained by anything visible here. The trigger for the stop cannot be identified from the available evidence.

## Causal chain
1. 2026-12-07 20:00:20 `ingest_shipments` The 20:00 cycle starts with ingest_shipments. [E13]
2. 2026-12-07 20:09:34 `mart_hub_sla` The last mart_hub_sla run starts. [E40]
3. 2026-12-07 20:09:59 `mart_hub_sla` The last mart_hub_sla run finishes with rows_written=5. Its run_id, run_20261207_2000, is the data the dashboard keeps showing. [E40]
4. 2026-12-07 20:11:21 `scheduler` The last task finishes and no DAG run is created afterwards. [E33]
5. 2026-12-09 16:48:00 `mart_hub_sla` The signal is raised: the operations dashboard shows old numbers. [E01]

## Evidence for each claim
- No pipeline task started after 2026-12-07 20:11:21, so the schedule stopped for all tasks together. [E55: "0 | NULL | NULL"]
- mart_hub_sla had 6 runs since 2026-12-07, and its last start was 2026-12-07 20:09:34. [E20: "mart_hub_sla | 6 | 2026-12-07 20:09:34 | 2026-12-07 20:09:59"]
- The repo has no schedule, pause or catchup setting that explains the stop. [E46: "(no match for schedule|cron|paused|catchup|dag_id)"]
- The last change to jobs.yaml was on 2026-12-06, so no config change in the repo explains the stop on 2026-12-07. [E24, E37: "ae4c455 | 2026-12-06 11:35:00 | Asha Pillai | jobs.yaml: lint"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No job run has ended since 2026-12-08 00:00, so the scheduled mart rebuild stopped. | == 0 | 0 | passed |
| P02 | S1 | raw_scans has no rows with scanned_at on or after 2026-12-08, so no new scans arrived to be loaded. | == 0 | 0 | passed |
| P03 | S1 | After 2026-12-07 20:10, no task in job_runs has a started_at value, so the scheduler started nothing new. | == 0 | 2 | failed |
| P04 | S1 | mart_hub_sla has no successful run that started after 2026-12-07 20:10, so the dashboard reads the last rebuild from 2026-12-07. | == 0 | 0 | passed |
| P05 | S1 | The schedule in jobs.yaml has no run of mart_hub_sla after 2026-12-07 20:09, so the task was removed or skipped after that point, not because data stopped. | == 0 | 0 | passed |
| P06 | S1 | The export_tracking_portal and mart_revenue runs at 20:10 read mart_hub_sla? No, mart_hub_sla is absent from the 20:10 batch, so every later cycle skipped it while still running the other downstream jobs. | == 2 | 2 | passed |
| P07 | S1 | Runs of mart_revenue and export_tracking_portal started after 2026-12-08 00:00, while mart_hub_sla has none, so only the mart_hub_sla branch stopped. | == 0 | 0 | passed |
| P08 | S1 | No DAG run for any task was created after 2026-12-07 20:11, so the schedule itself stopped for the whole pipeline. | == 0 | 0 | passed |
| P09 | S1 | No job_runs row has a started_at after 2026-12-07 20:11:21 for any service account, so the scheduled runs for all accounts stopped together rather than only one account failing. | == 0 | 0 | passed |
| P10 | S1 | The 2026-12-07 20:10 cycle is the last one with any mart_hub_sla run, and the runs at 2026-12-07 16:00 and 20:00 exist for mart_hub_sla, so the cycles before the stop were complete. | == 2 | 6 | failed |
| P11 | S3 | The 6 job_runs rows started after 2026-12-07 20:11:21 have no matching task start in the composer log at the same timestamps. | == 6 | 0 | failed |
| P12 | S4 | The scheduler kept parsing DAG files after the stop, so the scheduler process was alive and the stop happened at the scheduling level. | > 0 | 12 | passed |
| P13 | S4 | No scheduler log line after 2026-12-07 20:11 mentions a DAG run being created or triggered for any task, while parse lines continue. | == 0 | 0 | passed |
| P14 | S4 | The 2026-12-07 20:00 cycle created DAG runs for all tasks, so the stop came after a normal cycle and not at its start. | == 15 | 15 | passed |
| P15 | S4 | Every task of the 2026-12-07 20:00 cycle used a service account that also ran tasks in earlier cycles, so no account change explains the stop. | >= 3 | 4 | passed |
| P16 | S4 | The last composer log line before the stop, excluding parse and heartbeat lines, is the export_tracking_portal finish at 20:11:21, so the stop begins right after the 20:00 cycle's final task. | == 0 | 0 | passed |
| P17 | S4 | The scheduler parsed DAG files at least once after 2026-12-08 00:00, so the scheduler process was alive after the stop. | > 0 | 12 | passed (not counted) |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S3; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The feed-side explanation failed its rival checks. The scheduler stopped creating runs while the composer log kept parsing DAGs, which points to scheduling, not the upstream feed.
- S3: Prediction P11 failed. The job_runs timestamps after the cycle match the composer log, so the table is not miscounting runs.
- S1: S1 described the mart being skipped, but the later checks show that every task stopped together, so S1 is subsumed by S4.

## Missing evidence
- Composer or Airflow DAG run history for the period after 2026-12-07 20:11:21
- Composer environment operations log (pause, update, restart or quota events) for 2026-12-07
- Cloud audit log for the Composer environment and its service accounts for the same window

## Assumptions, not proven
- The job_runs and composer logs are complete for the period after 2026-12-07 20:11:21
- No run was created silently without a log line

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Composer or Airflow DAG run history for the period after 2026-12-07 20:11:21
2. Composer environment operations log (pause, update, restart or quota events) for 2026-12-07
3. Cloud audit log for the Composer environment and its service accounts for the same window

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
