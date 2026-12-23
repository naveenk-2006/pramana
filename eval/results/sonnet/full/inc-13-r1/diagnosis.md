# inc-13: Real incident

- Signal: billed_shipments jumped to 555 in run_20261218_1200 from 129 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (Billed shipments and revenue in mart_revenue are inflated several-fold in the affected run, which can mislead revenue reporting. The cause is still in the repo, so every later run will be wrong too.)
- Proposed, not applied: Restore r.zone = p.hub join condition in fct_revenue.sql

Commit 882d283 ('fct_revenue: clean up join') removed the `r.zone = p.hub` condition from the join to raw_rates in fct_revenue.sql. Every shipment now matches several rate rows, so fct_revenue returned 555 rows for 111 distinct shipments, and mart_revenue inflated by the same amount. The input stg_shipments has no duplicates, and restoring the old join condition returns 111 rows. Restore the join condition and rebuild the affected runs.

## Root cause
Commit 882d283 by Fatima Sheikh removed the `AND r.zone = p.hub` condition from the raw_rates join in sql/fct_revenue.sql. The join then matched each shipment to every rate row of the same service and run.

Component: `fct_revenue`, time: 2026-12-18 10:55:00 UTC

## Causal chain
1. 2026-12-18 10:55:00 `fct_revenue` Commit 882d283 'clean up join' dropped the zone condition from the raw_rates join in sql/fct_revenue.sql. [E05]
2. 2026-12-18 12:00:00 `fct_revenue` run_20261218_1200 produced 555 rows for only 111 distinct shipments, so the join multiplied rows. [E04]
3. 2026-12-18 12:00:00 `mart_revenue` mart_revenue for the same run carried the inflated count and revenue of 407044.08. [E06]
4. 2026-12-18 12:48:00 `mart_revenue` The data-monitor raised the alert on billed_shipments of 555 against 129 the day before. [E01]

## Dependencies and impact
- First affected: `fct_revenue`
- Upstream: ingest_rates, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: finance_report, mart_revenue
- Started 113 minutes before the alert
- mart_revenue for run_20261218_1200 reports 555 billed shipments and 407044.08 INR instead of about 111 shipments and normal revenue. The error is in every hub, and any run executed with the new SQL is affected too.

## Evidence for each claim
- run_20261218_1200 in fct_revenue has 555 rows but only 111 distinct shipments, while the earlier 1200 runs have as many rows as distinct shipments. [E04: "run_20261218_1200 | 555 | 111"]
- Commit 882d283 deleted the `r.zone = p.hub` join condition from fct_revenue.sql about an hour before the run. [E07: "r.zone = p.hub"]
- stg_shipments for run_20261218_1200 has no duplicate shipment_ids, so the source data is not the cause. [E09: "actual value = 0"]
- Running the join with the old zone condition on the same input gives exactly 111 rows, one per shipment. [E10: "actual value = 111"]
- mart_revenue revenue for run_20261218_1200 is 407044.08, against 98929.43 for run_20261211_1200, the same slot a week earlier. [E06: "407044.0809999999"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | stg_shipments for run_20261218_1200 has no duplicate shipment_ids, so the fan-out happens in the join and not in the source data. | == 0 | 0 | passed |
| P02 | S1 | Running the join with the old condition r.zone = p.hub for run_20261218_1200 returns 111 rows, one per shipment. | == 111 | 111 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: stg_shipments for the run has no duplicate shipment_ids (P01 returned 0), and the old join condition gives 111 rows from the same input (P02), so the source did not duplicate rows.

## Missing evidence
- Whether the runs after 12:00 on 2026-12-18 were also affected and need a rebuild.
- Lineage or SQL for mart_revenue to confirm that it reads fct_revenue directly.

## Assumptions, not proven
- mart_revenue is built directly from fct_revenue, which fits the matching row counts in E04 and E06.
- The jump is fully explained by the join fan-out, with no second cause.

## Proposed change (NOT APPLIED)
**Restore r.zone = p.hub join condition in fct_revenue.sql** (code_change)

Commit 882d283 removed the zone condition from the raw_rates join, so each shipment matched every rate row of the same service and run (555 rows for 111 shipments). Restoring the single removed line brings the join back to one rate row per shipment; the replay on the private copy returned 111 rows for run_20261218_1200.

```diff
--- a/repo/sql/fct_revenue.sql
+++ b/repo/sql/fct_revenue.sql
@@ -3,5 +3,6 @@
 FROM stg_shipments p
 JOIN raw_rates r
   ON r.service = p.service
+ AND r.zone = p.hub
  AND r.run_id = p.run_id
 WHERE p.run_id = '{{ run_id }}'
```


Stored data: Rebuild in this order: (1) fct_revenue for run_20261218_1200, and for every run executed after commit 882d283 (2026-12-18 10:55:00) with the new SQL; (2) mart_revenue for the same runs, after fct_revenue is rebuilt; (3) refresh finance_report from the rebuilt mart_revenue windows. Runs before 10:55 on 2026-12-18 used the old join and do not need a rebuild.

### Risks
- Shipments whose hub has no matching zone row in raw_rates will be dropped by the inner JOIN, so the row count could fall below the shipment count. Mitigation: After the rebuild, compare COUNT(*) of fct_revenue with COUNT(DISTINCT shipment_id) of stg_shipments for each run; the replay gave 111 for run_20261218_1200, so a gap would show up there.
- Reports or exports of finance_report that already used the inflated figures (555 shipments, 407044.08 INR) may have been shared. Mitigation: Tell the finance_report owners which runs were affected and that corrected figures will replace them after the rebuild.

### Validation
- SELECT COUNT(*) FROM fct_revenue WHERE run_id = 'run_20261218_1200' -> expect 111
- SELECT COUNT(*) - COUNT(DISTINCT shipment_id) FROM fct_revenue WHERE run_id = 'run_20261218_1200' -> expect 0
- SELECT billed_shipments FROM mart_revenue WHERE run_id = 'run_20261218_1200' -> expect 111 (not 555), and revenue back in line with the normal level (about 129 shipments the day before), no longer 407044.08
- The data-monitor alert on billed_shipments clears on the next run

### Rollback
- If the rebuilt row counts are lower than the distinct shipment counts in stg_shipments, or the next run fails, revert this edit and rebuild again. Then check raw_rates for missing zone rows before trying again.

### Replayed on a private copy
- With the r.zone = p.hub condition restored, fct_revenue for run_20261218_1200 returns one row per shipment, 111 rows. Expected == 111, got 111: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
