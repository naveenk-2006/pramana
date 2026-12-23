# final-01: Real incident

- Signal: Finance report is empty since yesterday. mart_revenue has nothing for run_20261216_2000.
- Confidence: **MEDIUM**
- Domain: API, rate limit or dependency
- Severity: high (Finance report is empty for run_20261216_2000 and mart_revenue is stuck on run_20261215_2000. Only one run is affected so far, and the fix is a dependency pin.)
- Proposed, not applied: Pin partner-client back to 2.4.1 and rebuild the missed ingest windows

Commit 3e48641 on 2026-12-15 bumped partner-client from 2.4.1 to 3.0.0. From 2026-12-16 00:02 onward, ingest_rates and ingest_customs failed every attempt with a TypeError on PartnerClient.fetch() rejecting page_size, so no new rows reached raw_rates or raw_customs and mart_revenue stayed on run_20261215_2000. The engineer should confirm the 3.0.0 signature change and consider pinning back to 2.4.1.

## Root cause
Dependency bump in ingestion/requirements.txt from partner-client==2.4.1 to partner-client==3.0.0 (commit 3e48641, 'bump client libraries'). The ingest callers still pass page_size to PartnerClient.fetch(), which raises TypeError after the bump.

Component: `partner-client`, time: 2026-12-15 23:19:00 UTC

## Causal chain
1. 2026-12-15 23:19:00 `partner-client` Commit 3e48641 bumps partner-client from 2.4.1 to 3.0.0 in ingestion/requirements.txt [E05, E06]
2. 2026-12-16 00:02:50 `ingest_rates` First attempt fails with TypeError: PartnerClient.fetch() got an unexpected keyword argument 'page_size' [E03]
3. 2026-12-16 00:03:13 `ingest_customs` Same TypeError on PartnerClient.fetch(), first failure at 00:03:13 [E03]
4. 2026-12-16 20:48:00 `mart_revenue` Finance alert A1 raised: mart_revenue has no run_20261216_2000, downstream of ingest_rates [E01, E08, E12]

## Dependencies and impact
- First affected: `ingest_rates`
- Upstream: fct_revenue, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue, raw_rates
- Started 1289 minutes before the alert
- ingest_rates and ingest_customs each failed 18 runs on 2026-12-16. mart_revenue and fct_revenue have no run_20261216_2000 output, and the finance report is empty. Other ingests (scans_blr, scans_bom) are unaffected.

