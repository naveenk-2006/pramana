# final-02: Real incident

- Signal: fct_revenue was skipped again in run_20261208_1200.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (Rates ingestion has failed on every run since 2026-12-07 08:00, so fct_revenue and mart_revenue have had no new data since run_20261207_0400 and revenue reporting is stale. The cause is a retired endpoint, so it will not clear without a code change.)
- Proposed, not applied: Ask partner for the successor to retired /v2/rates, then repoint only ingest_rates

The partner API retired the /v2/rates endpoint at its announced sunset time of 2026-12-07 08:00 GMT. Every ingest_rates run since then gets HTTP 410 Gone, so raw_rates stopped updating and fct_revenue and mart_revenue are skipped as upstream_failed. ingest_customs uses the same partner-api and the same service account and still succeeds, so this is not a credential problem. Our code still calls /v2/{resource}, so the rates ingestion needs to move to whatever replacement endpoint the partner offers.

## Root cause
The partner API retired the /v2/rates endpoint at its announced Sunset time of Mon, 07 Dec 2026 08:00:00 GMT. Our ingestion still calls /v2/rates, which now returns HTTP 410 Gone.

Component: `ingest_rates`, time: 2026-12-07 08:00:00 UTC

## Causal chain
1. 2026-12-07 00:01:35 `ingest_rates` The partner API advertises a Sunset time of 2026-12-07 08:00 GMT for /v2/rates, and the last successful runs still complete [E14]
2. 2026-12-07 08:02:19 `ingest_rates` The first call after the sunset gets HTTP 410 Gone, and every later run fails the same way [E09]
3. 2026-12-08 12:48:00 `fct_revenue` With ingest_rates failed, fct_revenue and mart_revenue are marked upstream_failed and the alert is raised [E03, E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 1728 minutes before the alert
- ingest_rates failed on every run from 2026-12-07 08:01:50 to 2026-12-08 12:11:50, 24 failed runs in total. raw_rates, fct_revenue and mart_revenue are stuck at run_20261207_0400, so revenue and mart_revenue figures are stale. Scans, shipments and customs ingestion are unaffected.

## Evidence for each claim
- The partner's response header announced a Sunset of 2026-12-07 08:00 GMT for /v2/rates, and the first HTTP 410 followed at 08:02:19 on 2026-12-07. [E14, E09: "Attempt 1 failed: HTTP 410 Gone from partner-api: /v2/rates"]
- ingest_rates has 24 failed runs since 2026-12-07 08:01:50. [E10: "ingest_rates | failed | 24"]
- ingest_customs, which uses the same partner-api and sa-partner account, succeeded in all 16 of its runs since 2026-12-06, which rules out a credential or shared-config fault. [E10: "ingest_customs | success | 16"]
- The cutover is clean: ingest_rates succeeded 8 times up to 2026-12-07 04:01:50 and every run from 2026-12-07 08:01:50 failed, which fits a scheduled retirement rather than a gradual fault. [E10: "ingest_rates | success | 8"]
- In run_20261208_1200, fct_revenue and mart_revenue are upstream_failed and ingest_rates failed three times. [E03: "fct_revenue upstream_failed x1"]
- The ingestion code builds the path from the resource name, so it still requests the retired /v2/rates path. [E06: "/v2/{resource}"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ingest_customs run has failed since 2026-12-07 08:00, because only the /v2/rates endpoint was retired and the shared sa-partner credential still works. | == 0 | 0 | passed |
| P02 | S1 | Every ingest_rates run that started before 2026-12-07 08:00 succeeded and every run from then on failed, with no mix. | == 0 | 0 | passed |
| P03 | S1 | The Sunset header is logged only for ingest_rates, never for ingest_customs, because only the /v2/rates endpoint is being retired. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: expiry
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A credential or config fault on sa-partner would also break ingest_customs. It has no failures since 2026-12-07 08:00 (P01 passed, rival failed), and the failure switches on cleanly at the sunset time (P02 passed, rival failed).
- S0: This is not a false alarm. raw_rates, fct_revenue and mart_revenue have no data newer than run_20261207_0400 while other tables are current, and retries do not recover.

## Missing evidence
- The partner's notice or documentation naming the replacement for /v2/rates
- Whether the partner offers a newer rates endpoint version that our code can call
- Partner API response bodies for the 410, which the logs do not show

## Assumptions, not proven
- The 410 on /v2/rates is the planned retirement announced by the Sunset header, not an unrelated partner-side error
- The Sunset header and the 24 failures cover the same endpoint, since the logs show only /v2/rates
- No later runs have succeeded beyond what job_runs and raw_rates show

## Proposed change (NOT APPLIED)
**Ask partner for the successor to retired /v2/rates, then repoint only ingest_rates** (escalate)

The partner retired /v2/rates at its announced Sunset of 2026-12-07 08:00 GMT, and every call now returns HTTP 410 Gone. Nothing in our code, logs, README or past incidents names the replacement endpoint, so a code edit now would be a guess. ingest_customs still works on /v2/customs with the same sa-partner account, so credentials are fine and /v2/customs must not change. The cause is outside our systems and needs the partner's answer first.

1. Data-platform owner: contact the partner API team and ask for (a) the successor endpoint or version for rates, (b) any change in response schema, pagination or page_size limits, (c) whether the new endpoint can serve rates from 2026-12-07 08:00 GMT onward, and (d) whether /v2/customs has its own sunset date.
2. Once the partner replies, open a code change to repo/ingestion/partner_api.py. Line 10 builds the URL as f"/v2/{resource}" for both resources. Route only resource == 'rates' to the new path and leave customs on /v2/customs.
3. Check the new response against raw_rates columns and types before merging. Run one ingest_rates run and look at the row count and schema.
4. Search for other callers of /v2/rates, such as monitoring or other repositories, and ask the partner whether any other endpoint we use has a Sunset header.
5. Until the partner answers, keep the stale-revenue alert open and tell finance that finance_report and mart_revenue are frozen at run_20261207_0400.

Stored data: After the endpoint is fixed, rebuild in this order: (1) raw_rates by re-ingesting every window from run_20261207_0800 through the latest run, which is the 24 failed runs plus any later ones, if the new endpoint can return that history; (2) fct_revenue for the same windows, oldest first; (3) mart_revenue; (4) refresh finance_report. If the partner cannot supply the gap, ask them for a bulk export and load it into raw_rates before rebuilding downstream. Do not rebuild fct_revenue until raw_rates is complete, otherwise it will compute revenue with missing rates.

### Risks
- The new endpoint may use a different schema, pagination or page_size limit, so raw_rates could get wrong or null columns that flow into fct_revenue and mart_revenue. Mitigation: Compare one test run against existing raw_rates columns and row counts before enabling the schedule.
- A shared change to the f"/v2/{resource}" line could break ingest_customs, which works today. Mitigation: Change only the rates path and keep customs on /v2/customs.
- The new endpoint may not serve the gap since 2026-12-07 08:00 GMT, which would leave revenue permanently incomplete for that period. Mitigation: Ask the partner for history in step 1 and check the gap windows after backfill.

### Validation
- The next ingest_rates run succeeds with no HTTP 410 in the logs.
- SELECT max(run_id) FROM raw_rates is newer than run_20261207_0400.
- After backfill, raw_rates has rows for every 4-hour window from 2026-12-07 08:00 onward, with no gaps.
- fct_revenue and mart_revenue update, and the freshness alert for mart_revenue clears.
- ingest_customs still succeeds on /v2/customs.

### Rollback
- If the new endpoint returns wrong schema or data, revert the partner_api.py change, pause ingest_rates and delete the bad raw_rates rows for that run_id.
- Rebuild fct_revenue and mart_revenue from the last good window, run_20261207_0400.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
