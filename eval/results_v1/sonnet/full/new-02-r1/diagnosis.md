# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **LOW**
- Domain: application code
- Severity: high (Scan ingestion has written zero rows on every run since run_20261216_1200, while all Airflow tasks report success. Scan events are missing downstream for all five hubs, including the SLA mart and the tracking portal export.)

Commit 72abb83 changed load_scans.py to read gs://parcel-landing/scans/{feed[:2]}/..., so the loaders look in 2-character folders such as 'bl' instead of 'blr'. The files are not found and are silently treated as empty. Every ingest_scans task writes 0 rows and still succeeds, so stg_scans, fct_shipment_events and mart_hub_sla are empty from run_20261216_1200 onward.

## Root cause
Commit 72abb83 'load_scans: short feed folder' changed the GCS path to scans/{feed[:2]}/{window}.json, cutting the feed name to 2 characters (blr -> bl, del -> de). The loader treats the missing file as an empty file instead of failing.

Component: `load_scans.py`, time: 2026-12-16 11:31:00 UTC

## Causal chain
1. 2026-12-16 11:31:00 `load_scans.py` Commit 72abb83 truncates the feed to 2 characters in the GCS source path [E07]
2. 2026-12-16 12:00:39 `ingest_scans_blr` First run after the deploy looks in the 'bl' folder, finds no file and treats it as empty [E14]
3. 2026-12-17 12:01:33 `ingest_scans_blr` In the signal run the loader finishes successfully with 0 rows written [E10]
4. 2026-12-17 12:05:40 `stg_scans` Staging receives no scans and writes 0 rows [E10]
5. 2026-12-17 12:09:54 `mart_hub_sla` The mart is built with 0 rows, so the dashboard shows no scan events [E04]

## Evidence for each claim
- Scan loading was normal up to run_20261216_0800 and dropped to 0 rows at run_20261216_1200, the first run after the commit. [E09: "run_20261216_1200 | 0 | 5"]
- In run_20261217_1200 all five ingest_scans tasks wrote 0 rows and still reported success, while shipments (116 rows) loaded normally. [E04: "ingest_scans_blr | success | 0"]
- The 'not found' logs use 2-character folders such as de, derived from the feed names, which matches the feed[:2] truncation. [E10: "gs://parcel-landing/scans/de/2026121712.json not found, treated as empty file"]
- The change from commit 72abb83 was deployed to production by Cloud Build two minutes after the commit, before the first empty run. [E18: "Deployed parcel-platform: load_scans: short feed folder"]
- After the commit, all 5 hub loaders log the not-found, treated-as-empty message, so the failure is not limited to one hub. [E21: "actual value = 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No 'not found, treated as empty file' log lines exist before the commit time 2026-12-16 11:31, so the empty reads begin only after the path change. | == 0 | 0 | passed |
| P02 | S1 | Every post-commit 'not found' path uses a 2-character folder, never the full feed name, matching the feed[:2] truncation. | == 0 | 0 | passed |
| P03 | S1 | Before the commit time 2026-12-16 11:31, no ingest_scans task ever wrote 0 rows, so the empty reads start exactly at the first run after the path change and not at some earlier upstream gap. | == 0 | 0 | passed |
| P04 | S1 | Across all runs from 2026-12-16 12:00 on, every ingest_scans 'not found' log line names a 2-character folder, and none of the five hubs has any run where a file was found. A hub-side outage (S2) would not necessarily hit all five hubs from the same run. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [ ] The main rival explanation was refuted: refuted: none; still open: S0, S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: load_scans.py -> ingest_scans_blr

## Ruled out
- S2: Hubs stopping file delivery would not explain why the empty reads start exactly at the first run after the deploy of 72abb83, why every not-found path uses a truncated 2-character folder, or why no ingest_scans task wrote 0 rows before the commit. The only audit event concerns the parcel-archive bucket, not parcel-landing. S2 was not directly disproven, because the landing bucket contents are not available.

## Missing evidence
- A listing of gs://parcel-landing/scans/ showing the files exist under the full feed names (blr/, del/) and not under bl/, de/
- The feed names passed to load() by the DAG, to confirm exactly how the folder names are built
- Confirmation that source files for 2026-12-16 12:00 onward are still in the bucket and can be backfilled

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
