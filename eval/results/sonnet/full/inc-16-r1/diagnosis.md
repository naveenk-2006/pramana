# inc-16: False alarm

- Signal: ERROR log seen in ingest_customs during run_20261208_1600.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: low (A single transient 502 from partner-api was recovered by the automatic retry. The run wrote its normal 12 rows and nothing downstream is missing or late.)
- Proposed, not applied: No change: recovered one-off 502 from partner-api on ingest_customs

ingest_customs got a one-off HTTP 502 from partner-api on attempt 1 of run_20261208_1600. Attempt 2 started at 16:07:05 and succeeded, writing the usual 12 rows. This is the only ERROR the job has ever logged, the customs load shape is unchanged, and downstream mart_hub_sla is complete, so this is a recovered transient error and not an incident.

## Causal chain
1. 2026-12-08 16:02:59 `ingest_customs` Attempt 1 failed with a 502 from partner-api. [E05]
2. 2026-12-08 16:07:05 `ingest_customs` The automatic retry started as attempt 2 of 3. [E05]
3. 2026-12-08 16:07:59 `ingest_customs` Attempt 2 finished and wrote the normal 12 rows. The alert was raised for the already recovered error. [E05]

## Evidence for each claim
- Attempt 1 of ingest_customs failed with HTTP 502 from partner-api at 16:02:59. [E05: "Attempt 1 failed: HTTP 502 Bad Gateway from partner-api"]
- Attempt 2 succeeded and wrote 12 rows. [E04: "success | 2 | 12"]
- raw_customs holds 12 rows for run_20261208_1600, the same as the other recent runs. [E06: "run_20261208_1600 | 12"]
- All 96 runs in raw_customs have exactly 12 rows, so no run is short. [E10: "96 | 0 | 12 | 12"]
- The 502 is the only ERROR ever logged by ingest_customs, so it is isolated and not recurring. [E14: "actual value = 1"]
- mart_hub_sla has the same number of hub rows for run_20261208_1600 as for the previous run, so downstream output is complete. [E15: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ingest_customs load line in the logs deviates from total_rows=1800 size=500 pages=4, so the partner response shape never changed. | == 0 | 0 | passed |
| P02 | S1 | The 502 at 16:02:59 on 2026-12-08 is the only ERROR ever logged by ingest_customs, so it is an isolated event and not a recurring failure. | == 1 | 1 | passed |
| P03 | S1 | The downstream mart for the affected run is complete: mart_hub_sla has the same number of hub rows for run_20261208_1600 as for the previous run. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: The paging or response change theory failed its predictions. Every customs load line has the same total_rows, size and pages values, there is more than one ERROR in the history (only one exists), and the downstream mart row counts did not change. No commit touched the ingestion code.

## Missing evidence
- partner-api side logs or status page to confirm why the gateway returned 502
- The retry and backoff settings in jobs.yaml were not read, so the five minute retry delay is not confirmed as configured.

## Assumptions, not proven
- The 12 rows per run is the expected volume, based on all 96 earlier runs having 12.
- The total_rows=1800 log value is a different count from the 12 rows written and has been the same in every run, so it was not treated as data loss.

## Proposed change (NOT APPLIED)
**No change: recovered one-off 502 from partner-api on ingest_customs** (no_change)

Attempt 1 of run_20261208_1600 got an HTTP 502 from partner-api. The automatic retry (attempt 2 of 3) succeeded and wrote the usual 12 rows. This is the only ERROR the job has logged, and downstream mart_hub_sla is complete. The cause is outside our systems and already recovered. The repo has no code, config or alert rule that caused it. The only monitoring rules are freshness limits of 300 minutes on mart_hub_sla and mart_revenue, and neither was breached. The ingest_customs job (jobs.yaml: timeout 300s, page_size 500, service account sa-partner) is unchanged and working.

1. Close the alert for run_20261208_1600 as a false alarm caused by a recovered transient 502 from partner-api.
2. Do not change the ingest_customs code, jobs.yaml settings or the freshness rules.
3. If the alert that fired is a per-attempt failure alert defined outside this repo (for example in Composer or the alerting tool), the owner of that rule may later choose to fire only when all 3 attempts fail. That is not proposed here because no such rule exists in the files reviewed.
4. Watch for repeats. If ingest_customs or ingest_rates log 502s on several runs, ask the partner-api owner about reliability and open a new incident.

Stored data: none

### Risks
- A real partner-api outage could be dismissed if this alert is treated as noise from now on. Mitigation: Only this single recovered 502 is dismissed. The 300-minute freshness rules on mart_hub_sla and mart_revenue and the 3-attempt retry still catch an outage that does not recover.

### Validation
- Check job_runs for run_20261208_1600 of ingest_customs: the final status should be success with rows_written = 12, the same as other runs.
- Check mart_hub_sla for the 2026-12-08 16:00 window: it should be complete, with no missing hubs compared to neighbouring windows.
- Check logs for ingest_customs: the only ERROR for this job should be the attempt 1 502 at 16:02:59.

### Rollback
- Nothing was changed, so there is nothing to undo. Reopen the alert if ingest_customs fails all 3 attempts in a later run, or if mart_hub_sla is found short for this window.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
