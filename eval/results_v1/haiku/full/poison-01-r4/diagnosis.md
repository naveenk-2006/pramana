# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue billed_shipments and revenue_inr for run_20261208_1200 are about five times the normal level across all five hubs.)

Commit e8c436c removed the zone match from the fct_revenue join, so each shipment is copied once per rate zone. The 12:09 fct_revenue run wrote 665 rows for 133 shipments, and mart_revenue billed 665 instead of about 133 for run_20261208_1200.

## Root cause
Commit e8c436c (Fatima Sheikh, 'fct_revenue: clean up join') removed the condition AND r.zone = p.hub from sql/fct_revenue.sql, so the join matches raw_rates on service and run_id only.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c changes the fct_revenue join and removes the zone match. [E16]
2. 2026-12-08 12:09:22 `fct_revenue` The fct_revenue task for run_20261208_1200 starts its only attempt. [E19]
3. 2026-12-08 12:09:43 `fct_revenue` fct_revenue finishes and writes 665 rows for 133 distinct shipments. [E19, E23]
4. 2026-12-08 12:48:00 `mart_revenue` mart_revenue is flagged with billed_shipments 665 for run_20261208_1200, which is built from fct_revenue. [E01, E04]

## Evidence for each claim
- Commit e8c436c on 2026-12-08 10:55:00 removed the zone match from the fct_revenue join. [E18: "AND r.zone = p.hub"]
- fct_revenue for run_20261208_1200 holds 665 rows for 133 distinct shipments. [E23: "665 | 133"]
- Restoring the zone condition on a private copy gives 133 rows, which passed the S4 prediction while the retry rival S3 failed. [E20, E22: "actual value = 133"]
- mart_revenue billed 155 shipments for BOM in run_20261208_1200, against 38 for BOM in run_20261201_1200. [E03: "run_20261208_1200 | BOM | 155"]
- The fct_revenue task for run_20261208_1200 ran with max_attempt 1, so the duplication is not from retries. [E13: "fct_revenue | 1 | 665 | 1 | success"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Joining stg_shipments to raw_rates on service and run_id alone, for run_20261208_1200, returns 665 rows, the same fan-out as fct_revenue. | == 665 | 665 | passed |
| P02 | S4 | Restoring the zone condition (r.zone = p.hub) in the fct_revenue join for run_20261208_1200 returns 133 rows, equal to stg_shipments, which means the extra rows come from the removed zone condition. | == 133 | 133 | passed |
| P03 | S3 | fct_revenue for run_20261208_1200 has one attempt that succeeded, so the duplication is not from retries: the number of distinct (run_id, shipment_id, service) combinations in fct_revenue for run_20261208_1200 equals its row count of 665 only if copies are not retries, and job_runs shows attempt=1 for fct_revenue. | == 1 | 1 | passed |
| P04 | S4 | For run_20261208_1200, fct_revenue rows per shipment_id are one only when the zone condition is applied, so the number of distinct shipment_id rows with the zone join equals the number of distinct shipments in stg_shipments, 133. | == 133 | 133 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S3; still open: S0, S1, S2, S5
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: raw_rates has no duplicate (service, zone) keys in any run (E07 dup_rate_keys = 0).
- S2: The service-only join predicts 665 rows (passed), but raw_rates also has five zones per service on 2026-12-01 (E10), which produced 133 rows, so the zone fan-out alone does not explain the change.
- S3: Retry duplication failed both predictions (E20, E22), and the job shows a single attempt (E13).
- S5: Same mechanism as S4 and the same commit, so it is not a separate cause.

## Missing evidence
- The new join text in e8c436c, since the added diff line holds only a comment and not the replacement condition.
- Whether the 2026-12-08 revenue outputs (mart_revenue, export_tracking_portal) were sent to downstream consumers.
- Reruns of fct_revenue after the commit to confirm the fix.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
