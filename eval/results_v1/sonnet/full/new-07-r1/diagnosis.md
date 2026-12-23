# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Every hyd scan since run_20261208_0800 is dated about 5.5h too late. The fault is ongoing, with 377 staged rows already future-dated, and it flows into fct_shipment_events and the hub SLA numbers.)

From run_20261208_0800 onward, the hyd scan feed delivers scanned_at about 5.5 hours later than before, consistent with IST local time labelled as UTC. The shift is already present in raw_scans, so the staging SQL and the load_scans.py commit are not the cause. The run_20261208_0400 hyd load was normal and the run_20261208_0800 hyd load was shifted. The other four feeds are unaffected.

## Root cause
The hyd feed started sending scanned_at about 5.48h later (consistent with IST +5:30 labelled as UTC) in the ingest_scans_hyd load of run_20261208_0800. The run_20261208_0400 hyd load was not shifted. No code or config change on our side explains it.

Component: `raw_scans`, time: 2026-12-08 08:01:35 UTC

## Causal chain
1. 2026-12-08 08:01:35 `ingest_scans_hyd` First hyd scan load with shifted scanned_at: all 42 rows are later than the run end, while the previous run (run_20261208_0400) had none [E20, E19]
2. 2026-12-08 08:06:42 `fct_shipment_events` The shifted hyd scans are carried unchanged into fct_shipment_events [E20]
3. 2026-12-09 20:48:00 `fct_shipment_events` Monitor flags scans with scanned_at later than the run that loaded them [E01]

## Evidence for each claim
- Only the hyd feed has future-dated scans: 377 of its 3236 staged rows, and no other feed has any. [E04: "hyd | 3236 | 377"]
- The hyd shift begins exactly at run_20261208_0800: all 42 of its hyd rows are later than the run end, while run_20261208_0400 has 0. [E19: "run_20261208_0800 | 42 | 2026-12-08 09:34:00"]
- Average hyd scan time relative to run start jumped from -2.29 hours in the previous run to 3.55 hours in run_20261208_0800. [E07: "run_20261208_0400 | 25 | -2.29 | -0.65"]
- The average hyd shift in raw_scans is 5.48 hours, which matches an IST +5:30 offset. [E13: "actual value = 5.48"]
- The future-dated hyd rows (385) are already in raw_scans, so the staging SQL is not the cause. [E10: "actual value = 385"]
- The other feeds show no shift: their average differs by only 0.08 hours before versus after. [E18: "actual value = 0.08"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The shift is already present in raw_scans: hyd rows from run_20261208_0800 onward have scanned_at later than the run end, so the source feed is sending local IST time labelled as UTC. | > 300 | 385 | passed |
| P02 | S1 | In raw_scans the hyd feed is shifted by a constant IST offset: average (scanned_at minus run start) for runs from run_20261208_0800 onward is 5 to 6 hours greater than for earlier runs. | between [5, 6] | 5.48 | passed |
| P03 | S1 | Hyd scans already shifted into the future exist in runs that started before the load_scans.py commit at 09:38 on 2026-12-08, so the code change cannot be the cause. | > 0 | 42 | passed |
| P04 | S1 | The other four feeds show no shift: average scanned_at minus run start for runs from run_20261208_0800 onward differs from earlier runs by less than 0.5 hours. | < 0.5 | 0.08 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The shift is already in raw_scans (385 future-dated hyd rows), upstream of stg_scans.sql, and the prediction for S2 failed.
- S3: 42 shifted hyd rows exist in runs that started before the load_scans.py commit at 09:38 on 2026-12-08, and the prediction for S3 failed.

## Missing evidence
- Raw hyd landing files in gs://parcel-landing/scans/hyd from before and after 2026-12-08 08:00
- Any notice or change record from the hyd hub or its handheld scanner vendor about timezone or firmware
- Ingestion logs showing the hyd file contents or metadata at the first shifted run

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
