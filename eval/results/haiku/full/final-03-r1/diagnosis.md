# final-03: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261215_1600.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (raw_rates and fct_revenue have had no new run since run_20261213_2000, and ingest_rates has written 0 rows in every run since 2026-12-14, so rates-based revenue data is stale.)
- Proposed, not applied: Pace partner page requests to stay under 5 per minute

Partner-api began returning HTTP 429 with X-RateLimit-Limit 5/min on page 6 of 9 for the rates feed at 2026-12-14 00:02:34. Every ingest_rates run since then has failed, so raw_rates and fct_revenue have no data after run_20261213_2000. Customs on the same partner-api is unaffected.

## Root cause
Partner-api began enforcing a 5/min limit on the rates feed at page 6 of 9. Our rates pull still makes the same 9 pages per run (pages=9), so the change is on the partner side.

Component: `partner-api`, time: 2026-12-14 00:02:34 UTC

## Causal chain
1. 2026-12-13 20:02:29 `ingest_rates` Last successful rates run, all 9 pages fetched, 15 rows written [E18]
2. 2026-12-14 00:02:34 `partner-api` Rates pull returns 429 on page 6 of 9 with limit 5/min [E18]
3. 2026-12-14 00:02:34 `raw_rates` No new rates run lands after run_20261213_2000, so raw_rates goes stale [E23, E25]
4. 2026-12-15 16:12:46 `mart_revenue` Run_20261215_1600 attempt 3 fails with the same 429, and upstream_failed cascades to fct_revenue and mart_revenue [E05, E06]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: none
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 2445 minutes before the alert
- ingest_rates: 33 failed attempts since 2026-12-14 00:02, 0 successful runs; raw_rates and fct_revenue have no rows after run_20261213_2000; mart_revenue is upstream_failed in run_20261215_1600.

