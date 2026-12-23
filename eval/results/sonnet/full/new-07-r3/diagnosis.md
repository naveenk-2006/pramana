# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (Event timestamps for one hub feed (hyd) are about 5.5 hours in the future in every load since 2026-12-08 08:00. Hyd SLA and tracking figures are wrong, but no rows are lost and the other four feeds are clean.)

Since run_20261208_0800, every scan from the hyd feed has arrived with scanned_at about 329 minutes ahead of the run that loaded it. This looks like a +05:30 IST-vs-UTC shift on the partner side. The shift is already present in raw_scans, stg_scans does not change it, and no code or config commit touched the scan path before the first bad run.

## Root cause
From run_20261208_0800 the hyd scan feed started sending scanned_at about 329 minutes ahead of the load time, consistent with local IST time labelled as UTC. Earlier hyd runs, such as run_20261208_0400, were normal.

Component: `raw_scans (feed hyd)`, time: 2026-12-08 08:00:35 UTC

## Causal chain
1. 2026-12-08 08:00:35 `raw_scans` The hyd feed started delivering future-dated scanned_at in run_20261208_0800. Every hyd row in that run, 42 of 42, is after the run end. The run before it had 0. [E10, E18]
2. 2026-12-08 08:00:35 `stg_scans` stg_scans passes scanned_at through unchanged, so the shifted values flow downstream. [E15]
3. 2026-12-09 20:48:00 `fct_shipment_events` fct_shipment_events holds scans dated after the run that loaded them. The monitor raised SIG-7538 on this. [E08, E01]

## Evidence for each claim
- Only the hyd feed has scans dated after the run end. 385 of its 3317 raw rows are affected, and blr, del, bom and maa have 0. [E07: "hyd | 3317 | 385"]
- The problem starts exactly at run_20261208_0800. All 42 hyd rows in that run are late, while run_20261208_0400 had 0 late rows. [E10: "run_20261208_0800 | 42 | 42 | 319"]
- The shift is about 329.1160849382541 minutes on average between hyd runs before and after the start. That matches a +05:30 IST-vs-UTC offset. [E16: "329.1160849382541"]
- Staging does not alter timestamps. No scan has a different scanned_at between raw_scans and stg_scans, so the shift is already in the raw data. [E15: "actual value = 0 -> passed"]
- No scan-related code or config change preceded the first bad run. The commits between 2026-12-07 20:00 and 2026-12-08 08:15 touched mart_hub_sla.sql, jobs.yaml (lint) and partner_api.py (notes), which handles rates and customs and not scans. [E17: "partner_api.py: update notes"]
- The fact table is still affected. On 2026-12-09 all 226 hyd-hub rows are after their run end, and 15 on 2026-12-10 are too. [E08: "2026-12-09 | 226 | 226"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | From run_20261208_0800 onward, no non-hyd feed has scans dated after its run end, so the shift is specific to the hyd feed. | == 0 | 0 | passed |
| P02 | S1 | stg_scans does not alter scanned_at. The late timestamps already exist in raw_scans, so no scan has a different scanned_at between raw_scans and stg_scans. | == 0 | 0 | passed |
| P03 | S1 | The hyd feed's scan timestamps relative to run end moved forward by about 330 minutes (a +05:30 IST vs UTC shift) from run_20261208_0800 onward, compared with earlier runs. | between [310, 350] | 329.1160849382541 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A code change in stg_scans or load_scans would also shift other feeds or change scanned_at between raw and staging. Predictions P01 and P02 showed 0 late non-hyd rows and 0 changed timestamps, so S2 failed. The commit log has no scan-related change before the first bad run.

## Missing evidence
- Raw hyd landing files in gs://parcel-landing/scans/hyd, to confirm the timezone label the partner sent
- Any partner or hub notice about a scanner firmware, device or timezone change on 2026-12-08
- The hyd ingest_scans task row for run_20261208_0800, which was cut off in E18

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
