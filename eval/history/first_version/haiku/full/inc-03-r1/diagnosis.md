# inc-03: Real incident

- Signal: scan_events for run_20261217_1600 is 162, cleaned scans for the same run is 202. All tasks report success.
- Confidence: **MEDIUM**
- Domain: data quality or source data
- Severity: high (40 of the 202 cleaned scans for run_20261217_1600 are missing from mart_hub_sla, and the MAA hub has lost its scans in every run since 12:00 on 2026-12-17. The data is wrong, not late, and no task reports a failure.)

The MAA scan feed began sending 10-character zero-padded shipment_ids from run_20261217_1200, while shipments and earlier MAA scans use 7-character ids. The fct_shipment_events join to raw_shipments_index therefore drops every MAA scan, so mart_hub_sla shows 162 scan_events against 202 cleaned scans for run_20261217_1600.

## Root cause
The MAA scan feed began sending zero-padded 10-character shipment_ids (for example 0007429163) from run_20261217_1200. The 08:00 run used 7-character ids.

Component: `raw_scans (feed maa)`, time: 2026-12-17 12:01:20 UTC

## Causal chain
1. 2026-12-17 12:01:20 `raw_scans` MAA scan feed loaded run_20261217_1200 with 10-character zero-padded shipment_ids [E29]
2. 2026-12-17 12:05:41 `stg_scans` stg_scans kept the padded MAA rows for run_20261217_1200, so they reached the fct join [E30]
3. 2026-12-17 12:06:33 `fct_shipment_events` fct_shipment_events joins to raw_shipments_index on the 7-character shipment_id, so the padded MAA scans are dropped and the run has 152 rows [E29]
4. 2026-12-17 16:06:44 `fct_shipment_events` run_20261217_1600 has 162 fct rows, with no MAA rows, and mart_hub_sla is built from this table [E29]
5. 2026-12-17 16:48:00 `mart_hub_sla` The data-monitor raised SIG-1531 because mart_hub_sla shows 162 scan_events against 202 cleaned scans [E01]

## Evidence for each claim
- The MAA scan feed sent 7-character ids in run_20261217_0800 and switched to 10-character ids from run_20261217_1200. [E32: "run_20261217_0800 | maa | 7 | 40"]
- All 40 MAA scans in run_20261217_1600 have 10-character shipment_ids and none match raw_shipments. [E22: "10 | 40 | 40"]
- Stripping leading zeros from the MAA ids makes all 40 MAA scans match raw_shipments, which confirms the padding as the cause. [E35: "actual value = 40 -> passed"]
- The alert shows 162 scan_events for run_20261217_1600, while stg_scans wrote 202 cleaned rows for the same run. [E01, E05: "Finished, rows_written=202"]
- stg_scans only removes TEST rows and does not trim or pad shipment_id, so the padding reaches the fct join unchanged. [E38: "AND (status IS NULL OR status <> 'TEST')"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Distinct MAA shipment_ids in raw_shipments for this run are fewer than the 40 MAA scans, so the fct join drops scans whose shipments never arrived. | == 40 | 38 | failed |
| P02 | S1 | All 10-character shipment_ids in stg_scans for this run are absent from raw_shipments, because the MAA scan feed writes ids in a format the shipment load does not produce. | == 40 | 40 | passed |
| P03 | S1 | In runs before 2026-12-17, MAA scans with 10-character shipment_ids are zero, so the 10-character format starts with this run. | == 0 | 40 | failed |
| P04 | S1 | Every 10-character MAA shipment_id in the 16:00 run starts with '000', matching the zero-padded 7-character ids from raw_shipments, so the feed is padding ids with three leading zeros. | == 40 | 40 | passed |
| P05 | S1 | If the join uses the 7-character id after stripping leading zeros, all 40 MAA scans in the 16:00 run match raw_shipments, so the MAA row count in fct_shipment_events goes from 0 to 40. | == 40 | 40 | passed |
| P06 | S1 | Every 10-character MAA scan id in the 12:00 run, once its leading zeros are stripped, matches a raw_shipments id, so the padding is the only difference. | == 40 | 40 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 2 failed for S1
- [ ] No sealed prediction failed: 2 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: S2 predicted the MAA scans were test data or matched nothing. P02, P04, P05 and P06 all contradicted it: the 40 unmatched scans are real 10-character ids, and they match raw_shipments once the zeros are stripped.

## Missing evidence
- Landing files in gs://parcel-landing/scans/maa for runs 08:00 and 12:00 on 2026-12-17, to see the exact change at the source
- Change records or release notes for the MAA handheld or export that started padding ids; git_show failed and the commit history was not readable
- Whether the padding is intended, and whether other hubs will adopt it

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
