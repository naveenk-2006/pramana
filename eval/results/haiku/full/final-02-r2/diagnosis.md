# final-02: Real incident

- Signal: fct_revenue was skipped again in run_20261208_1200.
- Confidence: **MEDIUM**
- Domain: API, rate limit or dependency
- Severity: high (The rates feed has been stale since 2026-12-07 08:00, which blocks fct_revenue and mart_revenue for every run since then, including the 12-08 12:00 run that triggered the alert. Revenue numbers are not updating, but the shipment tables are still loading.)
- Proposed, not applied: Partner removed /v2/rates (HTTP 410); escalate to partner-api owner for a supported endpoint

The partner API endpoint /v2/rates began returning HTTP 410 Gone at 2026-12-07 08:01, so every ingest_rates run since then has failed after three attempts. Downstream, fct_revenue and mart_revenue have been upstream_failed or skipped, while customs and shipment ingestion on the same partner host still succeed.

## Root cause
The partner removed the /v2/rates endpoint, and calls now return HTTP 410 Gone

Component: `partner-api`, time: 2026-12-07 08:01:50 UTC

## Causal chain
1. 2026-12-07 08:02:19 `partner-api` /v2/rates returns HTTP 410 Gone on the first attempt [E05]
2. 2026-12-07 08:01:50 `ingest_rates` run_20261207_0800 starts and its attempts fail with 0 rows written [E08]
3. 2026-12-08 12:01:50 `raw_rates` no new raw_rates rows since run_20261207_0400, so the rates feed is stale [E03]
4. 2026-12-08 12:08:46 `fct_revenue` fct_revenue is marked upstream_failed in run_20261208_1200 [E18]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: ingest_shipments, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 1726 minutes before the alert
- ingest_rates has written 0 rows in every run since 2026-12-07 08:00 (about 28 failed attempts over the period). fct_revenue and mart_revenue have not run successfully since then.

## Evidence for each claim
- ingest_rates has no successful run after 2026-12-07 08:00 [E08: "2026-12-07 08:01:50 | failed | 1 | 0"]
- Customs ingestion from the same partner host still succeeds in runs after the rates failures begin [E23, E24: "GET /v2/customs total_rows=1800"]
- No commit changed the rates path or the endpoint before the failure; the jobs.yaml commit only added a comment [E21: "+# reviewed 18"]
- fct_revenue has no successful run since 2026-12-07 08:00 and was upstream_failed in run_20261208_1200 [E18: "fct_revenue | upstream_failed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the partner removed /v2/rates, no ingest_rates run succeeds after 2026-12-07 08:00:00 | == 0 | 0 | passed |
| P02 | S1 | Rows written by ingest_rates stop at exactly the first failed run, with no partial load: the last successful run wrote 15 rows and no raw_rates row exists after 2026-12-07 04:00 | == 0 | 0 | passed |
| P03 | S1 | Customs ingestion from the same partner-api kept succeeding after 2026-12-07 08:00, so the 410 is specific to /v2/rates and not a whole-host outage | > 0 | 8 | passed |
| P04 | S1 | Customs ingestion from the same partner-api kept succeeding after 2026-12-07 08:00, so the 410 is specific to /v2/rates and not a whole-host outage | > 0 | 8 | passed (not counted) |
| P05 | S1 | fct_revenue has no successful run after 2026-12-07 04:00, because its upstream ingest_rates has produced no new raw_rates since then | == 0 | 0 | passed |
| P06 | S1 | The 410 started at the first failed ingest_rates attempt, so the last successful raw_rates load is at run_20261207_0400 and no raw_rates row carries a run_id after that | == 0 | 0 | passed |
| P07 | S1 | Customs ingestion from the same partner host still succeeded in runs after 2026-12-07 08:00, while the rates endpoint failed in the same runs | > 0 | 8 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [ ] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Partner-api error_rate and latency stayed normal, and the failure is an HTTP 410 status on the endpoint path, not a rate limit or call-volume increase, so our call count does not explain it

## Missing evidence
- The partner's own notice that /v2/rates was retired, or a replacement endpoint path
- Full log of the 12-07 08:00 run start to confirm no change on our side in the minutes before the failure

## Assumptions, not proven
- The partner did not announce the change to us; no ticket or changelog was available to confirm this
- The partner endpoint remains unavailable after 12-08 12:11

## Proposed change (NOT APPLIED)
**Partner removed /v2/rates (HTTP 410); escalate to partner-api owner for a supported endpoint** (escalate)

Since 2026-12-07 08:02 the partner returns HTTP 410 Gone for /v2/rates while /v2/customs on the same host still returns data. Our partner_api.py builds the same /v2/{resource} path for both, and the only commits touching it (98c8fe5, b6670f4) add comments. The 07:48 jobs.yaml commit (a9c5105) only adds a comment, so no change on our side removes the cause. The partner must restore the endpoint or name its replacement, and we cannot choose the new path ourselves.

1. Partner-API owner: open a ticket with the partner asking why /v2/rates returns 410 Gone since 2026-12-07 08:01, and ask for either a restored endpoint or the supported replacement path and its schema.
2. Data-platform owner: tell the finance and customs consumers that rates are stale since 2026-12-07 08:00 and that fct_revenue, mart_revenue and finance_report are not current.
3. Do not change partner_api.py or jobs.yaml to guess a new path. Wait for the partner's written answer, then propose the path change as a separate code_change with that reference.
4. Keep ingest_customs and ingest_shipments running; they are not affected.

Stored data: After rates ingestion succeeds again, rebuild raw_rates for the gap from 2026-12-07 08:00 onward, then rerun fct_revenue and then mart_revenue in that order. Nothing is stored wrong yet: ingest_rates wrote 0 rows, so the gap is missing data, not bad data.

### Risks
- The replacement endpoint may return a different schema or units, so rates loaded from it could corrupt fct_revenue if it is wired in without review. Mitigation: Require the partner's schema in writing and compare a sample of new rows against the last good run (run_20261207_0400, 15 rows) before loading.
- finance_report and customs_worklist are reading stale revenue until rates are restored. Mitigation: Notify both consumers now and mark the report as stale until mart_revenue is rebuilt.

### Validation
- SELECT COUNT(*) FROM job_runs WHERE task = 'ingest_rates' AND started_at >= TIMESTAMP '2026-12-07 08:00:00' AND state = 'success' should be greater than 0 after the partner fix, with rows_written above 0.
- SELECT MAX(run_id) FROM raw_rates should return a run from after 2026-12-07 08:00.
- fct_revenue and mart_revenue should show a success state for the run after the rates fix.

### Rollback
- No change is made on our side, so there is nothing to roll back in this step. If a later code change to a new path fails, revert that commit and rerun ingest_rates once the partner confirms the old path is back.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
