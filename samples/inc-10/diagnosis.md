# inc-10: Real incident

- Signal: mart_revenue is empty for run_20261211_1600 and run_20261211_2000 but every task is green.
- Confidence: **HIGH**
- Domain: schema or data contract
- Severity: high (mart_revenue has no rows for two consecutive runs (run_20261211_1600 and run_20261211_2000) and every task reports success, so nothing alerts on it. The gap grows with each 4-hour run until the source mapping is fixed.)
- Proposed, not applied: Accept 'origin_hub' as the hub value in ingest_shipments (fall back when 'hub' is absent)

From run_20261211_1600 the shipments source sends the hub value as 'origin_hub', and ingest_shipments ignores it because its fixed COLUMNS list only has 'hub'. Every raw_shipments row therefore has a null hub, fct_revenue writes 0 rows, and mart_revenue is empty. Every task still reports success, so no job alert fired. Commit cc661be only added a comment and is not the cause.

## Root cause
The source began sending the hub field as 'origin_hub' from run_20261211_1600. load_shipments.py keeps only its fixed COLUMNS list (which contains 'hub'), so the new column was ignored and hub was loaded as null.

Component: `raw_shipments`, time: 2026-12-11 16:00:26 UTC

## Causal chain
1. 2026-12-11 16:00:26 `ingest_shipments` Warning that the source sent unmapped column 'origin_hub', which was ignored, so hub was loaded as null [E06]
2. 2026-12-11 16:05:51 `stg_shipments` stg_shipments passes all 132 rows through unchanged, with null hub [E13]
3. 2026-12-11 16:09:17 `fct_revenue` fct_revenue writes 0 rows but reports success [E13]
4. 2026-12-11 16:10:27 `mart_revenue` mart_revenue writes 0 rows but reports success; the same repeats in run_20261211_2000 [E13]

## Dependencies and impact
- First affected: `raw_shipments`
- Upstream: fct_revenue, ingest_rates, ingest_shipments, partner-api, raw_rates, shipments-db, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments_index, stg_shipments
- Started 287 minutes before the alert
- mart_revenue has no rows for run_20261211_1600 or run_20261211_2000. Those runs hold 132 and 122 shipments in raw_shipments, all with a null hub. fct_revenue also wrote 0 rows for them. Revenue reporting by hub is missing from 16:00 UTC on 2026-12-11.

