# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **MEDIUM**
- Domain: SQL or transformation
- Severity: medium (The hub operations dashboard silently omits hubs, and in some runs all of them, so hub managers see incomplete SLA data. Nothing is lost upstream and no task fails. Reverting the filter and re-running the mart restores it.)

Commit 0bbe51c ("hide tiny groups", 2026-12-14 15:23) added HAVING count(*) >= 40 to mart_hub_sla.sql. Since then every hub with fewer than 40 scans in a run is dropped from the mart. Per-hub volume is now often 33-39 scans, so most hubs vanish in most runs. fct_shipment_events still holds all 5 hubs and no task fails.

## Root cause
Commit 0bbe51c by Fatima Sheikh added `HAVING count(*) >= 40` to sql/mart_hub_sla.sql. Any hub with fewer than 40 scan events in a run is removed from the dashboard mart.

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit 0bbe51c 'hide tiny groups' adds a HAVING count(*) >= 40 filter to the mart query [E07]
2. 2026-12-15 00:00:00 `mart_hub_sla` Hubs below the threshold are filtered out. run_20261215_0000 keeps one hub although fct_shipment_events has all 5. [E08]
3. 2026-12-15 12:48:00 `mart_hub_sla` Support desk reports hubs vanishing from the operations dashboard in some runs, with no failed tasks [E01]

## Evidence for each claim
- Commit 0bbe51c added a HAVING count(*) >= 40 clause to the mart_hub_sla query, so groups below 40 scan events are dropped. [E07: "+HAVING count(*) >= 40"]
- The hubs are not missing upstream. fct_shipment_events still has 5 hubs in run_20261215_0000, while the mart has only 1. [E10: "actual value = 5"]
- From run_20261214_1600 onward there are 30 hub groups in fct_shipment_events. 22 of them have fewer than 40 scans, and the mart holds 8 rows, which is exactly the 30 groups minus the 22 filtered. [E11, E14, E15: "actual value = 22"]
- Before the change the mart kept low-volume groups. 303 mart rows in runs up to run_20261214_1200 had scan_events below 40, so the filter is new behaviour. [E13: "actual value = 303"]
- Per-hub scan counts after the change sit just under the threshold, for example run_20261214_1600 with BLR at 33. That run has no mart rows at all. [E09: "run_20261214_1600 | BLR | 33"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In run_20261215_0000 the upstream fct_shipment_events still has all 5 hubs, so the hubs are lost in the mart and not upstream. | == 5 | 5 | passed |
| P02 | S1 | Without the HAVING filter, mart_hub_sla would show all 5 hubs in every run from run_20261214_1600 onward. This is checked on a copy of the same query run directly on fct_shipment_events. | == 35 | 30 | failed |
| P03 | S1 | For runs from run_20261214_1600 onward, the number of hub groups in fct_shipment_events with at least 40 scans equals the number of rows actually in mart_hub_sla for those runs, so the HAVING filter alone explains every missing hub. | == 0 | 0 | passed |
| P04 | S1 | Before the HAVING commit (runs up to run_20261214_1200), mart_hub_sla kept groups with fewer than 40 scans, so the mart has rows whose scan_events is below 40. | > 0 | 303 | passed |
| P05 | S1 | From run_20261214_1600 onward, exactly 22 of the 30 hub groups in fct_shipment_events have fewer than 40 scans, which is the number the HAVING filter removes. | == 22 | 22 | passed |
| P06 | S1 | From run_20261214_1600 onward the mart holds exactly 8 hub rows, so 30 groups minus 22 filtered equals 8. | == 8 | 8 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: An upstream feed problem would leave fewer than 5 hubs in fct_shipment_events. In run_20261215_0000 it still has 5 hubs (P01), and the group counts match the HAVING filter exactly (P05, P06).
- S0: Hubs are really missing from the dashboard mart. In run_20261215_0000 only 1 hub is present, while earlier runs, including low-volume ones, showed all 5.

## Missing evidence
- The reason for the 40-row threshold (the ticket or request behind 'hide tiny groups')
- Whether dashboard consumers expect low-volume hubs to be shown

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
