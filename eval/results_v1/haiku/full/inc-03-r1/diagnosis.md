# inc-03: Real incident

- Signal: scan_events for run_20261217_1600 is 162, cleaned scans for the same run is 202. All tasks report success.
- Confidence: **MEDIUM**
- Domain: data quality or source data
- Severity: medium (mart_hub_sla under-counts scans for run_20261217_1600 (162 vs 202 cleaned scans). The dashboard is wrong for that run, but no evidence shows revenue or customer-facing output affected.)

The maa scan feed sends 10-character zero-padded shipment_ids, first seen on run_20261217_1200. Those ids do not match the 7-character ids in raw_shipments, so the fct_shipment_events join drops the padded maa scans. mart_hub_sla therefore reports 162 scan_events for run_20261217_1600 while stg_scans holds 202 cleaned rows, although every task succeeded.

## Root cause
maa feed began sending 10-character zero-padded shipment_ids instead of 7-character ids, first seen on run_20261217_1200; no change on our side to load_scans.py

Component: `raw_scans`, time: 2026-12-17 12:02:04 UTC

## Causal chain
1. 2026-12-17 12:02:04 `raw_scans` maa ingest for run_20261217_1200 finished with 41 rows, all with 10-character shipment_ids [E48, E47]
2. 2026-12-17 16:02:17 `stg_scans` run_20261217_1600 keeps 202 cleaned scans, including the padded maa rows [E08, E24]
3. 2026-12-17 16:02:17 `fct_shipment_events` join to raw_shipments_index on exact shipment_id drops the padded maa scans, leaving 162 rows [E07, E08]
4. 2026-12-17 16:48:00 `mart_hub_sla` data-monitor signal: scan_events 162 against 202 cleaned scans for run_20261217_1600 [E01, E03]

## Evidence for each claim
- mart_hub_sla reports 162 scan_events for run_20261217_1600, while stg_scans holds 202 rows for the same run. [E03, E08: "run_20261217_1600 | 162 | 155"]
- All 40 unmatched stg_scans rows on run_20261217_1600 come from the maa feed and have 10-character shipment_ids. [E24: "run_20261217_1600 | maa | 10 | 40"]
- The maa feed on run_20261217_1600 has 41 rows with 10-character shipment_ids. [E54: "run_20261217_1600 | maa | 10 | 41"]
- The maa feed's 10-character ids first appear on run_20261217_1200, while run_20261216_1600 had only 7-character maa ids. [E47: "run_20261216_1600 | maa | 36 | 7 | 7"]
- The only commit on 2026-12-17 touched sql/mart_revenue.sql, not the scan loader, so no change on our side explains the padded ids. [E28: "sql/mart_revenue.sql"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | For run_20261217_1600, stg_scans rows whose shipment_id has no match in raw_shipments_index number exactly 40, which equals the gap between stg (202) and fct (162). | == 40 | Catalog Error: Table with name raw_shipments_index does not  | error |
| P02 | S1 | For run_20261217_1600, stg_scans rows whose shipment_id is absent from raw_shipments number exactly 40, the same as the gap between stg (202) and fct (162). | == 40 | 40 | passed |
| P03 | S1 | The 40 unmatched stg_scans rows for run_20261217_1600 have shipment_ids that exist in raw_shipments under a different run_id, so they were loaded in an earlier or later run and are simply not in this run's shipment set. | == 40 | 111 | failed |
| P04 | S1 | For run_20261217_1600, the 40 unmatched stg_scans shipment_ids match raw_shipments once leading zeros are stripped, so they are a 10-character zero-padded version of ids already in raw_shipments. | == 40 | 15 | failed |
| P05 | S1 | All 40 unmatched stg_scans rows for run_20261217_1600 come from a single feed, and that feed is the only one whose shipment_ids are 10 characters long on this run. | == 40 | 40 | passed |
| P06 | S3 | In raw_scans, every maa row for run_20261217_1600 has a 10-character shipment_id, and every maa row for run_20261210_1600 has a 7-character shipment_id. | == 42 | 41 | failed |
| P07 | S3 | The maa rows on run_20261217_1600 with 10-character shipment_ids all begin with three zeros, which means the maa source began zero-padding ids on this run, and no other feed on this run has such ids. | == 0 | 0 | passed |
| P08 | S3 | All 40 maa stg_scans rows on run_20261217_1600 with 10-character ids have a 7-character form (leading zeros stripped) that exists in raw_shipments, and no maa row on earlier Thursdays has a 10-character id. | == 40 | 15 | failed |
| P09 | S1 | If the leading zeros are stripped before matching, every stg_scans row for run_20261217_1600 finds its shipment in raw_shipments, so the count is 202, the same as the cleaned scan count. | == 202 | 202 | passed |
| P10 | S3 | The maa source began sending zero-padded ids at run_20261217_1600, so the maa rows on run_20261217_1200 have 7-character ids only, and run_20261217_1200 has zero padded maa rows. | == 0 | 41 | failed |
| P11 | S1 | On run_20261217_1200, the stg_scans rows whose shipment_id is 10 characters and is not in raw_shipments number exactly 41, the same as the padded maa rows on that run, so the 1200 run also loses scans from the join. | == 41 | 40 | failed |
| P12 | S1 | For run_20261217_1600, stg_scans rows whose 10-character shipment_id, after stripping leading zeros, appear in raw_shipments number exactly 40, which equals the fct gap (202 minus 162). | == 40 | 40 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 3 failed for S1
- [ ] No sealed prediction failed: 3 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Its prediction that no stg_scans row is unmatched on this run failed; 40 rows were unmatched (P02 actual 40, E11). Raw_scans and feed counts are complete (E04, E24).
- S3: Its claim that padding began on run_20261217_1600 failed (P10 actual 41 on run_20261217_1200, E49). The source change is real, but its onset is the 1200 run.

## Missing evidence
- maa landing JSON files for the 1200 and 1600 windows, to confirm what the source sent
- the mart_hub_sla shortfall for run_20261217_1200, since P11 did not confirm it
- any source-side change notice explaining why maa began zero-padding ids
- runs after 1600 on 2026-12-17 to confirm the scope is still growing

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
