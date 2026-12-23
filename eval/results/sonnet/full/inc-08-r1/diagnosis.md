# inc-08: Real incident

- Signal: scan_events dropped to 149 in run_20261211_1200, same slot yesterday was 181. No task failed.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: medium (The hub operations dashboard silently undercounts scan events in every run since the commit. No task failed, and the raw data is intact, so a fix plus a rerun can recover the numbers.)
- Proposed, not applied: Restore NULL-safe TEST filter in stg_scans

Commit ef75270 changed the stg_scans filter from `(status IS NULL OR status <> 'TEST')` to `status <> 'TEST'`. In SQL, NULL <> 'TEST' evaluates to NULL, so scans with NULL status (old handhelds, which the file comment says do not send it) are now dropped. Raw_scans is unchanged, but stg_scans, fct_shipment_events and mart_hub_sla all undercount from the 0800 run on 2026-12-11. Restoring the NULL-safe filter and rerunning the affected runs should fix it.

## Root cause
Commit ef75270 'stg_scans: simplify test filter' replaced `(status IS NULL OR status <> 'TEST')` with `status <> 'TEST'`, so rows with NULL status are silently excluded.

Component: `stg_scans`, time: 2026-12-11 07:10:00 UTC

## Causal chain
1. 2026-12-11 07:10:00 `stg_scans` Commit ef75270 removed the `status IS NULL OR` clause from the stg_scans filter. [E11]
2. 2026-12-11 08:00:00 `stg_scans` From the first run after the commit, stg_scans holds far fewer rows than raw_scans (152 against 192 in run 0800), whereas earlier runs lost only a few rows. [E07]
3. 2026-12-11 08:00:00 `fct_shipment_events` fct_shipment_events reads stg_scans and inherits the reduced row count unchanged. [E10]
4. 2026-12-11 12:48:00 `mart_hub_sla` mart_hub_sla counts rows from fct_shipment_events, so scan_events dropped to 149 and the monitor alerted. [E01]

## Dependencies and impact
- First affected: `stg_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard
- Started 338 minutes before the alert
- Runs 0800 and 1200 on 2026-12-11 are undercounted: stg_scans holds 152 of 192 and 149 of 191 raw scans, and 75 NULL-status rows are excluded across the two runs. The hub operations dashboard (mart_hub_sla) shows lower scan_events, and shipments_tracked can be affected too. Each later run will lose rows until the filter is fixed.

## Evidence for each claim
- Raw data is not smaller. run_20261211_1200 has 191 raw scans but only 149 in stg_scans and fct_shipment_events, while the previous run 0000 kept almost all of its rows (196 raw, 191 staged). [E07: "run_20261211_1200 | 191 | 149 | 149"]
- The commit removed the NULL-safe branch of the TEST filter, and the file's own comment says NULL status is expected from old handheld scanners. [E09: "status can be null: old handheld scanners do not send it"]
- The two runs after the commit contain 75 raw rows with NULL status, which matches the size of the raw-to-stg gap. [E12: "actual value = 75 -> passed"]
- After the commit, stg_scans holds zero NULL-status rows in runs 0800 and 1200, so the new filter removes them all. The rival source-feed explanation failed this test. [E13: "actual value = 0"]
- NULL-status scans are a normal part of the raw feed (258 on 2026-12-10), so the data did not change at the source; only our filter did. [E14: "20261210 | 258 | 29 | 1056"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In the two runs after the commit (0800 and 1200 on 2026-12-11), raw_scans has many rows with NULL status, about the size of the raw-to-stg gap of 82 rows after normal TEST rows are excluded. Earlier runs would have far fewer. | between [55, 82] | 75 | passed |
| P02 | S1 | After commit ef75270, stg_scans has zero NULL-status rows in runs 0800 and 1200 on 2026-12-11, because the new filter excludes them. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Raw_scans volume is steady (191 and 192 in the latest runs, in line with earlier runs), and NULL-status rows exist in raw every day. The prediction that stg_scans would still contain NULL-status rows, which S2 required, failed (0 rows).
- S0: Data is actually wrong: stg_scans, fct_shipment_events and mart_hub_sla lose NULL-status scans that raw_scans holds, and every run since the commit is affected.

## Missing evidence
- Per-hub breakdown of lost rows in the mart
- Whether any other downstream consumer reads stg_scans
- Run history after 12:00 on 2026-12-11

## Assumptions, not proven
- The 0400 run on 2026-12-11 was unaffected because it ran before the commit at 07:10.
- The pipeline reruns SQL from the repo at each run, so the commit took effect from the 0800 run.

## Proposed change (NOT APPLIED)
**Restore NULL-safe TEST filter in stg_scans** (code_change)

Commit ef75270 replaced `(status IS NULL OR status <> 'TEST')` with `status <> 'TEST'`. In SQL, NULL <> 'TEST' evaluates to NULL, so rows with NULL status (old handhelds that do not send it, as the file comment says) are dropped. Restoring only that condition brings those rows back. The replay on the private copy for run_20261211_0800 gave a difference of 0 between stg_scans and raw_scans minus TEST rows.

```diff
--- a/repo/sql/stg_scans.sql
+++ b/repo/sql/stg_scans.sql
@@ -3,4 +3,4 @@
 SELECT scan_id, shipment_id, hub, status, scanned_at, feed, run_id
 FROM raw_scans
 WHERE run_id = '{{ run_id }}'
