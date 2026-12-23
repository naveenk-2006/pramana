# inc-05: False alarm

- Signal: Freshness check failed: mart_hub_sla is 358 minutes old, limit is 300 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The false page will keep firing on the hub SLA freshness check until the timezone setting is reverted.)

The freshness alert on mart_hub_sla looks like a false alarm. Its latest successful run finished at 16:09:58 UTC with 5 rows, and a fresh age check returned 29 minutes. Commit b3d0628 changed its freshness timezone to Asia/Kolkata at 15:30, which most likely inflates the computed age, though no monitor log line confirms the calculation.

## Causal chain
1. 2026-12-10 15:30:00 `freshness-monitor` Commit b3d0628 changes mart_hub_sla timezone from UTC to Asia/Kolkata [E11]
2. 2026-12-10 15:32:00 `cloud-build` Deploys the commit to parcel-platform [E16]
3. 2026-12-10 16:09:58 `mart_hub_sla` Latest successful run run_20261210_1600 finishes and writes 5 rows, so the data is current [E08]
4. 2026-12-10 16:38:00 `freshness-monitor` Freshness check reports mart_hub_sla as 358 minutes old against a 300-minute limit [E01]

## Evidence for each claim
- The freshness alert reported mart_hub_sla as 358 minutes old against a 300-minute limit. [E01: "358 minutes old"]
- mart_hub_sla's latest successful run, run_20261210_1600, finished at 16:09:58 UTC and wrote 5 rows. [E07, E08: "Finished, rows_written=5"]
- Commit b3d0628 changed mart_hub_sla's freshness timezone from UTC to Asia/Kolkata and was deployed at 15:32:00. [E15, E16: "timezone: Asia/Kolkata"]
- The UTC-configured mart_revenue was 28 minutes old at the signal time. [E17: "actual value = 28"]
- A direct age check on mart_hub_sla returned 29 minutes at the signal time, far below the reported figure. [E18: "actual value = 29"]
- mart_hub_sla had 2 successful runs in the checked window, which failed the real-staleness suspect S1. [E13: "actual value = 2"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | mart_hub_sla has successful runs that ended between 10:40 and 16:38 UTC on 2026-12-10, so the data is not stale | >= 1 | 2 | passed |
| P02 | S1 | The 358-minute age comes from the 330-minute IST offset (358 - 330 = 28), so the monitor treats the last run end time 16:09:58 UTC as local time, giving 28 minutes plus 330 minutes | == 28 | 28 | passed |
| P03 | S2 | mart_revenue (timezone UTC, untouched by commit b3d0628) latest successful run ended about 28 minutes before the signal, so its age is within the 300-minute limit | between [20, 35] | 28 | passed |
| P04 | S2 | mart_hub_sla's latest successful run (run_20261210_1600) ended 28 minutes before the signal, so its true age is 28 minutes and the reported 358 is 330 minutes above it | between [20, 35] | 29 | passed |
| P05 | S2 | mart_revenue (UTC) latest successful run ended about 28 minutes before the signal, so the UTC-configured mart is fresh while mart_hub_sla shows the offset | between [20, 35] | 28 | passed (not counted) |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: none

## Ruled out
- S1: S1 predicted zero successful mart_hub_sla runs in the checked window. The actual count was 2, and the direct age check gave 29 minutes, so the data was not stale.

## Missing evidence
- No freshness-monitor log lines exist (E19, E20, E22, E24), so the offset calculation is not observed directly.
- The freshness-monitor source code was not in the bundle that was read.
- Confirmation that the alert clears after the timezone is reverted to UTC.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
