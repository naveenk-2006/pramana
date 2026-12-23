# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Scan timestamps in the fact table and the hub SLA mart are wrong for one feed (hyd) for every run since 2026-12-08 08:00, with no outage and no lost rows.)

Since the hyd batch run_20261208_0800, every hyd scan has a scanned_at later than the end of the run that loaded it, and the 5,775 affected rows are all from hyd. Non-hyd feeds are unaffected, and our load code did not change for that batch, so the timestamps appear to come from the hyd source. The downstream mart_hub_sla also reads these rows, but its numbers were not checked.

## Root cause
hyd feed scanned_at values arrive later than the run end, starting with run_20261208_0800 (scans from 09:34:00 to 13:29:00 against ended_at 08:02:11)

Component: `raw_scans`, time: 2026-12-08 08:00:20 UTC

## Causal chain
1. 2026-12-08 08:00:20 `raw_scans` hyd run run_20261208_0800 starts, and its scans are stamped 09:34:00 to 13:29:00 while the run ends about 08:02 [E06]
2. 2026-12-08 13:29:00 `stg_scans` the late hyd rows flow downstream from raw_scans into stg_scans and fct_shipment_events [E19]
3. 2026-12-09 20:48:00 `fct_shipment_events` the data monitor raises SIG-7538 for scans with scanned_at later than the loading run [E01]

## Evidence for each claim
- All 5,775 late rows come from the hyd feed; no other feed has late rows since run_20261208_0800. [E21: "hyd | 5775"]
- Non-hyd feeds have zero late rows from run_20261208_0800 onward, as predicted by the source hypothesis and contrary to the loader hypothesis. [E13: "actual value = 0 -> passed"]
- Run run_20261208_0800 has 42 of 42 hyd scans late, while the earlier run run_20261208_0400 has 0 late. [E12: "run_20261208_0400 | 25 | 0"]
- The first bad run started at 2026-12-08 08:00:20 and its hyd scans are stamped 09:34:00 to 13:29:00, while its ended_at is about 08:02:11. [E06, E16: "2026-12-08 09:34:00 | 2026-12-08 13:29:00"]
- The only nearby code changes are a comment-only edit to partner_api.py and a load_scans.py edit made at 09:38, after the first bad run had already ended. [E10, E07: "+# todo 0: add tracing"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Late scans in the affected window come only from the hyd feed, so non-hyd feeds have zero late rows from run_20261208_0800 onward. | == 0 | 0 | passed |
| P02 | S1 | Hyd scans from run_20261208_0800 onward are not all late by the same amount: the late gap is a constant offset from the scan-hour pattern of the clean runs, so every late row falls within one fixed window of hours. | between [4, 6] | 5 | passed |
| P03 | S1 | If the hyd source shifted scanned_at by a fixed number of hours starting at run_20261208_0800, then the hyd scans in that run, shifted back by the same amount, fall inside the 00:00 to 04:00 range that the clean 12-08 04:00 run had, so the earliest hour in run_20261208_0800 minus the earliest hour in run_20261208_0400 equals 9. | == 9 | 9 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The loader-change hypothesis predicted late rows in non-hyd feeds and failed that test; it also failed the rival test for the constant offset. The load_scans.py commit 54ba57a at 2026-12-08 09:38:00 came after the first bad run, so it cannot have caused it.

## Missing evidence
- Whether the hyd partner changed its timestamp format or timezone for that batch (partner-side change log or contact)
- Quantified effect on mart_hub_sla scan_events for the affected runs
- The exact offset of the shift, which was inferred from hour ranges and not confirmed from a source document

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
