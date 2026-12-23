# inc-02: Real incident

- Signal: stg_scans was skipped in run_20261210_1600, hub dashboard is stale.
- Confidence: **HIGH**
- Domain: cloud service
- Severity: medium (The hub dashboard is stale and the 16:00 scan data is late. Earlier runs succeeded and nothing indicates the data is lost, so a rerun after recovery should catch up.)
- Proposed, not applied: Wait for Cloud Storage asia-south1 recovery, then rerun run_20261210_1600 from the ingest tasks

Cloud Storage in asia-south1 degraded at about 16:00 on 2026-12-10, with error rate 0.5654 and p95 latency 3231.5 ms. All five ingest_scans tasks received backend errors from storage.googleapis.com and failed after 3 attempts. stg_scans, fct_shipment_events, mart_hub_sla and export_tracking_portal were then skipped as upstream_failed. The only recent commit is a docstring fix, so no change on our side explains it.

## Root cause
Cloud Storage (storage.googleapis.com) in asia-south1 degraded with error_rate 0.5654 and p95 latency 3231.5 ms at 16:00, and then returned backendError responses to all ingest_scans tasks.

Component: `cloud-storage`, time: 2026-12-10 16:00:00 UTC

## Causal chain
1. 2026-12-10 16:00:00 `cloud-storage` Error rate jumps to 0.5654 and p95 latency to 3231.5 ms in asia-south1. [E06]
2. 2026-12-10 16:01:30 `ingest_scans_bom` Scan ingest attempts hit 503 from storage.googleapis.com and fail after 3 attempts; the other four hub ingest tasks fail the same way. [E03]
3. 2026-12-10 16:48:00 `stg_scans` stg_scans is skipped as upstream_failed, so downstream tables are not refreshed and the dashboard goes stale. [E01]

## Dependencies and impact
- First affected: `ingest_scans_bom`
- Upstream: ingest_scans_blr, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, raw_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, ingest_scans_blr, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, mart_hub_sla, operations_dashboard, raw_scans, stg_scans
- Started 48 minutes before the alert
- All 5 hub ingest tasks (blr, bom, del, hyd, maa) failed in run_20261210_1600. stg_scans, fct_shipment_events, mart_hub_sla and export_tracking_portal were skipped, and these tables stay at run_20261210_1200 data.

