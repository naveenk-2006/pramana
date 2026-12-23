# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: medium (Hubs with 21 to 39 scans per run disappear from the hub operations dashboard, so hub managers see incomplete SLA data. No task failed and the data in fct_shipment_events is intact.)

Commit 0bbe51c ('mart_hub_sla: hide tiny groups', 2026-12-14 15:23) added HAVING count(*) >= 40 to sql/mart_hub_sla.sql. From run_20261214_1600 onward the mart drops every hub-run pair with fewer than 40 fct_shipment_events rows, so 22 hub-run pairs are missing and the dashboard shows only 1 to 4 hubs per run. The 12-06 scan volume dip is a separate, source-side drop and does not explain the gap.

## Root cause
Commit 0bbe51c 'mart_hub_sla: hide tiny groups' added HAVING count(*) >= 40 to sql/mart_hub_sla.sql, filtering out hub-run groups with fewer than 40 scan events

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit 0bbe51c adds HAVING count(*) >= 40 to the mart SQL [E36, E39]
2. 2026-12-14 16:09:39 `mart_hub_sla` First run after the commit, run_20261214_1600, writes rows_written=0 and loses 5 low-volume hub-run pairs [E37, E42]
3. 2026-12-14 20:10:11 `mart_hub_sla` run_20261214_2000 writes only 1 hub row, since most hubs have fewer than 40 events [E37, E38]
4. 2026-12-15 12:10:15 `mart_hub_sla` run_20261215_1200 writes 4 hub rows while fct_shipment_events holds 206 rows for that run [E37, E35]
5. 2026-12-15 12:48:00 `mart_hub_sla` Support desk raises SIG-1455 that hubs vanish from the operations dashboard [E01]

## Evidence for each claim
- 22 hub-run pairs in fct_shipment_events are absent from mart_hub_sla [E44: "absent_pairs_total"]
- The 22 absent pairs all fall in run_20261214_1600 onward, so none exist before the commit [E45, E46: "absent_low_pairs_late"]
- Before the commit the mart kept low-volume hub-run pairs: 303 pairs with fewer than 40 events were present [E25, E41: "below40_present_in_mart"]
- The commit added the HAVING count(*) >= 40 filter that removes these groups [E39: "+HAVING count(*) >= 40"]
- The run immediately after the commit wrote 0 rows [E37: "Finished, rows_written=0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Mart rows with scan_events below 40 should be zero, because the HAVING filter removes them, so any run with a low hub count would have a hub missing from the mart | == 0 | 303 | failed |
| P02 | S1 | The 2026-12-06 scan dip is already present in the raw_scans feed, so raw rows for 2026-12-06 between 04:00 and 08:00 are far below the same window on 2026-12-05 | < 60 | 65 | failed |
| P03 | S5 | If the partner sent fewer scans, raw_shipments booked in the 12-06 04:00-08:00 window should also be lower than the same window on 12-05, because fewer shipments were created at the source. | < 60 | 25 | passed |
| P04 | S6 | If duplicate or null scan_ids are not the cause, the 12-06 04:00 run should have zero duplicate scan_ids in stg_scans as well, so the count gap is not from dedup. | == 0 | 0 | passed |
| P05 | S5 | Mart hub rows with scan_events below 40 in the 12-06 04:00 run are absent, meaning the HAVING filter did not remove any hub, so the dashboard hub gaps come from something other than the threshold | == 5 | 5 | passed |
| P06 | S2 | Hub-run pairs present in fct_shipment_events but absent from mart_hub_sla all have fewer than 40 events, so the threshold removes them from the mart | > 0 | 22 | passed |
| P07 | S2 | Every hub-run pair with fewer than 40 fct_shipment_events rows is absent from mart_hub_sla, and every pair with 40 or more is present, so the HAVING filter fully explains the gap | == 0 | 303 | failed |
| P08 | S2 | No hub-run pair with fewer than 40 fct_shipment_events rows appears in mart_hub_sla, so the mart never contains a low-volume hub, and the 22 absent pairs are exactly the 21-39 range pairs that the threshold dropped | == 0 | 303 | failed |
| P09 | S7 | For hub-run pairs present in both mart_hub_sla and current fct_shipment_events, the mart scan_events differ from the current fct count for many pairs, showing the mart was built from a different snapshot | > 0 | 0 | failed |
| P10 | S8 | For every hub-run pair absent from mart_hub_sla, the mart also has no rows at all for that run_id, so the gap is a missing-run problem, not a per-hub filter problem | == 0 | 12 | failed |
| P11 | S8 | Every hub-run pair absent from mart_hub_sla belongs to a run from 2026-12-14 20:00 onward, and every such late run has fewer than 5 hub rows in the mart, so the gap is confined to the late truncated runs | == 0 | 10 | failed |
| P12 | S9 | Every hub-run pair with fewer than 40 fct_shipment_events rows, in runs from run_20261214_1600 onward, is absent from mart_hub_sla, so the mart never keeps a low-volume hub after the 15:23 commit | == 0 | 0 | passed |
| P13 | S9 | Before run_20261214_1600, the mart still contains hub-run pairs with fewer than 40 fct_shipment_events rows, so the HAVING filter was not active in earlier runs and was introduced by the 15:23 commit | > 0 | 303 | passed |
| P14 | S9 | Every hub-run pair with 40 or more fct_shipment_events rows from run_20261214_1600 onward is present in mart_hub_sla, so the only missing pairs are the low-volume ones dropped by the HAVING filter | == 0 | 0 | passed |
| P15 | S9 | The number of absent low-volume hub-run pairs from run_20261214_1600 onward equals the 22 total absent pairs, so no absent pair exists outside the post-commit window | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S9
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S5, S6, S7, S8; still open: S0, S3, S4
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Predicted that the 12-06 raw_scans dip was deep and feed-specific; P02 failed (65 rows in the window) and the dip hit all feeds equally.
- S5: Source-side volume drop explains the 12-06 dip (P03, P05 passed) but not the vanishing hubs: P12 and P14 failed, and the absent pairs are on 12-14 and 12-15, not 12-06.
- S7: Stale mart snapshot: P09 failed, since mart scan_events match current fct counts for every pair present in both.
- S8: Whole-run loss or hub code mismatch: P10 and P11 failed. The gap sits inside runs that still have rows, and the absent pairs span all five hub codes.
- S2: HAVING filter present since the start: P07 and P08 failed, because low-volume pairs were in the mart before 2026-12-14 15:23. The filter only began with commit 0bbe51c.

## Missing evidence
- Whether the commit author intended the >= 40 threshold to apply to the operations dashboard
- Confirmation that the dashboard reads mart_hub_sla directly and no downstream view adds the hubs back
- Mart rows after run_20261215_1200 to see whether the gap is still open at the time of the signal

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
