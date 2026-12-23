# final-02: Real incident

- Signal: fct_revenue was skipped again in run_20261208_1200.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (ingest_rates has failed on every attempt since the partner retired /v2/rates. raw_rates, fct_revenue and mart_revenue have had no new run since run_20261207_0400, and the failure will not clear until the client is moved off the retired endpoint.)
- Proposed, not applied: Partner retired /v2/rates (HTTP 410): get the supported rates endpoint from the partner, then move ingest_rates to it

The partner-api retired /v2/rates at its announced sunset time of 2026-12-07 08:00 GMT. Since then every ingest_rates attempt gets HTTP 410 Gone, so raw_rates stops updating and fct_revenue and mart_revenue are skipped as upstream_failed. Nothing in our own code or config changed the call. The repo commit just before the failures only added a comment line.

## Root cause
The partner retired the /v2/rates endpoint at its announced Sunset time (Mon, 07 Dec 2026 08:00:00 GMT). From then on ingest_rates gets HTTP 410 Gone on every attempt. The client was not moved to a newer endpoint version before the sunset.

Component: `partner-api /v2/rates`, time: 2026-12-07 08:00:00 UTC

## Causal chain
1. 2026-12-06 20:01:35 `ingest_rates` The partner response carried a Sunset header announcing the retirement of /v2/rates for 2026-12-07 08:00 GMT. [E08]
2. 2026-12-07 08:02:19 `ingest_rates` The first call after the sunset time failed with HTTP 410 Gone, and the retries failed the same way. [E08]
3. 2026-12-08 12:48:00 `fct_revenue` With raw_rates no longer updated, fct_revenue (and mart_revenue) were skipped as upstream_failed, which raised the alert. [E01, E03]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: ingest_shipments, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 1728 minutes before the alert
- ingest_rates fails on all 3 attempts in each 4-hourly run since 2026-12-07 08:00. raw_rates, fct_revenue and mart_revenue are stuck at run_20261207_0400, and run_20261208_1200 shows fct_revenue and mart_revenue as upstream_failed.

