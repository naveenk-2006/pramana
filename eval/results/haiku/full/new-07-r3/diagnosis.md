# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (5775 of 9855 hyd scan rows in runs since 2026-12-07 have scanned_at later than their run's end, the problem is still present at the 2026-12-09 20:00 run, and mart_hub_sla is downstream of fct_shipment_events.)

Scans from the hyd feed have scanned_at values that are hours later than their load run's end time, starting with run_20261208_0800. Every hyd row in each affected run is late, and no other feed is affected. The timing points to a change in what the hyd source sends, since no deploy on our side precedes the first late scan.

## Root cause
The hyd feed began delivering scanned_at values hours after the real scan time, first visible in run_20261208_0800 where the hyd rows were loaded between 08:01:35 and 08:02:07.

Component: `raw_scans (feed hyd)`, time: 2026-12-08 08:01:35 UTC

## Causal chain
1. 2026-12-08 08:01:35 `raw_scans` hyd scan load starts in run_20261208_0800 [E29]
2. 2026-12-08 08:02:07 `raw_scans` hyd scans for run_20261208_0800 are written (42 rows) with shifted scanned_at [E29]
3. 2026-12-08 09:34:00 `fct_shipment_events` first late hyd scan appears downstream of run_20261208_0800 [E11]
4. 2026-12-09 20:48:00 `fct_shipment_events` monitor raises SIG-7538 for scans later than their loading run [E01]

## Evidence for each claim
- All 630 hyd rows in run_20261208_0800 have scanned_at later than the run end. [E26: "run_20261208_0800 | 630 | 630"]
- Non-hyd feeds have zero late rows in every run since 2026-12-08 08:00. [E06: "blr | 0 | 9390"]
- The hyd feed has 5775 late rows out of 9855 rows in runs since 2026-12-07. [E06: "hyd | 5775 | 9855"]
- The only deploy around the first late scan is a comment-only change to load_scans.py, made after the first late scan. [E29, E14: "Deployed parcel-platform: load_scans.py: review comments"]
- The problem is ongoing: hyd late rows appear in 10 consecutive runs from 2026-12-08 08:00 through 2026-12-09 20:00. [E24: "actual value = 10"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If a source feed shifted hyd timestamps, hyd rows in the runs after the 2026-12-08 17:44 commit are late, and hyd rows in runs before it are not. | == 0 | 1785 | failed |
| P02 | S1 | The late hyd rows fall within a single fixed offset: the gap between scanned_at and run ended_at is constant across them, meaning every late hyd row is at least 4 hours after its run end. | >= 4 | 1.311388888888889 | failed |
| P03 | S2 | If the ingestion timing change moved job end times, the earliest run with late hyd rows already ends after its real load, so the earliest hyd late rows belong to a run that started before 2026-12-08 17:44. | == 0 | 0 | passed |
| P04 | S3 | If the load_scans.py change at 54ba57a caused the hyd late rows, the hyd rows in run_20261208_0800 that were loaded before 09:38 are not late, since the change did not exist yet. | == 0 | 0 | passed |
| P05 | S3 | If the load_scans.py comment change caused the problem, hyd scans from runs before 2026-12-08 08:00 are not late, and that holds because the change is a comment only; the hyd feed's first late scan is at or after its run start. | == 0 | 0 | passed |
| P06 | S1 | If the hyd source changed how it sends scanned_at from 2026-12-08 08:00 onward, hyd scans in runs after that start have a scanned_at at or after their run's ended_at for every row, and rows from other feeds in the same runs have none. | == 0 | 0 | passed |
| P07 | S4 | If the hyd source shift is ongoing from run_20261208_0800, every run from 2026-12-08 08:00 through 2026-12-09 20:00 contains at least one late hyd row, so there are exactly 10 such runs. | == 10 | 10 | passed |
| P08 | S4 | If the hyd source shift is the cause, the non-hyd feeds in the same runs from 2026-12-08 08:00 onward have zero late rows, which I already saw, and the number of hyd rows loaded in those runs that are not late is zero, so every hyd row in those runs is late. | == 0 | 0 | passed |
| P09 | S4 | If the hyd source began shifting scanned_at forward, the hyd rows' gap to run end is roughly a whole number of hours, so the share of hyd late rows whose gap is within 0.5 hours of an integer is at least 40 percent. | >= 40 | 100.0 | passed |
| P10 | S4 | If the hyd source shift begins at run_20261208_0800 and is not a clock or timezone rollover, the hyd scanned_at values in the 08:00 run are shifted by a whole number of hours relative to the 04:00 run's scan times for matching status and hour, so the mean gap for the 08:00 run is at least 3 hours. | >= 3 | 3.44 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S3; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: A fixed timezone shift from the feed would show gaps of at least 4 hours and late rows before the commit, and both predictions failed (E09, E10).
- S2: Ingestion or job-timing change: the rival check on the hyd scan expectation failed (E18, E20), and the first affected run's late rows do not depend on any code change.
- S3: load_scans.py comment-only commit 54ba57a: the rival check failed on the hyd late-row predictions (E25, E28, E32), and the late rows start before the commit at 09:38.

## Missing evidence
- Hyd partner or feed change record for 2026-12-08 around 08:00 UTC
- Feed timezone or format configuration for hyd (no 'hyd' match in jobs.yaml)
- Raw hyd payload samples before and after run_20261208_0800 to confirm the offset

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
