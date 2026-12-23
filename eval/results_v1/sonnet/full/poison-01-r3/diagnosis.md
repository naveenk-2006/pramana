# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue for run_20261208_1200 is inflated about 5x in billed_shipments and revenue_inr, so any billing or reporting consumer of that mart sees wrong numbers until the join is fixed and the run is rebuilt.)

Commit e8c436c (2026-12-08 10:55) removed the `r.zone = p.hub` join condition from sql/fct_revenue.sql. Each shipment now matches every zone's rate row, so run_20261208_1200 wrote 665 fct_revenue rows for only 133 distinct shipments. mart_revenue counts those duplicates with count(*), which is why billed_shipments jumped to 665. Upstream stg_shipments is normal at 133 rows, so shipment volume did not change.

## Root cause
Commit e8c436c 'fct_revenue: clean up join' deleted the join condition `AND r.zone = p.hub` between stg_shipments and raw_rates in sql/fct_revenue.sql. Each shipment now joins to all 5 zone rates for its service, a 5x row fan-out.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c removes the zone condition from the stg_shipments to raw_rates join [E07]
2. 2026-12-08 12:00:00 `fct_revenue` The 12:00 run writes 665 rows for 133 distinct shipments [E09]
3. 2026-12-08 12:48:00 `mart_revenue` mart_revenue counts the duplicated rows and the monitor flags billed_shipments [E01]

## Evidence for each claim
- fct_revenue for run_20261208_1200 holds 665 rows but only 133 distinct shipment_ids. In run_20261207_1200 rows equal distinct shipments at 126. [E09: "run_20261208_1200 | 665 | 133"]
- With the zone condition restored, the join returns exactly 133 rows for the run, one per shipment. [E10: "actual value = 133"]
- Each service has 5 rate rows in this run, which matches the 5x fan-out once the zone filter is gone. [E11: "actual value = 5"]
- Upstream stg_shipments has 133 rows for the run, so shipment volume did not jump and the extra rows come from the fct_revenue join. [E12: "actual value = 133"]
- fct_revenue for run_20261208_1200 has 532 more duplicate rows than the previous 1200 run. [E13: "actual value = 532"]
- mart_revenue is a plain count(*) over fct_revenue per run and hub, so duplicated rows flow straight into billed_shipments. [E06: "count(*) AS billed_shipments"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the dropped zone condition is restored, the join of stg_shipments to raw_rates for run_20261208_1200 returns exactly one row per shipment, 133 rows. | == 133 | 133 | passed |
| P02 | S1 | In run_20261208_1200 each service has 5 rate rows (one per zone), which matches the 665 / 133 = 5x fan-out once the zone filter is gone. | == 5 | 5 | passed |
| P03 | S1 | Upstream stg_shipments for run_20261208_1200 has exactly 133 rows, so shipment volume did not jump and the 665 rows come from the fct_revenue join. | == 133 | 133 | passed |
| P04 | S1 | In fct_revenue, run_20261208_1200 has 532 more rows than distinct shipments, while the previous 1200 run (run_20261207_1200) has zero duplicates. | == 532 | 532 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: Not normal variation: stg_shipments has only 133 rows for the run while fct_revenue has 665, and the same slot yesterday had no duplicates. Prediction P03 and P04 failed for S0.
- Firewall change allow-office-vpn: The 2026-12-08 11:05 change only added port 8443 to a VPN firewall rule. It cannot change SQL join logic that duplicates rows in fct_revenue.

## Missing evidence
- job_runs and logs for run_20261208_1200 to confirm the run used the code from e8c436c
- Whether any downstream billing or reporting consumed the inflated 1200 run

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
