# inc-09: Real incident

- Signal: stg_shipments and fct_revenue were skipped in run_20261210_2000.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (Shipment staging, the revenue and SLA marts and the tracking export were skipped for run_20261210_2000, so this run's shipment and revenue data is missing.)

The 19:05 UTC change to firewall rule allow-composer-sql removed TCP 5432 for 10.20.0.0/16 and kept only 3306. ingest_shipments connects to 10.20.4.11:5432 and timed out on all three attempts from 20:00 to 20:10, so raw_shipments and stg_shipments received no rows for run_20261210_2000 and the downstream tables were marked upstream_failed. Other ingest tasks succeeded, so the block looks specific to the Postgres port.

## Root cause
firewall patch changed allowed ports from ["5432", "3306"] to ["3306"] for targets 10.20.0.0/16, removing TCP 5432

Component: `allow-composer-sql`, time: 2026-12-10 19:05:00 UTC

## Causal chain
1. 2026-12-10 19:05:00 `allow-composer-sql` firewall patch removes port 5432 for 10.20.0.0/16, changed by [EMAIL-0adc] [E08]
2. 2026-12-10 20:00:55 `ingest_shipments` attempt 1 cannot connect to 10.20.4.11 on port 5432 and times out [E09]
3. 2026-12-10 20:05:53 `stg_shipments` skipped as upstream_failed because ingest_shipments did not succeed [E09, E11]
4. 2026-12-10 20:05:53 `fct_revenue` skipped as upstream_failed in the same run [E11]

## Evidence for each claim
- The firewall patch changed the allowed ports for 10.20.0.0/16 to 3306 only, removing 5432. [E16: ""after": {"ports": ["3306"]}"]
- ingest_shipments failed three times between 20:00 and 20:10 with connection timeouts to 10.20.4.11:5432. [E07, E18: "Attempt 3 failed: could not connect to server: Connection timed out"]
- Other sa-ingest tasks in the same window succeeded, so the block is specific to ingest_shipments. [E11: "ingest_scans_blr | success | 1"]
- raw_shipments and stg_shipments have zero rows for run_20261210_2000, while earlier runs show 66 to 121 rows. [E19, E20, E27, E28: "run_20261210_1600 | 110"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_shipments runs after 19:05 on 2026-12-10 all failed, and no run before 19:05 failed. | >= 3 | 3 | passed |
| P02 | S1 | Among ingest tasks that ran after the 19:05 firewall patch, only ingest_shipments failed; the other sa-ingest tasks in the same runs succeeded. | == 0 | 0 | passed |
| P03 | S1 | The 19:05 firewall patch is the only change to allow-composer-sql on 2026-12-10, and its after-state excludes port 5432. | == 1 | 0 | failed |
| P04 | S3 | Every failed ingest_shipments run started at or after the 19:05 patch, and no ingest_shipments run before 19:05 on 2026-12-10 failed. | == 0 | 0 | passed |
| P05 | S3 | stg_shipments has no rows for run_20261210_2000, because the ingest_shipments failure left it skipped. | == 0 | 0 | passed |
| P06 | S3 | Every ingest_shipments failure on 2026-12-10 after 19:05 is a connection timeout to 10.20.4.11 on port 5432, and no failure is a different error. | == 0 | 0 | passed |
| P07 | S3 | The only ingest_shipments connection target in the job config is 10.20.4.11 on port 5432, which lies inside the firewall target 10.20.0.0/16 whose 5432 rule was removed. | >= 3 | 3 | passed |
| P08 | S3 | raw_shipments has no rows for run_20261210_2000, because the ingest_shipments task that writes it failed before loading. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: S2 (source database down for its own reasons) failed P01, P03, P04, P06, P07 and P08. ingest_shipments failed only on the 5432 connection after the patch, and other tasks on the same network segment succeeded.
- S1: S1 was a rival formulation of the same firewall cause. P03 failed on a query-pattern error, not a contradiction, and S3 superseded it.

## Missing evidence
- Firewall effective rules or GCP firewall logs confirming that TCP 5432 traffic from Composer is actually dropped.
- Confirmation that 10.20.4.11 is up and listening on 5432 from another network path.
- The change ticket or reason for the patch by [EMAIL-0adc].

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
