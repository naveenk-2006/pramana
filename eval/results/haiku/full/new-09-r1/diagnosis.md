# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (The hub SLA dashboard has been frozen since run_20261208_0000, and ingest_shipments has written zero rows since then. No source data was lost, but the dashboard shows stale numbers and the shipments feed is not being loaded.)

A manual disable of Secret Manager version 7 of shipments-db-password on 2026-12-08 at 02:54 stopped ingest_shipments, which still reads version 7. Every ingest_shipments attempt since then has failed with state DISABLED, so stg_shipments and the downstream tasks, including mart_hub_sla, were skipped. The last successful mart run is run_20261208_0000, and the dashboard has been stale since then.

## Root cause
secretmanager.versions.disable on shipments-db-password version 7 by a principal, about two hours after version 8 was added. ingest_shipments still reads versions/7, so its DB credential is disabled.

Component: `shipments-db-password (Secret Manager) / ingest_shipments`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-07 21:54:00 `shipments-db-password` Version 8 of the secret was added, but ingest_shipments kept reading version 7. [E08]
2. 2026-12-08 02:54:00 `shipments-db-password` Version 7 was disabled. [E08]
3. 2026-12-08 04:01:18 `ingest_shipments` The first attempt failed with Permission denied on versions/7, state DISABLED. All later attempts failed the same way. [E09]
4. 2026-12-09 16:05:39 `mart_hub_sla` mart_hub_sla was skipped and marked upstream_failed because the upstream shipments ingest did not succeed. [E04, E05]
5. 2026-12-09 16:48:00 `mart_hub_sla` The support-desk signal reported the dashboard as stale, last updated before run_20261209_1600. [E01]

## Evidence for each claim
- ingest_shipments has failed on every attempt since the disable: 15 failed runs on 2026-12-08 and 15 on 2026-12-09, each writing 0 rows. [E07: "2026-12-09 | failed | 15 | 0"]
- The last successful mart_hub_sla run is run_20261208_0000, and no later run has written a row. [E03, E13: "run_20261208_0000 | 86"]
- The 14:22 partner_api.py deploy on 2026-12-09 came after the failures began on 2026-12-08 04:01:18, so it cannot explain them. [E09, E15: "2026-12-09 14:22:00 | INFO | cloud-build | Deployed parcel-platform: partner_api.py: review comments"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | After secretmanager.versions.disable on shipments-db-password version 7 at 2026-12-08 02:54, every ingest_shipments attempt fails with the DISABLED error, so zero shipments rows are written from that point on. | == 0 | 0 | passed |
| P02 | S1 | The last successful ingest_shipments run finished before the secret version 7 disable at 2026-12-08 02:54, and every ingest_shipments run after that point has state failed. | == 1 | 1 | passed |
| P03 | S1 | Among ingest_scans_* tasks, which use the same sa-ingest service account, all runs from 2026-12-08 03:00 onward succeed, so the failure is confined to the shipments secret and not to the account. | == 0 | 0 | passed |
| P04 | S1 | No mart_hub_sla row has a run_id later than run_20261208_0000, so the dashboard has been frozen since the disable of secret version 7. | == 0 | 0 | passed |
| P05 | S1 | ingest_customs runs that started after the disable at 2026-12-08 02:54 all succeed, so the partner source is not failing and the fault stays on the shipments secret. | == 0 | 0 | passed |
| P06 | S1 | Among ingest_scans_* tasks, all runs that started after the disable at 2026-12-08 02:54 have state success, so the scan feed kept loading under the same sa-ingest account. | == 0 | 0 | passed (not counted) |
| P07 | S1 | raw_scans has rows with scanned_at on or after 2026-12-08 03:00 from every hub, so the scan feed kept delivering data after the secret disable. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 3 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S2; still open: S3
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: Its predictions failed: shipments ingest kept failing after the disable, and the mart stayed frozen.
- S2: The 14:22 partner_api.py deploy came after the failures began, and its prediction failed.

## Missing evidence
- Who the principal [EMAIL-2ba2] is, and why version 7 was disabled. The audit log has only three rows.
- The ingest_shipments config or repo file that pins versions/7. I did not read repo/config/jobs.yaml or repo/ingestion/load_shipments.py.
- Confirmation that version 8 is valid for the DB account and would let ingest_shipments run.
- lineage does not list ingest_shipments or stg_shipments as upstream of mart_hub_sla. The link is inferred from the upstream_failed status and the skip messages.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