-  AND status <> 'TEST'
+  AND (status IS NULL OR status <> 'TEST')
```


Stored data: Rebuild in this order: 1) stg_scans for run_20261211_0800 and run_20261211_1200, and for every later run since the commit (check job_runs for runs after 2026-12-11 07:10:00). 2) fct_shipment_events for the same runs. 3) mart_hub_sla for the same runs. Run each layer fully for all affected runs before starting the next layer, and keep the runs in chronological order. Runs before 0800 on 2026-12-11 do not need a rebuild.

### Risks
- Rebuilding stg_scans, fct_shipment_events and mart_hub_sla changes numbers that the operations dashboard and the customer tracking portal already show, so scan_events and shipments_tracked will go up after the rebuild. Mitigation: Tell the hub operations owners before the rebuild. The new values should match raw_scans minus TEST rows.
- If a rebuild runs out of order, mart_hub_sla could be computed from stg_scans or fct_shipment_events that still hold the old undercounted rows. Mitigation: Rebuild layer by layer (stg_scans, then fct_shipment_events, then mart_hub_sla) and check the counts after each layer.
- NULL-status rows that were dropped by the bad filter may include some scans that are duplicates or test scans from old handhelds, which would now reach the facts again. Mitigation: This is the behavior before ef75270, so the earlier runs show the normal level. Compare the rebuilt counts with the runs before 0800 on 2026-12-11.

### Validation
- For each rebuilt run, run: SELECT (SELECT COUNT(*) FROM stg_scans WHERE run_id = '<run>') - (SELECT COUNT(*) FROM raw_scans WHERE run_id = '<run>' AND (status IS NULL OR status <> 'TEST')). Expect 0.
- For run_20261211_0800, SELECT COUNT(*) FROM stg_scans WHERE run_id = 'run_20261211_0800' should be higher than the current 152 by the number of NULL-status rows in that run, and for run_20261211_1200 it should be higher than the current 149.
- SELECT COUNT(*) FROM raw_scans WHERE status IS NULL AND run_id = '<run>' should match the number of rows gained in stg_scans for that run.
- After the mart_hub_sla rebuild, scan_events for run_20261211_1200 should be back at the level of the runs before 0800 and the scan_events monitor should no longer alert.

### Rollback
- Revert the one-line edit in sql/stg_scans.sql to `AND status <> 'TEST'` only if the rebuilt stg_scans counts do not match raw_scans minus TEST rows. This would bring the incident back, so it is unlikely to be the right choice.
- Keep a copy of the previous stg_scans, fct_shipment_events and mart_hub_sla tables for the affected runs before rebuilding, so the old values can be restored if the rebuild fails midway.

### Replayed on a private copy
- With the NULL-safe filter restored, stg_scans for run_20261211_0800 keeps every raw scan except TEST scans, so NULL-status rows return (40 more than the current 152 minus the few TEST rows). Expected == 0, got 0: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
