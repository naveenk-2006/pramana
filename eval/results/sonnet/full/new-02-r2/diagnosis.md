# new-02: Real incident

- Signal: No scan events on the operations dashboard in run_20261217_1200. Airflow is all green.
- Confidence: **HIGH**
- Domain: application code
- Severity: high (No scan rows have reached raw_scans, stg_scans, fct_shipment_events or mart_hub_sla for any hub since run_20261216_1200. The operations dashboard and tracking portal export are empty, and every task reports success, so Airflow raises no alert.)

A deploy of commit 72abb83 changed load_scans.py to read gs://parcel-landing/scans/{feed[:2]}/..., so the folder became 'bl' instead of 'blr'. The loader treats the missing files as empty, so every scan ingest has written 0 rows since run_20261216_1200 while Airflow stays green. mart_hub_sla for run_20261217_1200 is therefore empty.

## Root cause
Commit 72abb83 'load_scans: short feed folder' changed the read path in load_scans.py from scans/{feed}/{window}.json to scans/{feed[:2]}/{window}.json, and it was deployed by cloud-build. The 2-letter folders (bl, de, bo, ma, hy) are not found and the loader treats a missing file as empty.

Component: `ingest_scans_blr`, time: 2026-12-16 11:33:00 UTC

## Causal chain
1. 2026-12-16 11:33:00 `cloud-build` Deploy of the load_scans change that shortens the feed folder [E24]
2. 2026-12-17 12:00:39 `ingest_scans_blr` The shortened path is not found and treated as an empty file; the other four scan feeds behave the same way [E08, E26]
3. 2026-12-17 12:05:40 `stg_scans` stg_scans receives no scans and writes 0 rows [E08]
4. 2026-12-17 12:48:00 `mart_hub_sla` mart_hub_sla writes 0 rows for run_20261217_1200 and support reports no scan events on the dashboard [E04, E23]

## Evidence for each claim
- Commit 72abb83 changed the scan read path to use feed[:2], which cuts 'blr' to 'bl'. [E11: "scans/{feed[:2]}/{window}.json"]
- In run_20261217_1200 the scan ingest tasks report success but wrote 0 rows, while shipments still loaded 116 rows. [E04: "ingest_scans_blr | success | 0"]
- The ingest logs show the 2-letter path not found and treated as empty for the 12:00 window. [E08: "gs://parcel-landing/scans/bl/2026121712.json not found, treated as empty file"]
- The same not-found pattern repeats for every 4-hour run from 2026-12-16 12:00 onward, which is the first run after the deploy. [E12: "2026121616.json not found, treated as empty file"]
- raw_scans has zero rows for all runs from run_20261216_1200 onward (predicted before the query ran). [E14: "actual value = 0"]
- The last run with scans in raw_scans is run_20261216_0800 for every feed, just before the deploy. [E16: "run_20261216_0800"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No 'not found, treated as empty file' log lines exist before the 72abb83 commit time, so the empty reads began only after the path change. | == 0 | 0 | passed |
| P02 | S1 | Every run from run_20261216_1200 onward has zero raw_scans rows, while all runs before the commit have scans. | == 0 | 0 | passed |
| P03 | S1 | Before commit 72abb83, ingest logs reference 3-letter feed folders such as scans/blr/, and from the commit onward no log line references them, because the path became 2 letters. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A partner outage would not change the path format. Prediction P03 contradicted it, and all five feeds fail identically from the first run after the deploy while shipments, rates and customs still arrive.

## Missing evidence
- A listing of gs://parcel-landing/scans/ confirming the files exist under the 3-letter folders and not the 2-letter ones
- Logs from before 2026-12-16 11:31 showing the old successful path
- Confirmation that the missed scan windows can be re-read, since a backfill is needed

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
