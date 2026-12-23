# final-06: Not enough evidence

- Signal: Operations dashboard shows old numbers. No failed task in Airflow.
- Confidence: **INSUFFICIENT**
- Domain: infrastructure or configuration
- Severity: high (The operations dashboard shows numbers from the 2026-12-07 20:00 run, about 45 hours old by the signal time, and every scheduled DAG has stopped, not only the mart.)
- Proposed, not applied: Collect the missing evidence before changing anything

The Composer scheduler stopped starting tasks after the 2026-12-07 20:00 slot, so no job has started since 20:10 on Dec 7. The last mart_hub_sla run (run_20261207_2000) therefore stays on the dashboard. The logs contain no explicit reason for the stop, so the scheduler needs checking.

## Lead, not proven
Scheduler stopped triggering all DAG tasks after run_20261207_2000; no task started after 2026-12-07 20:10:41 (export_tracking_portal)

## Causal chain
1. 2026-12-07 20:09:34 `mart_hub_sla` Last mart_hub_sla run started, rows_written=5 [E05]
2. 2026-12-07 20:10:41 `scheduler` Last task start across all jobs; no later starts appear in job_runs [E41]
3. 2026-12-09 16:48:00 `operations_dashboard` Signal raised: dashboard shows old numbers [E01]

## Evidence for each claim
- No job_runs row starts after 2026-12-07 20:30 for any task [E23: "(no rows)"]
- The raw scan feed is not the cause: ingest kept succeeding at 20:00 on Dec 7, and no task of any kind started after the stop [E19, E26: "ingest_scans_blr | 2026-12-07 20:00:35 | success"]
- The mart_hub_sla slot at 2026-12-08 00:00 has zero runs (P09), while the same slot on 2026-11-30 has one run (P10), so cadence was normal before the stop [E46, E47: "mart_runs_nov30_0000"]
- The mart_hub_sla slot at 2026-12-07 20:00 has one run, matching the normal cadence right before the stop [E48, E49: "mart_runs_dec7_2000"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the scheduler stopped triggering mart_hub_sla, no mart_hub_sla job_runs row exists after 2026-12-07 20:00, even though the upstream ingest jobs keep running on schedule. | > 0 | 0 | failed |
| P02 | S2 | If the scan feed stopped delivering, raw_scans gets no rows after 2026-12-07 20:00 but the scheduler keeps writing ingest runs, so the scan row count after that time is zero while blr ingest keeps running. | == 0 | 0 | passed |
| P03 | S1 | If the scheduler stopped triggering the whole DAG after Dec 7 20:00, job_runs has no task starts at all after that time, so the count of runs after 2026-12-07 20:30 is zero across every task, including ingest. | == 0 | 0 | passed |
| P04 | S1 | If the scheduler stopped triggering the DAG at Dec 7 20:00, the ingest job_runs slot at 2026-12-08 00:00 should be absent, while the same slot one week earlier (2026-12-01 00:00) is present. | == 0 | 0 | passed |
| P05 | S1 | If the scheduler stopped triggering runs on Dec 7 20:00 and not because of data, the scheduler log has no ERROR-level entries between Dec 7 20:10 and Dec 8 00:00, which fits a silent stop rather than a crash. | == 0 | 0 | passed |
| P06 | S1 | If the scheduler stopped on Dec 7 after 20:10 without a deploy, there is no cloud-build deploy event between Dec 7 19:00 and Dec 8 00:00 in the composer logs. | == 0 | 0 | passed |
| P07 | S1 | If the scheduler stopped triggering all DAGs after Dec 7 20:10, the number of distinct task names with a job_runs start on Dec 8 or later is zero, including tasks that run only on the 20:00 slot. | == 0 | 0 | passed |
| P08 | S1 | If the scheduler stopped at about Dec 7 20:10, the newest job_runs end time across all tasks is on or before Dec 7 20:12, so nothing finished after the trigger gap opened. | == 0 | 0 | passed |
| P09 | S1 | If the scheduler stopped after the Dec 7 20:00 slot and the cadence was normal before, the mart_hub_sla slot at 2026-12-08 00:00 has zero runs while the same slot on 2026-11-30 00:00 has one run. | == 0 | 0 | passed |
| P10 | S1 | If the scheduler stopped after the Dec 7 20:00 slot and the cadence was normal before, the mart_hub_sla slot at 2026-11-30 00:00 has exactly one run. | == 1 | 1 | passed |
| P11 | S1 | If the scheduler stopped after the Dec 7 20:00 slot, the mart_hub_sla slot at 2026-12-07 20:00 has exactly one run, matching the normal cadence right before the stop. | == 1 | 1 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 9 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: scheduler -> operations_dashboard

## Ruled out
- S2: Raw scans, staging and ingest kept completing at 20:00 on Dec 7, and the rival test that the feed stopped failed (P04, P07): no task started after the stop, so the scheduler, not the feed, is the cause.

## Missing evidence
- Scheduler or Composer event explaining why triggering stopped at about 20:10 on Dec 7
- Composer environment state (paused DAGs, scheduler restarts, worker pool) for 2026-12-07 20:10 to 2026-12-09
- Airflow DAG run table, since job_runs only records task starts
- P01 failed as a tie-break; no discriminating test separated S1 from S2 on the first query
- check not met: No sealed prediction failed
- check not met: The event that started it is known
- check not met: A dependency path joins cause and symptom

## Assumptions, not proven
- job_runs is complete: a task that was triggered but never started would not appear
- Scheduler heartbeats continuing to Dec 9 10:48 mean the scheduler process was alive

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Scheduler or Composer event explaining why triggering stopped at about 20:10 on Dec 7
2. Composer environment state (paused DAGs, scheduler restarts, worker pool) for 2026-12-07 20:10 to 2026-12-09
3. Airflow DAG run table, since job_runs only records task starts
4. P01 failed as a tie-break; no discriminating test separated S1 from S2 on the first query
5. check not met: No sealed prediction failed
6. check not met: The event that started it is known
7. check not met: A dependency path joins cause and symptom

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
