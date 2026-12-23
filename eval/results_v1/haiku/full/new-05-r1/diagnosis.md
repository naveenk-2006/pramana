# new-05: Real incident

- Signal: Hub managers say that some hubs vanish from the operations dashboard in some runs. No failed tasks.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (The operations dashboard silently drops hubs in ongoing runs with no failed tasks, so managers see incomplete hub data and nothing alerts them.)

Since commit 0bbe51c added HAVING count(*) >= 40 to mart_hub_sla, each run removes hubs with fewer than 40 scan events. Six consecutive runs since 2026-12-14 16:09 show only 0 to 4 of 5 hubs, while the upstream scans still hold all 5 hubs and every job reports success.

## Root cause
Commit 0bbe51c by Fatima Sheikh added HAVING count(*) >= 40 to sql/mart_hub_sla.sql, so any hub with fewer than 40 scan events in a run is dropped from the mart.

Component: `mart_hub_sla`, time: 2026-12-14 15:23:00 UTC

## Causal chain
1. 2026-12-14 15:23:00 `mart_hub_sla` Commit 0bbe51c 'hide tiny groups' adds HAVING count(*) >= 40 to mart_hub_sla.sql [E14, E16]
2. 2026-12-14 16:09:12 `mart_hub_sla` run_20261214_1600 writes 0 hubs to mart_hub_sla while raw_scans for that run hold 5 hubs [E03, E07]
3. 2026-12-15 04:09:57 `mart_hub_sla` run_20261215_0400 writes 0 hubs to mart_hub_sla with 115 raw scan rows across 5 hubs, each hub below 40 events [E03, E07, E08]
4. 2026-12-15 12:48:00 `mart_hub_sla` Support desk reports hubs vanishing from the operations dashboard [E01]

## Evidence for each claim
- Commit 0bbe51c added HAVING count(*) >= 40 to sql/mart_hub_sla.sql. [E16: "HAVING count(*) >= 40"]
- run_20261214_1600 wrote 0 hubs to mart_hub_sla while raw_scans held 5 hubs and 185 rows for that run. [E07: "run_20261214_1600 | 185 | 5 | 5 | 0"]
- Six consecutive runs from run_20261214_1600 to run_20261215_1200 show 0 to 4 hubs in mart_hub_sla instead of 5. [E03: "run_20261215_1200 | mart_hub_sla"]
- Upstream still held all 5 hubs: fct_shipment_events had 5 hubs for run_20261215_0400, and each of the 5 hubs in run_20261214_1600 had fewer than 40 events. [E15, E18: "actual value = 5 -> passed"]
- In run_20261215_0400 raw_scans had 22 to 24 rows per hub, below the threshold of 40. [E08: "run_20261215_0400 | blr | 22"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | fct_shipment_events still has all 5 hubs for run_20261215_0400, so the drop to 0 hubs happens in the mart's HAVING step and not upstream | == 5 | 5 | passed |
| P02 | S1 | In run_20261214_1600 every fct hub has fewer than 40 scan events, so the HAVING count(*) >= 40 filter removes all 5 hubs and explains the 0-hub mart output | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Predicted 0 to 4 hubs in fct_shipment_events for run_20261215_0400, but the actual value was 5, so upstream hub loss did not happen.
- S0: The mart drops from 5 hubs to 0 to 4 in six runs while raw_scans keeps all 5 hubs, so the signal is real.

## Missing evidence
- Per-hub fct_shipment_events counts for run_20261215_0400, which were not queried directly
- Confirmation of which dashboard reads mart_hub_sla, since lineage shows no known downstream
- Confirmation from the commit author whether hiding low-volume hubs was intended

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