## Evidence for each claim
- All 132 rows of run_20261211_1600 and all 122 rows of run_20261211_2000 have a null hub in raw_shipments, while earlier runs on 2026-12-11 have none. [E04: "run_20261211_1600 | 132 | 132"]
- The loader keeps only a fixed column list that contains 'hub' and has no 'origin_hub', so a renamed source column is dropped without any error. [E07: "COLUMNS = ["shipment_id", "hub""]
- Commit cc661be only added a SQL comment to stg_shipments, so it cannot have nulled the hub. [E08: "+-- one row per booking"]
- fct_revenue and mart_revenue wrote 0 rows for both affected runs but reported success. mart_revenue had 5 hub rows per run up to run_20261211_1200 and none afterwards. [E13, E14: "run_20261211_2000 | fct_revenue | success | 0"]
- raw_scans is unaffected: it has no null hub in the three latest runs, so the problem is limited to the shipments feed. [E15: "run_20261211_1600 | 198 | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every raw_shipments row from run_20261211_1600 onward has a null hub, and every earlier run on 2026-12-11 has none. That is a sharp break at the 1600 run, not a gradual one. | == 0 | 0 | passed |
| P02 | S1 | The break in hub starts at the source, before staging. Rows in run_20261211_1600 are present in raw_shipments with null hub, and they reach stg_shipments with the same count. This means stg_shipments did not drop or alter rows, so the comment-only commit cc661be changed nothing. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The commit diff only adds a comment. Row counts between raw_shipments and stg_shipments match for run_20261211_1600, so staging did not drop or alter rows (P02 passed for S1, failed for S2).

## Missing evidence
- The shipments-db schema or release record showing when and why hub became origin_hub
- Confirmation from the source owner that the rename is intended and permanent

## Assumptions, not proven
- The source column carries the same hub values under the new name, which cannot be checked because the loader discards the column
- Re-running the affected runs after the loader mapping is fixed would restore the data

## Proposed change (NOT APPLIED)
**Accept 'origin_hub' as the hub value in ingest_shipments (fall back when 'hub' is absent)** (code_change)

From run_20261211_1600 the source sends the hub as 'origin_hub'. load_shipments.py keeps only its fixed COLUMNS list, so hub is loaded as null for every row. The join in fct_revenue (r.zone = p.hub) then matches nothing and writes 0 rows. Filling hub from origin_hub when hub is missing restores the values and still works if the producer goes back to 'hub'. A replay on the private copy, with hub filled for run_20261211_1600, made the fct_revenue join return all 132 rows instead of 0. The replay used synthetic hub values from the known zones, so the real origin_hub values still need checking against raw_rates zones (BLR, BOM, DEL, HYD, MAA).

```diff
--- a/repo/ingestion/load_shipments.py
+++ b/repo/ingestion/load_shipments.py
@@ -8,7 +8,8 @@
 @with_retry(attempts=3)
 def load(run_id, window):
     rows = connect("shipments-db").fetch(window)
-    rows = [{c: r.get(c) for c in COLUMNS} for r in rows]
+    rows = [{**{c: r.get(c) for c in COLUMNS},
+             "hub": r.get("hub") or r.get("origin_hub")} for r in rows]
     # safe to retry: clear whatever this run already wrote
     warehouse.execute("DELETE FROM raw_shipments WHERE run_id = ?", run_id)
     warehouse.append("raw_shipments", rows, run_id=run_id)
```


Stored data: Rebuild two windows, oldest first: run_20261211_1600, then run_20261211_2000. For each run, in this order: ingest_shipments (reloads raw_shipments with hub filled), stg_shipments, fct_revenue, mart_revenue. Then rerun the other tasks that read these tables for the same two runs (mart_hub_sla, fct_shipment_events, raw_shipments_index), if they use hub. Runs up to run_20261211_1200 are fine and need no rebuild. Any run after 2000 that was loaded with the old code must also be rebuilt. Because the loader already acked these windows on shipments-db, check with the source owner that those windows can be fetched again before the rerun.

### Risks
- The loader acks the window after loading, so a rerun of run_20261211_1600 or run_20261211_2000 may return no rows if shipments-db does not serve acked windows again. The rebuild would then leave raw_shipments empty for that run, because the loader deletes the run's rows before it appends. Mitigation: Before rerunning, confirm with the shipments-db / partner-api owner that the two windows can be re-fetched. Check raw_shipments row counts after each rerun: 132 for run_20261211_1600 and 122 for run_20261211_2000.
- The real origin_hub values may use a different format from the zone codes in raw_rates, such as lower case or full names. The fct_revenue join would then still drop rows. Mitigation: Compare the distinct origin_hub values for the run with raw_rates.zone before the rebuild. If they differ, do not apply the fix as it stands. Send it back for an added mapping, or ask the producer to use the old codes.
- The producer may rename other columns later, or switch back to 'hub'. The same silent null can come back. Mitigation: The fallback accepts both names. Ask the producer owner to announce schema changes. Add a null-rate check on raw_shipments.hub as a separate follow-up, not part of this change.

### Validation
- After the rerun: SELECT run_id, COUNT(*) FROM raw_shipments WHERE hub IS NULL AND run_id IN ('run_20261211_1600','run_20261211_2000') GROUP BY run_id -> expect no rows (0 null hubs).
- SELECT COUNT(*) FROM fct_revenue WHERE run_id = 'run_20261211_1600' -> expect 132, and the same for run_20261211_2000 -> expect 122, if every hub matches a raw_rates zone.
- SELECT COUNT(*) FROM mart_revenue for both runs -> expect more than 0 rows, with revenue by hub for BLR, BOM, DEL, HYD and MAA.
- The next scheduled run after the fix: no 'unmapped column' warning in ingest_shipments, and raw_shipments.hub null count is 0.

### Rollback
- Revert the one edit in repo/ingestion/load_shipments.py to the original line `rows = [{c: r.get(c) for c in COLUMNS} for r in rows]`.
- Do this if the rerun loads wrong hub values, or if the fct_revenue row counts do not match raw_shipments. Then rebuild the affected runs again.

### Replayed on a private copy
- After the loader maps origin_hub into hub, the fct_revenue join for run_20261211_1600 returns all 132 shipments instead of 0. Expected == 132, got 132: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
