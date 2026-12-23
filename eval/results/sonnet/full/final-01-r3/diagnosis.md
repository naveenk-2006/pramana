# final-01: Real incident

- Signal: Finance report is empty since yesterday. mart_revenue has nothing for run_20261216_2000.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (Revenue data has not refreshed since run_20261215_2000. Every 4-hourly run on 2026-12-16 failed in ingestion, and finance sees an empty report.)
- Proposed, not applied: Pin partner-client back to 2.4.1 in ingestion/requirements.txt

Commit 3e48641 bumped partner-client from 2.4.1 to 3.0.0 and was deployed at 23:21 on 2026-12-15. From the next run, ingest_rates and ingest_customs fail with a TypeError because PartnerClient.fetch() rejects the page_size argument. raw_rates and raw_customs get no new rows, so fct_revenue and mart_revenue are skipped as upstream_failed.

## Root cause
Commit 3e48641 'bump client libraries' changed partner-client==2.4.1 to partner-client==3.0.0. It was deployed at 23:21, and PartnerClient.fetch() in the new version no longer accepts the page_size keyword.

Component: `ingestion/requirements.txt`, time: 2026-12-15 23:21:00 UTC

## Causal chain
1. 2026-12-15 23:21:00 `cloud-build` The bump client libraries change (partner-client 3.0.0) was deployed to production [E17]
2. 2026-12-16 00:02:50 `ingest_rates` First attempt of the first run after the deploy fails with a TypeError on page_size; ingest_customs fails the same way [E17]
3. 2026-12-16 00:09:02 `fct_revenue` fct_revenue is skipped as upstream_failed because its ingest inputs failed [E12]
4. 2026-12-16 00:09:40 `mart_revenue` mart_revenue is skipped as upstream_failed, so it gets no new run [E12]
5. 2026-12-16 20:48:00 `mart_revenue` Finance reports the empty report for run_20261216_2000 [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 1287 minutes before the alert
- ingest_rates and ingest_customs failed 18 attempts each across 6 runs on 2026-12-16. raw_rates, raw_customs, fct_revenue and mart_revenue have had no new data since run_20261215_2000. The finance revenue report is empty. Scans, shipments and mart_hub_sla are unaffected and still succeed.

## Evidence for each claim
- partner-client was bumped from 2.4.1 to 3.0.0 in commit 3e48641 at 2026-12-15 23:19 and deployed two minutes later. [E07, E17: "partner-client==3.0.0"]
- Both ingest tasks succeeded in run_20261215_2000, before the deploy. [E06: "run_20261215_2000 | ingest_rates | success"]
- Every ingest_rates and ingest_customs run after the bump failed (18 failed attempts each on 2026-12-16), and none before it did. The test count of 12 failures before the jobs.yaml commit rules out that commit as the cause. [E12, E13: "ingest_rates | failed | 18"]
- The failure is a TypeError from PartnerClient.fetch() on the page_size keyword, which matches an API change in the new client major version. [E17: "unexpected keyword argument 'page_size'"]
- Downstream fct_revenue and mart_revenue were upstream_failed in all 6 runs on 2026-12-16, and the newest mart_revenue run is still run_20261215_2000. [E12, E03: "mart_revenue: newest run_id is run_20261215_2000"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Ingest_customs and ingest_rates runs already failed before the jobs.yaml commit at 2026-12-16 04:57, so S2 cannot be the cause. | > 0 | 12 | passed |
| P02 | S1 | The ingest_customs and ingest_rates state flips exactly at the library bump (2026-12-15 23:19): every run before it succeeded and every run after it failed. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The jobs.yaml commit 3c31b92 at 04:57 only added a comment line, and 12 ingest failures happened before it (P01).
- S0: Data is missing: 6 runs failed and mart_revenue is stale, so this is not a false alarm.

## Missing evidence
- Changelog of partner-client 3.0.0 showing that page_size was removed or renamed
- The code that calls PartnerClient.fetch() is not in the repo files (partner_api.py uses http.get, not PartnerClient)
- Installed package versions on the Composer workers

## Assumptions, not proven
- partner-client 3.0.0 is what changed the fetch() signature, inferred from timing and the TypeError text
- The deploy at 23:21 installed the new requirements.txt

## Proposed change (NOT APPLIED)
**Pin partner-client back to 2.4.1 in ingestion/requirements.txt** (code_change)

Commit 3e48641 changed only one line: partner-client 2.4.1 to 3.0.0. In 3.0.0, PartnerClient.fetch() no longer accepts the page_size keyword, so ingest_rates and ingest_customs fail with a TypeError on every attempt. That leaves raw_rates and raw_customs empty and makes fct_revenue and mart_revenue skip as upstream_failed. Restoring the 2.4.1 pin brings back the call signature that worked until 23:21 on 2026-12-15. google-cloud-storage and psycopg are unchanged in the diff, so they stay as they are. Scans, shipments and mart_hub_sla do not use partner-client and are unaffected.

```diff
--- a/repo/ingestion/requirements.txt
+++ b/repo/ingestion/requirements.txt
@@ -1,3 +1,3 @@
-partner-client==3.0.0
+partner-client==2.4.1
 google-cloud-storage==2.18.0
 psycopg==3.2.1
```


Stored data: After the fix is deployed, rebuild the windows with no new data since run_20261215_2000, which are the 6 runs of 2026-12-16 plus any later runs that also failed. Order: 1) raw_rates and raw_customs (re-run ingest_rates and ingest_customs for each missed run, oldest first); 2) fct_revenue for the same windows; 3) mart_revenue last, so finance_report is rebuilt from complete data. Do not rebuild raw_scans, raw_shipments or mart_hub_sla, since they were not affected.

### Risks
- Pinning back to 2.4.1 drops anything else that 3.0.0 brought, such as security fixes or a newer partner API behavior. The partner may also deprecate the version 2.4.1 talks to. Mitigation: Treat the pin as temporary. Open a follow-up to migrate the callers to the 3.0.0 signature (page_size handling), and ask the partner whether 2.x remains supported and until when.
- Re-running the 6 missed runs at once may send a burst of calls to the partner API and hit its rate limit (429). Mitigation: Run the backfill one run at a time, oldest first, and watch the response codes in the ingest logs before starting the next run.
- If the rebuild order is wrong, fct_revenue or mart_revenue is built from incomplete raw tables and the finance report stays wrong. Mitigation: Rebuild strictly in the order raw_rates and raw_customs, then fct_revenue, then mart_revenue, and check row counts after each step.

### Validation
- After deploy, the next scheduled ingest_rates and ingest_customs runs show status success in job_runs, with no TypeError about page_size in the logs.
- raw_rates and raw_customs contain rows for the rebuilt run_ids of 2026-12-16 (count per run_id greater than 0).
- fct_revenue and mart_revenue have a run after the backfill, and mart_revenue has rows for run_20261216_2000, which was the run finance reported as empty.
- The finance revenue report shows data again for 2026-12-16.

### Rollback
- If ingest_rates or ingest_customs still fail after the pin is deployed, or fail with a different error, revert this change and look at the new error. Do not set the pin to 3.0.0 again, because that is the version that causes the TypeError.
- If the backfill causes 429 errors or bad numbers in fct_revenue, stop the backfill and rebuild the affected windows again in the order given above.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