## Evidence for each claim
- Our rates call count did not rise: the GET line still shows pages=9 on the 2026-12-13 20:01:53 run. [E18: "GET /v2/rates total_rows=4200 size=500 pages=9"]
- mart_hub_sla has 5 rows for run_20261215_1600, so it is unaffected by the rates stall. [E34: "run_20261215_1600 | 5"]
- Every ingest_rates run from 2026-12-14 has rows_written 0. [E15: "run_20261214_0000 | failed | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | If our code raised the rates call count, the number of rates GET lines per run after 2026-12-14 00:00 is higher than before. I expect the count to differ from the same count before the change. | > 12 | 0 | failed |
| P02 | S1 | If the partner lowered the limit, the 429 appears only on rates calls, and customs calls to the same partner-api in the same window succeed. Customs runs with no error after 2026-12-14 00:00. | == 0 | 0 | passed |
| P03 | S1 | If the partner lowered the limit at 2026-12-14 00:00, every rates run from that time fails with a 429 on page 6, and no rates run from that time succeeds. | == 0 | 0 | passed |
| P04 | S1 | If the partner lowered the limit at 2026-12-14, the 2026-12-13 20:00 rates run got all 9 pages without a 429, so no 429 appears in logs before 2026-12-14 00:00. | == 0 | 0 | passed |
| P05 | S1 | If the partner lowered the limit at the boundary, customs runs in the same window before 2026-12-14 00:00 have no 429 and customs runs after it still have none, so the number of customs 429 lines across the whole window is zero. | == 0 | 0 | passed |
| P06 | S1 | If the partner lowered the rates limit at the boundary, raw_rates has no run_id from 2026-12-14 onward, so the count of raw_rates rows with run_id at or after run_20261214_0000 is zero. | == 0 | 0 | passed |
| P07 | S1 | If the partner limit change hit only the rates feed, customs runs in the same window have zero rows-written failures, so the count of failed customs job runs from 2026-12-14 onward is zero. | == 0 | 0 | passed |
| P08 | S1 | If the rates feed stopped at run_20261213_2000, fct_revenue gets no run_id at or after run_20261214_0000, so the count of fct_revenue rows with run_id at or after run_20261214_0000 is zero. | == 0 | 0 | passed |
| P09 | S1 | If the rates feed stopped at run_20261213_2000 because of the partner limit, mart_revenue has no run_id at or after run_20261214_0000, so the count of mart_revenue rows with run_id at or after run_20261214_0000 is zero. | == 0 | 0 | passed |
| P10 | S1 | If the rates feed stopped at run_20261213_2000 because of the partner limit, mart_hub_sla is unaffected by rates, so its newest run_id is still run_20261215_1600 and rows exist for run_20261215_1600. | > 0 | 5 | passed |
| P11 | S1 | If the rates stall is confined to raw_rates, mart_hub_sla has rows for run_20261215_1600 with a positive count, which I expect to be greater than 0. | > 0 | 5 | passed (not counted) |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 3 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 9 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: P01 failed: rates GET lines after 2026-12-14 are not above 12, so our call count did not rise.

## Missing evidence
- Partner-side notice or changelog for the rate limit change
- Partner response headers for Retry-After or the changed limit history

## Assumptions, not proven
- The partner changed the limit at the boundary, since no code or config change in our repo lines up with it.
- No other source fills raw_rates for the missing runs.

## Proposed change (NOT APPLIED)
**Pace partner page requests to stay under 5 per minute** (code_change)

Partner-api now allows 5 requests per minute on /v2/rates. partner_api.load fires all pages back to back (9 for rates), so page 6 gets 429 every run. A 13-second gap before each page after the first keeps 9 pages under the limit (about 104s, inside the 300s timeout) without changing the page count or the data pulled.

```diff
--- a/repo/ingestion/partner_api.py
+++ b/repo/ingestion/partner_api.py
@@ -1,5 +1,6 @@
 """Rates and customs status from the partner API."""
 import math
+import time
 from ingestion.common import config, http, warehouse
 
 
@@ -7,6 +8,8 @@
     cfg = config("jobs.yaml")[f"ingest_{resource}"]
     pages = math.ceil(total_rows / cfg["page_size"])
     for page in range(1, pages + 1):
+        if page > 1:
+            time.sleep(13)
         r = http.get(f"/v2/{resource}", params={"page": page, "size": cfg["page_size"]})
         r.raise_for_status()
         warehouse.append(f"raw_{resource}", r.json(), run_id=run_id)
```


Stored data: After ingest_rates succeeds, rerun it for every missing run from run_20261214 to the present, then rebuild fct_revenue and mart_revenue for the same windows, oldest first. Confirm the exact run list in job_runs before rerunning. Nothing is stored for those windows yet, so no deletes are needed.

### Risks
- customs and rates share the sa-partner key and this loader, so the customs run also gets about 100 seconds slower and may overlap a rates run and exceed 5/min together. Mitigation: Do not schedule ingest_customs and ingest_rates in the same minute, and check that the customs run still finishes under its 300-second timeout.
- if the partner's limit is per client, or lower than 5/min, pacing alone will still fail, and the 429 response has no retry logic. Mitigation: Ask the partner to confirm the limit and the window. If the 429 persists, escalate to the partner for a higher quota or a batch endpoint, and add Retry-After handling in a separate change.
- a 5-minute pull on a shared host may run into the 300-second timeout if the partner slows down. Mitigation: Watch the first run's duration in job_runs. If it nears 300s, raise the timeout in jobs.yaml for ingest_rates first, not the sleep.

### Validation
- Run ingest_rates once manually. Expect status finished, rows_written greater than 0, and 9 HTTP 200 responses for the run with no 429 in logs/composer.jsonl. Elapsed time should be about 110 seconds.
- SELECT COUNT(DISTINCT run_id) FROM raw_rates WHERE run_id > 'run_20261213_2000' should return at least 1 after the first successful run.
- Check that ingest_customs still completes with rows_written unchanged from its last successful run.

### Rollback
- Revert the two edits to repo/ingestion/partner_api.py (remove 'import time' and the 'if page > 1: time.sleep(13)' lines). Do this only if the partner raises the limit above 9 pages per run, or if pacing causes timeouts, because the 429 returns once the old code is back.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
