# inc-08: Real incident

- Signal: scan_events dropped to 149 in run_20261211_1200, same slot yesterday was 181. No task failed.
- Confidence: **MEDIUM**
- Domain: SQL or transformation
- Severity: medium (mart_hub_sla and fct_shipment_events scan counts are low for every hub on 2026-12-11 12:00. The failing stage reports success, so no failure alert fired, and revenue and other downstream tables were not checked.)

Commit 0d394e6 at 2026-12-11 07:10:00 changed the stg_scans filter from (status IS NULL OR status <> 'TEST') to status <> 'TEST', so scans with NULL status are dropped. The 12:00 run on 2026-12-11 staged 149 rows instead of 185, and mart_hub_sla shows 149 scan_events against 181 the day before. All ingest and transform tasks reported success, so no failure alert fired.

## Root cause
commit 0d394e6 replaced the WHERE clause (status IS NULL OR status <> 'TEST') with status <> 'TEST', which drops every raw scan whose status is NULL.

Component: `stg_scans`, time: 2026-12-11 07:10:00 UTC

## Causal chain
1. 2026-12-11 07:10:00 `stg_scans` commit 0d394e6 by Fatima Sheikh removes the NULL-status allowance from the test filter [E13]
2. 2026-12-11 12:05:20 `stg_scans` stg_scans run for 2026-12-11 12:00 writes 149 rows and reports success [E21]
3. 2026-12-11 12:48:00 `mart_hub_sla` data-monitor raises SIG-6953 because mart_hub_sla scan_events fell to 149 from 181 [E01]

## Evidence for each claim
- Commit 0d394e6 at 2026-12-11 07:10:00 changed stg_scans.sql so that NULL-status rows are no longer kept. [E15: "-  AND (status IS NULL OR status <> 'TEST')"]
- Staging for run_20261211_1200 holds 149 rows, down from 181 in run_20261210_1200. [E24: "run_20261211_1200 | 149"]
- run_20261210_1200 kept its 40 NULL-status rows in stg_scans, before the commit. [E19: "run_20261210_1200 | 40"]
- The raw_scans table holds 36 NULL-status rows for run_20261211_1200, and all 36 are absent from stg_scans. [E28, E27: "null_status_raw_1211"]
- The stg_scans job and all ingest tasks reported success on 2026-12-11, so no task failure exists to alert on. [E21: "stg_scans | sa-transform | 2026-12-11 12:05:20"]
- The stg_scans.sql comment states that NULL status is expected from old handheld scanners, so dropping NULLs is not the intended behaviour. [E07: "status can be null: old handheld scanners do not send it"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Non-TEST raw_scans rows for run_20261211_1200 that are missing from stg_scans number about 32, the drop from 181 to 149 in staging. | between [30, 34] | 36 | failed |
| P02 | S4 | If stg_scans for run_20261211_1200 keeps NULL-status rows (status IS NULL OR status <> 'TEST'), it holds 185 rows, the full non-TEST raw count, so the 36 missing rows are exactly the NULL-status rows. | == 185 | 185 | passed |
| P03 | S4 | If the pre-commit filter is restored (status IS NULL OR status <> 'TEST') for run_20261211_1200, stg_scans count returns to 185; under current logic the NULL-status raw rows in run_20261211_1200 number 36. | == 36 | 36 | passed |
| P04 | S4 | Raw_scans for run_20261211_1200 holds 36 NULL-status rows, and raw_scans for run_20261210_1200 holds 40 NULL-status rows, so the NULLs reach raw in both runs and only staging differs. | == 76040 | 36040 | failed |
| P05 | S4 | stg_scans for run_20261211_1200 holds zero NULL-status rows, because the current filter drops all of them, while other feeds' non-NULL rows still remain. | == 0 | 0 | passed |
| P06 | S4 | Raw_scans NULL-status rows for run_20261211_1200 that are absent from stg_scans number 36, and every such row has a NULL status, so no non-NULL row is lost. | == 0 | 0 | passed |
| P07 | S4 | Restoring the pre-commit predicate (status IS NULL OR status <> 'TEST') for run_20261211_1200 brings the staged row count back to 185, the non-TEST raw total. | == 185 | 185 | passed |
| P08 | S4 | Staged row count for run_20261210_1200 is 181 under the current predicate, and it stays 181 if the old predicate is applied, because that run already kept its NULL rows. | == 181 | 181 | passed |
| P09 | S4 | Raw_scans rows for run_20261211_1200 with NULL status number 36, and all of them are absent from stg_scans, so the restored predicate adds exactly these rows back. | == 36 | 36 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 1 failed for S4
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2, S3
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Predicted all 36 missing rows come from one feed; actual value was 36 with rows spread over all five feeds (E11), and the test failed (E12).
- S2: Upstream DEL feed loss does not explain it: the missing rows are NULL-status rows across all feeds, and raw_scans still holds 185 non-TEST rows in run_20261211_1200 (E14).
- S3: Opened as a duplicate of the single-feed skip hypothesis; not tested separately, and the feed breakdown in E11 already excludes it.

## Missing evidence
- Confirmation of the SQL version actually executed in the 12:05 run, to verify the old predicate was live before 07:10
- Business confirmation that NULL-status scans should be kept (the file comment suggests yes)
- Check of mart_revenue and fct_revenue for the same run, since they may read stg_scans downstream
- Diff of ac49b66 (bigger worker for shipment events, 07:25) to rule out a second cause

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
