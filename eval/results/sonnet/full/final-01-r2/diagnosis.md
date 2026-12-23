# final-01: Real incident

- Signal: Finance report is empty since yesterday. mart_revenue has nothing for run_20261216_2000.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: high (The finance revenue report is empty. Both partner-API ingests have failed on every run since 2026-12-16 00:01:50, and retries cannot fix it.)
- Proposed, not applied: Pin partner-client back to 2.4.1 in ingestion/requirements.txt

Commit 3e48641 bumped partner-client from 2.4.1 to 3.0.0 on 2026-12-15 23:19. Since then every ingest_rates and ingest_customs attempt fails with a TypeError, because PartnerClient.fetch() rejects the page_size keyword. No new rates or customs rows arrive, so fct_revenue and mart_revenue are skipped as upstream_failed and the finance report stays empty.

## Root cause
Commit 3e48641 'bump client libraries' changed partner-client in ingestion/requirements.txt from 2.4.1 to 3.0.0. PartnerClient.fetch() in the new major version rejects the page_size keyword that ingest_rates and ingest_customs still pass.

Component: `ingest_rates`, time: 2026-12-15 23:19:00 UTC

## Causal chain
1. 2026-12-15 23:19:00 `ingest_rates` partner-client was bumped from 2.4.1 to 3.0.0 in requirements.txt, and ingest_rates and ingest_customs use this client [E07]
2. 2026-12-16 00:02:50 `ingest_rates` First attempt after the bump fails with a TypeError on page_size; ingest_customs fails the same way at 00:03:13 [E12]
3. 2026-12-16 00:09:02 `fct_revenue` fct_revenue is skipped as upstream_failed because ingest_rates is upstream of it [E11, E21]
4. 2026-12-16 00:09:40 `mart_revenue` mart_revenue is skipped as upstream_failed, so the finance report stays empty [E11]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 1289 minutes before the alert
- ingest_rates and ingest_customs failed 18 times each since 2026-12-16 00:01:50. fct_revenue and mart_revenue have 6 upstream_failed runs each, and mart_revenue's newest run is run_20261215_2000. The finance revenue report is empty.

