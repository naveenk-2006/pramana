# final-01: Real incident

- Signal: Finance report is empty since yesterday. mart_revenue has nothing for run_20261216_2000.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (The finance report is empty for the 2026-12-16 20:00 run, and the failing ingest feeds revenue and customs data.)
- Proposed, not applied: Pin partner-client back to 2.4.1 to stop the page_size TypeError in ingest_rates and ingest_customs

The partner-client library was bumped from 2.4.1 to 3.0.0 on 2026-12-15 at 23:19. From the next run, ingest_rates and ingest_customs fail on every attempt with a TypeError about the page_size keyword, so fct_revenue and mart_revenue are upstream_failed and the finance report is empty. The repo has no PartnerClient source, so the removed parameter is inferred from the error and the timing.

## Root cause
Commit 3e48641 changed ingestion/requirements.txt from partner-client==2.4.1 to partner-client==3.0.0; from the next run PartnerClient.fetch() rejects the page_size keyword that ingest_rates and ingest_customs pass.

Component: `partner-client`, time: 2026-12-15 23:19:00 UTC

## Causal chain
1. 2026-12-15 23:19:00 `partner-client` Dependency bumped from 2.4.1 to 3.0.0 in ingestion/requirements.txt [E13]
2. 2026-12-16 00:02:50 `ingest_rates` Attempt 1 fails with TypeError on PartnerClient.fetch page_size; attempts 2 and 3 fail the same way [E14]
3. 2026-12-16 20:00:00 `fct_revenue` fct_revenue and mart_revenue are upstream_failed for run_20261216_2000, since ingest_rates feeds them [E09, E21]
4. 2026-12-16 20:48:00 `mart_revenue` Finance report alert raised: mart_revenue has nothing for run_20261216_2000 [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 1289 minutes before the alert
- ingest_rates and ingest_customs have 36 failed attempts and no successes since 2026-12-15 23:19:00. raw_rates and raw_customs have no new run after run_20261215_2000. fct_revenue and mart_revenue have no run_20261216_2000, so finance_report is empty. customs_worklist is downstream of raw_customs per lineage, but it is not a table in the warehouse, so its state could not be checked.

## Evidence for each claim
- The only dependency change in the bump is partner-client from 2.4.1 to 3.0.0, committed at 2026-12-15 23:19:00. [E13: "+partner-client==3.0.0"]
- Before the bump, ingest_rates and ingest_customs finished successfully on 2026-12-14. [E11: "Finished, rows_written=15"]
- The first TypeError is at 2026-12-16 00:02:50, the first run after the bump. [E14: "Attempt 1 failed: TypeError"]
- Since the bump there are 36 failed ingest attempts and zero successful ones. [E30, E28: "failed_attempts"]
- mart_revenue has no rows for run_20261216_2000; its newest run is run_20261215_2000 with 5 rows. [E29: "run_20261215_2000 | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | After the partner-client bump at 2026-12-15 23:19, no ingest_rates or ingest_customs job_runs row is successful, because the library call fails on every attempt. | == 0 | 0 | passed |
| P02 | S2 | No TypeError line from the ingest tasks exists before the 2026-12-16 00:00 run, so the failure starts at the first run after the bump. | == 0 | 0 | passed |
| P03 | S2 | Every ingest_rates and ingest_customs attempt that raised the page_size TypeError started after the partner-client bump, so the count of such lines at or before 2026-12-15 23:19 is zero and the count after is positive. | == 0 | 0 | passed |
| P04 | S2 | Tasks that call partner-api without a page_size argument (none in jobs.yaml) would not be affected, so the count of partner-api job_runs in the failure window with state 'success' after the bump equals the count of attempts that raised TypeError ... rephrased: every partner-api task run after the bump is failed, and zero are successful. | == 0 | 0 | passed |
| P05 | S2 | Every ingest_rates and ingest_customs attempt from the bump onward fails, so the count of such failed attempts since 2026-12-15 23:19 equals the count of all attempts since then, with zero successes. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0; still open: S1
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: Nothing is broken was rejected: the successful runs stopped at the bump, and the TypeError appears only after it. S0 failed the rival check in P01, P03, P04 and P05.
- S1: Commit 62f2fe0 changed partner_api.py, but load() takes no page_size argument (E07), and the error names PartnerClient.fetch, which is not in that file. P02 passed: no page_size TypeError appears before 2026-12-16 00:00, so the 2026-12-14 commit cannot be the start.

## Missing evidence
- Source or changelog of partner-client 3.0.0, to confirm that page_size was removed
- Runtime check of the installed partner-client version in the Composer environment
- Whether customs_worklist exists outside the warehouse and was affected

## Assumptions, not proven
- The installed partner-client is 3.0.0, because the requirements file was bumped and no other version change was found
- The removed parameter is page_size, inferred from the TypeError text and the timing

## Proposed change (NOT APPLIED)
**Pin partner-client back to 2.4.1 to stop the page_size TypeError in ingest_rates and ingest_customs** (code_change)

Commit 3e48641 changed the only partner-client pin from 2.4.1 to 3.0.0. From run_20261216_0000 onward, ingest_rates and ingest_customs fail on every attempt with 'PartnerClient.fetch() got an unexpected keyword argument page_size', which first appeared after that bump. Restoring 2.4.1 removes the change that introduced the failing call signature. The other two pins in the file were not changed by that commit and stay as they are.

```diff
--- a/repo/ingestion/requirements.txt
+++ b/repo/ingestion/requirements.txt
@@ -1,3 +1,3 @@
-partner-client==3.0.0
+partner-client==2.4.1
 google-cloud-storage==2.18.0
 psycopg==3.2.1
```


Stored data: Rebuild, in this order, every window from run_20261216_0000 onward: (1) ingest_rates and ingest_customs for each missed window, checking raw_rates and raw_customs for duplicate rows first because warehouse.append in partner_api.py does not delete before writing; (2) fct_revenue; (3) mart_revenue; (4) finance_report. Treat customs_worklist as needing its own check, since it is downstream of raw_customs and could not be inspected here.

### Risks
- The page_size call site is not in this repo. partner_api.py calls http directly and never imports PartnerClient, so the exact caller is unverified and the revert could still fail if the error comes from another module. Mitigation: Before the rerun, the engineer should find the code that calls PartnerClient.fetch(page_size=...), for example by searching the ingest image or the sa-partner job, and confirm 2.4.1 accepts that call.
- 2.4.1 may lack fixes shipped in 3.0.0, and the bump may have been intended for another consumer. Mitigation: Ask Fatima Sheikh, who made commit 3e48641, whether the bump was deliberate. Schedule a supported migration of the page_size call to 3.0.0 later, with the partner's agreement.
- Backfilled runs could duplicate rows in raw_rates and raw_customs, since partner_api.py appends without deleting. Mitigation: Delete rows for each affected run_id in raw_rates and raw_customs before rerunning that window, or count duplicates afterwards.

### Validation
- After the change, the composer log for run_20261216_1600 should show no 'unexpected keyword argument page_size' lines for ingest_rates or ingest_customs.
- raw_rates for the first rebuilt window should contain total_rows rows from the API, for example 4200 rows across 9 pages at size 500 as in the 2026-12-01 run, with no duplicates.
- finance_report should have a row for run_20261216_2000 after fct_revenue and mart_revenue are rebuilt.

### Rollback
- If the rerun still fails with the same TypeError, or the API rejects 2.4.1 requests, restore partner-client==3.0.0 and escalate to the owner of the page_size call site.
- If any downstream table is wrong after the rebuild, drop the affected run_id windows from fct_revenue and mart_revenue and rebuild them from raw_rates and raw_customs.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
