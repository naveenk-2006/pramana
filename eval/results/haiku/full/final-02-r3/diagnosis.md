# final-02: Real incident

- Signal: fct_revenue was skipped again in run_20261208_1200.
- Confidence: **MEDIUM**
- Domain: API, rate limit or dependency
- Severity: high (fct_revenue has produced no output since run_20261207_0400, and mart_revenue and finance_report depend on it. No freshness check covers fct_revenue or raw_rates.)
- Proposed, not applied: Partner retired /v2/rates: get the replacement endpoint, then repoint ingest_rates and rebuild

The partner API returned HTTP 410 Gone for /v2/rates after the Sunset time announced in its response header, 2026-12-07 08:00 GMT. ingest_rates has failed on every run since, so raw_rates has not been updated and fct_revenue and mart_revenue are upstream_failed. Customs ingestion on the same partner API still succeeds.

## Root cause
Partner retired /v2/rates at the Sunset time announced in its response header; our unchanged client still calls /v2/rates and gets 410 Gone.

Component: `partner-api`, time: 2026-12-07 08:00:00 UTC

## Causal chain
1. 2026-12-06 20:01:35 `partner-api` Partner response header announces Sunset for /v2/rates at 2026-12-07 08:00 GMT [E12]
2. 2026-12-07 08:02:19 `ingest_rates` First attempt fails with HTTP 410 Gone on /v2/rates [E12]
3. 2026-12-07 08:01:50 `raw_rates` Last successful load is run_20261207_0400; raw_rates has no rows after it [E20]
4. 2026-12-07 08:08:51 `fct_revenue` fct_revenue run is upstream_failed and writes no output [E11]
5. 2026-12-08 12:08:46 `fct_revenue` Signal: fct_revenue skipped in run_20261208_1200 [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: ingest_shipments, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 1728 minutes before the alert
- fct_revenue has been skipped for every run from 2026-12-07 08:00 to 2026-12-08 12:00 (9 runs). Downstream mart_revenue is also upstream_failed. raw_rates is frozen at 1320 rows from run_20261207_0400.

## Evidence for each claim
- Every ingest_rates run since 2026-12-07 08:01 has failed with HTTP 410 Gone on /v2/rates. [E07, E08: "Attempt 3 failed: HTTP 410 Gone from partner-api: /v2/rates"]
- No ingest_customs run failed after the Sunset time, so the 410 is limited to the rates resource. [E34: "n_410_other_paths"]
- The partner-api service_metrics show no outage at the Sunset time (error_rate 0.0036 at 08:00). [E17: "2026-12-07 08:00:00 | partner-api | asia-south1 | 0.0036"]
- fct_revenue has produced no output from run_20261207_0800 onward; its last successful run is run_20261207_0400. [E24, E29: "run_20261207_0400 | 8861"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No commit since 2026-12-01 touched ingestion or jobs config, so our own change did not cause the 410. | == 0 | 10 | failed |
| P02 | S2 | Only ingest_rates failed after the Sunset time; ingest_customs kept succeeding on /v2/customs. | > 0 | 8 | passed |
| P03 | S2 | raw_rates has no rows from runs after the Sunset time, so the last loaded rates run is run_20261207_0400. | == 0 | 0 | passed |
| P04 | S2 | fct_revenue has no successful run after the Sunset time, and its last successful run is run_20261207_0400. | == 0 | 0 | passed |
| P05 | S2 | The only HTTP 410 errors in the logs are for /v2/rates; no 410 is logged for /v2/customs. | == 0 | 0 | passed |
| P06 | S2 | The only successful fct_revenue output after the rates stop is from runs before the Sunset time, so no fct_revenue row carries a run_id from 2026-12-07 08:00 onward. | == 0 | 0 | passed |
| P07 | S2 | No ingest_customs run has failed since the Sunset time, so the failure is limited to the rates resource. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: external_event
- [ ] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The prediction that no commit touched ingestion or jobs config since 2026-12-01 failed (actual 10), but the commits before the Sunset time do not reach the 410 path and none touches ingestion or jobs config after 2026-12-07 08:00 (E36), so our own change does not explain the failure.

## Missing evidence
- Partner-side confirmation that /v2/rates was removed (only the header and 410 responses are available)
- Whether a replacement endpoint exists and what the partner's new path is
- Alerting coverage: freshness.yaml does not list fct_revenue or raw_rates

## Assumptions, not proven
- The Sunset header reflects an actual removal of /v2/rates at the stated time

## Proposed change (NOT APPLIED)
**Partner retired /v2/rates: get the replacement endpoint, then repoint ingest_rates and rebuild** (escalate)

The partner's Sunset header retired /v2/rates at 2026-12-07 08:00 GMT. partner_api.py builds the path as /v2/{resource}, so ingest_rates calls a dead endpoint and gets 410 Gone on every attempt since. customs still succeeds on the same API, which points to the rates path alone. Neither our code nor our config holds the successor path, so no safe code edit can be made yet.

1. Ask the partner for the supported endpoint that replaces /v2/rates, its version, and its Sunset/deprecation date for any remaining v2 paths. Confirm that sa-partner's credentials are authorized for it.
2. Once the partner confirms the path, change the ingest_rates path so it no longer comes from the /v2/{resource} pattern. The change is to partner_api.py load(), and the new path goes in config if you prefer it there. Leave ingest_customs on /v2/customs, which still works.
3. Run ingest_rates once manually and confirm it returns HTTP 200 with rows before re-enabling the schedule.
4. Then run the rebuild in data_repair, in order.

Stored data: After ingest_rates succeeds again: (1) reload raw_rates from the first missed window, 2026-12-07 08:00, onward (its last good load is run_20261207_0400 with 1320 rows); (2) rebuild fct_revenue for the 9 skipped runs from 2026-12-07 08:00 to 2026-12-08 12:00; (3) rebuild mart_revenue for the same window. Do them in that order, because fct_revenue reads raw_rates and mart_revenue reads fct_revenue.

### Risks
- The replacement endpoint may return a different schema or paging than /v2/rates. Loading it with the current parser could write bad rows into raw_rates. Mitigation: Check one page against the expected columns in a manual run before the scheduled run loads anything. Keep the raw_rates reload behind that check.
- The partner may take days to respond, and fct_revenue and mart_revenue, which finance_report depends on, stay stale until then. Mitigation: Tell the finance_report owners about the stale window now. Do not fill the gap with fabricated or copied rate rows.
- We do not know whether the partner's successor path or the sa-partner access on it has been provisioned yet. Mitigation: Ask for the path and the access grant in the same request. Give the access grant back only as the partner provides it. Do not widen the role.

### Validation
- After the change, the next ingest_rates run in job_runs has state = 'success' and rows_written > 0. Query: SELECT run_id, state, rows_written FROM job_runs WHERE task = 'ingest_rates' ORDER BY started_at DESC LIMIT 1, expect state 'success' and rows_written > 0.
- raw_rates contains rows loaded after run_20261207_0400, and the row count is above 1320.
- fct_revenue has output for every run from 2026-12-07 08:00 through 2026-12-08 12:00, and none of those runs is upstream_failed or skipped.
- ingest_customs keeps reporting success on every run, unchanged.

### Rollback
- If the new path misbehaves, revert the path change in partner_api.py to the previous form and disable ingest_rates in the schedule. Do not restore the 410 path, because it will keep failing.
- If the raw_rates reload is wrong, drop the loaded run IDs after 2026-12-07 04:00 and reload again from the partner's corrected data. Do not rebuild fct_revenue or mart_revenue until the raw data passes validation.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
