# new-03: False alarm

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **MEDIUM**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late and no job failed. The alert compares a Sunday slot with Saturday's, and Sunday volume is always much lower.)

billed_shipments of 38 in run_20261213_2000 is normal Sunday volume, not a pipeline fault. The same slot was 43 on 2026-12-06 and 40 on 2026-11-29. The alert compared it with Saturday's 135. Row counts are identical from raw to mart, and no job failed or retried.

## Causal chain
1. 2026-12-13 16:18:00 `raw_shipments` Low Sunday booking volume: run_20261213_2000 holds only 38 shipments, the same pattern as earlier Sundays [E11]
2. 2026-12-13 20:10:11 `mart_revenue` mart_revenue job succeeded and wrote 5 hub rows from the 38 shipments, with no loss between stages [E04]
3. 2026-12-13 20:48:00 `mart_revenue` data-monitor raised the alert by comparing the Sunday value with Saturday's 135 [E01]

## Evidence for each claim
- The 38 shipments of run_20261213_2000 are present at every stage (raw, staging, fct and mart), so nothing was lost in the pipeline. [E07: "run_20261213_2000 | Sunday | 38 | 38 | 38 | 38"]
- The same 20:00 slot was also low on earlier Sundays: 43 on 2026-12-06 and 40 on 2026-11-29. [E03: "run_20261206_2000 | 5 | 43"]
- The 20:00 slot on earlier Sundays never exceeded 43 shipments, so 38 is within the normal Sunday range. [E13: "actual value = 43"]
- Excluding the 0000 runs, which hold Saturday-evening bookings, no earlier Sunday run exceeded 46 shipments, so low volume holds all day on Sundays. [E14: "actual value = 46"]
- No job on 2026-12-13 had a non-success state or a retry, and mart_revenue wrote 5 rows on attempt 1. [E15: "actual value = 0"]
- Revenue per billed shipment in run_20261213_2000 is normal, so the shipments that exist were billed correctly. [E16: "actual value = 802.468494736842"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S0 | On earlier Sundays, all runs (not just the 20:00 slot) carry low shipment volume, averaging under 60 shipments per run, so the 38 is normal Sunday behaviour. | < 60 | 52.083333333333336 | passed |
| P02 | S0 | Every earlier Sunday run, not only the 20:00 slot, has fewer than 100 shipments, so low Sunday volume is a consistent weekly pattern and not a one-off drop. | < 100 | 120 | failed |
| P03 | S0 | The 20:00 slot on earlier Sundays always has fewer than 60 shipments, so 38 is normal for this slot. | < 60 | 43 | passed |
| P04 | S0 | Every earlier Sunday run except the 0000 run (which covers Saturday evening) has fewer than 60 shipments, so low Sunday volume holds all day. | < 60 | 46 | passed |
| P05 | S0 | No job_runs row on 2026-12-13 has a state other than success or an attempt above 1, so no pipeline failure happened that day. | == 0 | 0 | passed |
| P06 | S0 | Revenue per billed shipment in run_20261213_2000 is within the normal range of other 20:00 runs, between 600 and 1000 INR, so the shipments that exist are billed normally. | between [600, 1000] | 802.468494736842 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 1 failed for S0
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: none

## Ruled out
- S1: S1 predicted normal Sunday volume of at least 100 per run. Predictions P03 and P04 failed for S1, because Sunday runs peak at 43 to 46. Counts are identical from raw to mart (38 at every stage), no job failed or retried (P05), and revenue per shipment is normal (P06). No recent commit explains a loss.

## Missing evidence
- The data-monitor alert rule definition itself. Only repo/monitoring/freshness.yaml was read, and it has no volume comparison.
- Source-side confirmation that Sunday booking volume is expected to be about a third of weekday volume.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
