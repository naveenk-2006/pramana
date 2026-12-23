# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue for run_20261208_1200 is inflated about 5x, with revenue of roughly 486k INR against about 86k in the same slot the day before. Any billing or finance consumer of the mart reads wrong numbers, and every later run will repeat the fan-out until the join is fixed.)

Commit e8c436c (2026-12-08 10:55) removed the `r.zone = p.hub` join condition from sql/fct_revenue.sql. Each shipment now joins to every rate row for its service, so run_20261208_1200 has 665 fct_revenue rows for 133 distinct shipments. mart_revenue billed_shipments and revenue_inr are inflated as a result. Restoring the zone condition gives 133 rows again.

## Root cause
Commit e8c436c 'fct_revenue: clean up join' by Fatima Sheikh removed the `r.zone = p.hub` condition from the stg_shipments to raw_rates join, causing a many-to-one fan-out on rates

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c 'clean up join' changed sql/fct_revenue.sql and dropped the zone join condition [E04]
2. 2026-12-08 10:55:00 `fct_revenue` Run run_20261208_1200 produced 665 rows for only 133 distinct shipments (fan-out against raw_rates) [E09]
3. 2026-12-08 12:48:00 `mart_revenue` mart_revenue counts fct_revenue rows per hub, so billed_shipments reached 665 and the monitor raised SIG-1477 [E03]

## Evidence for each claim
- mart_revenue billed_shipments for run_20261208_1200 is 665, against 126 in the same slot the previous day. [E03: "run_20261207_1200 | 126"]
- fct_revenue for run_20261208_1200 has 665 rows but only 133 distinct shipment_ids. stg_shipments has 133 rows for the same run, so the duplication is introduced in the fct_revenue join. [E09, E10: "run_20261208_1200 | 133 | 133"]
- Commit e8c436c removed the `r.zone = p.hub` join condition from fct_revenue.sql, leaving the join on service and run_id only. [E07: "r.zone = p.hub"]
- Joining on service and run_id only reproduces exactly 665 rows for the run. [E11: "actual value = 665"]
- With the zone condition restored, the join returns 133 rows, one per shipment, so the inflation disappears. [E12: "actual value = 133"]
- The firewall change on allow-office-vpn at 11:05 is not needed to explain the counts, because the join logic alone reproduces and then removes the inflation. [E06: "compute.firewalls.patch"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Joining stg_shipments to raw_rates on service and run_id only (no zone condition) for run_20261208_1200 yields 665 rows, matching the inflated fct_revenue count. | == 665 | 665 | passed |
| P02 | S1 | With the original zone condition restored, the join for run_20261208_1200 yields exactly 133 rows, one per shipment, so the numbers return to normal. | == 133 | 133 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The firewall port change on allow-office-vpn (2026-12-08 11:05) is not connected to the data. The what-if with the zone join restored returned 133 rows, where S2 predicted 665, and the 665-row fan-out is reproduced purely by the SQL join.
- S0: This is not normal variation. The same-slot value the previous day was 126, and the 665 rows come from 133 distinct shipments, so the extra rows are duplicates and the revenue figures are wrong.

## Missing evidence
- Runs after 12:00 on 2026-12-08, to confirm the inflation continues in later runs
- A list of downstream consumers of mart_revenue that may have used the inflated figures

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
