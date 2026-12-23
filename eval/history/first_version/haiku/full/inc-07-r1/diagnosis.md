# inc-07: Real incident

- Signal: mart_hub_sla was not updated in run_20261216_0800 and run_20261216_1200.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (Two consecutive scheduled runs (08:00 and 12:00) produced no mart_hub_sla output. The failure has repeated on every attempt since 08:00, and no successful fct_shipment_events attempt appears after 06:25.)

Commit 8f2cafd lowered the fct_shipment_events timeout from 900s to 90s at 06:25 on 2026-12-16. Every fct_shipment_events attempt in the 08:00 and 12:00 runs was killed at 90s, so mart_hub_sla was marked upstream_failed and wrote no rows for either run.

## Root cause
Commit 8f2cafd (Fatima Sheikh) changed timeout_seconds for fct_shipment_events from 900 to 90 in config/jobs.yaml, while successful runs before the commit took at least 140 seconds.

Component: `fct_shipment_events`, time: 2026-12-16 06:25:00 UTC

## Causal chain
1. 2026-12-16 06:25:00 `fct_shipment_events` Commit 8f2cafd lowers timeout_seconds from 900 to 90. [E16]
2. 2026-12-16 08:07:49 `fct_shipment_events` Attempt 1 of run_20261216_0800 is terminated at the 90s deadline and fails, with retries also failing. [E17]
3. 2026-12-16 08:10:10 `mart_hub_sla` mart_hub_sla for run_20261216_0800 is marked upstream_failed and writes no rows. [E09]

## Evidence for each claim
- All six failed fct_shipment_events attempts after the 06:25 commit lasted between 85 and 95 seconds. [E19: "actual value = 6"]
- The successful fct_shipment_events run on 2026-12-16 04:00 took 142 seconds, which is above the new 90s limit. [E18: "run_20261216_0400 | success | 1 | 142 | 105"]
- mart_hub_sla has no rows for run_20261216_0800 or run_20261216_1200. [E21: "(no rows)"]
- Successful fct_shipment_events runs before the 06:25 commit took at least 140 seconds, with a maximum of 189 seconds. [E22: "140 | 189"]
- The 12:00 run's fct_shipment_events attempts all failed at 90 seconds with 0 rows. [E24: "run_20261216_1200 | failed | 3 | 90 | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every fct_shipment_events attempt that started after the 06:25 config commit was terminated at 90 seconds and failed, while the successful 04:00 run took about 142 seconds, which is longer than 90. | >= 6 | 6 | passed |
| P02 | S1 | Every fct_shipment_events run that succeeded before the 06:25 commit took longer than 90 seconds, so the 90s limit would have killed all of them. | >= 10 | 94 | passed |
| P03 | S1 | The fct_shipment_events runs that succeeded before the 06:25 commit had durations of at least 140 seconds, so the 90s limit is below their normal runtime. | >= 1 | 67 | passed |
| P04 | S1 | Every fct_shipment_events attempt that started after the 06:25 commit failed, with none succeeding, so the count of successful attempts after 06:25 is zero. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The comment-only SQL change (0d0dbc1) was tested as a rival. Its prediction failed in E19 and E25, and the errors are deadline terminations rather than SQL errors.

## Missing evidence
- E26 is empty, so I could not confirm whether runs after 12:30 were executed, or whether the timeout has since been restored.
- The reason the intended limit was 900s and whether 90s was a typo or a deliberate change.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
