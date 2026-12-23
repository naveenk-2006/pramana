# inc-02: Real incident

- Signal: stg_scans was skipped in run_20261210_1600, hub dashboard is stale.
- Confidence: **LOW**
- Domain: cloud service
- Severity: high (All five hub scan feeds failed in run_20261210_1600, so stg_scans, fct_shipment_events and mart_hub_sla were skipped and the hub dashboard is stale. Earlier data is intact, and the outage's end time is unknown.)

The 2026-12-10 16:00 run failed to load all five hub scan feeds because Cloud Storage in asia-south1 returned 503 backendError on every attempt. That caused stg_scans, fct_shipment_events and mart_hub_sla to skip, leaving the hub dashboard stale. The 15:05 commit fd0cab8 only changed a docstring and does not explain the failures.

## Root cause
Cloud Storage asia-south1 backendError 503 on reads from gs://parcel-landing for the five ingest_scans_* tasks

Component: `cloud-storage`, time: 2026-12-10 16:01:30 UTC

## Causal chain
1. 2026-12-10 16:01:30 `cloud-storage` Cloud Storage asia-south1 returns 503 backendError to ingest_scans_bom, the first failed attempt [E04]
2. 2026-12-10 16:11:35 `ingest_scans_hyd` After three attempts, ingest_scans_hyd is marked failed with 0 rows written [E03]
3. 2026-12-10 16:05:20 `stg_scans` stg_scans is skipped because its upstream did not succeed [E04]
4. 2026-12-10 16:06:33 `mart_hub_sla` mart_hub_sla is skipped because its upstream did not succeed, leaving the hub dashboard stale [E04]

## Evidence for each claim
- Cloud Storage in asia-south1 had an error rate of 0.5654 at 16:00 while the other asia-south1 services stayed at or below 0.0036. [E29: "cloud-storage | asia-south1 | 0.5654"]
- All five ingest_scans_* tasks failed with 0 rows written in run_20261210_1600, and the three non-scans ingests succeeded. [E15, E31: "run_20261210_1600 | ingest_scans_blr | failed | 1 | 2026-12-10 16:00:35 | 0"]
- No 503 errors appear in the logs before 16:00 on 2026-12-10, and none appear in any component other than the scans ingests. [E30, E31: "n503_before"]
- The 15:05 commit fd0cab8 changed only a docstring in load_scans.py, so it does not explain the failures. [E10, E11: "fix docstring in load_scans"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Cloud Storage in asia-south1 stayed degraded after 16:15, so the maximum error_rate in that later window is above 0.1. | > 0.1 | None | failed |
| P02 | S1 | Only the five ingest_scans_* tasks in run_20261210_1600 failed with a storage 503, and every other task in that run that reads from an external service succeeded, so the failure is scoped to the cloud-storage path. | == 3 | 3 | passed |
| P03 | S1 | No 503 backendError lines exist in logs for any component other than the five ingest_scans_* tasks, so the storage 503 is confined to the scans reads. | == 0 | 0 | passed |
| P04 | S1 | The 16:00 run wrote zero rows to raw_scans, so no run_20261210_1600 rows exist in stg_scans. | == 0 | 0 | passed |
| P05 | S1 | Every ingest_scans_* task in run_20261210_1600 logged its first 503 within 60 seconds after its own start, so the failure is tied to the storage read at task start rather than to a later step. | == 5 | 5 | passed |
| P06 | S1 | Only ingest_scans_* tasks wrote to raw_scans in run_20261210_1600, and the one other ingest that reads from a storage path, ingest_shipments, wrote its rows through shipments-db rather than gs://parcel-landing, so its success is consistent with a storage-only fault. | == 1 | 1 | passed |
| P07 | S1 | Every ingest_scans_* task in run_20261210_1600 failed on all three attempts with the same 503 backendError text, so no scans task got a non-503 error message. | == 0 | 0 | passed |
| P08 | S1 | The 16:00 run's raw_scans rows for all five feeds are zero, but the 12:00 run had nonzero rows for every feed, so the outage removed data that the earlier healthy run had. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: cloud_service
- [ ] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: cloud-storage -> ingest_scans_hyd

## Ruled out
- S2: S2 (code fault from fd0cab8) predicted failures that storage health would not explain. P02, P03 and P04 failed against it, and every scans failure carried the storage 503 text.

## Missing evidence
- Cloud Storage status or incident record for asia-south1 on 2026-12-10
- service_metrics rows for cloud-storage after 16:00 to show when the outage ended (the series stops at 16:00)
- A rerun of run_20261210_1600 or a later scans run showing whether the feeds recovered
- lineage entries linking cloud-storage to ingest_scans_* (lineage returned none)

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
