# new-03: False alarm

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. Sunday volume is normally far below Saturday, and the alert compared against the previous day.)

billed_shipments of 38 in run_20261213_2000 is the normal Sunday level. Earlier Sundays show the same low pattern at the 20:00 slot, and the whole of Sunday 12-13 is within about 1% of the average of the two earlier Sundays. Row counts match across raw, staging and fct for every run, and all jobs succeeded. The alert compared against Saturday's 135, so it fired on normal weekly seasonality.

## Causal chain
1. 2026-12-13 20:00:20 `ingest_shipments` Sunday ingest wrote the normal low Sunday volume of 38 shipments and succeeded [E04]
2. 2026-12-13 20:10:11 `mart_revenue` mart_revenue completed successfully with 5 hub rows [E04]
3. 2026-12-13 20:48:00 `mart_revenue` Monitor compared 38 with Saturday's 135 and raised the signal [E01]

## Evidence for each claim
- Earlier Sundays show the same low pattern. On 2026-12-06 the 20:00 slot was 43, against 38 on 2026-12-13. [E11: "2026-12-06 | Sunday | 117 | 25 | 46 | 44 | 41 | 43"]
- Prediction P01 passed. Two of the three earlier Sundays' 20:00 runs fell in the 30 to 50 range, and the rival S1 failed. [E14: "actual value = 2"]
- The Sunday 2026-12-13 total is 1.008 times the average of the two earlier Sundays, so volume is normal. [E15: "actual value = 1.008"]
- No layer lost rows. Raw, staging and fct counts are identical for run_20261213_2000, at 38 each. [E07: "run_20261213_2000 | 38 | 38 | 38"]
- All pipeline jobs for the 20:00 run succeeded on attempt 1, so no service is failing. [E04: "export_tracking_portal | success | sa-export | 1 | 1 | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S0 | At the 20:00 slot on earlier Sundays (2026-12-06, 2026-11-29, 2026-11-22), total billed_shipments was also between 30 and 50, so 38 is normal for a Sunday. | >= 2 | 2 | passed |
| P02 | S0 | Total billed_shipments for all six runs on Sunday 2026-12-13 is within 15% of the average daily total of the two earlier Sundays 2026-12-06 and 2026-11-29, so the Sunday volume is normal and nothing is lost. | between [0.85, 1.15] | 1.008 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S0
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S2

## Ruled out
- S1: It predicted a large drop in the Sunday total. The Sunday total is 1.008 times the average of earlier Sundays, and the raw, staging and fct counts match in every run.
- S2: It was not tested separately. It describes the same cause as S0, a day-over-day baseline on a weekly-seasonal metric. The repository search found no rule text defining the baseline.

## Missing evidence
- The monitor's alert rule definition. The repo has no baseline config, and freshness.yaml only has max_age_minutes: 300.
- The 2026-11-22 Sunday run was named in the signal. The P01 count reported 2 qualifying runs, so one of the three Sundays did not qualify or has no data.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
