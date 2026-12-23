# final-02: Real incident

- Signal: fct_revenue was skipped again in run_20261208_1200.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (Revenue tables have had no refresh since run_20261207_0400, and every run since then fails at ingest_rates. The failure is persistent, not transient.)
- Proposed, not applied: Escalate to partner-api owner: /v2/rates returns HTTP 410 Gone since 2026-12-07 08:02

The partner-api answers HTTP 410 Gone on /v2/rates, so ingest_rates has failed on every attempt since 2026-12-07 08:02. fct_revenue and mart_revenue are skipped as upstream_failed and have not refreshed since run_20261207_0400. No ingestion code changed in that window, and ingest_customs, which uses the same client, still succeeds, so the endpoint appears to have been retired on the partner side.

## Root cause
The partner-api began returning HTTP 410 Gone for /v2/rates, which our client still calls. No code or config change on our side explains it.

Component: `partner-api /v2/rates (called by ingest_rates)`, time: 2026-12-07 08:02:19 UTC

## Causal chain
1. 2026-12-07 08:02:19 `ingest_rates` The first HTTP 410 Gone from partner-api /v2/rates is logged. [E09]
2. 2026-12-08 12:11:50 `ingest_rates` Runs keep failing, so no new raw_rates rows are written. [E10]
3. 2026-12-08 12:48:00 `fct_revenue` fct_revenue and mart_revenue are marked upstream_failed in run_20261208_1200, and the alert is raised. [E03, E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: ingest_shipments, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 1725 minutes before the alert
- fct_revenue and mart_revenue have had no refresh since run_20261207_0400. ingest_rates has 24 failed runs from 2026-12-07 08:01:50 to 2026-12-08 12:11:50, and run_20261208_1200 skipped fct_revenue and mart_revenue. Shipment and scan tables are not affected.

## Evidence for each claim
- ingest_rates logged 24 errors, all HTTP 410 Gone from partner-api /v2/rates, between 2026-12-07 08:02:19 and 2026-12-08 12:12:55. [E09: "Attempt 1 failed: HTTP 410 Gone from partner-api: /v2/rates"]
- ingest_rates succeeded in 8 runs up to 2026-12-07 04:01:50 and has failed in every run since 2026-12-07 08:01:50. [E10: "ingest_rates | success | 2026-12-06 00:01:50 | 2026-12-07 04:01:50 | 8"]
- No commit touched ingestion code between the last good run and the first failure, so our own change is not the cause. [E13: "actual value = 0"]
- ingest_customs, which uses the same partner_api client, has no failed runs after 2026-12-07 08:00, so only the rates endpoint is affected. [E15: "actual value = 0"]
- fct_revenue and mart_revenue are skipped as upstream_failed in run_20261208_1200, and their newest data is run_20261207_0400. [E03: "fct_revenue upstream_failed x1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No commit touched partner_api.py or the ingestion code between the last successful ingest_rates run (2026-12-07 04:01) and the first failure (08:01), so the break came from outside. | == 0 | 0 | passed |
| P02 | S1 | Every ingest_rates error since the first failure is an HTTP 410 from /v2/rates, with no other error type such as 429 or 5xx. | == 0 | 0 | passed |
| P03 | S1 | Only the rates endpoint is affected: ingest_customs, which uses the same partner_api client on /v2/customs, has no failed runs after 2026-12-07 08:00. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: No commit touched ingestion files between the last successful run and the first failure (P01 returned 0). The only jobs.yaml commit in that window, a9c5105, added a comment line. The errors are all 410, and ingest_customs through the same client is healthy.
- S0: Data is genuinely stale: the revenue tables are two days behind and jobs fail on every run, so this is not a false alarm.

## Missing evidence
- Partner-api response body or deprecation notice for /v2/rates, and the replacement endpoint or version
- Partner communication confirming when /v2/rates was retired
- The raw HTTP response headers from the failing calls

## Assumptions, not proven
- The 410 reflects a partner-side endpoint retirement, because no ingestion commit or config change coincides with the first failure.
- The /v2/rates path in partner_api.py is unchanged since the last successful run.

## Proposed change (NOT APPLIED)
**Escalate to partner-api owner: /v2/rates returns HTTP 410 Gone since 2026-12-07 08:02** (escalate)

The cause is outside our systems. Every ingest_rates attempt since 2026-12-07 08:02:19 gets HTTP 410 Gone on /v2/rates, while ingest_customs, which uses the same client and service account (sa-partner), still succeeds on /v2/customs (run_20261208_1200: rows_written=12). No commit touched ingestion/partner_api.py or the ingest_rates entry in config/jobs.yaml in that window, and our call pattern is unchanged (page_size 500, 9 pages for 4200 rows). The failing logs do not name a replacement endpoint, so changing the client path now would be a guess. The partner must confirm the new endpoint or version, or restore the old one. Until then fct_revenue and mart_revenue stay skipped as upstream_failed.

1. Data-platform owner: contact the partner-api owner and report that GET /v2/rates has returned HTTP 410 Gone since 2026-12-07 08:02:19, while /v2/customs still works with the same credentials. Include the sample error 'Attempt 1 failed: HTTP 410 Gone from partner-api: /v2/rates'.
2. Ask the partner three things: (1) was /v2/rates retired on purpose, (2) what is the supported replacement endpoint or version, with its path, parameters, response fields and page-size and rate limits (the earlier incident PI-101 showed a limit of 60 calls per minute), (3) can the old endpoint be restored temporarily while we migrate.
3. Tell finance_report and customs_worklist consumers that revenue data is stale since run_20261207_0400, so nobody uses it as current.
4. Once the partner answers: if the old endpoint is restored, change nothing in code and rerun the pipeline (see data_repair). If a new endpoint is given, send a follow-up proposal with a code_change to the path and fields in partner_api.py, checked against the partner's documented limits, because the client builds the path as f"/v2/{resource}" for both rates and customs and an edit must not break customs.
5. Do not change retry counts or page_size in config/jobs.yaml while waiting. A 410 is permanent, so retries will not help, and a smaller page_size raises calls per run toward the partner's rate limit.

Stored data: No wrong rows are stored, but raw_rates has had no new rows since run_20261207_0400, and fct_revenue and mart_revenue have not refreshed since then. After ingest_rates works again, rebuild in this order: (1) ingest_rates, covering the missed windows from run_20261207_0800 through the latest run, if the partner API can return past data. Otherwise take one full pull and ask the partner whether the data for the gap can be backfilled. (2) fct_revenue for the same windows. (3) mart_revenue for the same windows. Do not rebuild fct_revenue or mart_revenue before raw_rates is complete, or they will be built from missing data again.

### Risks
- The partner may not offer backfill, so rates for 2026-12-07 08:00 to the recovery time may stay missing and revenue for that period may be understated. Mitigation: Ask the partner for historical access in the first message. Compare the rebuilt fct_revenue row counts per window with earlier days before releasing the mart.
- The replacement endpoint may use different paging, field names or rate limits, so a quick client fix could break ingest_customs, which shares partner_api.py, or hit the 60 calls per minute limit. Mitigation: Wait for the documented contract. Keep the fix separate per resource and test it with a small run first.
- Waiting leaves finance_report stale for longer, and it is already stale for about a day and a half. Mitigation: Notify the consumers now and escalate with a clear request for a date.

### Validation
- After the partner fix, ingest_rates succeeds: job_runs shows status 'success' for ingest_rates in the next run, and logs show 'GET /v2/rates total_rows=4200 size=500 pages=9' with no 'HTTP 410'.
- SELECT max(ts) or the load time on raw_rates is newer than 2026-12-07 04:00, with new rows written by the latest run.
- fct_revenue and mart_revenue are no longer upstream_failed and have a refresh time after the ingest_rates success.
- ingest_customs still succeeds with rows_written=12 after any client change.

### Rollback
- No change is applied by this proposal, so nothing needs undoing.
- If a later client change is made for a new endpoint and ingest_customs or ingest_rates fails, revert that commit and restore the current partner_api.py at once.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
