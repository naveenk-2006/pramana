# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (The operations dashboard has been stale since run_20261209_1600 was skipped, and every new shipment since 2026-12-08 is missing from the marts. Rows already loaded are intact.)

Secret shipments-db-password version 7 was disabled at 2026-12-08 02:54:00, and every ingest_shipments attempt since has failed with 'state is DISABLED'. Shipments stopped loading after run_20261208_0000, so stg_shipments, fct_shipment_events and mart_hub_sla were skipped or upstream_failed from run_20261209_1600 onward. The scan and partner ingests kept succeeding.

## Root cause
secretmanager.versions.disable on shipments-db-password version 7 by principal [EMAIL-2ba2], while version 8 was added at 2026-12-07 21:54:00; ingest_shipments reads version 7

Component: `shipments-db-password`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-08 02:54:00 `shipments-db-password` Secret version 7 is disabled by an audit event [E08]
2. 2026-12-08 04:01:18 `ingest_shipments` First attempt fails reading shipments-db-password/versions/7 with state DISABLED [E15]
3. 2026-12-09 16:05:39 `stg_shipments` Staging is skipped because ingest_shipments did not succeed [E07]
4. 2026-12-09 16:05:39 `fct_shipment_events` Shipment events are skipped with the same upstream failure [E07]
5. 2026-12-09 16:05:39 `mart_hub_sla` mart_hub_sla run_20261209_1600 is marked upstream_failed [E04]
6. 2026-12-09 16:48:00 `mart_hub_sla` Support signal: dashboard has not moved since run_20261209_1600 [E01]

## Evidence for each claim
- The version 7 disable was recorded as secretmanager.versions.disable on shipments-db-password at 2026-12-08 02:54:00. [E08: "secretmanager.versions.disable"]
- Every ingest_shipments run since 2026-12-08 is failed, with 0 successes after the disable. [E18, E37: "shipments_success_after_disable"]
- The last shipment booked is 2026-12-07 23:58:00, and 1808 scans landed after 2026-12-08 00:00. [E34: "8860 | 2026-12-07 23:58:00 | 1808"]
- The mart_hub_sla last materialised run is run_20261208_0000 with 41 max scans. [E03, E14: "run_20261208_0000 | 41 | 5"]
- Scan and partner ingests succeeded through run_20261209_1600, so the loss is limited to shipments. [E18, E36: "ingest_scans_hyd | 10 | 10 | 363"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every ingest_shipments run that started after the version 7 disable at 2026-12-08 02:54 has state failed. | == 0 | 0 | passed |
| P02 | S1 | Every ingest_shipments attempt after the version 7 disable fails with the 'state is DISABLED' message, and none fails with a different error. | == 0 | 0 | passed |
| P03 | S1 | Scan ingests, which use the same sa-ingest service account but not the shipments DB secret, have no failed runs after the version 7 disable. | == 0 | 0 | passed |
| P04 | S1 | The latest shipments row in raw_shipments has booked_at on or before 2026-12-08 00:00, because no new shipments loaded after the disable. | == 0 | 0 | passed |
| P05 | S1 | Shipment-side tables have no rows booked after 2026-12-08 00:00, while scan tables still have rows scanned after that time. | > 0 | 1698 | passed |
| P06 | S1 | Shipment rows written by the last successful ingest_shipments run (run_20261208_0000) equal the 125 rows logged, and no later run wrote any rows. | == 0 | 1 | failed |
| P07 | S1 | The successful post-disable ingest_shipments log lines name version 8 of shipments-db-password, not version 7, which shows the job falls back to the newest version. | >= 1 | 0 | failed |
| P08 | S1 | Shipment ingests that succeed after the version 7 disable are not present: every ingest_shipments attempt with a log line after 2026-12-08 02:54 is an ERROR mentioning 'state is DISABLED'. | == 0 | 0 | passed |
| P09 | S1 | The number of ingest_shipments log lines mentioning 'versions/8' is zero, so the job never read version 8. | == 0 | 0 | passed |
| P10 | S1 | The mart_hub_sla rows for run_20261209_1600 are absent, so the last materialised run is run_20261208_0000. | == 0 | 0 | passed |
| P11 | S1 | Scan ingests in the outage window (after 2026-12-08 04:00) have zero failed runs, so the harm is limited to shipments. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 6 chain steps verified
- [x] At least two sealed predictions came true: 9 passed, 2 failed for S1
- [ ] No sealed prediction failed: 2 failed, 2 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit 5b099e1 to partner_api.py is dated 2026-12-09 14:20:00, after the first failure at 2026-12-08 04:01:18. Its predictions failed on the checks that passed for S1 (E12, E13, E19, E21).
- S0: The signal is real: shipments have not loaded since run_20261208_0000, and mart_hub_sla is stale (E01, E04).

## Missing evidence
- The loader source for ingest_shipments showing which secret version it reads (search for shipments-db-password found no match in jobs.yaml or load_shipments)
- Whether version 7 was pinned or the job should read latest, which would explain why version 8 did not help
- The change ticket or approver for the 2026-12-08 02:54:00 disable by [EMAIL-2ba2]

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