## Evidence for each claim
- The partner announced the retirement of /v2/rates in advance through a Sunset header for 2026-12-07 08:00 GMT, and ingest_rates logged it before the failures began. [E08: "response header Sunset: Mon, 07 Dec 2026 08:00:00 GMT"]
- The first failure came right after the sunset time, with HTTP 410 Gone from partner-api on /v2/rates. [E08: "Attempt 1 failed: HTTP 410 Gone from partner-api: /v2/rates"]
- No ingest_rates attempt failed before the sunset and none succeeded after it, so the unchanged call worked until the partner retired the endpoint. [E10, E11: "actual value = 0"]
- The only commit near the start of the failures, a9c5105 to jobs.yaml, added a single comment line and cannot change the API call. [E07: "+# reviewed 18"]
- Downstream tables are stale. fct_revenue, mart_revenue and raw_rates still have the older newest run_id while other tables have data for 2026-12-08 12:00. [E03: "fct_revenue: newest run_id is run_20261207_0400"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_rates logged a Sunset header announcing the retirement of /v2/rates at 2026-12-07 08:00 GMT before the failures began. | > 0 | 8 | passed |
| P02 | S1 | Every ingest_rates attempt from the sunset time onward failed, with no success and no retry that worked. | == 0 | 0 | passed |
| P03 | S1 | No ingest_rates attempt failed before the sunset time, so the same unchanged call worked until the partner retired the endpoint. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit a9c5105 only added a comment line to jobs.yaml (E07). The same call worked on every attempt before the sunset and failed only after it (E11), so a config change on our side does not explain the failures.
- S0: Data is stale and jobs fail on every attempt, with no successful retry after the sunset (E10), so this is not a false alarm.

## Missing evidence
- The partner's migration notice or the replacement endpoint or version to move to.
- Whether the partner offers a grace period or rollback for /v2/rates.
- Which dashboards or consumers read fct_revenue and mart_revenue, to size the business impact.

## Assumptions, not proven
- The Sunset header seen in the 2026-12-06 and earlier logs reflects the partner's real retirement schedule.
- No other change, such as credentials or network, contributed to the 410 responses. 410 points to a removed resource, not an access problem.

## Proposed change (NOT APPLIED)
**Partner retired /v2/rates (HTTP 410): get the supported rates endpoint from the partner, then move ingest_rates to it** (escalate)

Since the sunset at 2026-12-07 08:00 GMT, every ingest_rates call to /v2/rates gets HTTP 410 Gone, and the other partner endpoint (/v2/customs) still works. Our code and config did not change the call, and the last repo commit only added a comment. The retirement was announced in the Sunset header on every run before it, but nobody moved the client. No log or repo file names the successor endpoint or response format, so editing partner_api.py now would be a guess. The partner must confirm the supported version and path, and may agree to extend access or restore /v2/rates. After that the client change is small.

1. Owner: data-platform team (repo README). Contact the partner API owner today and ask for three things: (a) the supported replacement for /v2/rates, including path, auth and any changed fields or paging, (b) whether /v2/rates can be temporarily restored, and (c) the sunset date for /v2/customs, which uses the same client and will probably be retired next.
2. Once the partner confirms the new rates endpoint, change the call in ingestion/partner_api.py. Line 10 builds the path as f"/v2/{resource}" for both rates and customs, so make a rates-only change, for example a per-resource path or version, and leave ingest_customs on /v2/customs until the partner says otherwise. Send the new change for review separately.
3. Before enabling it, run ingest_rates once by hand and compare the response fields and row counts with an earlier raw_rates run, for example run_20261207_0400. Check that the schema written to raw_rates is unchanged, or that any new fields are mapped.
4. Until the fix is in, tell finance_report and customs_worklist owners that revenue data is stale since run_20261207_0400. The ingest_rates failures will keep repeating every 4 hours and will keep fct_revenue and mart_revenue skipped.

Stored data: Nothing wrong is stored. raw_rates, fct_revenue and mart_revenue are stuck at run_20261207_0400, and every run from run_20261207_0800 onward is missing. After ingest_rates works on the new endpoint: (1) check with the partner whether the rates data can be fetched for the missed period 2026-12-07 08:00 onward, or whether each fetch is a current snapshot, then backfill raw_rates for the missed run windows in time order; (2) rebuild fct_revenue for the same windows; (3) rebuild mart_revenue; (4) refresh finance_report. Rebuild in this order, as each step reads the one before. ingest_customs, raw_customs and the shipments and scans tables need no repair.

### Risks
- The new rates endpoint may return different fields or paging, and a blind switch could write bad rows into raw_rates and then into fct_revenue and mart_revenue. Mitigation: Run one manual fetch first and compare schema and row counts with run_20261207_0400 before enabling the schedule.
- ingest_customs uses the same f"/v2/{resource}" client code, so a global version change would break the working customs ingest or move it early. Mitigation: Change only the rates path, and ask the partner for the /v2/customs sunset date so it can be planned.
- If the partner serves only current rates, revenue for the missed windows may be calculated with rates that differ from those in force at the time. Mitigation: Ask the partner for historical rates by date. If they are not available, ask finance whether current rates are acceptable for the backfill.

### Validation
- After the fix, the ingest_rates log shows 'Finished' with rows_written greater than 0 and no HTTP 410 entries in the next 4-hourly run.
- SELECT max(run_id) FROM raw_rates is later than run_20261207_0400 and moves forward on each run.
- In the first run after the fix, job_runs shows fct_revenue and mart_revenue as success, not upstream_failed.
- After the backfill there are no gaps in the 4-hourly run windows from 2026-12-07 08:00 onward in raw_rates, fct_revenue and mart_revenue.
- ingest_customs keeps finishing successfully on /v2/customs.

### Rollback
- If the new rates endpoint returns bad or different data, set ingest_rates back to the previous behaviour, stop the schedule for it, delete the bad run_ids from raw_rates and escalate to the partner again.
- Revert the client change if ingest_customs fails after the deploy; the change must not touch the /v2/customs path.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
