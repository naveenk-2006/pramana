# new-07: Real incident

- Signal: Some scans in fct_shipment_events have a scanned_at later than the run that loaded them.
- Confidence: **MEDIUM**
- Domain: data quality or source data
- Severity: high (385 hyd scans in fct_shipment_events carry scanned_at values later than the batch that loaded them, across 10 batches since 2026-12-08 08:00 UTC. The pipeline runs without failing, so the wrong values are silent. Downstream marts that use scan time were not checked.)

Since the 2026-12-08 08:00 UTC batch, hyd scans that are late have scanned_at values later than the batch that loaded them, by about 3 to 5 hours. Other feeds and earlier hyd batches are clean. The evidence points to the hyd source sending these scanned_at values, not to a change on our side, but the landing file contents could not be read to confirm this.

## Root cause
Starting with run_20261208_0800, hyd scans arrive with scanned_at later than the batch that loaded them; the first late scan is 09:34 while the batch finished at 08:02

Component: `raw_scans (feed=hyd)`, time: 2026-12-08 08:01:35 UTC

## Causal chain
1. 2026-12-08 08:01:35 `raw_scans` hyd batch run_20261208_0800 starts loading scans [E21]
2. 2026-12-08 08:02:07 `raw_scans` hyd batch finishes, writing 42 rows that are later rejected as late [E25]
3. 2026-12-08 09:34:00 `raw_scans` first late hyd scan from this batch has scanned_at after the batch end [E16]
4. 2026-12-08 13:29:00 `raw_scans` last scan of this batch is 13:29, several hours after the batch loaded it [E43]
5. 2026-12-09 20:48:00 `fct_shipment_events` monitor raises SIG-7538 on late scans [E01]

## Evidence for each claim
- 10 hyd batches from run_20261208_0800 onward have scanned_at later than their run's end, 385 scans in total. [E46, E42: "385 | 385"]
- Batches up to run_20261208_0000 have no late hyd scans, so the problem starts with the 08:00 batch. [E35: "run_20261208_0000 | 2026-12-07 20:02:00"]
- The 08:00 hyd batch wrote 42 rows at 08:02, but their scanned_at values run from 09:34 to 13:29. [E25, E43: "Finished, rows_written=42"]
- Within the 08:00 batch, the late rows average about 200 minutes after run end with SD about 76 minutes, so the lateness is not a fixed offset. [E44: "200.6309523809523"]
- Staging does not change scanned_at for hyd rows, so the values are already wrong in raw_scans. [E27: "actual value = 0 -> passed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the hyd source shifted, hyd scans from 2026-12-08 09:00 onward have scanned_at values that are ahead of the other feeds' scan-time range for the same run windows, while hyd scans before that hour do not. | == 0 | 0 | passed |
| P02 | S1 | Hyd scans loaded in runs that started before 2026-12-08 09:00 UTC all have scanned_at at or before their run's end time, so the shift is not present in earlier data. | == 0 | 630 | failed |
| P03 | S3 | Hyd rows tagged run_20261208_0800 with scanned_at at or after 09:00 UTC on 2026-12-08 exist, which a source-only timestamp shift would not produce for that specific run. | > 0 | 42 | passed |
| P04 | S3 | Every hyd row with scanned_at after its tagged run's end is tagged with a run_id whose ingest_scans_hyd job started at 08:01 or later on 2026-12-08, and no hyd row from 2026-12-08 onward is tagged with a run started before 08:00. | == 0 | 0 | passed |
| P05 | S3 | The hyd ingest job for run_20261208_0800 wrote the same number of rows as the late rows it tagged: rows_written for ingest_scans_hyd at 08:01 on 2026-12-08 equals 42 plus the non-late hyd rows of that run, and the late rows are not counted as on-time rows. | == 42 | 42 | passed |
| P06 | S4 | Hyd rows in stg_scans have the same scanned_at as in raw_scans for every scan_id, so staging does not shift timestamps. | == 0 | 0 | passed |
| P07 | S5 | Among hyd rows from run_20261208_0800, the late rows (scanned_at after run end) have scan_id values that fall within the scan_id range of on-time hyd rows from the surrounding runs, so the IDs show they were genuinely scanned earlier and only the timestamp is wrong. | > 0 | 600 | passed |
| P08 | S5 | The hyd rows from run_20261208_0800 that are late all have scanned_at values in a single hour band shifted by a constant offset, so the sd of minutes-after-run-end within that run is small. | < 60 | 75 | failed |
| P09 | S3 | Within run_20261208_0800, the hyd rows scanned after 09:00 UTC all carry scanned_at values later than the run that loaded them, and the rows scanned before 09:00 UTC are all on time, so the split follows the hour of scanned_at rather than scan_id order. | == 0 | 0 | passed |
| P10 | S3 | Among hyd rows tagged with any run that started before 2026-12-08 09:00 UTC, none is late when the run's batch is the 08:00 batch or earlier, but late rows from the 08:00 batch onward total 630 plus later batches, all from runs started on or after 08:00. | == 0 | 0 | passed |
| P11 | S3 | Among hyd rows of run_20261208_0800, the late rows are exactly the rows whose scanned_at is at or after 09:00 UTC on 2026-12-08, and their count equals 42 when measured against the run's maximum job end time. | == 42 | 42 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S3
- [ ] No sealed prediction failed: 0 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S5; still open: S0, S4
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: A single fixed hyd shift is not supported: the prediction that earlier hyd runs have no late rows failed with 630 (E17).
- S2: Code change to hyd timestamp handling failed the rival test (E15).
- S4: Staging keeps raw scanned_at for hyd rows unchanged (passed, E27).
- S5: A constant sender offset was predicted and failed (E32), and the rival test in E45 failed.

## Missing evidence
- Contents of the hyd landing file for run_20261208_0800 (the parquet file was not readable as text)
- Source-side logs or device clock state for the hyd feed on 2026-12-08
- Whether downstream marts that use scan time (e.g. mart_hub_sla) were affected
- Full commit history of load_scans.py before 2026-12-08 to rule out an earlier change

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
