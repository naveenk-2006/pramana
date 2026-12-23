# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (The operations dashboard silently drops hubs for managers without any failed task, so the data they see is incomplete. Scan data is intact upstream, so nothing is lost and the fix is a SQL change.)

Commit 0bbe51c (Fatima Sheikh, 2026-12-14 15:23:00, 'mart_hub_sla: hide tiny groups') added HAVING count(*) >= 40 to mart_hub_sla.sql. From run_20261215_0000 onward the mart keeps only hubs with at least 40 scan events per run, so hubs with 33 to 38 events disappear from the dashboard even though their scans exist upstream.

## Root cause
Commit 0bbe51c added HAVING count(*) >= 40 to sql/mart_hub_sla.sql, so hub groups with fewer than 40 scan events per run are dropped from the dashboard mart.

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit 0bbe51c 'mart_hub_sla: hide tiny groups' adds HAVING count(*) >= 40 to the mart SQL. [E13, E16]
2. 2026-12-15 00:09:35 `mart_hub_sla` run_20261215_0000 publishes only 1 hub with 42 scan events, while fct_shipment_events, its upstream, holds all five hubs for that run. [E03, E05, E14]
3. 2026-12-15 12:48:00 `mart_hub_sla` Support desk reports hubs vanishing from the operations dashboard, with no failed tasks. [E01]

## Evidence for each claim
- mart_hub_sla showed 5 hubs on the 2026-12-08 runs and only 1, 0, 2, 4 hubs on the 2026-12-15 runs. [E03: "run_20261215_0400 | 2026-12-15 04:09:57 | 0 | NULL"]
- The fct_shipment_events table holds all five hubs in run_20261215_0000, and the predicted hub count of 5 passed. [E14: "actual value = 5"]
- The mart keeps only hubs with at least 40 scan events; on run_20261215_0800 exactly 2 hubs meet that, matching the 2 hubs the mart shows. [E17, E03: "actual value = 2"]
- Per-hub event counts on the 2026-12-15 0800 run are 35 to 44, so the HAVING count(*) >= 40 filter drops BLR (38), BOM (35) and HYD (36). [E09, E12: "HAVING count(*) >= 40"]
- stg_scans holds scans for all five hubs on the 2026-12-15 0800 run, so the hub loss happens in the mart SQL rather than in the scan feeds. [E06: "run_20261215_0800 | BLR | 38"]
- On three 2026-12-08 runs, 9 hub groups had fewer than 40 scan events and still appeared in the mart, which is consistent with the filter being added after those runs. [E15, E03: "n_hub_runs_below_40"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Removing the HAVING count(*) >= 40 filter from mart_hub_sla restores all five hubs for run_20261215_0000. | == 5 | 5 | passed |
| P02 | S1 | For run_20261215_0800, the number of hubs with at least 40 scan events in fct_shipment_events equals the 2 hubs the mart shows for that run. | == 2 | 2 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Predicted fct_shipment_events would show fewer than 5 hubs for run_20261215_0000, but the actual value was 5, so an upstream scan loss is rejected. The same rival also failed the P02 check. The apparent halving of daily scans in E07 comes from a partial day on 2026-12-15, not from a real drop.

## Missing evidence
- Mart output for the 2026-12-14 runs before 15:23, to confirm the first affected run.
- The fct_shipment_events.sql logic, to rule out a second change in the upstream fact.
- Confirmation of which dashboard consumers read mart_hub_sla and whether the threshold was intended for this dashboard.
- The passed prediction P01 only checks fct_shipment_events, not the mart, so the mart-level test rests on P02.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
