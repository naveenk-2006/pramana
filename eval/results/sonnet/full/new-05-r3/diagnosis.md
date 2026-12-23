# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: medium (No task failed, but the hub operations dashboard silently drops hubs in most runs since 2026-12-14 15:23, so hub managers see incomplete SLA data. The fact table is intact and the fix is a one-line revert.)

Commit 0bbe51c ('mart_hub_sla: hide tiny groups') added HAVING count(*) >= 40 to mart_hub_sla.sql. Per-hub scan counts per run are often below that threshold in low-volume runs, so those hubs are filtered out and vanish from the dashboard. fct_shipment_events still has all hubs in every run, so no data is lost upstream and no task failed.

## Root cause
Commit 0bbe51c by Fatima Sheikh added 'HAVING count(*) >= 40' to sql/mart_hub_sla.sql. Any hub with fewer than 40 scan events in a run is dropped from the mart.

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit 0bbe51c 'hide tiny groups' adds a HAVING count filter to the mart SQL [E06]
2. 2026-12-14 16:00:00 `fct_shipment_events` Per-hub event counts in run_20261214_1600 are all below the new threshold, although the fact table has every hub [E08]
3. 2026-12-15 00:00:00 `mart_hub_sla` In run_20261215_0000 only one hub survives the filter and the other hubs are dropped [E07]
4. 2026-12-15 12:48:00 `mart_hub_sla` Support desk reports hubs vanishing from the dashboard in some runs, with no failed tasks [E01]

## Evidence for each claim
- Before the commit, the mart listed all 5 hubs per run, for example run_20261214_1200 with 191 events. [E07: "run_20261214_1200 | 5 | 191"]
- After the commit, runs show only 1 or 2 hubs, for example run_20261215_0000 with 1 hub and run_20261215_0800 with 2 hubs. [E07: "run_20261215_0800 | 2 | 85"]
- The mart row count from run_20261214_1600 onward equals the number of (run, hub) groups in fct_shipment_events that meet the HAVING threshold (difference 0), so the filter alone explains the missing hubs. [E09: "actual value = 0"]
- fct_shipment_events still has all hubs in every run since run_20261214_1200 (0 runs with missing hubs), so nothing is lost upstream. [E10: "actual value = 0"]
- The dropped hubs have low per-run counts, for example run_20261215_0400 where BLR has 21 events in the fact table. [E08: "run_20261215_0400 | BLR | 21"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | For runs from run_20261214_1600 onward, mart_hub_sla has exactly as many run/hub rows as the (run, hub) groups in fct_shipment_events with at least 40 events, so the HAVING filter alone explains the missing hubs. | == 0 | 0 | passed |
| P02 | S1 | fct_shipment_events still contains all 5 hubs in every run since run_20261214_1200, so no hub is lost upstream of the mart. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Upstream loss of hub rows was predicted to leave some runs with missing hubs in fct_shipment_events. P02 found 0 such runs, so the fact table is complete.

## Missing evidence
- Whether the threshold was requested or was a mistaken choice for low-volume overnight runs
- Dashboard-side logs showing which hub managers saw missing hubs

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
