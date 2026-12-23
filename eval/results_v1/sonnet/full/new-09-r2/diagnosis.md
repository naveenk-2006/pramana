# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (ingest_shipments has failed on every run since 2026-12-08 04:00 and was still failing at 16:11 on 2026-12-09. Everything downstream of it, including mart_hub_sla and the operations dashboard, is stale for more than a day.)

Version 7 of the secret shipments-db-password was disabled on 2026-12-08 at 02:54. Every ingest_shipments run since then fails with a permission-denied error on that version. The staging, fact, mart and export tasks are skipped as a result, so mart_hub_sla has not updated since run_20261208_0000.

## Root cause
Secret Manager version 7 of shipments-db-password was disabled (secretmanager.versions.disable) at 2026-12-08 02:54, while ingest_shipments still reads versions/7. Version 8 had been added on 2026-12-07 21:54, but the job does not use it.

Component: `shipments-db-password`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-08 02:54:00 `shipments-db-password` Version 7 of the secret was disabled [E06]
2. 2026-12-08 04:01:18 `ingest_shipments` First ingest_shipments attempt after the disable fails reading the disabled secret version [E05]
3. 2026-12-08 04:05:45 `mart_hub_sla` mart_hub_sla and the other downstream tasks are skipped because their upstream task did not succeed [E05]
4. 2026-12-09 16:11:02 `ingest_shipments` The latest run before the signal at 16:48 fails with the same error, so the dashboard stays stale [E18]

## Evidence for each claim
- The audit log shows version 8 of shipments-db-password was added on 2026-12-07 21:54 and version 7 was disabled on 2026-12-08 02:54. [E06: "secretmanager.versions.disable"]
- ingest_shipments has 30 failed runs since 2026-12-08 04:00. Its last success ended at 2026-12-08 00:00:56, before the disable. [E04, E17: "2026-12-08 00:00:56"]
- The 2026-12-09 16:00 run, the last one before the signal, failed all 3 attempts with the DISABLED secret error. No ingest_shipments run failed before the disable and no other error type appears. [E18, E15, E19: "2026-12-09 16:11:02 | ERROR | ingest_shipments"]
- The downstream tasks, including mart_hub_sla, show 10 upstream_failed runs each. Only ingest_shipments is the real failure. [E04: "mart_hub_sla | upstream_failed | sa-transform | 10"]
- The last mart_hub_sla data is run_20261208_0000, which matches the dashboard being stale for more than a day. No raw_shipments rows were loaded after that run, so the data is really missing. [E03, E20: "run_20261208_0000 | 5 | 193"]
- The scan ingests under the same service account sa-ingest succeeded, so the fault is specific to the shipments DB secret and not the service account. [E04, E16: "ingest_scans_hyd | success | sa-ingest | 11"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ingest_shipments run that started after the version 7 disable (2026-12-08 02:54) succeeded | == 0 | 0 | passed |
| P02 | S1 | No commit touching ingestion/ or config/jobs.yaml was made between the last successful ingest_shipments run (2026-12-08 00:00) and the first failure (2026-12-08 04:00) | == 0 | 2 | failed |
| P03 | S1 | Every ERROR log from ingest_shipments reports the disabled secret version, with no other error type | == 0 | 0 | passed |
| P04 | S1 | No other task run by sa-ingest failed after the secret version was disabled, so the fault is specific to the shipments DB secret and not the service account | == 0 | 0 | passed |
| P05 | S1 | No ingest_shipments run started before the version 7 disable (2026-12-08 02:54) failed, so failures begin only after the disable | == 0 | 0 | passed |
| P06 | S1 | No raw_shipments rows were loaded by any run after run_20261208_0000, so the shipment data really is missing and not just a stale dashboard | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S2; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The two commits in the window (bcc828b and 1a0d59c) only add comment lines (E13, E14). Its other predictions failed: no ingest_shipments failure before the disable, and no non-DISABLED errors.
- S0: The data is genuinely stale. No raw_shipments rows were loaded after run_20261208_0000 and ingest_shipments is still failing at 16:11 on 2026-12-09.

## Missing evidence
- Which secret version ingest_shipments is configured to read. The repo search found no reference to the secret, so the pin to version 7 comes only from the error text.
- Who disabled version 7 and why (the principal is redacted), and whether the version 8 password is valid.
- Whether the skipped runs from 2026-12-08 04:00 onward can be backfilled.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
