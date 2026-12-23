# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue has had no new rows since run_20261215_1600, and every scheduled fct_revenue run fails all 3 attempts, so revenue reporting is stale and still failing.)
- Proposed, not applied: Restore fct_revenue worker to e2-standard-4 in config/jobs.yaml

Commit b5c03f9 ('use cheaper workers where possible') changed the fct_revenue worker in config/jobs.yaml from e2-standard-4 to e2-small. Since the next run, run_20261215_2000, the worker has been killed with exit code 137 (container memory limit 2Gi) on every attempt. fct_revenue writes nothing, so mart_revenue is upstream_failed and gets no rows. Input volume did not change, and the job whose worker was not changed is healthy. Restoring a larger worker for fct_revenue should fix it.

## Root cause
Commit b5c03f9 changed the fct_revenue worker in config/jobs.yaml from e2-standard-4 to e2-small. The smaller worker runs out of memory and the job is killed on every attempt.

Component: `fct_revenue`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `fct_revenue` Commit b5c03f9 switched the fct_revenue worker from e2-standard-4 to e2-small [E07]
2. 2026-12-15 20:09:41 `fct_revenue` First run on the smaller worker (run_20261215_2000) was killed with exit 137 at the 2Gi memory limit [E04]
3. 2026-12-15 20:10:26 `mart_revenue` mart_revenue was marked upstream_failed and wrote no rows [E06]
4. 2026-12-16 20:48:00 `mart_revenue` Monitor alerted that mart_revenue has no rows for run_20261216_2000 and earlier runs [E01]

## Dependencies and impact
- First affected: `fct_revenue`
- Upstream: ingest_rates, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: finance_report, mart_revenue
- Started 1536 minutes before the alert
- fct_revenue fails all 3 attempts in every run since run_20261215_2000 (21 error lines), and mart_revenue is upstream_failed each time. Revenue data has been stale since run_20261215_1600.

## Evidence for each claim
- Commit b5c03f9 changed the fct_revenue worker from e2-standard-4 to e2-small, and the current config still has e2-small. [E07: "worker: e2-small"]
- fct_revenue attempts fail with exit code 137 at a 2Gi container memory limit, starting at 2026-12-15 20:09:41 and continuing through the latest run. [E04: "container memory limit 2Gi"]
- The last successful fct_revenue run was run_20261215_1600, and every run from run_20261215_2000 on failed, so mart_revenue got no rows. [E06: "run_20261215_2000 | fct_revenue | failed | 1 | 0"]
- Input volume did not grow. The smallest run, run_20261216_0400 with 61 rows, still failed all 3 attempts, which points to the worker size and not the data. [E11, E13: "run_20261216_0400 | 61 | 61"]
- fct_shipment_events, whose worker was not changed, has no failed runs after the config change. [E10: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | fct_shipment_events, whose worker was not changed, has no failed job runs after the jobs.yaml change at 2026-12-15 19:12 | == 0 | 0 | passed |
| P02 | S1 | fct_revenue fails all 3 attempts even for run_20261216_0400, whose input of 61 rows is about half the normal size, because the e2-small worker is too small whatever the volume | == 3 | 3 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Input rows stay at about 120 per run and rates stay at 15 rows per run (E11, E12). The 61-row run still failed all 3 attempts, so S2's prediction of 0 failures was wrong (E13).

## Missing evidence
- The memory size of e2-small compared with e2-standard-4. Nothing here ties the 2Gi limit to the worker type.
- Memory use of fct_revenue before the change, to confirm the job needs more than 2Gi.
- Whether fct_revenue has been backfilled for the missed runs.

## Assumptions, not proven
- The 2Gi container limit comes from the e2-small worker type set in jobs.yaml.
- Nothing else changed in the fct_revenue environment at the same time.

## Proposed change (NOT APPLIED)
**Restore fct_revenue worker to e2-standard-4 in config/jobs.yaml** (config_change)

Commit b5c03f9 changed only the fct_revenue worker from e2-standard-4 to e2-small. On the 2Gi e2-small the job is killed with exit 137 on every attempt, so fct_revenue writes nothing and mart_revenue is upstream_failed. fct_shipment_events, whose worker was not changed, is healthy, and input volume did not change. Restoring the previous value removes the cause and leaves the rest of the config untouched.

```diff
--- a/repo/config/jobs.yaml
+++ b/repo/config/jobs.yaml
@@ -26,7 +26,7 @@
 fct_revenue:
   service_account: sa-transform
   timeout_seconds: 900
-  worker: e2-small
+  worker: e2-standard-4
 export_tracking_portal:
   service_account: sa-export
   target: tracking-portal
```


Stored data: Rebuild in this order after the config fix is merged and deployed: (1) fct_revenue for every window from run_20261215_2000 through the latest run, oldest first; (2) mart_revenue for the same windows, oldest first, only after the matching fct_revenue window has succeeded; (3) refresh finance_report once mart_revenue is complete. Run one window at a time and check that each fct_revenue window has rows before starting the next. The last good window is run_20261215_1600 and does not need a rebuild.

### Risks
- e2-standard-4 costs more than e2-small, which was the aim of b5c03f9 Mitigation: Cost is limited to this one job. If savings are still wanted, resize later with a measured peak memory figure for fct_revenue, not a guess.
- Backfilling many windows at once could overload the worker or the warehouse and cause new failures or timeouts (timeout_seconds is 900) Mitigation: Rebuild windows sequentially, oldest first, and confirm each succeeds before starting the next.
- If a rebuilt window still fails with exit 137, memory need may have grown since the earlier successful runs Mitigation: Check the error text and peak memory of the first rebuilt window before continuing. If it fails, stop and escalate for a sizing review rather than shrinking the worker again.
- finance_report consumers have seen stale revenue since run_20261215_1600 Mitigation: Tell finance the data is being rebuilt and when it is complete so they do not use partial figures.

### Validation
- config/jobs.yaml shows worker: e2-standard-4 under fct_revenue, and the diff against the pre-b5c03f9 version is empty for that block
- The next fct_revenue run finishes on attempt 1 with no exit code 137 in logs
- SELECT count(*) FROM fct_revenue for run_20261215_2000 is greater than 0, and the same for every later run
- SELECT count(*) FROM mart_revenue for run_20261216_2000 is greater than 0, and the monitor 'mart_revenue has no rows' alert clears
- mart_revenue has rows for every run from run_20261215_2000 to the latest, with no gaps

### Rollback
- If the larger worker causes a problem, such as quota errors or an unexpected cost spike, revert this one line, but expect fct_revenue to fail again on e2-small
- If fct_revenue still fails on e2-standard-4, do not revert. Escalate to the job owner for a memory sizing review.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
