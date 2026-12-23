# inc-08: Real incident

- Signal: scan_events dropped to 149 in run_20261211_1200, same slot yesterday was 181. No task failed.
- Confidence: **MEDIUM**
- Domain: SQL or transformation
- Severity: high (Commit 0d394e6 dropped valid NULL-status scans from stg_scans, understating hub SLA counts for each run after the deploy that has been checked.)

Commit 0d394e6 by Fatima Sheikh, deployed at 07:12 UTC on 2026-12-11, removed the NULL-status clause from the stg_scans filter, so scans with a NULL status are no longer staged. The 08:00 and 12:00 runs on 2026-12-11 each lost their NULL-status scans (39 and 36), and mart_hub_sla shows 149 scan_events for the 12:00 run against 181 the day before. The raw landing volume was not smaller, so the loss is in our staging step.

## Root cause
commit 0d394e6 changed the WHERE clause from (status IS NULL OR status <> 'TEST') to status <> 'TEST', so NULL-status scans are dropped

Component: `stg_scans`, time: 2026-12-11 07:10:00 UTC

## Causal chain
1. 2026-12-11 07:10:00 `stg_scans` Commit 0d394e6 by Fatima Sheikh changes the stg_scans filter and removes the NULL-status clause [E20]
2. 2026-12-11 07:12:00 `stg_scans` The composer deploy of stg_scans goes live with the new filter [E11]
3. 2026-12-11 12:00:35 `stg_scans` run_20261211_1200 stages 149 of 191 raw scans; 36 of the missing ones have NULL status [E35, E23]
4. 2026-12-11 12:48:00 `mart_hub_sla` scan_events drops to 149 against the same-slot baseline [E01]

## Evidence for each claim
- The 07:10 commit removed the NULL-status clause from the stg_scans filter. [E20: "AND status <> 'TEST'"]
- 36 raw NULL-status scans for run_20261211_1200 are absent from stg_scans. [E23: "actual value = 36"]
- The run_20261211_0800 run, staged after the deploy, lost 39 NULL-status scans. [E41: "run_20261211_0800 | 192 | 39 | 0"]
- The 12-10 run, which predates the commit, had 186 raw rows and 181 staged and in the mart. [E35: "run_20261210_1200 | 186 | 40 | 181 | 181"]
- The 12-11 raw landing was not smaller: S3 expected a drop of at least 15 rows against 12-10 and the actual value was -5. [E34: "actual value = -5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | For run_20261211_1200, raw_scans holds about 42 more rows than stg_scans, because the new filter removes valid scans after ingest. | between [35, 50] | 42 | passed |
| P02 | S1 | For run_20261211_1200, raw scans with NULL status that are absent from stg_scans number exactly 36, the NULL-status rows the new filter removes. | == 36 | 36 | passed |
| P03 | S1 | After the 07:10 filter change, stg_scans holds no NULL-status rows for run_20261211_1200. | == 0 | 0 | passed |
| P04 | S1 | The 12-06 run predates the 07:10 commit, so its stg_scans should still contain NULL-status raw scans, and raw NULL-status rows missing from stg_scans for run_20261206_1200 should be zero. | == 0 | 0 | passed |
| P05 | S1 | Adding back the 36 NULL-status raw scans for run_20261211_1200 brings the total scan_events in mart_hub_sla to 185, within a few rows of the 181 same-slot baseline. | between [178, 190] | 149 | failed |
| P06 | S1 | For run_20261211_1200, the hub-level staged count in stg_scans equals mart_hub_sla.scan_events for every hub, so the 42 lost rows are lost before the mart and not in the mart's count. | == 5 | 5 | passed |
| P07 | S1 | For run_20261211_1200, the total of raw_scans rows minus stg_scans rows equals mart_hub_sla's scan_events shortfall against the 12-04 baseline of 198, within 2 rows, so the NULL filter explains the drop in the mart's total. | between [-2, 2] | -7 | failed |
| P08 | S3 | raw_scans for run_20261210_1200 holds at least 15 more rows than raw_scans for run_20261211_1200, because the 12-11 landing window is smaller. | >= 15 | -5 | failed |
| P09 | S1 | For run_20261129_1200, the raw NULL-status scans missing from stg_scans number zero, so the 11-29 Sunday drop is not caused by the 07:10 filter change, which postdates it. | == 0 | 0 | passed |
| P10 | S1 | For run_20261211_0800, raw NULL-status scans absent from stg_scans number exactly the same as the NULL-status loss in the 12:00 run, which is 36 or more, showing the filter has been dropping them since the 07:12 deploy. | >= 1 | 39 | passed |
| P11 | S1 | For run_20261210_1200, which predates the 07:12 deploy on 12-11, raw NULL-status scans absent from stg_scans number zero. | == 0 | 0 | passed |
| P12 | S1 | For run_20261211_1600, raw NULL-status scans absent from stg_scans number zero, which would mean either no run exists or the filter is no longer dropping them after the 12:00 window. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 9 passed, 2 failed for S1
- [ ] No sealed prediction failed: 2 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S2, S3; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: S0 expected zero missing NULL-status rows and failed P02, P04, P10 and P11; the scans are missing.
- S2: S2 expected staged to equal raw and failed P01; the 42-row gap is real.
- S3: S3 expected the 12-11 landing to be at least 15 rows smaller than 12-10 and failed P08 with actual -5.

## Missing evidence
- No run exists in raw_scans for 12-11 16:00 or 20:00, so whether the bug is still active after 12:00 is unconfirmed.
- The Sunday raw-volume drops on 2026-11-29 and 2026-12-06 across all feeds are unexplained by this commit.
- The 07:25 commit ac49b66 changed config/jobs.yaml for shipment events and was not tested against this path.
- The 12-11 shortfall is not fully reconciled: 36 NULL-status and 6 TEST rows explain 42 of the raw-to-staged gap, but the mart-level gap versus baseline has not been fully closed by a passed prediction.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
