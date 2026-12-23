# final-03: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261215_1600.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (ingest_rates has failed on every run since 2026-12-14 00:01, so raw_rates has had no new data since run_20261213_2000. fct_revenue and mart_revenue are blocked as upstream_failed and are about two days stale.)
- Proposed, not applied: Ask the partner-api owner to confirm or restore the /v2/rates limit, then rebuild raw_rates and the revenue tables

partner-api now enforces 5 calls per minute (X-RateLimit-Limit: 5/min). ingest_rates needs 9 sequential page calls per run, so the 6th call is rejected with 429 on every attempt. Our call pattern and page_size did not change. The partner-side limit appears to have dropped between the last successful run (2026-12-13 20:02) and the first failure (2026-12-14 00:02). ingest_customs makes only 4 calls and keeps succeeding.

## Root cause
The partner API now enforces X-RateLimit-Limit: 5/min on /v2/rates. ingest_rates makes 9 unthrottled page calls per run (4200 rows, size 500), so page 6 gets HTTP 429. Our code and config did not change the call volume.

Component: `partner-api`, time: 2026-12-14 00:02:34 UTC

## Causal chain
1. 2026-12-14 00:02:34 `ingest_rates` First 429 from partner-api on page 6 of 9 after the same 9-page pattern had succeeded on 2026-12-13 20:01:53 [E11]
2. 2026-12-15 16:48:00 `ingest_rates` All 3 attempts of run_20261215_1600 failed, raising alert A1 [E01]
3. 2026-12-15 16:48:00 `fct_revenue` fct_revenue and mart_revenue were marked upstream_failed in the same run [E03]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: none
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 2445 minutes before the alert
- ingest_rates has failed 33 times since 2026-12-14 00:01. raw_rates, fct_revenue and mart_revenue are stuck at run_20261213_2000, while other tables are current to 2026-12-15 16:00.

## Evidence for each claim
- The last successful ingest_rates run made 9 page calls at size 500, the same pattern as the failing runs. [E11: "total_rows=4200 size=500 pages=9"]
- The 429 is returned on page 6 of 9 and the response states a limit of 5 per minute, which matches a 5-call allowance. [E11: "page 6 of 9 (X-RateLimit-Limit: 5/min)"]
- ingest_customs uses the same API but needs only 4 pages, under the limit, and keeps succeeding. [E17, E10: "pages=4"]
- page_size is still 500 for ingest_rates, and the recent partner_api.py commit only added a comment line. Our side did not raise the call count. [E07, E18: "page_size: 500"]
- A past incident, PI-101, shows the earlier partner limit was 60 per minute. The current limit of 5/min is therefore much lower. [E12: "limit of 60 per minute"]
- The failure blocks the revenue chain, which is stale since run_20261213_2000. [E03: "ingest_rates failed x3"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Before 2026-12-14 every ingest_rates request log shows pages=9, so call volume per run did not change before the failures began. | == 0 | 0 | passed |
| P02 | S2 | Every HTTP 429 error from ingest_rates fails on page 6 of 9, as expected when 5 calls per minute are allowed and the 6th call is rejected. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Every ingest_rates request logged before 2026-12-14 already had pages=9 (P01 returned 0 non-9 rows). jobs.yaml still has page_size 500 and no commit changed it, so our own call volume did not rise.

## Missing evidence
- Partner notice or changelog about the rate-limit change
- Earlier partner-api response headers showing the previous limit
- The exact time the partner changed the limit

## Assumptions, not proven
- The partner lowered its limit between 2026-12-13 20:02 and 2026-12-14 00:01, because no code or config change explains the 429
- The client has no throttling or backoff, as seen in partner_api.py

## Proposed change (NOT APPLIED)
**Ask the partner-api owner to confirm or restore the /v2/rates limit, then rebuild raw_rates and the revenue tables** (escalate)

partner-api now returns X-RateLimit-Limit: 5/min on /v2/rates. ingest_rates needs 9 sequential calls (4200 rows at page_size 500), so page 6 gets HTTP 429 on every attempt. partner_api.py and jobs.yaml show no call-pattern change on our side: page_size is 500 and there is no throttle. The first failure is 2026-12-14 00:02, right after the last success at 2026-12-13 20:02. ingest_customs makes only 4 calls and still succeeds. Whether the limit is permanent decides whether we need a code change, and only the partner can tell us that.

1. Data platform owner: contact the partner-api owner today. Tell them that /v2/rates now returns 429 with X-RateLimit-Limit: 5/min for sa-partner, with the first failure at 2026-12-14 00:02 and the last success at 2026-12-13 20:02.
2. Ask them three things: (a) was the limit change intentional, (b) can the previous limit be restored or raised for sa-partner to at least 10 calls/min, so the 9-page run fits with margin, and (c) is there a bulk or larger-page_size option for /v2/rates.
3. While waiting, do not raise retries or the timeout on ingest_rates. The retries only add 429s. Note that ingest_customs uses 4 of the 5 allowed calls per minute, so it has little headroom if customs volume grows.
4. If the partner confirms 5/min is permanent, come back with a follow-up proposal. It would be a small change in repo/ingestion/partner_api.py that waits about 12 seconds between page calls, or reads the Retry-After header on 429. The 9 pages would then take about 2 minutes, which fits the 300 s timeout_seconds of ingest_rates. Alternatively, move to a larger page_size if the partner allows it.
5. Once calls succeed again (a manual ingest_rates run finishes without 429), run the data repair below.

Stored data: Rebuild in this order after ingest_rates succeeds: 1) raw_rates: reload the missing window after run_20261213_2000 (every run since 2026-12-14 00:00 up to the latest). If the partner only serves current data, one successful run is enough, but confirm with the partner that past rates can be backfilled. 2) fct_revenue for the same window. 3) mart_revenue for the same window. 4) Refresh finance_report last. Other tables are current to 2026-12-15 16:00 and need no rebuild. Delete any partial raw_rates rows from failed runs for the window before reloading, because the load appends per run_id and could duplicate pages 1-5.

### Risks
- The partner keeps 5/min and no one acts, so raw_rates, fct_revenue, mart_revenue and finance_report stay stale at run_20261213_2000 and the gap grows daily. Mitigation: Set a deadline for the partner's answer. If there is none by then, submit the throttle change in partner_api.py as the next proposal.
- A reload after the limit is fixed could duplicate partial pages from failed runs (pages 1-5 are appended before page 6 fails). Mitigation: Check raw_rates for rows with failed run_ids and remove them before the rebuild. Verify the row count after the reload.
- ingest_customs, with 4 calls per run, shares the 5/min limit and could start failing if its volume grows or if it runs close in time to ingest_rates. Mitigation: Ask the partner whether the limit is per account or per endpoint, and avoid scheduling the two jobs in the same minute.

### Validation
- After the partner change, a manual ingest_rates run finishes with status success and no 429 in its logs.
- SELECT count(*) FROM raw_rates WHERE run_id = '<new run_id>' returns 4200, or the current total_rows reported by the partner.
- SELECT max(run_id) FROM raw_rates is later than run_20261213_2000. fct_revenue and mart_revenue show the same latest run_id.
- SELECT run_id, count(*) FROM raw_rates GROUP BY run_id HAVING count(*) > 4200 returns 0 rows, which means no duplicates from partial runs.
- Alert A1 stays quiet over the next 3 scheduled ingest_rates runs.

### Rollback
- No code or config is changed by this proposal, so there is nothing to undo.
- If a data rebuild produces duplicates or wrong counts, delete the reloaded run_ids from raw_rates and rebuild from the last good run, run_20261213_2000.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
