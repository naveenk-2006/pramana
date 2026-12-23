# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue overstated billed_shipments and revenue_inr about 5x in the 12:00 run. The faulty join is still deployed, so later runs will repeat it.)

Commit e8c436c (2026-12-08 10:55) removed the `r.zone = p.hub` join condition from sql/fct_revenue.sql. Each shipment now matches several raw_rates rows, so run_20261208_1200 has 665 fct_revenue rows for 133 distinct shipments. mart_revenue counts those rows, so billed_shipments and revenue_inr are inflated roughly 5x.

## Root cause
Commit e8c436c 'fct_revenue: clean up join' removed the join condition `AND r.zone = p.hub` between stg_shipments and raw_rates. Shipments now fan out across every zone rate row for their service.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c 'fct_revenue: clean up join' removes the zone = hub join condition [E04]
2. 2026-12-08 12:00:00 `fct_revenue` Run run_20261208_1200 produces 665 rows for only 133 distinct shipments [E08]
3. 2026-12-08 12:00:00 `mart_revenue` mart_revenue uses count(*) over fct_revenue, so billed_shipments is inflated to 665 [E06, E03]
4. 2026-12-08 12:48:00 `mart_revenue` The data monitor raises the alert on the jump from 126 to 665 [E01]

## Evidence for each claim
- The 12:00 run's mart_revenue total is 665 billed shipments, against 126 in the same slot the day before and 133 on 2026-12-01. [E03: "run_20261208_1200 | 665"]
- fct_revenue for run_20261208_1200 has 665 rows but only 133 distinct shipments. Earlier runs have one row per shipment (126 of 126, 114 of 114). [E08: "run_20261208_1200 | 665 | 133"]
- Commit e8c436c, made at 10:55 on the day of the incident, removed the line `AND r.zone = p.hub` from the fct_revenue join. [E07, E04: "r.zone = p.hub"]
- With the original join condition restored, the 12:00 run gives exactly 133 rows, one per distinct shipment. [E09: "actual value = 133"]
- stg_shipments for the 12:00 run has zero duplicate shipments, so the extra rows come from the join and not from the source. [E10: "actual value = 0"]
- mart_revenue counts rows from fct_revenue, so duplicated fct_revenue rows flow straight into billed_shipments and revenue_inr. [E06: "FROM fct_revenue"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | With the original zone = hub join condition restored, the 12:00 run produces exactly 133 fct_revenue rows, one per distinct shipment. | == 133 | 133 | passed |
| P02 | S1 | stg_shipments for the 12:00 run has no duplicate shipments, so the source is clean and the extra rows come from the join. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: stg_shipments has 0 duplicate shipments in run_20261208_1200 (E10), and restoring the join gives 133 rows (E09), so the source is not duplicating anything.
- S0: Billed shipments and revenue are genuinely inflated: 665 rows for 133 distinct shipments (E08) and revenue_inr 486692.58700000006 against 86356.8664 the previous day (E03). This is not normal variation.

## Missing evidence
- Runs after 12:00 on 2026-12-08, which would confirm the fan-out continues
- Why zone = hub was removed (it was labelled a 'clean up'), and whether the zone-to-hub mapping was intended to change

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
