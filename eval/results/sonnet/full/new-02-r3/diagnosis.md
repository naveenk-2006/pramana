# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **MEDIUM**
- Domain: application code
- Severity: high (Scan ingestion has silently written 0 rows in every run since 2026-12-16 12:00 while Airflow shows success. The operations dashboard has had no scan events for about 24 hours.)

Commit 72abb83 changed load_scans.py to read gs://parcel-landing/scans/{feed[:2]}/ instead of the full feed folder, and it was deployed at 11:33 on 2026-12-16. Every ingest_scans_* task has since logged the file as not found and treated it as empty, so it writes 0 rows and reports success. stg_scans, fct_shipment_events and mart_hub_sla therefore have no scan events from run_20261216_1200 on.

## Root cause
Commit 72abb83 'load_scans: short feed folder' changed the GCS path from scans/{feed}/{window}.json to scans/{feed[:2]}/{window}.json. Feeds are blr, del, bom, hyd and maa, so the loader now looks in bl, de, bo, hy and ma. Those files are not found, and the loader treats a missing file as empty.

Component: `ingestion/load_scans.py`, time: 2026-12-16 11:31:00 UTC

## Causal chain
1. 2026-12-16 11:31:00 `ingestion/load_scans.py` Commit 72abb83 truncates the feed folder name to 2 letters in the GCS path. [E11]
2. 2026-12-16 11:33:00 `cloud-build` The change is deployed to the platform before the next scan run. [E19]
3. 2026-12-16 12:00:39 `ingest_scans_blr` The first run after the deploy looks in the truncated folder, does not find the file and treats it as empty. The other four feeds do the same. [E08]
4. 2026-12-16 12:05:56 `stg_scans` stg_scans finishes with no input rows. [E08]
5. 2026-12-17 12:09:54 `mart_hub_sla` The mart task still reports success but writes 0 rows, so the dashboard shows no scan events. [E04]

## Evidence for each claim
- Scan ingestion was healthy up to run_20261216_0800 and wrote 0 scan rows from run_20261216_1200 onward, while shipment ingestion kept writing rows. [E07: "run_20261216_1200 | 0 | 111"]
- Commit 72abb83 changed the loader path to use feed[:2], and the deploy log shows it went out before the 12:00 run. [E11, E19: "feed[:2]"]
- Each of the five ingest_scans_* tasks logged the 'not found, treated as empty file' message 7 times, from the 2026-12-16 12:00 run through the 2026-12-17 12:00 run, so the failure has been continuous since the deploy. [E21: "ingest_scans_blr | 7 | 2026-12-16 12:00:39"]
- In the 2026-12-17 12:00 run every ingest_scans task reports success with 0 rows, so Airflow stays green. [E04: "ingest_scans_blr | success | sa-ingest | 0"]
- Before the change all 5 feeds had scan rows in the last healthy run, so the files were being delivered and found. This does not fit an upstream delivery stop. [E23: "actual value = 5"]
- No raw_scans rows exist for any run since the deploy (count 0), so nothing was loaded after the path change. [E22: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No 'not found, treated as empty file' log message exists before the commit 72abb83 at 2026-12-16 11:31:00, so the missing files only began after the path change. | == 0 | 0 | passed |
| P02 | S1 | Every 'not found' message refers to a 2-letter feed folder, as feed[:2] produces, and none refers to a full 3-letter hub folder. | == 0 | 0 | passed |
| P03 | S1 | No raw_scans rows exist for any run from run_20261216_1200 onward, so every ingest_scans_* task loaded nothing after the deploy of the feed[:2] path. | == 0 | 0 | passed |
| P04 | S1 | Before the deploy, all five feeds (blr, del, bom, hyd, maa) had scan rows in raw_scans, so the full feed folders held files that the truncated path no longer reaches. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: cloud-build -> ingest_scans_blr

## Ruled out
- S2: No 'not found' message exists before commit 72abb83, and all 5 feeds had scan rows in run_20261216_0800. The files were being delivered and found until the path changed, so the S2 predictions failed.

## Missing evidence
- A GCS listing to confirm the full-name folders (blr, del, bom, hyd, maa) still hold the scan files for the missed windows
- The contents of the scan windows since 2026-12-16 12:00, to plan a backfill
- Whether the later commit e07b325 changed the path again (the diff was not inspected)

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