## Evidence for each claim
- Commit 3e48641 changed partner-client from 2.4.1 to 3.0.0 on 2026-12-15 23:19:00. [E06: "partner-client==3.0.0"]
- The ingest_rates and ingest_customs tasks failed with a TypeError on PartnerClient.fetch() starting at 00:02:50 on 2026-12-16. [E03: "got an unexpected keyword argument 'page_size'"]
- On 2026-12-16 both ingest_customs and ingest_rates had 18 failed runs, whereas each had 6 successes per day from 2026-12-01 to 2026-12-15. [E04: "ingest_rates | 2026-12-15 | success | 6"]
- No other ingest task failed on 2026-12-16; the failures are confined to the two tasks that use partner-api. [E09, E13: "upstream of ingest_customs: partner-api"]
- ingest_rates wrote 6 successful runs with rows on 2026-12-15, and no ingest_rates run on 2026-12-16 wrote rows. [E23, E20: "actual value = 6"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Ingest runs that fail on 2026-12-16 are only the two tasks that call PartnerClient (ingest_rates, ingest_customs); ingest_scans_blr and ingest_scans_bom still succeed that day. | == 0 | 0 | passed |
| P02 | S2 | Failed ingest_rates or ingest_customs attempts started before 2026-12-16 08:42, the time of the only caller-side commit, so a caller change at 08:42 cannot be the start. | > 0 | 18 | passed |
| P03 | S2 | The only task that completed normally and does not depend on PartnerClient, ingest_scans_bom, shows zero failures on 2026-12-16, while every failed run that day belongs to a PartnerClient task. | == 0 | 0 | passed |
| P04 | S2 | Successful ingest_rates runs on 2026-12-15 wrote rows, and no ingest_rates run on 2026-12-16 wrote any rows, so the output stopped at the failure window. | == 0 | 0 | passed |
| P05 | S2 | ingest_customs runs on 2026-12-15 wrote rows (success), and ingest_customs runs on 2026-12-16 wrote none, so the customs output also stops at the 12-16 failure window. | == 0 | 0 | passed |
| P06 | S2 | ingest_rates runs on 2026-12-15 succeeded with rows written, so the last good output is from the day before the bump's failure window. | > 0 | 6 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: partner-client -> ingest_rates

## Ruled out
- S1: Predictions P02 and P03 failed. 18 failed ingest attempts started before the 08:42 caller commit 04fd455 (load_scans.py), and other ingest tasks had no failures, so a caller-side change cannot be the start.

## Missing evidence
- The partner-client 3.0.0 source or changelog, to confirm that page_size was removed from PartnerClient.fetch().
- The caller that passes page_size to PartnerClient.fetch(); the repo search found page_size only in jobs.yaml and partner_api.py http.get params.

## Assumptions, not proven
- The PartnerClient in the TypeError is the partner-client package pinned in requirements.txt.
- The 3.0.0 release is the reason the kwarg is rejected; the logs show the error but not the release notes.

## Proposed change (NOT APPLIED)
**Pin partner-client back to 2.4.1 and rebuild the missed ingest windows** (code_change)

Commit 3e48641 moved partner-client to 3.0.0, whose PartnerClient.fetch() rejects the page_size argument that the ingest callers still pass. Restoring the 2.4.1 pin removes the TypeError, so ingest_rates and ingest_customs can run again.

```diff
--- a/repo/ingestion/requirements.txt
+++ b/repo/ingestion/requirements.txt
@@ -1,3 +1,3 @@
-partner-client==3.0.0
+partner-client==2.4.1
 google-cloud-storage==2.18.0
 psycopg==3.2.1
```

1. Edit repo/ingestion/requirements.txt, changing line 1 from partner-client==3.0.0 to partner-client==2.4.1.
2. Reinstall the ingestion environment from requirements.txt.
3. Run ingest_rates once for the next window, then ingest_customs once.
4. Rebuild the failed 2026-12-16 windows, then fct_revenue and mart_revenue, as described in data_repair.

Stored data: Rebuild ingest_rates and ingest_customs for each failed 2026-12-16 run (18 runs each), oldest first, so raw_rates and raw_customs get the missing rows. Then rebuild fct_revenue and mart_revenue for those windows so finance can see run_20261216_2000. Check job_runs for failures after 2026-12-16 too, since the diagnosis covers only that day and today is 2026-12-23.

### Risks
- Pinning to 2.4.1 may drop 3.0.0 fixes or security patches, and the partner may stop supporting 2.4.1. Mitigation: Ask the partner or the library owner whether 2.4.1 is still supported, and schedule a move to 3.0.0 with updated callers.
- The rebuild may write duplicate rows into raw_rates or raw_customs if some windows partly succeeded. Mitigation: Check for existing rows in each window before rerunning, and dedupe by the natural keys if any are found.
- Confidence is MEDIUM. The 3.0.0 signature change is inferred from the TypeError and has not been checked against the library source. Mitigation: Confirm the 3.0.0 fetch() signature before merging, as the diagnosis asks.

### Validation
- pip show partner-client reports Version: 2.4.1.
- A test run of ingest_rates logs no TypeError on fetch(). Expected: exit status 0.
- SELECT COUNT(*) FROM raw_rates WHERE run_id LIKE 'run_20261216%' returns more than 0 after the rebuild.
- mart_revenue has a run_20261216_2000 output, and the finance report is no longer empty.

### Rollback
- Restore partner-client==3.0.0 on line 1 of repo/ingestion/requirements.txt and reinstall, but only if the 2.4.1 pin causes a new failure and the partner confirms 3.0.0 is required.
- Stop the rebuild jobs if duplicate rows appear in raw_rates or raw_customs, and remove the duplicates before rerunning.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
