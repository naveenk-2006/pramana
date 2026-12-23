# new-03: False alarm

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **MEDIUM**
- Domain: monitoring
- Severity: low (No data is missing, late or wrong. Raw, fact and mart counts for run_20261213_2000 all agree at 38, so no downstream consumer loses data. Only the alert fires falsely.)

The 2026-12-13 20:48 alert on mart_revenue reports billed_shipments 38 against 135, but 135 is the Saturday 12-12 run. Raw shipments and the mart total agree at 38 for run_20261213_2000, which is within the 38 to 43 range of earlier Sundays. The alert appears to compare each run with the previous calendar run regardless of weekday, so a normal Sunday reads as a drop of about 72 percent.

## Causal chain
1. 2026-11-07 20:00:00 `monitoring` Initial platform import committed, including monitoring/freshness.yaml. The drop-alert baseline rule is not visible in the repo, so its start date is unknown. [E21]
2. 2026-12-13 20:48:00 `mart_revenue` Alert fires with billed_shipments 38 against a previous-run value of 135 from the Saturday 12-12 run, although the 12-13 data is complete. [E01, E05]

## Evidence for each claim
- Raw shipments for run_20261213_2000 count 38 rows with 38 distinct ids, so the Sunday data is complete. [E05: "run_20261213_2000 | 38 | 38"]
- Sunday billed totals across three earlier weeks ranged from 38 to 43. [E08: "Sun | 3 | 38 | 40.333333333333336 | 43"]
- The Saturday-to-Sunday change was -0.65 for 12-05 to 12-06. [E18: "run_20261205_2000 | run_20261206_2000 | 124 | 43 | -0.65"]
- Across all weeks, the average Monday billed total is about 3.2 times the average Sunday total. [E19: "actual value = 3.2"]
- Commit dd4ae94 on 2026-12-06 only adds a comment line '# checked 16' to freshness.yaml, so it cannot change the comparison logic. [E23: "+# checked 16"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If mart_revenue drops shipments on run_20261213_2000, billed_shipments totals will be below the raw_shipments row count for that run. | < 0 | 0 | failed |
| P02 | S2 | If the 12-12 run inflated counts through duplicates, raw_shipments rows for run_20261212_2000 will exceed its distinct shipment_ids. | > 0 | 0 | failed |
| P03 | S4 | If the 12-13 drop is only a weekday-blind baseline artifact, the 12-13 billed total will be within 15% of the average of the prior Sunday totals (11-29 and 12-06). | between [-0.15, 0.15] | -0.08433734939759036 | passed |
| P04 | S5 | If the monitor uses the previous calendar run as baseline, the drop from 12-12 to 12-13 computed as (38 - 135) / 135 will be about -0.72, which is the scale of the alert, and no earlier Sunday shows a similar fall from its prior Saturday. | == -0.72 | -0.72 | passed |
| P05 | S5 | If the monitor compares each run with the previous calendar run regardless of weekday, Monday runs should be about three times the Sunday runs, so the average Monday billed total divided by the average Sunday billed total is at least 2. | >= 2 | 3.2 | passed |
| P06 | S5 | If the alert baseline was set by a recent change, a commit touching monitoring files will exist after 2026-11-01. None exists, so the alert rule was not changed recently and the weekday-blind baseline has been in place for weeks. | == 0 | 2 | failed |
| P07 | S6 | If the 12-06 commit dd4ae94 changed the drop alert, the Sunday 12-06 run should show a drop from Saturday 12-05 of at most -0.15 in billed total, because the commit is the only change; instead the Sunday drop from Saturday is -0.65, which the commit cannot explain. | == -0.65 | -0.65 | passed |
| P08 | S7 | Across all weeks, the Thursday billed total divided by the Wednesday billed total is between 0.85 and 1.15, so there is no large day-over-day drop on non-Sunday weekdays, which a weekday-blind alert would not fire on. | between [0.85, 1.15] | 1.03 | passed |
| P09 | S5 | Across all weeks, the average Monday billed total divided by the average Thursday billed total is at least 1.0, because a weekday-blind baseline has no effect on Monday versus Thursday, but a true Sunday loss would not produce a Monday rise above Thursday; S4 predicts Monday is below Thursday. | >= 1.0 | 1.0 | passed |
| P10 | S5 | Across all weeks, the average Saturday billed total divided by the average Sunday billed total is at least 2, because a weekday-blind baseline makes Saturday's previous run (Friday) look normal while Sunday always falls from Saturday; S4 expects Saturday and Sunday to be close. | >= 2 | 3.2 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 1 failed for S5
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S4; still open: S3, S6, S7

## Ruled out
- S1: mart_revenue billed far fewer shipments than raw_shipments for 12-13, so no transform filter is dropping rows. P01 failed (actual value = 0).
- S2: Raw shipments for 12-12 have no duplicates (135 rows, 135 distinct ids), so the Saturday total is not inflated. P02 failed and S0 passed.
- S4: The 12-13 total is within 15 percent of the prior Sunday average (P03 passed), but S4 failed when tested against S5 on the Monday and Saturday ratios (P05, P09, P10), so the weekday pattern points to the baseline rule.
- S6: The 12-06 commit dd4ae94 only adds a comment line, so it cannot explain the drop. P06 failed and P07 did not separate it from S5.

## Missing evidence
- The data-monitor alert rule or config, which is not in the repo or the logs, so the baseline logic is inferred from the data
- The date the weekday-blind baseline was introduced (the earliest checked Saturday is 11-28)
- Alert firing history for earlier Sundays, to confirm the same false alert fired each week
- No sealed prediction has failed for S5 against its rival. Its strongest test was a rival comparison that S4 lost (P05, P09, P10), not a direct loss for S5

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
