# final-01: Real incident

- Signal: Finance report is empty since yesterday. mart_revenue has nothing for run_20261216_2000.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (Finance revenue data has been missing for every run since 2026-12-16 00:01. The failure repeats on every run and will not recover until the dependency is fixed.)
- Proposed, not applied: Pin partner-client back to 2.4.1 in ingestion requirements

Commit 3e48641 bumped partner-client from 2.4.1 to 3.0.0 on 2026-12-15 at 23:19. From the next scheduled run at 2026-12-16 00:01, ingest_rates and ingest_customs fail on every attempt with a TypeError on the page_size argument of PartnerClient.fetch(). raw_rates and raw_customs got no new data, so fct_revenue and mart_revenue ended as upstream_failed. Pin partner-client back to 2.4.1, or adapt the call to the 3.0.0 signature, then rerun the missed runs.

## Root cause
Commit 3e48641 'bump client libraries' changed the partner-client dependency from 2.4.1 to 3.0.0. The new PartnerClient.fetch() rejects the page_size keyword that the partner API ingestion passes.

Component: `partner-api`, time: 2026-12-15 23:19:00 UTC

## Causal chain
1. 2026-12-15 23:19:00 `partner-api` partner-client dependency bumped from 2.4.1 to 3.0.0 [E07]
2. 2026-12-16 00:02:50 `ingest_rates` First run after the bump fails with a TypeError on page_size [E18]
3. 2026-12-16 20:12:18 `fct_revenue` With ingest_rates still failing, fct_revenue ends as upstream_failed in run_20261216_2000 [E03]
4. 2026-12-16 20:48:00 `mart_revenue` Finance desk reports the empty report [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, fct_revenue, finance_report, ingest_customs, mart_revenue, raw_customs, raw_rates
- Started 1289 minutes before the alert
- ingest_rates and ingest_customs each have 18 failed job_runs rows since 2026-12-16 00:01. raw_rates, raw_customs, fct_revenue and mart_revenue have no data after run_20261215_2000, so the finance report is empty.

## Evidence for each claim
- partner-client was bumped from 2.4.1 to 3.0.0 in commit 3e48641 at 2026-12-15 23:19, before the first failure. [E07: "partner-client==2.4.1"]
- The last successful ingest on 2026-12-15 finished at 20:02, and the first failed attempts started at 2026-12-16 00:01, right after the bump. [E18: "Finished, rows_written=15"]
- Both ingest jobs fail with the same TypeError on the page_size keyword of PartnerClient.fetch(). [E18: "PartnerClient.fetch() got an unexpected keyword argument 'page_size'"]
- Each of ingest_rates and ingest_customs has 18 failed job_runs rows and no success since 2026-12-16 00:01. [E05: "2026-12-16 00:01:50"]
- ingest_rates is upstream of fct_revenue and mart_revenue, so its failure explains the empty finance report. [E19: "upstream of mart_revenue: fct_revenue, ingest_rates"]
- The page_size setting in jobs.yaml is unchanged, and no ingestion Python file was changed in the window, so the incompatibility comes from the library. [E14: "page_size: 500"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | After the library bump at 2026-12-15 23:19, no job other than ingest_rates and ingest_customs has state 'failed', and every ingest_rates and ingest_customs run since then has failed with none succeeding. | == 0 | 0 | passed |
| P02 | S1 | No commit touched any ingestion Python file between the last successful ingest run and the first failure at 2026-12-16 00:01, so the only relevant change in that window is the library bump. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: No ingestion .py commit exists between the last good run and the first failure. The last partner_api.py commit 62f2fe0 only added a comment, so our own code change is not the trigger (P02 passed for S1, rival S2 failed).
- S0: Data is really missing: raw_rates, raw_customs, fct_revenue and mart_revenue stop at run_20261215_2000 while other tables have newer data.

## Missing evidence
- Changelog of partner-client 3.0.0 showing the fetch() signature change
- The code path that calls PartnerClient.fetch() with page_size, since the repo search found no such call in our files
- The Composer environment's installed package list, to confirm 3.0.0 is what runs
- Content of commit 3c31b92 (jobs.yaml, 2026-12-16 04:57), not inspected

## Assumptions, not proven
- The Composer environment installed partner-client 3.0.0 from requirements.txt around the time of the commit
- The page_size keyword reaches the client through a shared helper or library layer that is not visible in the repo files

## Proposed change (NOT APPLIED)
**Pin partner-client back to 2.4.1 in ingestion requirements** (code_change)

Commit 3e48641 changed only this line, from partner-client==2.4.1 to 3.0.0. From that point, every ingest_rates and ingest_customs attempt fails with a TypeError on page_size in PartnerClient.fetch(). Restoring the pin removes the cause with a one-line change. The other two dependencies (google-cloud-storage, psycopg) were not changed by the commit and stay as they are. Adapting the call to the 3.0.0 signature would need an unverified change to the call site.

```diff
--- a/repo/ingestion/requirements.txt
+++ b/repo/ingestion/requirements.txt
@@ -1,3 +1,3 @@
-partner-client==3.0.0
+partner-client==2.4.1
 google-cloud-storage==2.18.0
 psycopg==3.2.1
```


Stored data: Rebuild in this order after the fix is deployed. 1) Rerun ingest_rates and ingest_customs for every missed scheduled run since 2026-12-16 00:01, oldest first, so that raw_rates and raw_customs are filled again. 2) Rebuild fct_revenue for the windows after run_20261215_2000, including run_20261216_2000. 3) Rebuild mart_revenue for the same windows. 4) Refresh the consumers customs_worklist and finance_report. Do not start a later step before the earlier one succeeds for that window.

### Risks
- partner_api.py as read calls http.get with page and size and does not call PartnerClient.fetch() directly, so the failing call is probably in ingestion/common. Pinning 2.4.1 fixes it only if that code path is the one that broke. Mitigation: Check the first rerun of ingest_rates for the TypeError before running the full backfill. If it still fails, send the proposal back, because the call site needs a different change.
- Rerunning ingestion may append duplicate rows to raw_rates and raw_customs if the same run_id was partly loaded. The warehouse.append call does not show whether it is idempotent. Mitigation: Before the backfill, count rows per run_id in raw_rates and raw_customs for the missed windows. Rerun only windows with no rows, or clear partial windows first.
- partner-client 2.4.1 may stop being supported by the partner API later. Mitigation: Open a follow-up to adapt the call to the 3.0.0 signature in a separate, tested change.

### Validation
- After deploy, the first ingest_rates and ingest_customs run in job_runs has status success and no TypeError appears in its logs.
- SELECT COUNT(*) FROM job_runs WHERE job IN ('ingest_rates','ingest_customs') AND status='failed' AND started_at > deploy time: expect 0.
- SELECT COUNT(*) FROM mart_revenue WHERE run_id='run_20261216_2000': expect a value greater than 0.
- raw_rates and raw_customs have rows for every missed run, with no duplicate rows per run_id and page.

### Rollback
- Revert the requirements.txt edit back to partner-client==3.0.0 only if 2.4.1 causes new failures in other jobs that use partner-client. That would bring back the original TypeError, so the call site would then need an adaptation.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
