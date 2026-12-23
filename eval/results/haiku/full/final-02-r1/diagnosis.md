# final-02: Real incident

- Signal: fct_revenue was skipped again in run_20261208_1200.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (The revenue fact table and its mart are stale, and finance_report also reads from raw_rates. No SLA evidence was available.)
- Proposed, not applied: Partner retired /v2/rates (410 Gone); get the successor endpoint and restore raw_rates

The partner API retired /v2/rates with a Sunset header effective 2026-12-07 08:00 GMT, and it now returns 410 Gone. Every ingest_rates run since then has failed on all three attempts, so raw_rates has not been refreshed, and fct_revenue and mart_revenue were skipped as upstream_failed. Customs ingestion from the same partner API still succeeds, so only the rates endpoint is affected.

## Root cause
The partner retired GET /v2/rates. A Sunset header set it to 'Mon, 07 Dec 2026 08:00:00 GMT', and after that the endpoint returns 410 Gone.

Component: `partner-api /v2/rates (ingest_rates)`, time: 2026-12-07 08:00:00 UTC

## Causal chain
1. 2026-12-06 00:01:35 `ingest_rates` The partner API began sending a Sunset header for /v2/rates, announcing retirement at 2026-12-07 08:00 GMT. The warning was logged on every run until the cutover. [E16]
2. 2026-12-07 04:01:50 `ingest_rates` The last successful rates load ran, writing 15 rows to raw_rates in run_20261207_0400. [E04]
3. 2026-12-07 08:02:19 `ingest_rates` The first attempt failed with HTTP 410 Gone from partner-api /v2/rates after the sunset time. The same happened on attempts 2 and 3. [E13]
4. 2026-12-08 12:08:46 `fct_revenue` fct_revenue was marked upstream_failed in run_20261208_1200 because raw_rates had no new data, so the revenue fact was skipped. [E04]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: ingest_shipments, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 1728 minutes before the alert
- raw_rates stopped refreshing after run_20261207_0400 (15 rows). fct_revenue has not run successfully since run_20261207_0400 (67 rows), and mart_revenue is also skipped. finance_report reads from raw_rates and is affected too.

## Evidence for each claim
- The partner API returns 410 Gone on /v2/rates from 2026-12-07 08:02:19, after the announced sunset time of 2026-12-07 08:00 GMT. [E13: "Attempt 1 failed: HTTP 410 Gone from partner-api: /v2/rates"]
- The last successful rates load wrote 15 rows in run_20261207_0400, and raw_rates has no newer run. [E04, E05: "run_20261207_0400 | 15"]
- Zero successful ingest_rates runs have occurred since 2026-12-07 08:00, which matches the partner retiring the endpoint. [E17: "actual value = 0"]
- Customs ingestion through the same partner API kept succeeding after the cutover, so the problem is limited to the rates endpoint. [E14: "actual value = 8"]
- fct_revenue and mart_revenue were skipped as upstream_failed in run_20261208_1200. [E04: "run_20261208_1200 | fct_revenue | upstream_failed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the partner retired /v2/rates, ingest_customs, which also calls partner-api, should show no failures since 2026-12-07 08:00 if it uses a different path, so I expect zero failed customs runs since then; the rival expects failed customs runs if the whole partner host or auth broke. | == 0 | 0 | passed |
| P02 | S3 | If our client changed the rates request, the rates job should have stopped succeeding right after the last commit touching the partner client, not on 2026-12-07 08:02. I expect zero successful ingest_rates runs after 2026-12-07 08:00, and the rival S1 expects the same, so this test does not separate them; I expect ingest_customs to keep succeeding, which the rival S1 also expects. | > 0 | 8 | passed |
| P03 | S1 | If the partner sunset /v2/rates at 08:00 on 2026-12-07, the number of successful ingest_rates runs on or after that time should be zero, and the last successful rates load should be run_20261207_0400 with rows_written 15. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0, S4
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The whole partner host or auth did not fail. The customs failure prediction came back at zero, while S2 expected failures, so only the rates endpoint is affected.
- S3: Our client change was rejected by prediction P03, which expected rates runs to fail at the commit date. The last commit touching the partner client, 2026-12-04, is three days before the first failure and does not match the sunset time.

## Missing evidence
- The partner's announced replacement for /v2/rates, if one exists
- Whether a newer rates endpoint is configured anywhere in the repo
- Any SLA or freshness target for fct_revenue

## Assumptions, not proven
- The Sunset header is the partner's official retirement notice and was not extended
- No replacement rates path is configured in this repo, since partner_api.py uses a generic /v2 template

## Proposed change (NOT APPLIED)
**Partner retired /v2/rates (410 Gone); get the successor endpoint and restore raw_rates** (escalate)

The partner set Sunset on GET /v2/rates for 2026-12-07 08:00 GMT, and it now returns 410 Gone. ingest_rates calls f"/v2/{resource}" in partner_api.py, so every run fails. Only the partner can name the supported replacement, so our code cannot be fixed safely until they do.

1. Ask the partner owner (sa-partner account contact) for the supported replacement for GET /v2/rates, its version, and a sunset date for any legacy path.
2. Ask for a temporary extension of /v2/rates if the partner can provide one, while we move over.
3. Do NOT change the ingest_customs or ingest_shipments calls. Customs still succeeds on /v2/customs, so leave it running.
4. Once the partner confirms the new path, change repo/ingestion/partner_api.py line 10 to use it, and submit that as a separate code_change proposal with the exact find/replace text.
5. Keep the service account sa-partner unchanged. Do not widen its roles.

Stored data: After ingest_rates succeeds again, rebuild in this order: (1) ingest_rates for the window since run_20261207_0400 (last good load, 15 rows); (2) fct_revenue from that window (last good load had 67 rows); (3) mart_revenue; (4) finance_report, which reads raw_rates. Do not rebuild fct_shipment_events, raw_customs or customs_worklist, which are unaffected.

### Risks
- Guessing a new API path or version could return data in a different shape, and raw_rates would load wrong rows. Mitigation: Only change the path after the partner confirms the replacement, and check the first page's row count and columns before loading.
- The partner may retire /v2/customs next, which would also break customs_worklist. Mitigation: Ask for the customs sunset date in the same message to the partner.
- Backfilling fct_revenue and mart_revenue could double-count if the window overlaps existing rows. Mitigation: Rebuild from the last good run boundary, and compare revenue totals before and after the rebuild.

### Validation
- Check job_runs: the latest ingest_rates run has status = success, and its loaded row count is greater than 0.
- Check raw_rates: MAX(loaded_at) is later than 2026-12-07 04:01:50.
- Check fct_revenue: the row count for the rebuilt window is 67 or more, and mart_revenue and finance_report show runs with status = success.

### Rollback
- If a new endpoint loads bad data, stop ingest_rates, delete the rows from the failed run_id in raw_rates, and rebuild fct_revenue and mart_revenue from the last good load.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
