# inc-01: Real incident

- Signal: billed_shipments is 220 in run_20261218_2000, same slot yesterday was 127.
- Confidence: **HIGH**
- Domain: application code
- Severity: high (Every shipment in run_20261218_2000 is counted twice, so billed_shipments in mart_revenue is overstated and the duplicates reached the tracking portal export. The load is also no longer safe to retry, so the next connection reset will duplicate data again.)
- Proposed, not applied: Restore delete-before-append in load_shipments.py so ingest_shipments retries are idempotent

Commit 89ffe5e removed the DELETE that made the shipments load safe to retry. At 20:00:29 the ack failed with a connection reset and load() was retried inside ingest_shipments, which appended the whole batch a second time. Every shipment in run_20261218_2000 now exists twice, and the duplicates flowed through stg_shipments and fct_revenue into mart_revenue.

## Root cause
Commit 89ffe5e 'load_shipments: drop slow delete' removed the DELETE FROM raw_shipments WHERE run_id = ? that preceded the append in load_shipments.py, the script that loads shipments-db into raw_shipments for the ingest_shipments task. The ack-failure retry at 20:00:29 therefore re-appended the full batch.

Component: `ingest_shipments`, time: 2026-12-18 07:20:00 UTC

## Causal chain
1. 2026-12-18 07:20:00 `ingest_shipments` Commit 89ffe5e removed the delete-before-insert from load_shipments.py that made retries safe [E05]
2. 2026-12-18 20:00:29 `ingest_shipments` ack failed with a connection reset, so load() was retried and appended the batch again [E09]
3. 2026-12-18 20:01:07 `raw_shipments` ingest_shipments finished and wrote the batch twice into raw_shipments [E09]
4. 2026-12-18 20:10:25 `mart_revenue` mart_revenue was built from the duplicated rows [E08]
5. 2026-12-18 20:48:00 `mart_revenue` Monitor flagged billed_shipments of 220 against 127 the day before [E01]

## Dependencies and impact
- First affected: `raw_shipments`
- Upstream: fct_revenue, ingest_rates, partner-api, raw_rates, shipments-db, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments_index, stg_shipments
- Started 808 minutes before the alert
- run_20261218_2000 has 110 shipments counted twice (220 rows). The duplicates reached stg_shipments, fct_revenue (220 rows), mart_revenue and export_tracking_portal, so billed_shipments and revenue for that run are about double.