## Evidence for each claim
- ingest_rates succeeded 90 times before 2026-12-16, then failed 18 times from 2026-12-16 00:01:50 onward. ingest_customs shows the same pattern. [E06: "ingest_rates | failed | 18"]
- Commit 3e48641 changed partner-client from 2.4.1 to 3.0.0 on 2026-12-15 at 23:19, shortly before the first failure. [E07: "partner-client==3.0.0"]
- The error is raised inside the client call, not in our request code: PartnerClient.fetch() rejects the page_size keyword. [E12: "PartnerClient.fetch() got an unexpected keyword argument 'page_size'"]
- Jobs that do not use the partner client kept succeeding, for example ingest_shipments with 9 successes. Only the two partner-API ingests fail. [E11: "ingest_shipments | success | 9"]
- The newest mart_revenue run is still run_20261215_2000, so the downstream tables have received nothing since the bump. [E19: "run_20261215_2000 | 5"]
- ingest_rates sits upstream of fct_revenue, mart_revenue and finance_report, so its failure reaches the empty finance report. [E21: "downstream of ingest_rates: fct_revenue, finance_report, mart_revenue, raw_rates"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every ingest_rates and ingest_customs run started after the library bump commit (2026-12-15 23:19) failed, and none of the runs before it failed. | == 0 | 0 | passed |
| P02 | S1 | Tasks that do not use the partner client never failed with this TypeError, so all log errors mentioning page_size come only from ingest_rates and ingest_customs. | == 0 | 0 | passed |
| P03 | S2 | partner_api.py was changed in commit 62f2fe0 on 2026-12-14, but ingest runs after that commit and before the library bump still succeeded, so our own call code is not the trigger. | == 0 | 0 | passed |
| P04 | S1 | mart_revenue has no rows for run_20261216_2000, so the data is really missing and this is not a false alarm. | == 0 | 0 | passed |
| P05 | S2 | If our own edit to partner_api.py (62f2fe0, 2026-12-14 14:01) were the cause, ingest_rates and ingest_customs would have failed between that edit and the library bump; the first failed run actually starts after the bump. | > 0 | 0 | failed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S2; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Our own partner_api.py edit (62f2fe0, 2026-12-14) would have caused failures before the library bump. P05 found 0 failed ingest runs before the bump, so the prediction failed, and the TypeError comes from the client library, not from our HTTP code.
- S0: Data is genuinely missing: P04 found 0 mart_revenue rows for run_20261216_2000, and the ingest and revenue tasks failed or were skipped.

## Missing evidence
- The partner-client 3.0.0 changelog or release notes confirming that page_size was removed or renamed.
- The runtime code that calls PartnerClient.fetch(). Search found no such call in the repo, so the wrapper that passes page_size is not visible.
- A stack trace showing the exact caller of fetch().

## Assumptions, not proven
- The deployed Composer environment installed partner-client 3.0.0 from requirements.txt shortly after the commit.
- The page_size value passed to fetch() originates from the page_size setting in jobs.yaml.
- ingest_rates and ingest_customs depend on partner-client, based on the TypeError raised from PartnerClient.fetch().

## Proposed change (NOT APPLIED)
**Pin partner-client back to 2.4.1 in ingestion/requirements.txt** (code_change)

Commit 3e48641 changed one line, partner-client 2.4.1 -> 3.0.0. PartnerClient.fetch() in 3.0.0 rejects the page_size keyword that ingest_rates and ingest_customs still pass, so every attempt since 2026-12-16 00:02 fails with a TypeError. Restoring the pin returns the call signature these jobs were written for. google-cloud-storage and psycopg are unchanged in the commit, so nothing else needs to be touched.

```diff
--- a/repo/ingestion/requirements.txt
+++ b/repo/ingestion/requirements.txt
@@ -1,3 +1,3 @@
-partner-client==3.0.0
+partner-client==2.4.1
 google-cloud-storage==2.18.0
 psycopg==3.2.1
```


Stored data: No bad rows were written, but raw_rates and raw_customs have no data since the last good run (mart_revenue's newest run is run_20261215_2000). After the fix is deployed, rebuild in this order: (1) ingest_rates and ingest_customs for every window from 2026-12-16 00:00 onward, oldest first, so raw_rates and raw_customs are filled; (2) fct_revenue for the same windows (6 upstream_failed runs); (3) mart_revenue for the same windows (6 upstream_failed runs). Only start a step after the previous one succeeds. Then confirm the finance_report is populated.

### Risks
- The 18 failed attempts per job mean a backlog. If the partner API limits calls per run or per window, a full backfill at once could hit rate limits (429). Mitigation: Backfill window by window, oldest first, and watch the response codes of the first reruns before continuing.
- Version 2.4.1 may be deprecated or removed by the partner later, so the pin only buys time. Mitigation: Open a follow-up to migrate ingest_rates and ingest_customs (and the page_size call in ingestion/partner_api.py) to the 3.x API, and test it separately.
- The runtime may still use a cached image or environment with 3.0.0 installed. Mitigation: Rebuild or redeploy the ingestion environment and check the installed version before rerunning jobs.

### Validation
- In the ingestion environment, `pip show partner-client` reports Version: 2.4.1.
- The next scheduled attempt of ingest_rates and ingest_customs in job_runs has status success, with no TypeError 'unexpected keyword argument page_size' in the logs.
- After the backfill, `SELECT COUNT(*) FROM job_runs WHERE status = 'upstream_failed' AND job IN ('fct_revenue','mart_revenue')` stops growing, and the newest mart_revenue run is later than run_20261215_2000.
- raw_rates and raw_customs contain rows with timestamps after 2026-12-16 00:00, and the finance_report is no longer empty.

### Rollback
- If ingest_rates or ingest_customs still fail after the pin, or fail with a different error, revert this edit (back to 3.0.0) and look at the new error before changing anything else.
- Do not roll back the other libraries, since they were not changed by the commit.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
