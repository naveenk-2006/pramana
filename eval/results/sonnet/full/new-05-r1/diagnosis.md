# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: medium (The hub operations dashboard silently omits low-volume hubs, so managers get an incomplete SLA view. No data is lost upstream and the filter can be reverted, but nothing alerts on it.)
- Proposed, not applied: Remove HAVING count(*) >= 40 from mart_hub_sla so small hubs such as BOM reappear

Commit eff5d44 ('hide tiny groups') added HAVING count(*) >= 40 to mart_hub_sla.sql. Any hub with fewer than 40 scan events in a run is now dropped from the mart. BOM had 37 scans in run_20261215_1200, and the data upstream is intact, so the hub disappears without any task failing.

## Root cause
Commit eff5d44 by Fatima Sheikh ('mart_hub_sla: hide tiny groups') added HAVING count(*) >= 40 to sql/mart_hub_sla.sql, which removes every hub with fewer than 40 scan events per run.

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit eff5d44 adds a HAVING count(*) >= 40 filter to the mart query [E09]
2. 2026-12-15 12:48:00 `mart_hub_sla` Hub managers report hubs vanishing from the dashboard while no task fails [E01]

## Dependencies and impact
- First affected: `mart_hub_sla`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, operations_dashboard
- Started 1285 minutes before the alert
- mart_hub_sla drops every hub below 40 scan events per run. In run_20261215_1200 only 4 hubs are listed and BOM, with 37 scans, is absent. Earlier runs had 5 hubs, and 303 earlier mart rows had fewer than 40 events.

## Evidence for each claim
- The mart query keeps only hubs with at least 40 scan events per run, because of the HAVING clause added by commit eff5d44. [E09: "HAVING count(*) >= 40"]
- The commit is titled 'hide tiny groups' and was made on 2026-12-14, the day hubs began disappearing. [E07: "mart_hub_sla: hide tiny groups"]
- BOM data is intact upstream: fct_shipment_events and stg_scans both hold 37 BOM rows for run_20261215_1200, yet the mart has no BOM row for that run. [E08, E04: "run_20261215_1200 | 37 | 37"]
- From run_20261214_1600 onward, no mart row has scan_events below 40. [E10: "actual value = 0"]
- Before the change, 303 mart rows had scan_events below 40, so small hubs were shown then. [E11: "actual value = 303"]
- The latest run, run_20261215_1200, lists only 4 hubs and none of them is BOM. [E04: "run_20261215_1200 | 4 | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In mart_hub_sla, runs from run_20261214_1600 onward contain no hub rows with scan_events below 40. | == 0 | 0 | passed |
| P02 | S1 | Before the commit, runs up to run_20261214_1200 did contain hub rows with scan_events below 40, so small hubs were shown then. | > 0 | 303 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: BOM counts in fct_shipment_events match stg_scans in every run (E08), so no BOM rows are lost upstream. The mart contained small-hub rows before the commit (P02).
- S0: Hubs are really missing from the dashboard table. They are filtered out by the new HAVING clause, not by normal behaviour.

## Missing evidence
- Ticket or review discussion showing why the threshold of 40 was chosen
- Full list of hubs dropped per run since 2026-12-14 15:23

## Assumptions, not proven
- The mart is rebuilt per run using the committed SQL, so deployment of eff5d44 coincides with its commit time.
- Hubs are supposed to appear in the dashboard regardless of volume.

## Proposed change (NOT APPLIED)
**Remove HAVING count(*) >= 40 from mart_hub_sla so small hubs such as BOM reappear** (code_change)

Commit eff5d44 added HAVING count(*) >= 40, which silently drops every hub with fewer than 40 scan events in a run. BOM had 37 scans in run_20261215_1200 and vanished from the dashboard while no task failed. The upstream fct_shipment_events data is intact. Replaying the query without the filter on the private copy gave 5 hubs for run_20261215_1200 (prediction P03 passed), which matches the earlier runs. Removing only this line restores the previous logic and leaves the harmless comment lines in place.

```diff
--- a/repo/sql/mart_hub_sla.sql
+++ b/repo/sql/mart_hub_sla.sql
@@ -4,7 +4,7 @@
 FROM fct_shipment_events e
 WHERE e.run_id = '{{ run_id }}'
 GROUP BY e.run_id, e.hub
-HAVING count(*) >= 40
+
 -- reviewed 15
 -- reviewed 21
 -- reviewed 3
```


Stored data: Rebuild mart_hub_sla for every run produced since commit eff5d44 was deployed (2026-12-14 15:23:00), from the oldest run to the latest, including run_20261215_1200. Do this after the SQL fix is merged and deployed. fct_shipment_events and the layers above it are intact and need no rebuild. After mart_hub_sla is rebuilt, refresh the consumers that read it: operations_dashboard, customer_tracking_portal and export_tracking_portal.

### Risks
- Fatima Sheikh may have added the filter on purpose, for example to hide noisy hubs on the dashboard. Reverting it would show those hubs again. Mitigation: Ask the author before merging. If small groups must be hidden, the dashboard layer should do it, not the mart, because a mart-level filter makes hubs disappear without any signal.
- Rebuilding several runs changes values the dashboard and portals already show, and the rebuild uses compute. Mitigation: Rebuild one run at a time in chronological order. Check run_20261215_1200 first, then continue with the rest.
- The edit leaves an empty line between GROUP BY and the comments. This is harmless in SQL, but a strict linter could flag it. Mitigation: Remove the empty line in the same commit if the linter complains.

### Validation
- After the rebuild: SELECT count(*) FROM mart_hub_sla WHERE run_id = 'run_20261215_1200' returns 5.
- After the rebuild: SELECT scan_events FROM mart_hub_sla WHERE run_id = 'run_20261215_1200' AND hub = 'BOM' returns 37.
- For every rebuilt run, the number of hubs in mart_hub_sla equals the number of distinct hubs in fct_shipment_events for the same run_id.
- BOM appears again on operations_dashboard for the latest run.

### Rollback
- Revert the commit with this fix to bring back HAVING count(*) >= 40, and rebuild the affected runs again. Do this only if the owner confirms that hiding small hubs was required and the dashboard cannot filter them itself.

### Replayed on a private copy
- Without the HAVING count(*) >= 40 filter, mart_hub_sla for run_20261215_1200 lists 5 hubs again, including BOM. Expected == 5, got 5: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
