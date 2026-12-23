# inc-06: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261211_1600.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (ingest_rates has failed on every attempt since the 12:00 run, so the rates table and the revenue tables built from it have had no new data since the 08:00 run. The failure will keep repeating on every 4-hourly run until the config is changed.)
- Proposed, not applied: Restore ingest_rates page_size to 500 in config/jobs.yaml

Commit 27f0da5 cut page_size for ingest_rates from 500 to 50 in config/jobs.yaml at 10:50. One run now needs 84 requests instead of 9, and the partner API allows 60 per minute, so it returns 429 on page 61. The 12:00 run was the first to use the new setting and every attempt since has failed. Downstream fct_revenue and mart_revenue are blocked as upstream_failed.

## Root cause
Commit 27f0da5 'rates: smaller pages to save memory' changed ingest_rates page_size from 500 to 50 in config/jobs.yaml. This multiplied the page requests per run beyond the partner-api rate limit, and partner_api.py has no throttling or backoff.

Component: `config/jobs.yaml (ingest_rates)`, time: 2026-12-11 10:50:00 UTC

## Causal chain
1. 2026-12-11 10:50:00 `ingest_rates` Commit 27f0da5 reduced page_size for ingest_rates in config/jobs.yaml from 500 to 50 [E07]
2. 2026-12-11 12:01:53 `ingest_rates` The first run after the change requested 84 pages instead of 9 [E08]
3. 2026-12-11 12:02:40 `ingest_rates` partner-api returned 429 on page 61, over the 60/min limit; retries failed the same way [E08]
4. 2026-12-11 16:12:34 `ingest_rates` The 16:00 run also failed 3 of 3 attempts, which raised the alert [E01]
5. 2026-12-11 16:12:34 `fct_revenue` fct_revenue and mart_revenue were skipped as upstream_failed [E03]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: partner-api
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 358 minutes before the alert
- ingest_rates failed 3 of 3 attempts in both run_20261211_1200 and run_20261211_1600 and wrote 0 rows, against 15 rows on every successful run. fct_revenue and mart_revenue are upstream_failed for the 16:00 run, and raw_rates, fct_revenue and mart_revenue are stuck at run_20261211_0800.

## Evidence for each claim
- Before the change a run fetched 4200 rows in 9 pages of size 500 and succeeded. [E08: "size=500 pages=9"]
- After the change a run needs 84 pages of size 50, and the partner rejects page 61 with 429 under a 60/min limit. [E08: "X-RateLimit-Limit: 60/min"]
- The client fetches pages in a loop based on page_size with no rate pacing or retry delay, so more pages means more calls per minute. [E12: "pages = math.ceil(total_rows / cfg["page_size"])"]
- ingest_customs also calls partner-api with the same account but keeps page_size 500, and no other job or log line shows a 429 or a failure after 12:00. [E09, E10: "actual value = 0"]
- Every ingest_rates attempt before the 10:50 commit succeeded and every attempt after it failed, so the failures start exactly at the first run with the new setting. [E11: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | After 2026-12-11 12:00, no task other than ingest_rates is in state failed, and no non-ingest_rates log line mentions HTTP 429. Only the job whose page size was changed is throttled. | == 0 | 0 | passed |
| P02 | S1 | Every ingest_rates attempt started before the 2026-12-11 10:50 page_size commit succeeded, and every attempt started after it failed, so the failures begin exactly with the first run that used the new page size. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A partner-side limit change or outage would also hit ingest_customs and other jobs, but no other job failed and no other component logged a 429 (P01). The failures also start exactly at the first run after the config commit (P02).

## Missing evidence
- Partner API documentation or logs confirming how the 60/min limit is counted (per account or per client, sliding or fixed window)
- Confirmation that fct_revenue and mart_revenue were also blocked in the 12:00 run, since the first scan only lists the 16:00 run
- The memory problem that motivated the page size change, and whether it was real

## Assumptions, not proven
- The 60/min limit applies to sa-partner calls as a whole and the 61st request within a minute triggers the 429
- Reverting page_size to 500 or adding pacing would restore the run, which was not tested

## Proposed change (NOT APPLIED)
**Restore ingest_rates page_size to 500 in config/jobs.yaml** (config_change)

Commit 27f0da5 cut page_size from 500 to 50. A run then needs 84 requests instead of 9, which exceeds the partner-api limit of 60 per minute, so page 61 gets HTTP 429 and every retry fails the same way. Restoring page_size to 500 brings a run back to about 9 requests, well under the limit. This is the only harmful line in the commit, and the commit changes nothing else. ingest_customs already runs with page_size 500 and is not affected.

```diff
--- a/repo/config/jobs.yaml
+++ b/repo/config/jobs.yaml
@@ -12,7 +12,7 @@
 ingest_rates:
   service_account: sa-partner
   source: partner-api
-  page_size: 50
+  page_size: 500
   timeout_seconds: 300
 ingest_customs:
   service_account: sa-partner
```


Stored data: After the fix is deployed, rerun ingest_rates for the failed windows run_20261211_1200 and run_20261211_1600, plus any later window that failed, oldest first. Once raw_rates has loaded, rebuild fct_revenue for the same windows, oldest first, and then mart_revenue. finance_report reads from mart_revenue, so refresh it last. Today, raw_rates, fct_revenue and mart_revenue are stuck at run_20261211_0800.

### Risks
- The commit reduced page_size to save memory on the ingest_rates worker. Going back to 500 could bring back the memory pressure that motivated the change. Mitigation: This setting ran without incident up to the 08:00 run. Watch worker memory on the first rerun. If memory is a real problem, fix it separately by raising the worker size or adding throttling and backoff in partner_api.py, not by shrinking pages.
- The edit matches on a newline. If the file uses CRLF line endings, the find text may not match. Mitigation: Check that the edit matches exactly once. Otherwise change the single line 'page_size: 50' under ingest_rates by hand.
- Rerunning several backlogged windows in a row could hit the 60 per minute limit, because the platform has no throttling. Mitigation: Run the windows one after another, not in parallel. Each run needs about 9 requests.

### Validation
- In repo/config/jobs.yaml, ingest_rates shows page_size: 500, and ingest_customs is still 500.
- The rerun log for ingest_rates shows 'size=500 pages=9' and no HTTP 429.
- The rerun ingest_rates writes 15 rows, the same as every successful run before 12:00.
- raw_rates, fct_revenue and mart_revenue show the latest run_id as the rerun window and no longer run_20261211_0800.
- fct_revenue and mart_revenue no longer show upstream_failed for the rerun windows.

### Rollback
- If a rerun fails with an out-of-memory error, set page_size back to 500 only after the worker size has been increased, or raise the worker size first. Do not go back to 50 without throttling, because it fails again at 84 requests.
- If the rerun still gets 429 at page_size 500, stop and escalate to the partner-api owner to check whether their rate limit changed.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
