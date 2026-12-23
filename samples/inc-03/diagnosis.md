# inc-03: Real incident

- Signal: scan_events for run_20261217_1600 is 162, cleaned scans for the same run is 202. All tasks report success.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (The loss is silent: every task reports success, yet all MAA scans are dropped from the hub SLA mart in every run since 1200. It will continue until the ID format is handled.)

Starting with run_20261217_1200, the maa scan feed sends 10-character zero-padded shipment_ids (e.g. 0007429163). raw_shipments holds 7-character ids (e.g. 7429182). The inner join in fct_shipment_events therefore drops every maa scan, so mart_hub_sla shows 162 scans against 202 cleaned scans. No code or config change touched the scan feed, so this looks like a change in what the source sends.

## Root cause
The maa scan feed began sending shipment_id as 10-character zero-padded values (length 10) instead of 7 characters. The first affected run is run_20261217_1200, and no other feed is affected. The join key no longer matches raw_shipments_index.

Component: `raw_scans`, time: 2026-12-17 08:04:00 UTC

## Causal chain
1. 2026-12-17 08:04:00 `raw_scans` The maa feed's first scan in run_20261217_1200 carries a 10-character shipment_id, where earlier runs had 7. [E23]
2. 2026-12-17 12:01:00 `stg_scans` stg_scans only filters out TEST status, so the padded-id scans pass through (202 staged for run_20261217_1600). [E03]
3. 2026-12-17 12:01:00 `fct_shipment_events` The inner join to raw_shipments_index on shipment_id silently drops the 40 maa scans in run_20261217_1200 and again in run_20261217_1600, while the task reports success. [E05, E09]
4. 2026-12-17 16:48:00 `mart_hub_sla` mart_hub_sla counts 162 scan_events against 202 cleaned scans, which raised the signal. [E01]

## Evidence for each claim
- In run_20261217_1600, 202 scans were staged but only 162 reached fct_shipment_events and mart_hub_sla. [E03: "fct | 162"]
- All 40 lost scans come from the maa feed. The other four feeds (blr, bom, del, hyd) lose none. [E17: "maa | 40 | 40"]
- The maa feed switched from 7-character to 10-character shipment_ids in run_20261217_1200. Earlier runs (0000, 0400, 0800) had length 7. [E23: "run_20261217_0800 | maa | 7 | 40"]
- After stripping leading zeros, no scan in run_20261217_1600 lacks a matching shipment in raw_shipments, so the shipments exist and only the id format differs. [E21: "actual value = 0"]
- No raw scan before the 1200 run has an id length other than 7, and no non-maa scan in the 1200 run has length 10, so the change is isolated to the maa feed. [E22, E27: "actual value = 0"]
- The loader copies feed files unchanged, and fct_shipment_events joins on exact shipment_id equality with no normalisation. Nothing in the code handles a changed id format. [E24, E05: "JOIN raw_shipments_index p ON s.shipment_id = p.shipment_id"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | After stripping leading zeros from stg_scans.shipment_id, every scan in run_20261217_1600 matches a shipment in raw_shipments. | == 0 | 0 | passed |
| P02 | S3 | Before the 1200 run, no raw scan has a shipment_id whose length is not 7. | == 0 | 0 | passed |
| P03 | S3 | In run_20261217_1200 every maa scan is 10 characters long while the other four feeds have none, so the format change is isolated to the maa feed. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S1
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: raw_shipments loaded normally: 133 rows for run_20261217_1600 and about 25 to 29 MAA rows per run, with no drop. Once zero-padding is stripped, every scan matches a shipment.
- S2: Late-arriving shipments would leave unmatched ids after normalisation. P01 found 0 unmatched, so S2 failed. The lost scans match shipments already loaded.
- S0: Data is genuinely missing: 40 maa scans per run are dropped from the mart in both the 1200 and 1600 runs.

## Missing evidence
- The raw files at gs://parcel-landing/scans/maa/ and any notice from the MAA hub or scanner vendor about an ID format change
- Logs from the maa feed export or a scanner firmware change around 2026-12-17 08:00
- Confirmation of whether other downstream tables (e.g. fct_revenue) also rely on the scan shipment_id

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