## Evidence for each claim
- All 15 ingest attempts in run_20261210_1600 failed, while the 08:00 and 12:00 runs succeeded for all 5 tasks. [E08: "run_20261210_1600 | failed | 15"]
- Cloud-storage was the only degraded service in asia-south1 at 16:00. For example, bigquery had error_rate 0.0012, while cloud-storage had error_rate 0.5654 and p95 latency 3231.5 ms. [E06: "bigquery | asia-south1 | 0.0012"]
- Every ingest_scans error in the failing run was a 503 from storage.googleapis.com, and the count of error logs with any other message was 0, so there were no auth or path errors. [E03, E09: "Attempt 3 failed: 503 Service Unavailable"]
- The downstream tasks stg_scans, fct_shipment_events, mart_hub_sla and export_tracking_portal were skipped as upstream_failed, not failed on their own. [E03: "stg_scans upstream_failed x1"]
- The only recent code change was a docstring wording fix in load_scans.py, which cannot affect behaviour. [E05: "Load handheld scanner files"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In run_20261210_1600 every ingest_scans error log is a 503 from storage.googleapis.com, with no auth or path errors. | == 0 | 0 | passed |
| P02 | S1 | Only cloud-storage is degraded at 16:00; the other services in asia-south1 have error_rate under 0.05. | == 0 | 0 | passed |
| P03 | S1 | Before 16:00 on 2026-12-10, cloud-storage error_rate never exceeded 0.05, so the degradation started with the failed run and not earlier. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: cloud_service
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The only commit near the failure is a docstring fix (acd60f0). All ingest errors are 503 backendError from the service, with no auth or path errors, and the rival prediction failed.
- S0: Data is late and the dashboard is stale. Cloud-storage error rate was 0.5654 against a median of 0, and 15 ingest attempts failed.

## Missing evidence
- Google Cloud status or incident page confirming the asia-south1 Cloud Storage outage and its end time
- Logs showing whether the next run (after 16:00) recovered and backfilled the missed scan files

## Assumptions, not proven
- The 16:00 scan files are still in the landing bucket and can be loaded by a rerun, so no data is permanently lost.
- The cloud-storage degradation is a provider-side event and not caused by our own load.

## Proposed change (NOT APPLIED)
**Wait for Cloud Storage asia-south1 recovery, then rerun run_20261210_1600 from the ingest tasks** (wait)

All five ingest_scans tasks failed with 503 backendError from storage.googleapis.com after Cloud Storage in asia-south1 degraded at 16:00 (error rate 0.5654, p95 3231.5 ms). The only recent commit is a docstring fix, so nothing on our side caused it. A code or config change would not remove the cause. Once the provider recovers, a rerun should refresh the skipped downstream tables.

1. Check the Google Cloud status page and the project's Service Health for the Cloud Storage asia-south1 incident. If it is still open, wait and open or update a support case with the 16:00 window and the 503 backendError evidence.
2. Confirm recovery in service_metrics: SELECT error_rate, p95_latency_ms FROM service_metrics WHERE service='cloud-storage' AND region='asia-south1' ORDER BY ts DESC. Wait until the error rate is back to its normal baseline and p95 latency is back to normal for several consecutive intervals.
3. Clear or rerun the failed tasks of run_20261210_1600 in this order: ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd and ingest_scans_maa (all five are independent and can run in parallel), then stg_scans, then fct_shipment_events, then mart_hub_sla, then export_tracking_portal.
4. Do not change retry counts or timeouts, and do not edit any code or config for this incident.
5. Tell the operations_dashboard and customer_tracking_portal owners that data stays at run_20261210_1200 until the rerun finishes.

Stored data: No bad rows are stored. The 16:00 window (run_20261210_1600) was never loaded into raw_scans, and stg_scans, fct_shipment_events, mart_hub_sla and export_tracking_portal still hold run_20261210_1200 data. Rebuild the 16:00 window in this order: raw_scans (all 5 hub ingests), stg_scans, fct_shipment_events, mart_hub_sla, export_tracking_portal. Any later scheduled runs that were also skipped or failed must be rebuilt afterwards, oldest first.

### Risks
- The rerun starts while Cloud Storage is still partly degraded, so the ingests fail again and consume retries. Mitigation: Rerun only after service_metrics shows the error rate and latency back to baseline for several consecutive intervals.
- Downstream tasks run before all five hub ingests have loaded, so mart_hub_sla would be missing hubs. Mitigation: Start stg_scans only after all five ingest_scans tasks succeed, and keep the order above.
- Rerunning ingests loads duplicate scans if some hub data was partly written before the failure. Mitigation: After the rerun, check that the row count of raw_scans per hub for the 16:00 window equals the distinct scan_id count.

### Validation
- service_metrics for cloud-storage asia-south1 shows an error rate near baseline (well below 0.5654) and p95 latency well below 3231.5 ms before the rerun.
- All 5 ingest_scans tasks and the 4 downstream tasks show state success in job_runs for the rerun of run_20261210_1600.
- SELECT MAX(scan_ts) FROM stg_scans is later than 16:00 on 2026-12-10, so it is no longer stuck at the run_20261210_1200 data.
- SELECT COUNT(*) - COUNT(DISTINCT scan_id) FROM raw_scans for the 16:00 window returns 0, so there are no duplicates.
- mart_hub_sla has rows for all 5 hubs (blr, bom, del, hyd, maa) for the 16:00 window.

### Rollback
- No change is applied by this proposal, so there is nothing to undo.
- If the rerun fails again with 503 errors, stop, leave the tables at run_20261210_1200 data, and wait for the provider incident to close before retrying.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
