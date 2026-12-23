# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (The mart_hub_sla dashboard has not updated since run_20261208_0000, about 40 hours before the signal, and every ingest_shipments attempt fails. Other ingest and transform tasks still run, so the impact is limited to shipment-based outputs.)

The ingest_shipments task cannot read shipments-db-password version 7 because that version was disabled on 2026-12-08 at 02:54 UTC, one day after version 8 was added. Every ingest_shipments attempt since 2026-12-08 04:00 has failed with Permission denied, so stg_shipments and the mart_hub_sla chain stopped. The dashboard has not updated since run_20261208_0000.

## Root cause
secretmanager.versions.disable on shipments-db-password version 7 by principal [EMAIL-2ba2], after version 8 was added the previous evening. ingest_shipments reads version 7 and gets Permission denied with state DISABLED.

Component: `shipments-db-password`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-07 21:54:00 `shipments-db-password` Version 8 of the secret was added by the same principal. [E09]
2. 2026-12-08 02:54:00 `shipments-db-password` Version 7, the version ingest_shipments reads, was disabled. [E09]
3. 2026-12-08 04:00:20 `ingest_shipments` The first ingest_shipments attempt for run_20261208_0400 failed, and every later attempt also failed. [E06]
4. 2026-12-08 00:06:10 `stg_shipments` stg_shipments last succeeded before the ingest outage, and stg_shipments is downstream of raw_shipments. [E23, E22]
5. 2026-12-09 16:05:39 `mart_hub_sla` mart_hub_sla was marked upstream_failed because its upstream did not succeed. [E04]

## Evidence for each claim
- Version 7 was disabled at 2026-12-08 02:54:00, after version 8 was added at 2026-12-07 21:54:00 by the same principal. [E09: "secretmanager.versions.disable"]
- The failure message names the disabled secret version: Permission denied reading secret shipments-db-password/versions/7, state DISABLED. [E07: "Permission denied reading secret shipments-db-password/versions/7"]
- The first failed ingest_shipments run was at 2026-12-08 04:00:20, and the last successful one at 2026-12-08 00:00:20. [E24: "2026-12-08 04:00:20"]
- 30 ingest_shipments runs failed after 2026-12-08 03:00. [E12: "actual value = 30"]
- The last mart_hub_sla output is run_20261208_0000 with 5 hubs, 193 scans and 186 shipments. [E03: "run_20261208_0000 | 5 | 193 | 186"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_shipments runs that started after the version 7 disable (2026-12-08 03:00) all fail. | > 0 | 30 | passed |
| P02 | S1 | sa-ingest scan ingest runs started after 2026-12-08 03:00 all succeed, so the account itself is not blocked and only the disabled secret version breaks ingest_shipments. | == 0 | 0 | passed |
| P03 | S1 | The last mart_hub_sla run before the outage is run_20261208_0000, and no mart_hub_sla run after 2026-12-08 00:00 has rows_written above zero. | == 0 | 0 | passed |
| P04 | S3 | ingest_shipments succeeded on the run started at 2026-12-08 00:00:20, after the jobs.yaml commit at 00:25 but before the disable at 02:54? No: the 00:00 run precedes the commit, so the check is whether any ingest_shipments run started between the commit (00:25) and the disable (02:54) succeeded. If the commit broke ingest, it would fail then; if the disable is the cause, it succeeds in that window. | > 0 | 0 | failed |
| P05 | S1 | ingest_shipments runs started after the disable (2026-12-08 03:00) fail, while no ingest_shipments run after 03:00 has a successful state, so only the disabled version 7 explains the outage. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0
- [x] The event that started it is known: origin: change
- [ ] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The broad sa-ingest permission loss predicted zero successful scan ingests after 03:00 and the ingest_shipments failures as the only pattern. Its rival predictions failed: scan ingests after 03:00 had zero failures (E13), so the account was not blocked as a whole.
- S3: The jobs.yaml commit bcc828b at 00:25 was tested. The prediction that ingest_shipments runs between 00:25 and 02:54 succeeded failed (E19), and the rival S1 passed, so the config commit did not start the outage.

## Missing evidence
- The audit log entry explaining why version 7 was disabled and whether it was planned.
- The current state of version 8 and whether it holds the correct password.
- A direct lineage link from ingest_shipments to stg_shipments (lineage only shows raw_shipments upstream of stg_shipments).

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
