# inc-03: Real incident

- Signal: scan_events for run_20261217_1600 is 162, cleaned scans for the same run is 202. All tasks report success.
- Confidence: **HIGH**
- Domain: schema or data contract
- Severity: high (The MAA hub has disappeared from mart_hub_sla and the tracking exports since run_20261217_1200. Every task reports success, so nothing alerts on it. Scan data for one of five hubs is silently incomplete.)
- Proposed, not applied: Accept 10-character zero-padded shipment_ids in stg_scans by reducing them to 7 characters

From run_20261217_1200 the MAA scan feed sends 10-character zero-padded shipment_ids instead of the usual 7-character ids. They pass unchanged through ingest and stg_scans. The inner join to raw_shipments_index in fct_shipment_events then drops every MAA scan, so mart_hub_sla has no MAA row. Nothing on our side changed. The MAA hub feed changed its id format.

## Root cause
The MAA hub scan feed started sending 10-character zero-padded shipment_ids instead of 7-character ids from run_20261217_1200. These never match the shipment ids in raw_shipments.

Component: `ingest_scans_maa`, time: 2026-12-17 12:01:20 UTC

## Causal chain
1. 2026-12-17 12:01:20 `ingest_scans_maa` First run with the new 10-character MAA ids; the task still reports success and writes 41 rows [E29]
2. 2026-12-17 12:05:20 `stg_scans` stg_scans keeps the MAA rows because it only filters on status and run_id, so the bad ids pass through [E29]
3. 2026-12-17 12:06:33 `fct_shipment_events` The inner join to raw_shipments_index finds no match for any MAA scan, so all MAA rows are dropped (152 rows written) [E29, E07]
4. 2026-12-17 12:10:09 `mart_hub_sla` mart_hub_sla is built without an MAA row for run_20261217_1200, and again for run_20261217_1600 [E29, E30]
5. 2026-12-17 16:48:00 `mart_hub_sla` The data monitor flags scan_events 162 against 202 cleaned scans [E01]

## Dependencies and impact
- First affected: `ingest_scans_maa`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, raw_scans, stg_scans
- Started 286 minutes before the alert
- MAA scans (41 per run) are missing from fct_shipment_events and mart_hub_sla for run_20261217_1200 (152 rows against 192 in stg_scans) and run_20261217_1600 (162 against 202). The MAA hub is also missing from the operations dashboard and the downstream tracking portals. The issue is ongoing, and every task still reports success.

