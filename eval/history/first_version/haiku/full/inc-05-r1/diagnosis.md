# inc-05: Real incident

- Signal: Freshness check failed: mart_hub_sla is 358 minutes old, limit is 300 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: medium (The mart's data is current, so no data is lost, but the freshness monitor now reads mart_hub_sla with a wrong clock and will keep raising false freshness failures until the monitor config is fixed.)

The freshness alert for mart_hub_sla is caused by a monitor configuration change, not by stale data. Commit b3d0628 changed mart_hub_sla's freshness timezone from UTC to Asia/Kolkata, so the monitor reads the UTC run timestamp as local time and inflates its age by the offset. The mart itself ran successfully five times on 2026-12-10, and its last run ended 28 minutes before the alert.

## Root cause
commit b3d0628 'monitor: use local timezone' changed mart_hub_sla timezone from UTC to Asia/Kolkata in monitoring/freshness.yaml

Component: `freshness-monitor`, time: 2026-12-10 15:30:00 UTC

## Causal chain
1. 2026-12-10 15:30:00 `freshness-monitor` commit b3d0628 changes mart_hub_sla timezone from UTC to Asia/Kolkata [E19]
2. 2026-12-10 15:32:00 `freshness-monitor` cloud build deploys the monitor change to parcel-platform [E16]
3. 2026-12-10 16:09:58 `mart_hub_sla` last successful run ends with 5 rows written, so the data is current [E04]
4. 2026-12-10 16:38:00 `freshness-monitor` freshness alert fires for mart_hub_sla at 358 minutes old against a 300-minute limit [E01]

## Evidence for each claim
- The last successful mart_hub_sla run ended about 28 minutes before the alert, so the mart's data is not stale. [E11: "actual value = 28 -> passed"]
- Shifting that run's end time by the Asia/Kolkata offset gives an age of 358 minutes, which matches the alert exactly. [E20: "actual value = 358 -> passed"]
- The 15:30 commit changed the mart_hub_sla timezone from UTC to Asia/Kolkata. [E21: "timezone: Asia/Kolkata"]
- The mart_revenue job, still configured as UTC, shows an unshifted age of about 28 minutes, so the offset affects only mart_hub_sla. [E23: "actual value = 28 -> passed"]
- No mart_hub_sla run ended in the window before the shifted cutoff, so the inflated reading has no job behind it. [E26: "actual value = 0 -> passed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | If the freshness monitor applies the Asia/Kolkata offset to a UTC run timestamp, the latest successful mart_hub_sla run should show an ended_at that is 330 minutes earlier than the alert time when shifted, which means the monitor reads a value about 358 minutes old only if the timestamp is treated as local time. | between [350, 370] | 28 | failed |
| P02 | S3 | If the monitor is reading an ended_at from the job history, the most recent successful mart_hub_sla run should be about 28 minutes before the alert, so the age computed from it should fall within 20 to 40 minutes, not 358. | between [20, 40] | 28 | passed |
| P03 | S3 | If the freshness monitor is reading the mart's latest run correctly, the most recent mart_hub_sla row must come from a run ended within the last 40 minutes before the alert, so the number of mart rows written at that run should equal 5 and the run_id should be run_20261210_1600. | == 5 | 5 | passed |
| P04 | S4 | If the monitor reads the latest successful mart_hub_sla ended_at as Asia/Kolkata local time, the age computed from that value shifted back by 330 minutes should be between 350 and 370 minutes, the same as the 358 in the signal. The unshifted age from S3 is about 28 minutes, so S3 should fail this check. | between [350, 370] | 358 | passed |
| P05 | S4 | If the timezone change only shifts marts configured as Asia/Kolkata, the UTC-configured mart_revenue has no offset applied, so its unshifted age from the latest successful run should be between 20 and 40 minutes, not inflated. | between [20, 40] | 28 | passed |
| P06 | S4 | If the Asia/Kolkata setting is the only cause, the UTC-configured mart_revenue has no offset applied, so its age from the latest successful run should be between 20 and 40 minutes and not inflated by 330 minutes. | between [20, 40] | 28 | passed (not counted) |
| P07 | S0 | If mart_hub_sla is not stale, it should have completed exactly 5 successful runs on 2026-12-10 UTC before the alert at 16:38. | == 5 | 5 | passed |
| P08 | S4 | If the monitor applies the Asia/Kolkata shift to mart_hub_sla, then a run written at 16:09 UTC should look 358 minutes old, so the count of mart_hub_sla successful runs ended in the 330-minute window before the alert should be 0, since the shifted cutoff falls before 11:00 UTC. | == 0 | 0 | passed |
| P09 | S4 | If the Asia/Kolkata setting is the cause, mart_revenue (still UTC) shows no inflation, while the same 330-minute shift applied to any other Asia/Kolkata-configured mart would flip it past the limit; since only mart_hub_sla is Asia/Kolkata in freshness.yaml, the count of distinct monitored marts with an inflated age should be 1. | == 2 | 2 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S3, S5; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The prediction that the monitor reads a run from about 10:40 UTC failed: the latest successful run ended about 28 minutes before the alert (E11 shows rival S1 failed).
- S2: The Kolkata offset applied to the UTC age gave 28 minutes, not 358 (E07 failed).
- S3: The job-history reading is about 28 minutes, which is correct for the job, so the 358-minute value does not come from job history (E20 shows rival S3 failed).
- S5: The mart is fresh, but the alert reading is still wrong. The shifted-window prediction failed for the false-alarm suspect (E26 shows rival S5 failed).

## Missing evidence
- The deployed freshness monitor code, which is not in the repo bundle, to confirm exactly how it applies the timezone.
- Monitor runtime logs for SIG-9784, which would show the timestamp it actually read.
- A monitor run history showing when the 358-minute reading started.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
