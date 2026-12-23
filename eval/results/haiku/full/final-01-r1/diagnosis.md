# final-01: Real incident

- Signal: Finance report is empty since yesterday. mart_revenue has nothing for run_20261216_2000.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (Finance report is empty for run_20261216_2000, and both ingest tasks have failed on every attempt in every run since 2026-12-16 00:01:50, so no new rates or customs data has reached mart_revenue.)
- Proposed, not applied: Pin partner-client back to 2.4.1 in ingestion/requirements.txt

Commit 3e48641 at 2026-12-15 23:19 bumped partner-client from 2.4.1 to 3.0.0. From the 2026-12-16 00:01 run onward, ingest_rates and ingest_customs raise TypeError on page_size on every attempt, so no new rates or customs data reaches mart_revenue. An engineer should pin the client back or update the call sites to the 3.0.0 signature.

## Root cause
Commit 3e48641 changed partner-client==2.4.1 to partner-client==3.0.0, and PartnerClient.fetch() no longer accepts the page_size keyword that ingest_rates and ingest_customs pass.

Component: `ingestion/requirements.txt (partner-client)`, time: 2026-12-15 23:19:00 UTC

## Causal chain
1. 2026-12-15 23:19:00 `ingestion/requirements.txt` Commit 3e48641 bumps partner-client from 2.4.1 to 3.0.0. [E15]
2. 2026-12-16 00:01:50 `ingest_rates` First attempt of the 00:00 run starts with the new client and fails. [E10]
3. 2026-12-16 00:02:05 `ingest_customs` ingest_customs fails the same way on its first attempt. [E10]
4. 2026-12-16 20:12:18 `ingest_rates` Third attempt of the 20:00 run fails with the TypeError, so the run is marked failed. [E03]
5. 2026-12-16 20:48:00 `mart_revenue` Finance report is found empty for run_20261216_2000 and the signal is raised. [E01]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 1289 minutes before the alert
- ingest_rates and ingest_customs have failed on every run since run_20261216_0000, including run_20261216_2000. mart_revenue and fct_revenue have no rows for run_20261216_2000, and the finance report is empty. The count of TypeError lines before the bump is zero (E23).

## Evidence for each claim
- The 2026-12-15 20:00 run ran ingest_rates with page_size=500 before the bump. [E12: "GET /v2/rates total_rows=4200 size=500 pages=9"]
- Every ingest attempt from 2026-12-16 00:01:50 onward failed. [E10: "run_20261216_2000 | ingest_rates | failed | 3 | 2026-12-16 20:11:50"]
- The bump commit changed only the partner-client pin in requirements.txt. [E15: "+partner-client==3.0.0"]
- partner-api is upstream of ingest_rates in the lineage. [E22: "upstream of ingest_rates: partner-api"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | The ingest jobs of run_20261215_2000 ran before the library bump and succeeded, so both ingest tasks are in state success in that run | == 2 | 2 | passed |
| P02 | S3 | Among ingest task runs that started on or after 2026-12-15 23:19 (the bump), none succeeded; before the bump, all ingest runs succeeded | == 0 | 0 | passed |
| P03 | S3 | Among all runs that started between 2026-12-15 20:00 and 2026-12-16 00:00, the ingest tasks that succeeded are exactly the two from run_20261215_2000, and no ingest task from the 12-16 00:00 run succeeded | == 2 | 2 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: ingestion/requirements.txt -> ingest_rates

## Ruled out
- S1: A partner_api.py signature change would also fail the 2026-12-15 run, but that run succeeded (E09 and E13 passed for S3 while S1 failed).
- S0: Ingest jobs fail on every attempt and mart_revenue has no rows for run_20261216_2000, so data is missing and this is not normal behaviour.

## Missing evidence
- The partner-client 3.0.0 changelog or fetch() signature, to confirm page_size was removed rather than renamed.
- Whether the client has been pinned back since 2026-12-16 failures started.

## Assumptions, not proven
- The TypeError comes from the newly installed partner-client 3.0.0, since the failures start on the first run after the bump and the log names PartnerClient.fetch().

## Proposed change (NOT APPLIED)
**Pin partner-client back to 2.4.1 in ingestion/requirements.txt** (code_change)

Commit 3e48641 changed the single line partner-client==2.4.1 to 3.0.0. In 3.0.0, PartnerClient.fetch() no longer accepts page_size, which ingest_rates and ingest_customs pass, so both jobs raise TypeError on every attempt from run_20261216_0000 onward. Restoring the pin returns the client to the signature the call sites use. The other two lines in the file were not changed by the commit and stay as they are.

```diff
--- a/repo/ingestion/requirements.txt
+++ b/repo/ingestion/requirements.txt
@@ -1,3 +1,3 @@
-partner-client==3.0.0
+partner-client==2.4.1
 google-cloud-storage==2.18.0
 psycopg==3.2.1
```

1. Apply the edit to repo/ingestion/requirements.txt.
2. Rebuild the ingestion environment so the pinned client is installed.
3. Rerun ingest_rates and ingest_customs for each window from run_20261216_0000 through the latest run, oldest first.
4. Rebuild fct_revenue, then mart_revenue, for the same windows.
5. Regenerate the finance report after mart_revenue is complete.

Stored data: Rerun ingest_rates and ingest_customs for every window from run_20261216_0000 onward, in time order. Then rebuild fct_revenue and mart_revenue for those windows. Run_20261216_2000 is the window the finance report found empty, so it must be included. Do not rebuild raw_shipments or stg_shipments; they were not affected.

### Risks
- The 3.0.0 release may contain fixes or features that other ingestion code relies on, and pinning back removes them. Mitigation: Check the 3.0.0 changelog and grep the repo for other 3.0.0-only calls before merging. The diff does not show any other change in the commit.
- Rerunning the failed windows could write duplicate rows into raw_rates or raw_customs if the earlier failed attempts wrote anything. Mitigation: Confirm the failed attempts wrote zero rows for each window before rerunning. The diagnosis reports that they failed on the first call, so they should have written nothing.
- The diagnosis has MEDIUM confidence and the call-site code was not read, so the pin may not be the only issue. Mitigation: After the rerun, confirm ingest_rates and ingest_customs succeed on the first attempt. If they still fail, escalate with the new error.

### Validation
- In job_runs, the count of failed ingest_rates and ingest_customs attempts with started_at on or after 2026-12-16 00:00 should be 0 for the rerun windows.
- In mart_revenue, the row count for run_20261216_2000 should be greater than 0.
- In the finance report, the revenue total for run_20261216_2000 should be non-empty and match fct_revenue for the same window.
- In the composer log, the count of 'unexpected keyword argument' TypeError lines after the rerun should be 0.

### Rollback
- If the rerun shows new failures or the pinned client breaks other jobs, restore the line to partner-client==3.0.0 and reopen the incident with the new error.
- Do the rollback before any further rerun, so that windows are not written with a client the team does not want.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