## Evidence for each claim
- MAA shipment_ids are 10 characters long in run_20261217_1600, while every other hub stays at 7 characters. [E22: "MAA | run_20261217_1600 | 10 | 10 | 41"]
- The MAA ids are zero-padded versions of the normal numeric ids, e.g. 0007429524, where earlier runs had 7429228. [E21: "0007429524"]
- All 40 MAA scans in stg_scans match no shipment in raw_shipments or stg_shipments, even though raw_shipments still has MAA bookings. [E12, E15: "MAA | 40 | 40 | 40"]
- With leading zeros stripped in a private copy, all 41 MAA scans of run_20261217_1600 match a shipment. This confirms the id format as the cause, and the rival S1 (missing MAA shipments) failed. [E24: "actual value = 41 -> passed"]
- fct_shipment_events has had zero MAA rows since run_20261217_1200, while run_20261217_0800 still had 39. [E09: "run_20261217_1200 | 0 | 152"]
- fct_shipment_events joins stg_scans to raw_shipments_index on shipment_id with an inner join, so scans with ids that do not match are silently dropped and no task fails. [E07, E10: "JOIN raw_shipments_index p ON s.shipment_id = p.shipment_id"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | If leading zeros are stripped from the MAA shipment_ids in run_20261217_1600, almost all 41 MAA scans match a shipment in raw_shipments. | between [36, 41] | 41 | passed |
| P02 | S2 | No scan from any hub other than MAA has a shipment_id length other than 7 in any run, so the format change is confined to the MAA feed. | == 0 | 0 | passed |
| P03 | S2 | The 10-character MAA ids begin exactly at run_20261217_1200, so no MAA scan in an earlier run has a 10-character shipment_id. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: raw_shipments still contains MAA bookings (29 in run_20261217_1600), so ingest_shipments is not dropping them. The mismatch is on the scan id side, and S1's prediction failed (E24, E15).
- S0: Data is missing, not normal behaviour. The MAA hub has zero rows in fct_shipment_events and mart_hub_sla for two runs, against 39 to 44 per run before (E09, E30).

## Missing evidence
- Why the MAA hub feed changed its id format (no source-side change log or contact notes available)
- The raw landing file in gs://parcel-landing/scans/maa to confirm the ids are padded at the source
- Whether fct_revenue or mart_revenue are affected (only raw and stg joins were checked)

## Assumptions, not proven
- The 10-character ids are leading-zero-padded versions of the same ids, based on the 41 of 41 match after ltrim
- The cause lies in the MAA feed because no code or config change touches the ingest or the join path

## Proposed change (NOT APPLIED)
**Accept 10-character zero-padded shipment_ids in stg_scans by reducing them to 7 characters** (code_change)

The MAA feed has sent 10-character zero-padded ids since run_20261217_1200, for example 0007428920 instead of 7428920. The inner join in fct_shipment_events drops them because raw_shipments uses 7-character ids. Reducing 10-character ids to their last 7 characters in stg_scans makes all 41 MAA ids per run match again. The replay on the private copy gave 192 joined rows for run_20261217_1200, against 152 today. Only the one SELECT line changes. The join, the filters and the other feeds stay as they are, and raw_scans keeps the data as received.

```diff
--- a/repo/sql/stg_scans.sql
+++ b/repo/sql/stg_scans.sql
@@ -1,6 +1,6 @@
 -- clean scan events for one run, test scans removed
 -- status can be null: old handheld scanners do not send it
-SELECT scan_id, shipment_id, hub, status, scanned_at, feed, run_id
+SELECT scan_id, CASE WHEN length(shipment_id) = 10 THEN substr(shipment_id, -7) ELSE shipment_id END AS shipment_id, hub, status, scanned_at, feed, run_id
 FROM raw_scans
 WHERE run_id = '{{ run_id }}'
   AND (status IS NULL OR status <> 'TEST')
```


Stored data: Rebuild every run from run_20261217_1200 onward, including run_20261217_1600 and any later run, in time order. For each run, rebuild in this order: stg_scans, then fct_shipment_events, then mart_hub_sla. Do this only after the engineer has approved and deployed the SQL change. raw_scans does not need a reload, because the ids there are as received. Also ask the MAA hub feed owner whether the new format is intended and permanent. If they restore the 7-character format, the CASE simply stops applying.

### Risks
- The rule takes the last 7 characters of any 10-character id. If another feed or a future MAA id has 10 characters that are not zero-padded 7-digit ids, it would be cut to a wrong id and could match a different shipment. Mitigation: All 10-character ids today are 000 followed by a 7-digit id, and all 41 per run matched raw_shipments in the check. Run the match-rate check below after the rebuild to confirm.
- Rebuilding mart_hub_sla and fct_shipment_events changes numbers already shown on the operations dashboard and the tracking portals. Mitigation: Tell the dashboard and portal owners before the rebuild. Rebuild runs in order so each window is complete once it is written.
- ingest_scans_maa still reports success when the id format changes, so a future format change would go unnoticed again. Mitigation: This is out of scope for the minimal fix. Consider a separate follow-up for a join match-rate check per feed.

### Validation
- After the rebuild, SELECT count(*) FROM fct_shipment_events WHERE run_id = 'run_20261217_1200' should return 192, and 202 for run_20261217_1600.
- SELECT count(*) FROM fct_shipment_events WHERE run_id = 'run_20261217_1200' AND hub = 'MAA' should return 41, and 41 for run_20261217_1600.
- mart_hub_sla for run_20261217_1200 and run_20261217_1600 should have an MAA row, giving 5 hub rows instead of 4.
- The row count of fct_shipment_events should equal the row count of stg_scans for each rebuilt run.

### Rollback
- Restore the original SELECT line in repo/sql/stg_scans.sql and rebuild the affected runs in the same order (stg_scans, fct_shipment_events, mart_hub_sla).
- Roll back if the post-rebuild counts do not match the values above, or if non-MAA hubs lose or gain rows compared with their current counts.

### Replayed on a private copy
- After normalizing 10-character zero-padded shipment_ids to 7 characters in stg_scans, the join in fct_shipment_events keeps every scan of run_20261217_1200, including MAA, so it returns 192 rows instead of 152. Expected == 192, got 192: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
