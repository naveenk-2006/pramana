# new-03: False alarm

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The alert compares a Sunday with a Saturday, and Sunday volume is always much lower.)
- Proposed, not applied: Ask the data-monitor owner to compare billed_shipments with the same weekday one week earlier

This is normal Sunday behaviour. The previous three Sundays also had low totals (40 and 43 earlier), and the alert compared Sunday with Saturday's 135. Row counts match from raw to mart and all jobs succeeded. The HYD weight jump in the first scan came from a 5-row sample, and the HYD median for the whole day is 10.17, in the usual range.

## Causal chain
1. 2026-12-13 20:48:00 `mart_revenue` The monitor compared Sunday's total with Saturday's 135 and raised A1, though Sunday is normally low. [E01]
2. 2026-12-13 20:48:00 `mart_revenue` Raw, staging, fact and mart all hold 38 rows, so no data was lost along the way. [E12]

## Evidence for each claim
- Sunday totals at the 20:00 run are low every week (40, 43 and 38), while weekday totals are in the 116 to 135 range. [E07: "Sunday | 43"]
- No non-Sunday 20:00 run had a low total, so the low volume is specific to Sundays. [E09: "actual value = 0"]
- The highest earlier Sunday total was 43, in line with 38 on 2026-12-13. [E13: "actual value = 43"]
- Row counts agree across raw, stg, fct and mart (38 each), so nothing was dropped. [E12: "38 | 38 | 38 | 38"]
- All 15 jobs of run_20261213_2000 succeeded and wrote 359 rows. [E11: "success | 15 | 359"]
- The HYD median weight for the whole day was 10.17, so the first-scan jump came from a small sample and not from a unit change. [E10: "actual value = 10.17"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Across the 20:00 runs, no non-Sunday run has a total below 80 billed shipments, so only Sundays are low and the weekly pattern is structural. | == 0 | 0 | passed |
| P02 | S2 | If HYD weights were inflated by a unit change, the HYD median weight for the whole of 2026-12-13 would be well above the usual 10 to 13 kg, for example above 20. | > 20 | 10.17 | failed |
| P03 | S1 | Earlier Sundays in the data also have low 20:00 totals. The highest earlier Sunday total is between 35 and 50, so the 38 on 2026-12-13 is in line with them. | between [35, 50] | 43 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: The HYD median weight for the whole of 2026-12-13 is 10.17, in line with the usual range. The first-scan spike came from only 5 shipments in one run.

## Missing evidence
- The alert rule definition itself is not in the repo, so the baseline logic is inferred from the alert message.

## Assumptions, not proven
- Sunday volume is structurally lower, as the last three Sundays suggest, and nothing more than that is behind it.
- The monitor's comparison with the previous day's slot is taken from the alert text.

## Proposed change (NOT APPLIED)
**Ask the data-monitor owner to compare billed_shipments with the same weekday one week earlier** (escalate)

SIG-9078 is a false alarm. The data-monitor rule compared Sunday's 38 with Saturday's 135. Sunday volume is always low: the 20:00 runs on 2026-12-06 and 2026-11-29 were 43 and 40, while weekday runs were 116-135. Raw, staging, fact and mart all hold 38 rows and all jobs succeeded. The rule definition is not in parcel-platform (freshness.yaml, catalog.yaml, jobs.yaml and README.md do not contain it), so I cannot give an exact edit. The owner of the rule must change it. PI-125 was the same mistake on a Monday and was fixed the same way.

1. Send SIG-9078 to the data-monitor rule owner and to finance, who own mart_revenue. Ask them to find the volume rule for mart_revenue.billed_shipments using the rule id attached to the signal (source data-monitor, component mart_revenue).
2. Ask them to change the baseline from 'same slot yesterday' to 'same slot, same weekday, one week earlier'. For run_20261213_2000 the baseline is run_20261206_2000 = 43.
3. Keep the existing relative threshold and apply it only against the same-weekday baseline. Do not widen it.
4. Close SIG-9078 as a false alarm. Do not rerun, rebuild or change any job or SQL file.

Stored data: none

### Risks
- A one-week baseline can miss a real drop if the previous same weekday was also abnormal, for example after a holiday or an incident. Mitigation: If the monitor supports it, use the median of the last 3-4 same weekdays.
- Sunday volume is only about a third of weekday volume, so a wide threshold could hide a real Sunday outage. Mitigation: Keep the current relative threshold and use it only against the Sunday baseline.
- The rule is outside this repo, so the wrong rule or project could be changed. Mitigation: Identify the rule by the id attached to SIG-9078, not by name.

### Validation
- SELECT SUM(billed_shipments) FROM mart_revenue WHERE run_id = 'run_20261213_2000' returns 38, equal to the 38 rows in raw_shipments.
- Replay the new rule on run_20261213_2000 (38) against run_20261206_2000 (43): it should not fire.
- Replay it on run_20261206_2000 (43) against run_20261129_2000 (40): it should not fire.
- Replay it on run_20261212_2000 (135) against run_20261205_2000 (124): it should not fire. A weekday value of about 40 should still fire.

### Rollback
- Restore the previous 'same slot yesterday' baseline in data-monitor if the new rule misses a real volume drop or raises false alerts on other weekdays.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
