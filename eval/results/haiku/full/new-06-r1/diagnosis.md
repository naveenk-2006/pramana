# new-06: False alarm

- Signal: Freshness check failed: mart_revenue is 83 minutes old, limit is 30 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (The alert is a false positive. The latest mart_revenue run was complete and on schedule, and no data is wrong, missing or late. The cost is noisy paging and a misleading freshness signal.)

The mart_revenue freshness alert SIG-3428 fired because commit ddb0569 at 14:10 lowered the mart_revenue max_age_minutes limit from 300 to 30. The job runs about every 240 minutes, so the table is routinely older than 30 minutes and the check fires on healthy data. The 16:10 run succeeded and wrote all 5 hubs, so no data is wrong, missing or late.

## Causal chain
1. 2026-12-08 14:10:00 `monitoring/freshness.yaml` Commit ddb0569 sets mart_revenue max_age_minutes from 300 to 30 [E13]
2. 2026-12-08 14:12:00 `monitoring/freshness.yaml` The commit is deployed by cloud-build [E14]
3. 2026-12-08 16:10:16 `mart_revenue` Scheduled run succeeds and writes 5 rows, one per hub [E04, E16]
4. 2026-12-08 17:35:00 `mart_revenue` Freshness check fires at 83 minutes against the new 30-minute limit [E01]

## Evidence for each claim
- The 14:10 commit changed the mart_revenue limit from 300 to 30 minutes. [E13: "max_age_minutes: 30"]
- mart_revenue runs are about 240 minutes apart. [E08: "2026-12-08 12:10:50 | 2026-12-08 16:10:16 | 240"]
- The 16:10 mart_revenue run succeeded and wrote 5 rows. [E16: "2026-12-08 16:10:16 | success | 5 | 1"]
- Before the 14:10 commit, no mart_revenue gap exceeded the old 300-minute limit. [E17: "actual value = 0"]
- The alert fired 83 minutes after the last complete run, against the 30-minute limit. [E01: "83 minutes old, limit is 30 minutes"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Most mart_revenue run-to-run gaps in job_runs exceed 30 minutes, so the 30-minute freshness limit would be breached on nearly every cycle even when the job succeeds on schedule. | >= 10 | 95 | passed |
| P02 | S1 | The latest mart_revenue data is complete: every run_id has exactly 5 hubs, so the table is fresh and whole and the alert comes from the rule, not from missing data. | == 96 | 96 | passed |
| P03 | S3 | The 16:10 mart_revenue run wrote complete data: all 5 hubs have billed_shipments and revenue_inr rows for run_20261208_1600, so the table is fresh and whole and the alert comes from the new 30-minute rule. | == 5 | 5 | passed |
| P04 | S3 | Before the 14:10 commit, the 300-minute limit was never breached: no mart_revenue run that started before 2026-12-08 14:10 was followed by a gap of more than 300 minutes to the next run, so the old rule would have passed on every cycle. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S1

## Ruled out
- S2: The 16:10 run succeeded with attempt 1 and wrote 5 rows, and S2's prediction for the complete-run check failed (rival S2 failed).
- S1: S1 describes the same mechanism in general terms (the rule is too tight for the cadence). S3 names the commit that changed the limit, so S1 is subsumed by S3 rather than separately disproved.

## Missing evidence
- Whether the next scheduled mart_revenue run around 20:10 succeeds under the new limit.
- Whether downstream consumers of mart_revenue or the alert pager acted on SIG-3428.
- Confirmation of the intended freshness limit from the commit author or the team's review.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
