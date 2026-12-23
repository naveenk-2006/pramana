# final-03: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261215_1600.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (Rates ingest has failed on every run since 2026-12-14 00:02, so fct_revenue and mart_revenue have not refreshed since run_20261213_2000. The revenue data is about two days stale and the failure is still ongoing.)
- Proposed, not applied: Partner-api now enforces 5 requests/min: confirm the limit with the partner and pace ingest_rates

From 2026-12-14 00:02:34 partner-api returns HTTP 429 with X-RateLimit-Limit: 5/min on page 6 of 9 of every ingest_rates attempt. Our call pattern did not change: page_size is still 500, and no commit touched jobs.yaml or partner_api.py between the last good run and the first failure. The partner most likely lowered its limit. fct_revenue and mart_revenue are blocked as upstream_failed.

## Root cause
partner-api now enforces X-RateLimit-Limit: 5/min. The unchanged ingest_rates job (page_size 500, 9 pages) is rejected with HTTP 429 on page 6 on every attempt.

Component: `partner-api`, time: 2026-12-14 00:02:34 UTC

## Causal chain
1. 2026-12-14 00:02:34 `partner-api` Returns HTTP 429 with a 5/min limit on page 6 of 9 to ingest_rates [E05]
2. 2026-12-14 00:02:34 `ingest_rates` Attempt fails; later attempts and later runs fail the same way [E05]
3. 2026-12-14 00:09:13 `fct_revenue` Downstream task marked upstream_failed; mart_revenue is blocked as well [E14]
4. 2026-12-15 16:48:00 `ingest_rates` Alert A1 raised after 3 of 3 attempts failed in run_20261215_1600 [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: none
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 2445 minutes before the alert
- ingest_rates failed 33 times from 2026-12-14 00:02 to 2026-12-15 16:12. raw_rates, fct_revenue and mart_revenue are stuck at run_20261213_2000, with 11 upstream_failed runs each for fct_revenue and mart_revenue.

## Evidence for each claim
- All 33 ingest_rates error messages are the same HTTP 429 on page 6 of 9 with the 5/min limit. [E05, E17: "33 | 33 | 33"]
- The last good run fetched 9 pages of size 500, and jobs.yaml still has page_size 500, so our request pattern is unchanged. [E05, E13: "total_rows=4200 size=500 pages=9"]
- No commit touching jobs.yaml or partner_api.py landed between the last good run and the first 429. The count was 0, which rules out our own change (S1). [E15: "actual value = 0"]
- 63 successful ingest_rates runs before the first failure finished in under a minute, so the partner allowed faster calling before and the 5/min limit is new. [E16: "actual value = 63"]
- fct_revenue and mart_revenue each have 11 upstream_failed runs since the first failure, while ingest_shipments and ingest_customs keep succeeding. [E14: "mart_revenue | upstream_failed | 11"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | No commit touching jobs.yaml or partner_api.py landed between the last good ingest_rates run (2026-12-13 20:02:29) and the first 429 (2026-12-14 00:02:34), so our call pattern did not change and the partner lowered its limit. | == 0 | 0 | passed |
| P02 | S2 | Before 2026-12-14 the unchanged 9-page ingest_rates run completed in under 60 seconds, so the partner then allowed more than 5 calls a minute. The limit of 5/min is new. | > 0 | 63 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Prediction P01 failed for S1. No commit changed jobs.yaml or partner_api.py between the last good run and the first 429, and page_size stayed at 500 with 9 pages.

## Missing evidence
- Partner-api change notice or response headers showing when the limit was lowered
- Partner-api request logs showing call timing per page
- Any quota agreement with the partner

## Assumptions, not proven
- The partner lowered its limit. This is inferred from our side being unchanged and the 429 header, not seen directly.
- ingest_customs still succeeds on the same partner-api most likely because it needs only 3 pages (1152 rows at size 500), which fits under 5 calls a minute. This was not verified.

## Proposed change (NOT APPLIED)
**Partner-api now enforces 5 requests/min: confirm the limit with the partner and pace ingest_rates** (escalate)

ingest_rates sends 9 page requests in a burst and the 6th is always rejected with HTTP 429 (X-RateLimit-Limit: 5/min). Our call pattern is unchanged (page_size 500, no client throttling or 429 handling in partner_api.py, jobs.yaml untouched). ingest_customs makes a single call per run and still succeeds. The limit is set by the partner, so the partner must confirm or restore it. Until then, ingest_rates must stay within 5 calls per minute.

1. Partner-API owner (whoever holds the sa-partner relationship): contact the partner. Ask whether the limit changed to 5/min around 2026-12-14 00:02, whether it is permanent, and whether a higher quota or a documented larger max page_size is available for our key. Quote the 429 log lines from 2026-12-14 00:02:34 onward.
2. Data platform engineer, in parallel and only if the limit is confirmed or no answer arrives soon: open a small change to ingestion/partner_api.py so load() waits between page requests. Add 'import time' and, in the page loop, sleep about 13 seconds before every page after the first. 9 pages then take about 105 s against the 300 s timeout in jobs.yaml, and the rate stays under 5 per minute. Make the pause a value in jobs.yaml (e.g. min_interval_seconds) so it can be removed when the partner restores the quota.
3. Check first whether ingest_rates and ingest_customs can run at the same time. They share sa-partner and probably the same quota. If so, the paced ingest_rates plus a customs call could still exceed 5/min, so stagger them.
4. After the first successful ingest_rates run, run the data repair below.

Stored data: No partial pages were stored: raw_rates holds only complete runs of 15 rows, and the latest is run_20261213_2000 (E22). Nothing needs deleting. Once ingest_rates succeeds, backfill raw_rates oldest first for the missed windows from run_20261214_0000 to the latest run (run_20261215_1600 and anything later). If the partner API only returns current data, one successful run is enough, so check with the partner. Then rebuild fct_revenue for the same windows in the same order, then mart_revenue. The 11 upstream_failed runs of fct_revenue and mart_revenue need re-running after raw_rates is current. ingest_customs, raw_customs and customs_worklist are not affected.

### Risks
- ingest_customs shares the partner key and quota, so a paced ingest_rates running at the same time could still trigger 429s and break the currently healthy customs job. Mitigation: Stagger the two jobs in the schedule, and check job_runs for ingest_customs after the change.
- If the partner lowers the limit again or the quota is per key across all callers, pacing at 13 s may not be enough. Mitigation: Keep the interval configurable in jobs.yaml and alert on any 429 from partner-api.
- Pacing makes ingest_rates take about 105 s instead of under a minute. A larger total_rows adds more pages and could hit the 300 s timeout. Mitigation: Raise timeout_seconds only if pages x interval approaches 300 s.
- Backfilling several windows at once would burst the API again and trigger more 429s. Mitigation: Run the backfill sequentially with the same pacing, one window at a time.

### Validation
- SELECT MAX(run_id) FROM raw_rates should return run_20261215_1600 or later (it is run_20261213_2000 now).
- SELECT run_id, COUNT(*) FROM raw_rates GROUP BY run_id should show 15 rows for each backfilled run, with no duplicate run_id.
- SELECT state, attempt FROM job_runs WHERE task = 'ingest_rates' ORDER BY started_at DESC LIMIT 1 should return success with attempt 1 and rows_written greater than 0.
- SELECT COUNT(*) FROM logs WHERE message LIKE '%429%' AND ts > <time of the change> should return 0.
- SELECT COUNT(*) FROM job_runs WHERE task IN ('fct_revenue','mart_revenue') AND state = 'upstream_failed' AND started_at > <time of the change> should return 0.

### Rollback
- If ingest_customs starts failing with 429, or ingest_rates still fails after the pacing change, revert the change to partner_api.py and jobs.yaml and wait for the partner's answer.
- If the partner restores a higher limit, remove the pause or set min_interval_seconds to 0.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
