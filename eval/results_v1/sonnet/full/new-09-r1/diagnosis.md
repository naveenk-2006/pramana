# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (Shipment ingestion has been failing since 2026-12-08 04:00, so mart_hub_sla, mart_revenue, fct_revenue, fct_shipment_events and the tracking portal export have had no fresh data for more than a day.)

Version 7 of the secret shipments-db-password was disabled on 2026-12-08 at 02:54. Since then every ingest_shipments run fails with 'Permission denied ... state is DISABLED', and the downstream tasks, including mart_hub_sla, are skipped. The consumer was not moved to version 8, which was added earlier. The last good mart run is run_20261208_0000.

## Root cause
Secret version 7 of shipments-db-password was disabled (secretmanager.versions.disable) after version 8 was added, while ingest_shipments was still reading versions/7

Component: `shipments-db-password`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-08 02:54:00 `shipments-db-password` Version 7 of the secret was disabled; version 8 had been added on 12-07 at 21:54 [E06]
2. 2026-12-08 04:01:18 `ingest_shipments` The first run after the disable failed with permission denied on shipments-db-password/versions/7 and all 3 attempts failed [E05]
3. 2026-12-08 04:05:45 `mart_hub_sla` mart_hub_sla and the other downstream tasks were skipped because the upstream task did not succeed [E05]

## Evidence for each claim
- The audit log shows secret version 8 was added on 2026-12-07 at 21:54, and version 7 was disabled on 2026-12-08 at 02:54. [E06: "secretmanager.versions.add"]
- ingest_shipments has 30 failed runs and no successful run after the version 7 disable. [E04, E11: "ingest_shipments | failed | sa-ingest | 30"]
- Every ERROR log from ingest_shipments cites the disabled secret, so no other failure message exists. [E12: "actual value = 0"]
- The failure is specific to the secret and not to the sa-ingest account: 50 ingest_scans runs under sa-ingest succeeded after the disable. [E13: "actual value = 50"]
- mart_hub_sla stopped at run_20261208_0000, and no raw_shipments rows were loaded after that run. [E03, E14: "run_20261208_0000 | 5 | 193"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ingest_shipments run that started after the version 7 disable at 2026-12-08 02:54 succeeded. | == 0 | 0 | passed |
| P02 | S1 | Every ERROR log from ingest_shipments cites the disabled secret version, so none has a different failure message. | == 0 | 0 | passed |
| P03 | S1 | Other sa-ingest tasks (ingest_scans_*) kept succeeding after the version 7 disable, so the failure is specific to the disabled secret and not the account. | > 0 | 50 | passed |
| P04 | S1 | No raw_shipments data was loaded after the last successful ingest_shipments run, run_20261208_0000. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Every ingest_shipments ERROR cites the disabled secret and none shows a code or config error. Other sa-ingest tasks still succeed. No recent commit touched load_shipments.py.

## Missing evidence
- How ingest_shipments selects the secret version. The repo search found no reference to the secret, so the pin to version 7 is inferred from the error text.
- Who disabled version 7 and why. The audit principal is redacted.
- Whether version 8 holds the correct database password.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
