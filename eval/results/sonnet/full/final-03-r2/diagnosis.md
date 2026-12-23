# final-03: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261215_1600.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (ingest_rates has failed in every run since 2026-12-14 00:01, so raw_rates is stale and fct_revenue and mart_revenue are blocked with upstream_failed. The fault is persistent and retries do not help.)
- Proposed, not applied: Ask the partner API owner to confirm or raise the 5/min limit on /v2/rates for sa-partner

The partner API now answers HTTP 429 once the 6th page request arrives within a minute, and it advertises a limit of 5/min. ingest_rates makes 9 page calls per run, unchanged and unthrottled, so every run since 2026-12-14 00:01 fails. ingest_customs makes only 4 calls and still succeeds. No change on our side explains it, because the only partner_api.py commit is comment-only.

## Root cause
The partner API enforces X-RateLimit-Limit: 5/min. ingest_rates makes 9 page calls per run (page_size 500, unchanged), so page 6 gets HTTP 429 in every attempt.

Component: `partner-api (rate limit on /v2/rates)`, time: 2026-12-14 00:02:34 UTC

## Causal chain
1. 2026-12-14 00:02:34 `ingest_rates` First 429 on page 6 of 9 with the partner API limit shown as 5/min. The last good run at 2026-12-13 20:01 had made all 9 calls. [E10]
2. 2026-12-14 00:07:34 `ingest_rates` Attempt 2 fails the same way, so retries do not recover the run [E10]
3. 2026-12-15 16:01:50 `raw_rates` raw_rates stays at run_20261213_2000 because ingest_rates is its upstream, so fct_revenue is upstream_failed [E19, E03]
4. 2026-12-15 16:48:00 `ingest_rates` Alert A1 is raised for the 3 of 3 failed attempts in run_20261215_1600 [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: none
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 2445 minutes before the alert
- ingest_rates has failed in every run from run_20261214_0000 through run_20261215_1600, with 3 attempts each and 0 rows written. raw_rates, fct_revenue and mart_revenue have no data after run_20261213_2000.

## Evidence for each claim
- ingest_rates has failed in every run since 2026-12-14 00:01, and the last success was run_20261213_2000 [E09: "run_20261213_2000"]
- Our call volume did not change: the run still needs 9 pages of size 500, and the config still has page_size 500 [E10, E08: "page_size: 500"]
- ingest_customs uses the same partner API with 4 pages per run, stays under the 5/min limit, and logs no errors [E13, E18: "pages=4"]
- The only recent partner_api.py commit adds a comment and cannot change the call count [E11: "# todo 31: add tracing"]
- The earlier incident PI-101 had a limit of 60 per minute, while the log now shows 5/min [E15, E10: "limit of 60 per minute"]
- raw_rates sits directly downstream of ingest_rates and partner-api, and is stuck at run_20261213_2000 together with fct_revenue and mart_revenue [E19, E03: "newest run_id is run_20261213_2000"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Our call volume did not change: every logged GET /v2/rates line shows the same page count, so only one distinct pages value exists. | == 1 | 1 | passed |
| P02 | S1 | ingest_customs makes only 4 calls per run, under the 5/min limit, so it has no ERROR log lines at all. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Every logged GET /v2/rates line shows the same page count (1 distinct value, prediction P01). The only partner_api.py commit 66bfc11 is comment-only, and jobs.yaml still has page_size 500.

## Missing evidence
- Partner notice or changelog showing when the rate limit was lowered
- Response headers from the last successful run to confirm the earlier limit
- Whether the partner's 5/min limit is intended to be permanent

## Assumptions, not proven
- The partner lowered its limit between 2026-12-13 20:02 and 2026-12-14 00:02. This is inferred from the 429 header and incident PI-101, not seen in a partner record.
- The 5/min limit applies per client or account, and both rates and customs use the sa-partner account.

## Proposed change (NOT APPLIED)
**Ask the partner API owner to confirm or raise the 5/min limit on /v2/rates for sa-partner** (escalate)

The partner API now returns HTTP 429 on page 6 and advertises X-RateLimit-Limit: 5/min. ingest_rates needs 9 page calls per run (page_size 500, unchanged in jobs.yaml), so every attempt fails. partner_api.py loads pages in a tight loop with no pacing, and its only recent commit is comment-only, so nothing on our side caused this. ingest_customs needs only 4 calls and still succeeds. The fix is a decision by the partner: raise the limit back to at least 9 calls/min, or tell us it is permanent so we can plan a paced client.

1. Platform on-call: contact the partner API owner today. Report that /v2/rates returns 429 on the 6th request within a minute since 2026-12-14 00:02, with X-RateLimit-Limit: 5/min, and that our run_20261214_0000 through run_20261215_1600 all failed. Ask whether the limit change was intended.
2. Ask the partner to restore a limit of at least 9 calls/min for sa-partner on /v2/rates (we need 9 per run, and ingest_customs adds 4). If the limit is permanent, ask for a larger page_size maximum or a bulk endpoint and a written statement of the quota.
3. Data platform owner: if the limit is confirmed permanent, open a separate change to pace calls in ingestion/partner_api.py, about 12 s between requests. 9 pages is about 100 s, inside the 300 s timeout_seconds of ingest_rates. Make sure ingest_customs does not run at the same time on the same quota. Do not do this before the partner answers, because pacing against a limit that may be restored adds delay for nothing.
4. After the partner confirms the new limit, trigger one manual run of ingest_rates and check the result before starting the backfill.
5. Tell finance_report and customs_worklist owners that revenue data is stale since run_20261213_2000 until the backfill is done.

Stored data: No wrong rows are stored, but raw_rates has no data after run_20261213_2000, so windows are missing. After the partner fixes the limit, rebuild in this order, oldest window first: (1) ingest_rates for run_20261214_0000 through the latest failed run (at least run_20261215_1600), one window at a time so each stays under the limit; (2) raw_rates is filled by those runs; (3) fct_revenue for the same windows; (4) mart_revenue; (5) refresh finance_report. Do not start the downstream rebuild until raw_rates holds all windows.

### Risks
- A backfill makes 9 calls per window and can hit the same 429 again if windows run back to back or together with ingest_customs. Mitigation: Run windows one at a time with at least a minute between them, and keep ingest_customs paused or scheduled apart during the backfill.
- The partner may not restore the limit, so the failures continue and revenue stays stale. Mitigation: Set a deadline for the partner's answer. If there is none, prepare the paced-client change of about 12 s between calls.
- Downstream fct_revenue and mart_revenue were upstream_failed, and finance_report may show stale numbers in the meantime. Mitigation: Warn the finance_report owners now and rebuild downstream only after raw_rates is complete.

### Validation
- After the partner change, a manual ingest_rates run succeeds on attempt 1 and the log has no 'HTTP 429' line; expect 9 of 9 pages loaded.
- SELECT count(*) FROM raw_rates WHERE run_id = '<new run id>' returns a value greater than 0 (it was 0 for every run from run_20261214_0000).
- SELECT max(run_id) FROM raw_rates is no longer run_20261213_2000 and shows every backfilled window.
- fct_revenue and mart_revenue have rows for the backfilled windows, and job_runs shows no upstream_failed for fct_revenue.

### Rollback
- No change is applied on our side, so there is nothing to undo.
- If the backfill triggers new 429s, stop it, wait at least a minute and rerun the remaining windows one at a time.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
