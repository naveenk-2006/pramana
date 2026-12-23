# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: medium (The hub operations dashboard silently omits hubs in low-volume runs. No data is lost upstream and no task fails, but hub managers get an incomplete SLA view.)

Commit 0bbe51c (2026-12-14 15:23) added HAVING count(*) >= 40 to mart_hub_sla.sql. Any hub with fewer than 40 scan events in a run is now dropped from the dashboard mart, even though fct_shipment_events still holds its rows. No task fails, which matches the support report. The filter is a 'hide tiny groups' change, but the threshold is too high for normal per-hub volume.

## Root cause
Commit 0bbe51c 'mart_hub_sla: hide tiny groups' added HAVING count(*) >= 40 to sql/mart_hub_sla.sql, dropping every hub with fewer than 40 scan events per run

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit 0bbe51c 'hide tiny groups' adds a HAVING count(*) >= 40 filter to the mart query [E09]
2. 2026-12-14 20:00:00 `mart_hub_sla` From run_20261214_2000 the mart contains only 1 hub, while fct_shipment_events still has rows for the other hubs [E07]
3. 2026-12-15 12:48:00 `mart_hub_sla` Support desk reports hubs vanishing from the operations dashboard in some runs, with no failed tasks [E01]

## Evidence for each claim
- The current mart_hub_sla query contains a HAVING count(*) >= 40 clause that filters out hub groups with fewer than 40 scan events. [E05: "HAVING count(*) >= 40"]
- Before the filter existed, the mart held hub rows with fewer than 40 scan_events (303 such rows in runs up to run_20261214_1200), so low-volume hubs used to be shown. [E11: "actual value = 303 -> passed"]
- From run_20261214_1600 onward no hub with enough events is missing from the mart and no mart row is below the threshold, so only the sub-threshold groups are removed. This points to the filter and not to upstream loss. [E10, E12: "actual value = 0 -> passed"]
- After the change, runs show only 1 or 2 hubs in the mart (for example run_20261215_0000 has 1 hub), whereas earlier runs always showed 5 hubs. [E07: "run_20261215_0000 | 1 | 42"]
- Every run through run_20261214_1200 had all 5 hubs in the mart, so hubs vanishing is new and not normal behaviour. [E13: "actual value = 0 -> passed"]
- fct_shipment_events still holds rows for hubs that vanish from the mart, for example BLR with 34 events in run_20261214_2000, so the data exists upstream and is dropped only in the mart. [E08: "run_20261214_2000 | BLR | 34"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In runs from run_20261214_1600 onward, every hub with at least 40 events in fct_shipment_events appears in mart_hub_sla, so none is missing. Only hubs below 40 are dropped. | == 0 | 0 | passed |
| P02 | S1 | Before the HAVING filter was added, mart_hub_sla contained hub rows with fewer than 40 scan_events, so low-volume hubs were not hidden. | > 0 | 303 | passed |
| P03 | S1 | From run_20261214_1600 onward, mart_hub_sla has no row with scan_events below 40, while fct_shipment_events has hub groups below 40 in those same runs. | == 0 | 0 | passed |
| P04 | S1 | Before the HAVING filter was committed, every mart_hub_sla run through run_20261214_1200 had all 5 hubs, so hubs vanishing is new and not normal behaviour on earlier Tuesdays or other days. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Upstream scan loss would remove hubs that have enough events, but P01 found 0 such hubs missing from the mart. fct_shipment_events still contains the vanished hubs (E08).
- S0: P04 showed all runs before the change had 5 hubs, and the rival S0 failed. Hubs vanishing is not normal behaviour.

## Missing evidence
- Rationale or approval for the threshold of 40; the commit message gives only 'hide tiny groups'.
- A same-weekday volume comparison for 2026-12-08 and 2026-12-01 to confirm that sub-40 hub volumes are normal.
- The dashboard's own query or config, to confirm how it reads the mart.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
