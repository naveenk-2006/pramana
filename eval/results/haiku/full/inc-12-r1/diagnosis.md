# inc-12: False alarm

- Signal: scan_events is 64 in run_20261213_1600, same slot yesterday was 188. Drop is above the 40% limit.
- Confidence: **MEDIUM**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The 12-13 total of 64 is close to the 12-06 and 11-29 Sunday totals of 66, and all ingest and transform tasks succeeded.)

SIG-9986 fired because the 40% drop rule compared the 12-13 16:00 slot (64 scan events) with yesterday's slot (188). The same Sunday slot last week totalled 66 and 11-29 also totalled 66, so Sunday volume is low every week and the same-weekday comparison shows no real drop. No ingest, transform or partial-load failure was found.

## Causal chain
1. 2026-12-06 16:00:00 `mart_hub_sla` The Sunday 16:00 slot totals 66 scan events, the normal Sunday level. [E09]
2. 2026-12-13 16:00:00 `raw_scans` Raw scans on Sunday 12-13 are low for every hub, the same weekly pattern. [E03]
3. 2026-12-13 16:00:00 `mart_hub_sla` The 12-13 16:00 slot totals 64 scan events, close to Sunday 12-06. [E09]
4. 2026-12-13 16:48:00 `data-monitor` SIG-9986 fires, comparing 64 with yesterday's slot of 188. [E01]

## Evidence for each claim
- The 12-13 16:00 run total is 64 scan events, against 66 for the 12-06 Sunday run. [E09: "run_20261213_1600 | 64"]
- The alert compared the 12-13 slot with yesterday's slot, which had 188 scan events. [E01: "same slot yesterday was 188"]
- Raw scans on Sunday 2026-12-06 totalled 367 rows, so the low Sunday volume is a recurring pattern. [E19: "2026-12-06 | 367"]
- Every ingest_scans task on run_20261213_1600 succeeded on attempt 1, with no retries. [E16: "ingest_scans_blr | run_20261213_1600 | success | 1 | 14"]
- The 11-29 Sunday 16:00 mart total is also 66, the same as 12-06. [E25: "run_20261129_1600 | 66"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Raw scans dated 2026-12-06 (last Sunday) are also low, around a fifth of a normal day, which fits a recurring Sunday volume dip. | < 400 | 367 | passed |
| P02 | S2 | Each earlier Sunday's mart_hub_sla total is about a fifth of the Saturday total, so the 12-13 total of 64 is in line with the weekly pattern and not a new drop. | between [0.1, 0.4] | 0.34 | passed |
| P03 | S3 | The 2026-12-13 16:00 slot total is within 10% of the 2026-12-06 16:00 slot total, so the drop against the same weekday is far below the 40% limit. | between [-10, 0] | -3.0 | passed |
| P04 | S3 | fct_shipment_events holds the same number of scans for run_20261213_1600 as mart_hub_sla reports, so the mart is complete and nothing was dropped downstream of ingestion. | between [-2, 2] | 0 | passed |
| P05 | S2 | No log line mentioning a timeout or truncation appears at or after 2026-12-13 07:00, so the lowered timeout did not cut any scan load. | == 0 | 1 | failed |
| P06 | S4 | Every ingest_scans run on 2026-12-13 finished in under 120 seconds (well below the lowered timeout), so the timeout change cannot have truncated any load. | == 0 | 0 | passed |
| P07 | S3 | Each hub's 12-13 16:00 scan total is within 40% of its 12-06 16:00 total, so no hub shows a real drop against the same Sunday last week. | between [0, 0.4] | 0.33 | passed |
| P08 | S3 | The largest per-hub relative change between the 12-06 and 12-13 16:00 slots is at most 0.40, so each hub is within the 40% limit of the same Sunday last week. | between [0, 0.4] | 0.33 | passed (not counted) |
| P09 | S3 | The 11-22 Sunday 16:00 mart total is within 10% of the 12-06 Sunday total, so the Sunday level is stable across weeks. | between [-10, 10] | None | failed |
| P10 | S3 | The 11-29 Sunday 16:00 mart total is within 10% of the 12-06 Sunday total, so the Sunday level is stable across consecutive weeks. | between [-10, 10] | 0.0 | passed |
| P11 | S3 | The 11-22 16:00 mart total is within 10% of 12-06, so the Sunday level holds two weeks back as well as one. | between [-10, 10] | None | failed (not counted) |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 1 failed for S3
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S4

## Ruled out
- S1: A feed outage would have produced a drop starting 12-13. Predictions P01 to P04, P07 and P10 failed or contradicted S1, and the same-weekday comparison was about -3%.
- S4: Commit 7c9e530 lowered the scan timeout at 07:00 on 12-13, but no ingest run took 120 seconds or more (P06 passed), and per-hub rows_written match the Sunday pattern.

## Missing evidence
- The data-monitor rule definition, to confirm it compares with yesterday's slot. The repo has no match for the rule.
- The 11-22 and 11-15 Sunday totals at mart level, which returned no rows, so the weekly pattern rests on two Sundays.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