## Evidence for each claim
- run_20261218_2000 in raw_shipments has 220 rows but only 110 distinct shipment_ids, while earlier 20:00 runs have n equal to the distinct count. [E04: "run_20261218_2000 | 220 | 110"]
- All 110 duplicated ids are identical copies, which fits a re-append of the same batch. [E11: "110 | 110"]
- The ingest_shipments log shows an ack failure and a retry of load() within one task attempt, which job_runs records as attempt 1. [E09, E08: "retrying load() 2/3"]
- The same ack failure and retry occurred on 2026-12-17 12:00 while the DELETE was still in place, and that run had no duplicates (120 rows, 120 distinct). So the retry only duplicates data once the DELETE is gone. [E15, E10: "run_20261217_1200 | 120 | 120"]
- The diff of commit 89ffe5e removes only the DELETE line and leaves the append in load_shipments.py. [E07: "warehouse.append("raw_shipments", rows, run_id=run_id)"]
- load_shipments.py is the loader from shipments-db into raw_shipments, and lineage places ingest_shipments between those same two nodes, so the edited script is what the ingest_shipments task runs. [E16, E18: "["ingest_shipments", "raw_shipments"]"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No run before the 2026-12-18 07:20 commit has duplicated shipment_ids in raw_shipments, because the DELETE made retries safe. | == 0 | 0 | passed |
| P02 | S1 | In run_20261218_2000 every shipment_id is written exactly twice, which matches one full re-append of the batch by the retried load(). | == 0 | 0 | passed |
| P03 | S1 | The 2026-12-17 12:00 run had the same ack failure and load() retry but ran before the DELETE was removed, so it has no duplicated shipment_ids. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: If the source sent duplicates on a connection reset, run_20261217_1200 (same ack failure and retry) should have duplicates. It had none, so P03 failed for S2.
- S0: The duplicated rows are real wrong data in raw_shipments and reach mart_revenue, so this is not normal behaviour.

## Missing evidence
- No file in jobs.yaml or elsewhere in the repo names load_shipments.py as the script of ingest_shipments. The link rests on the file docstring and lineage.
- Revenue totals per hub for the affected run, to quantify the overstatement in INR
- Whether tracking portal consumers used the doubled export

## Assumptions, not proven
- The second append happened inside the retried load() call, based on the log line and the identical duplicate pairs
- ingest_shipments executes ingestion/load_shipments.py
- No other run after 07:20 on 2026-12-18 hit a retry, so only run_20261218_2000 is affected

## Proposed change (NOT APPLIED)
**Restore delete-before-append in load_shipments.py so ingest_shipments retries are idempotent** (code_change)

Commit 89ffe5e removed the DELETE that cleared the run's rows before the append. When the ack failed and with_retry re-ran load(), the batch was appended again, so run_20261218_2000 holds 220 rows for 110 shipments. Putting the two removed lines back makes each attempt start from a clean run_id, so a retry replaces the rows instead of doubling them. The replay on the private copy showed that one row per shipment gives 110 rows for the run. Nothing else in the commit is touched.

```diff
--- a/repo/ingestion/load_shipments.py
+++ b/repo/ingestion/load_shipments.py
@@ -9,5 +9,7 @@
 def load(run_id, window):
     rows = connect("shipments-db").fetch(window)
     rows = [{c: r.get(c) for c in COLUMNS} for r in rows]
+    # safe to retry: clear whatever this run already wrote
+    warehouse.execute("DELETE FROM raw_shipments WHERE run_id = ?", run_id)
     warehouse.append("raw_shipments", rows, run_id=run_id)
     connect("shipments-db").ack(window)
```


Stored data: Only run_20261218_2000 is affected. Rebuild in this order, after the code fix is merged: (1) raw_shipments: remove the 110 duplicate rows for run_id run_20261218_2000, or delete all its rows and reload the run from shipments-db. Check first that the ack of that window did not hide any new bookings. (2) stg_shipments for that run. (3) fct_revenue for that run. (4) mart_revenue for the 2026-12-18 20:00 window. (5) Other downstream tables fed from the rebuilt tables: fct_shipment_events, mart_hub_sla and raw_shipments_index. (6) Re-run export_tracking_portal, then confirm finance_report, operations_dashboard and customer_tracking_portal show the corrected numbers. Runs after run_20261218_2000 that reached the changed line have to be checked for the same duplication, because the commit has been live since 07:20 on 12-18.

### Risks
- The DELETE was removed because it was slow. On a large raw_shipments it could lengthen the ingest_shipments task and its retry window. Mitigation: Check that raw_shipments is partitioned or clustered by run_id so the delete only touches one run. Watch the ingest_shipments duration for the next runs. If it is too slow, speed the delete up instead of removing it again.
- The delete and the append are not atomic. A failure between them leaves the run empty until the retry succeeds. Mitigation: This is the behaviour before 89ffe5e. with_retry(attempts=3) re-runs both steps, and the freshness monitor would flag a run that stays empty.
- Other runs since 07:20 on 12-18 may also be duplicated if they had retries. Mitigation: Run SELECT run_id, COUNT(*) - COUNT(DISTINCT shipment_id) FROM raw_shipments GROUP BY run_id HAVING COUNT(*) > COUNT(DISTINCT shipment_id) and rebuild any run it returns.

### Validation
- SELECT COUNT(*) FROM raw_shipments WHERE run_id = 'run_20261218_2000' returns 110
- SELECT COUNT(*) - COUNT(DISTINCT shipment_id) FROM raw_shipments WHERE run_id = 'run_20261218_2000' returns 0
- fct_revenue has 110 rows for run_20261218_2000 (it had 220)
- mart_revenue billed_shipments for the 2026-12-18 20:00 window is 110 (it was 220), in line with the roughly 127 of the day before
- In the next run where the ack fails and load() is retried, the row count of that run_id stays equal to the number of shipments fetched

### Rollback
- If ingest_shipments starts timing out because of the delete, revert this change. Do it only together with another idempotency guard, for example a dedupe step on run_id and shipment_id, because reverting alone brings the duplicate-on-retry defect back.

### Replayed on a private copy
- After removing the duplicate rows of run_20261218_2000 from raw_shipments, the run has 110 rows, one per shipment. Expected == 110, got 110: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
