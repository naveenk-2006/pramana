# inc-13: Real incident

- Signal: billed_shipments jumped to 555 in run_20261218_1200 from 129 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue billing figures for run_20261218_1200 are inflated about 4x and were exported to the tracking portal. Every later run will repeat this until the join is fixed.)

Commit 8d05320 ("fct_revenue: clean up join", 10:55 UTC) removed the `r.zone = p.hub` condition from the fct_revenue join to raw_rates. raw_rates holds 5 zone rows per service per run, so each shipment now matches 5 rates. In run_20261218_1200, 111 shipments became 555 fct_revenue rows, which inflated mart_revenue.billed_shipments and revenue. Restoring the predicate gives exactly 111 rows again.

## Root cause
Commit 8d05320 removed `AND r.zone = p.hub` from the join of stg_shipments to raw_rates in sql/fct_revenue.sql. Each shipment now matches all 5 zone rates for its service, so rows are multiplied 5x.

Component: `fct_revenue`, time: 2026-12-18 10:55:00 UTC

## Causal chain
1. 2026-12-18 10:55:00 `fct_revenue` Commit 8d05320 'fct_revenue: clean up join' removes the zone predicate from the rates join [E04]
2. 2026-12-18 12:09:20 `fct_revenue` First fct_revenue run after the commit writes 555 rows for 111 shipments [E12]
3. 2026-12-18 12:10:16 `mart_revenue` mart_revenue aggregates the duplicated rows and shows inflated billed_shipments and revenue [E12]
4. 2026-12-18 12:48:00 `mart_revenue` Monitor flags billed_shipments at 555 against 129 in the same slot yesterday [E01]

## Evidence for each claim
- run_20261218_1200 has 555 fct_revenue rows but only 111 distinct shipments, a 5x fan-out. Earlier runs have rows equal to distinct shipments. [E05: "run_20261218_1200 | 555 | 111"]
- raw_rates has 5 distinct zones for each service, so dropping the zone condition makes each shipment match 5 rate rows. [E08: "EXPRESS | 480 | 5 | 96"]
- With the zone = hub predicate restored, the join returns exactly 111 rows for run_20261218_1200, so the old logic returns the numbers to normal. [E09: "actual value = 111"]
- stg_shipments for the run has no duplicate shipment_ids, so the inflation is not caused by upstream source data. [E10: "actual value = 0"]
- Only one run has fct_revenue rows exceeding distinct shipments, and it is the first run after the 10:55 commit. [E11: "actual value = 1"]
- mart_revenue for run_20261218_1200 shows revenue_inr of 407044.08 against 84091.68 in the same slot yesterday. [E03: "run_20261218_1200 | 555 | 407044.0809999999"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Joining stg_shipments to raw_rates with the zone = hub predicate restored gives exactly 111 rows for run_20261218_1200, matching its distinct shipment count, so the old join logic returns the numbers to normal. | == 111 | 111 | passed |
| P02 | S1 | stg_shipments for run_20261218_1200 has no duplicate shipment_ids, so the 5x inflation is not coming from upstream source data. | == 0 | 0 | passed |
| P03 | S1 | Only run_20261218_1200, the first run after the 10:55 commit, has more fct_revenue rows than distinct shipments. Every earlier run is clean. | == 1 | 1 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Upstream duplication in raw_shipments or stg_shipments is ruled out. stg_shipments has zero duplicate shipment_ids for the run (P02), and the corrected join gives 111 rows, not 555 (P01).

## Missing evidence
- Contents of the export_tracking_portal output, to confirm the inflated figures reached downstream consumers
- Any runs after 12:00 on 2026-12-18, to confirm the fan-out continues

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
