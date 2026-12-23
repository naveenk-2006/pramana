# inc-13: Real incident

- Signal: billed_shipments jumped to 555 in run_20261218_1200 from 129 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (Revenue and billed shipment counts in mart_revenue are inflated several times over for the run_20261218_1200 slot. Anyone using the mart for billing or finance reporting would see wrong figures.)
- Proposed, not applied: Restore `r.zone = p.hub` join condition in fct_revenue

Commit 882d283 ('fct_revenue: clean up join'), made at 10:55 on 2026-12-18, removed the `r.zone = p.hub` condition from the fct_revenue join to raw_rates. Each shipment now matches every zone rate row for its service, so fct_revenue holds 555 rows for 111 distinct shipments and mart_revenue is inflated. The raw_rates feed is normal, and re-adding the zone condition brings the count back to 111.

## Root cause
Commit 882d283 removed the join condition `AND r.zone = p.hub` from sql/fct_revenue.sql, so shipments join to every zone rate row for the service (5 zones per service) and are multiplied.

Component: `fct_revenue`, time: 2026-12-18 10:55:00 UTC

## Causal chain
1. 2026-12-18 10:55:00 `fct_revenue` Commit 882d283 'fct_revenue: clean up join' removed the zone condition from the join to raw_rates. [E05]
2. 2026-12-18 12:00:00 `fct_revenue` In run_20261218_1200 the join multiplied rows: 555 rows for only 111 distinct shipment_ids. [E04]
3. 2026-12-18 12:48:00 `mart_revenue` The data monitor flagged billed_shipments at 555 against 129 in the same slot yesterday. [E01]

## Dependencies and impact
- First affected: `fct_revenue`
- Upstream: ingest_rates, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: finance_report, mart_revenue
- Started 113 minutes before the alert
- fct_revenue for run_20261218_1200 has 555 rows instead of about 111 shipments. mart_revenue billed_shipments is 555 against 129 the previous day, and per-hub median revenue_inr is inflated (BOM 90439.36 vs 15418.86 a week earlier). Later runs that use the same SQL are likely to be affected too.

## Evidence for each claim
- fct_revenue in run_20261218_1200 has 555 rows but only 111 distinct shipment_ids, which means rows are multiplied. Earlier runs have n equal to d, for example 129 and 129 in run_20261217_1200. [E04: "run_20261218_1200 | 555 | 111"]
- Commit 882d283 deleted the `r.zone = p.hub` condition from the join in sql/fct_revenue.sql, leaving only service and run_id. [E07: "r.zone = p.hub"]
- raw_rates has 5 zones per service in every run, including run_20261218_1200, so a join without the zone condition multiplies each shipment by 5. [E08: "run_20261218_1200 | EXPRESS | 5 | 5"]
- A what-if with the old join (zone condition restored) gives 111 rows for run_20261218_1200 instead of 555. This matches the distinct shipment count. [E09: "actual value = 111"]
- raw_rates has no duplicated (service, zone) rows in run_20261218_1200, which rules out a source-data duplication. [E10: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Using the old join logic that includes r.zone = p.hub, run_20261218_1200 yields roughly one row per shipment (at most 111 rows) instead of 555. | between [100, 111] | 111 | passed |
| P02 | S1 | raw_rates has no duplicated (service, zone) rows in run_20261218_1200, so the source data is clean and the extra rows come from the join. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: raw_rates has exactly 5 rows per service and 5 zones in the affected run, the same as the normal runs. It has no duplicated (service, zone) pairs (E10), and the old join logic returns 111 rows from the same data (E09).

## Missing evidence
- job_runs start time for run_20261218_1200 to confirm it ran with the new SQL
- Whether any other runs after 10:55 on 2026-12-18 were also affected
- Whether fct_revenue feeds downstream reports that already consumed the inflated data

## Assumptions, not proven
- The deployed SQL matches repo/sql/fct_revenue.sql at commit 882d283.
- The run at 12:00 used the new version of the SQL.

## Proposed change (NOT APPLIED)
**Restore `r.zone = p.hub` join condition in fct_revenue** (code_change)

Commit 882d283 removed `AND r.zone = p.hub`, so each shipment joins to all 5 zone rates for its service and rows are multiplied (555 rows for 111 shipments). Restoring this one line returns the join to one rate row per shipment. A replay on the private copy gave 111 rows for run_20261218_1200.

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


Stored data: Rebuild fct_revenue for run_20261218_1200 and for every later run executed with the 882d283 SQL (all runs from 2026-12-18 10:55 onward), oldest first. After each fct_revenue window is rebuilt, rebuild the matching mart_revenue window, then refresh finance_report. Order: fct_revenue -> mart_revenue -> finance_report. Runs before 10:55 on 2026-12-18 are not affected.

### Risks
- Some shipments may have no raw_rates row where zone equals hub, so the restored condition would drop them from fct_revenue (inner join). Mitigation: After the rebuild, compare COUNT(DISTINCT shipment_id) in fct_revenue with stg_shipments for the same run_id. The two must match (111 for run_20261218_1200).
- finance_report may already have been read or exported with the inflated figures. Mitigation: Tell the finance_report owners which runs were wrong, and refresh the report only after mart_revenue has been rebuilt.
- Rebuilding mart_revenue for the affected runs overwrites the values that are stored now. Mitigation: Before the rebuild, save the current mart_revenue and fct_revenue rows for the affected runs so they can be compared afterwards.

### Validation
- SELECT COUNT(*) FROM fct_revenue WHERE run_id = 'run_20261218_1200' -> expect 111
- SELECT COUNT(*) - COUNT(DISTINCT shipment_id) FROM fct_revenue WHERE run_id = 'run_20261218_1200' -> expect 0
- mart_revenue billed_shipments for the 12:00 slot of 2026-12-18 -> expect 111, in line with the roughly 129 seen in the same slot the day before and not 555
- Per-hub median revenue_inr for BOM -> expect a value close to the 15418.86 seen a week earlier, not 90439.36

### Rollback
- Revert the edit to sql/fct_revenue.sql if the rebuilt fct_revenue loses shipments (distinct shipment_id count lower than in stg_shipments) or if the job fails. Then investigate the raw_rates zone coverage before trying again.

### Replayed on a private copy
- Restoring `AND r.zone = p.hub` in the fct_revenue join brings run_20261218_1200 back to one row per shipment (111 rows). Expected == 111, got 111: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
