# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: medium (Every hyd scan from run_20261208_0800 onward carries a timestamp about 5.5 hours too late. Nothing is missing, but the hyd scan times in fct_shipment_events and the downstream mart_hub_sla are wrong. The other four feeds are unaffected.)

From run_20261208_0800 on, the hyd feed in raw_scans delivers scanned_at about 5.5 hours later than it should, which matches an IST-as-UTC offset. stg_scans passes the values through unchanged, so fct_shipment_events holds scans stamped after the run that loaded them. No code or config change explains it, and the other four feeds are clean.

## Root cause
The hyd partner feed began sending scanned_at about 5.5 hours ahead (consistent with IST labelled as UTC) starting with run_20261208_0800. The other feeds (blr, bom, del, maa) have 0 future rows.

Component: `raw_scans`, time: 2026-12-08 08:00:20 UTC

## Causal chain
1. 2026-12-08 08:00:20 `raw_scans` The first run to load the shifted hyd feed starts, and 41 of its 193 rows in fct_shipment_events are future-dated. [E03]
2. 2026-12-08 08:00:20 `stg_scans` stg_scans passes scanned_at through unchanged for hyd, so the shift is not introduced by transformation. [E17]
3. 2026-12-09 20:00:20 `fct_shipment_events` Every later run keeps loading future-dated hyd scans, including run_20261209_2000, the last run before the signal. [E03]

## Evidence for each claim
- Only the hyd feed has scans later than the run start: 385 of 657 hyd rows, and 0 for blr, bom, del and maa. [E07: "hyd | 657 | 385"]
- The onset is sharp. Before run_20261208_0800 hyd rows are about 2 hours before run start on average (-2.1 in run_20261208_0000), and from run_20261208_0800 the average is 3.52 hours after. [E16: "run_20261208_0800 | 42 | 3.52"]
- In run_20261208_0800 all 42 hyd rows are future-dated. [E08: "run_20261208_0800 | hyd | 42 | 42"]
- After the onset, hyd scans sit about 5.4 hours later relative to run start than the other feeds, close to a 5:30 IST offset. The rival code-change explanation predicted under 1 hour and failed. [E11: "actual value = 5.4"]
- No hyd row differs between raw_scans and stg_scans, so the shift is already in the source data. [E17: "actual value = 0"]
- No hyd scan from run_20261208_0800 on is stamped at or before its run start, so the shift is uniform for the feed. [E18: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | From run_20261208_0800 onward, hyd scans average about 5.5 hours later relative to run start than scans from the other feeds, while before that run the gap is about zero. | between [5.2, 5.8] | 5.4 | passed |
| P02 | S1 | stg_scans passes scanned_at through unchanged for hyd, so no hyd row differs between raw_scans and stg_scans. The shift is already in the source data. | == 0 | 0 | passed |
| P03 | S1 | From run_20261208_0800 on, every hyd scan is stamped later than its run start. The shift is uniform for the feed and not a few stray rows. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commits 5a50f93 (E14) and 54ba57a (E19) only add todo comments. The shift began at the 08:00 run, before the 09:38 load_scans.py commit and the 09:40 deploy in E15. stg_scans does not alter the values, and the rival's prediction in P01 failed.

## Missing evidence
- The raw hyd partner payload or the partner's change notice confirming a timezone change
- The landing-bucket files for hyd feed windows before and after 2026-12-08 08:00
- The upstream feed's timezone documentation or contract

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
