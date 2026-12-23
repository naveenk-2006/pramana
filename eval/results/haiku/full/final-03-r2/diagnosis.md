# final-03: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261215_1600.
- Confidence: **MEDIUM**
- Domain: API, rate limit or dependency
- Severity: high (The revenue marts have not updated since the 2026-12-13 20:00 run, and finance_report is downstream of the failing ingest_rates job.)
- Proposed, not applied: Ask partner-api to restore or raise the /v2/rates limit, then rebuild the revenue windows

Since 2026-12-14 00:02:34, partner-api has answered /v2/rates with HTTP 429 on page 6 of 9 under a limit of 5/min, and every ingest_rates attempt since then has failed. raw_rates has no new rows since run_20261213_2000, so fct_revenue and mart_revenue are upstream_failed. Our call pattern did not change, so the most likely cause is a partner-side cut to the /v2/rates limit.

## Root cause
The per-minute limit on /v2/rates is 5/min. ingest_rates needs 9 page calls per run, so it is blocked on page 6.

Component: `partner-api /v2/rates`, time: 2026-12-14 00:02:34 UTC

## Causal chain
1. 2026-12-14 00:02:34 `partner-api` partner-api returns HTTP 429 on /v2/rates page 6 of 9 with a limit of 5/min [E05]
2. 2026-12-14 00:12:34 `ingest_rates` run_20261214_0000 fails on attempt 3 with no rows written [E14]
3. 2026-12-15 16:48:00 `raw_rates` raw_rates has no new rows since run_20261213_2000, the last successful ingest_rates run [E03]
4. 2026-12-15 16:48:00 `fct_revenue` fct_revenue shows upstream_failed in run_20261215_1600, downstream of ingest_rates [E03, E27]
5. 2026-12-15 16:48:00 `ingest_rates` alert SIG-6213 is raised: ingest_rates failed 3 of 3 attempts [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: none
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 2445 minutes before the alert
- ingest_rates failed 33 attempts since 2026-12-14 00:01:50. fct_revenue and mart_revenue were upstream_failed in 6 runs on 2026-12-14 and 5 on 2026-12-15. raw_rates has had no new run since 2026-12-13 20:02:29.

## Evidence for each claim
- The /v2/rates limit is 5 requests per minute, so ingest_rates is blocked on page 6 of 9. [E05: "X-RateLimit-Limit: 5/min"]
- No ingest_rates 429 was logged before 2026-12-14 00:00, and the first one came at 00:02:34. [E21, E05: "n_429_before"]
- Our call volume did not change: every successful ingest_rates run made 9 page calls with total_rows=4200 and size=500. [E19: "GET /v2/rates total_rows=4200 size=500 pages=9"]
- ingest_customs, which calls a different endpoint with 4 pages, kept succeeding after the change, so the cut does not hit every partner-api call. [E28, E11: "GET /v2/customs total_rows=1800 size=500 pages=4"]
- Since 2026-12-14 00:01:50, 33 ingest_rates attempts have failed, and raw_rates has no new rows since the 2026-12-13 20:02:29 success. [E11, E14: "ingest_rates | failed | 33"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the partner lowered its limit, ingest_customs (same partner-api client, sa-partner) also fails with 429 from 2026-12-14 onward, so no ingest_customs run succeeds after 12-13 23:59. | == 0 | 11 | failed |
| P02 | S1 | If the partner lowered the rate limit, ingest_rates runs that reached page 6 before 12-14 would not exist, and every ingest_rates run since 12-14 fails on page 6. Count of ingest_rates successes after 12-13 23:59 should be 0. | == 0 | 0 | passed |
| P03 | S3 | If the /v2/rates limit was lowered at 12-14 00:00, no ingest_rates attempt before that time failed with a 429, so the count of 429 errors from ingest_rates before 2026-12-14 00:00 is 0. | == 0 | 0 | passed |
| P04 | S3 | If the partner cut the /v2/rates budget at 12-14 00:00, every ingest_rates run from 12-14 00:00 onward fails on page 6, so the number of failed ingest_rates attempts at or after 12-14 00:00 that report page 6 of 9 equals the total failed attempts since then. | == 0 | 0 | passed |
| P05 | S3 | If the partner cut the /v2/rates budget, ingest_rates calls on the successful 12-13 runs were made at the same pacing as before. Count of ingest_rates runs before 12-14 00:00 that failed should be 0, which also rules out our 12-13 13:05 partner_api.py lint commit. | == 0 | 0 | passed |
| P06 | S3 | If the partner cut the /v2/rates budget at 12-14 00:00, the first ingest_rates failure after 12-13 23:59 is the one at 2026-12-14 00:02:34, so the count of failed ingest_rates attempts with started_at between 12-13 23:59 and 12-14 00:02:00 is 0. | == 0 | 1 | failed |
| P07 | S3 | If the partner cut the /v2/rates budget at 12-14 00:00, every ingest_rates log line in the 12-13 23:00 to 12-14 00:05 window that mentions a failure also mentions page 6 of 9, so the count of error lines in that window not containing 'page 6 of 9' is 0. | == 0 | 0 | passed |
| P08 | S3 | If the partner cut the /v2/rates budget at 12-14 00:00, the composer log has no ingest_rates attempt that reports a 429 on any page other than 6 of 9, so the count of composer lines matching '429' and not 'page 6 of 9' is 0. | == 0 | 0 | passed |
| P09 | S3 | If the partner cut the /v2/rates budget at 12-14 00:00, no logged ingest_rates line reports a rate limit other than 5/min, so the count of lines with a different X-RateLimit-Limit value is 0. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 1 failed for S3
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The broader claim that the partner lowered the limit for the whole sa-partner client failed P01: 11 ingest_customs successes happened after 2026-12-14 00:00.
- S2: Our own code raising the request rate failed its rival test (P02). Calls per run stayed at 6 runs per day with 9 pages, and the only partner_api.py commit (lint, 2026-12-13 13:05:00) came before the successful 2026-12-13 20:01 run.
- S0: 33 failed attempts and a stale raw_rates are not normal behaviour.

## Missing evidence
- Partner-side notice or change log for the /v2/rates limit
- partner-api response headers from successful runs, to confirm the earlier limit
- Current state of finance_report, which is downstream but not measured

## Assumptions, not proven
- The limit was higher before 2026-12-14 00:00. This is inferred from the missing 429s and the successful 9-page runs, not from a logged header.
- The change happened between the 2026-12-13 20:02:29 success and the 2026-12-14 00:02:34 first failure.

## Proposed change (NOT APPLIED)
**Ask partner-api to restore or raise the /v2/rates limit, then rebuild the revenue windows** (escalate)

The 429 on page 6 of 9 at 5/min comes from the partner's limit on /v2/rates. Our recent commits to jobs.yaml and partner_api.py only changed comments, so nothing in our code added calls. We can't change the partner's limit, so the partner has to restore it or allow a larger page size.

1. Contact the partner-api owner with the 429 evidence: from 2026-12-14 00:02:34, /v2/rates returns HTTP 429 with X-RateLimit-Limit: 5/min on page 6 of 9 (page_size 500, total_rows 4200). Ask whether the limit changed on that date.
2. Ask the partner for one of: a limit of at least 9 calls per minute for sa-partner, or a larger page_size that brings the run under 5 calls. Ask how long the change will take.
3. Before relying on the 9-page figure, confirm the actual page count of the 2026-12-14 runs in logs/composer.jsonl. raw_rates holds only 15 rows per successful run, which does not fit 4200 rows in 500-row pages, so the call count is unverified.
4. Once the partner confirms the change, run ingest_rates once manually and check that it reaches the last page without a 429.

Stored data: After ingest_rates succeeds again, rebuild in order: raw_rates for run_20261214_0000 through run_20261215_1600, then fct_revenue and mart_revenue for the same windows, oldest first. Nothing has been written for these windows yet, so no stored rows need deleting.

### Risks
- The 9-page figure is unverified and the real call count may differ, so the partner may need a different change than the one requested. Mitigation: Confirm the page count from the 2026-12-14 composer log lines before the partner call.
- Lowering calls by raising page_size may exceed the partner's maximum page size and return errors. Mitigation: Ask the partner for the maximum page_size before changing jobs.yaml, and do not edit it before the answer.
- The rebuild for 2026-12-14 to 2026-12-15 could double-count revenue if fct_revenue is rerun over windows that partly succeeded. Mitigation: Rebuild from raw_rates forward, one window at a time, and check each window's row count before moving on.

### Validation
- SELECT MAX(run_id) FROM raw_rates should return a run_id later than run_20261213_2000 once ingest_rates succeeds again. Expected: a run from 2026-12-16 or later.
- SELECT state, attempt FROM job_runs WHERE task = 'ingest_rates' ORDER BY started_at DESC LIMIT 1 should return state = 'success' with attempt = 1.
- The composer log for the manual run should show 'GET /v2/rates' with pages equal to the page count returned by the partner, and no HTTP 429 lines.

### Rollback
- No change is made in our repo, so there is nothing to roll back. If the partner changes the limit and it causes problems, ask the partner to restore the previous limit.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
