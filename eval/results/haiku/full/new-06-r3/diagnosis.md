# new-06: False alarm

- Signal: Freshness check failed: mart_revenue is 83 minutes old, limit is 30 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The alert is a false page caused by a tightened freshness limit that does not fit the 4-hourly schedule.)

The 17:35 UTC freshness alert on mart_revenue is a false alarm. Commit ddb0569 lowered the mart_revenue limit from 300 to 30 minutes at 14:10 today, while the job runs every 4 hours. The 16:10 run succeeded with complete data, and the 20:10 run is not yet due.

## Causal chain
1. 2026-12-08 14:10:00 `monitoring/freshness.yaml` Commit ddb0569 lowers the mart_revenue freshness limit from 300 to 30 minutes. [E13, E11]
2. 2026-12-08 16:11:01 `mart_revenue` The 16:10 mart_revenue run succeeds and writes 5 rows, so the table is refreshed. [E03]
3. 2026-12-08 17:35:00 `freshness-monitor` The freshness check finds mart_revenue 83 minutes old against the new 30-minute limit and raises SIG-3428. [E01]

## Evidence for each claim
- The mart_revenue freshness limit was changed from 300 to 30 minutes by commit ddb0569 at 2026-12-08 14:10:00. [E13, E11: "max_age_minutes: 30"]
- mart_revenue ran 6 times per day on 2026-12-01 to 2026-12-07, starting around 00:10 and ending around 20:10 UTC. [E08: "2026-12-07 00:09:41"]
- The gap between the last successful run and 17:35 UTC was 84 minutes on 2026-12-01 and 85 minutes on 2026-12-07, which is normal for a 4-hour schedule. [E12, E14: "actual value = 84"]
- No mart_revenue run failed and every run wrote 5 rows from 2026-12-01 to 2026-12-08, so no data was lost. [E15, E16: "actual value = 0"]
- The alert reports 83 minutes against the 30-minute limit at 17:35 UTC on 2026-12-08. [E01: "is 83 minutes old, limit is 30 minutes."]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | At 17:35 UTC on 2026-12-01 (a Tuesday with no stale alert needed under the old rule), mart_revenue age would already exceed 30 minutes, so the 30-minute rule breaches daily between runs. | > 30 | 84 | passed |
| P02 | S1 | On 2026-12-07 at 17:35 UTC the age of mart_revenue (last successful run before that time, 16:10 run) exceeds 30 minutes, so the 30-minute rule would have breached that day too, even though no freshness alert was logged then. | > 30 | 85 | passed |
| P03 | S1 | Every mart_revenue run from 2026-12-01 to 2026-12-07 succeeded and wrote 5 rows, so the table content is unchanged by any missed run, and the gap to the next run is the only reason the age exceeds 30 minutes. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: The 16:10 run succeeded with 5 rows and the 20:10 run is not yet due. Prediction P03 failed: the rival expected failed or short runs above 0 but the actual value was 0.

## Missing evidence
- The job schedule config (cron or Composer DAG) for mart_revenue, which would confirm the 4-hour cadence directly rather than from run history.
- Confirmation from the owner of mart_revenue that a 30-minute SLA is intended, since the commit subject only says 'stricter revenue freshness'.
- Any downstream consumer of mart_revenue, since lineage shows none.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
