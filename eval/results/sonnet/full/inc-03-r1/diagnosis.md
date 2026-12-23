# inc-03: Real incident

- Signal: scan_events for run_20261217_1600 is 162, cleaned scans for the same run is 202. All tasks report success.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (All MAA scans are silently dropped from fct_shipment_events and mart_hub_sla for two consecutive runs. Every task still reports success, and mart_hub_sla feeds the customer tracking portal, the tracking portal export and the operations dashboard.)
- Proposed, not applied: MAA scan feed sends 10-char zero-padded shipment_id since run_20261217_1200: owner must confirm or revert, then rebuild affected windows

From run_20261217_1200 the maa scan feed sends shipment_id as 10-character zero-padded values, where it previously sent 7 characters. fct_shipment_events inner-joins stg_scans to raw_shipments_index on exact shipment_id, so every MAA scan fails to match and is dropped without an error. MAA disappears from fct_shipment_events and mart_hub_sla while every job shows success.

## Root cause
From run_20261217_1200 the maa feed sends zero-padded 10-character shipment_id values instead of 7 characters. They no longer match raw_shipments_index in the exact-key inner join of fct_shipment_events.

Component: `raw_scans (feed maa, task ingest_scans_maa)`, time: 2026-12-17 12:01:20 UTC

## Causal chain
1. 2026-12-17 12:01:20 `ingest_scans_maa` The maa feed load for run_20261217_1200 succeeds but delivers zero-padded 10-character shipment_ids [E23]
2. 2026-12-17 12:01:20 `fct_shipment_events` The inner join to raw_shipments_index on exact shipment_id matches no MAA scan, so MAA has 0 rows from run_20261217_1200 on [E15]
3. 2026-12-17 16:48:00 `mart_hub_sla` The MAA row is missing from mart_hub_sla and the monitor flags scan_events 162 against 202 cleaned scans [E01]

## Dependencies and impact
- First affected: `raw_scans`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_shipments, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_shipment_events, mart_hub_sla, operations_dashboard, stg_scans
- Started 286 minutes before the alert
- MAA is missing from fct_shipment_events and mart_hub_sla for run_20261217_1200 and run_20261217_1600. 40 MAA scans are lost in each run, and the downstream tracking portal, its export and the operations dashboard lack MAA SLA data.

## Evidence for each claim
- From run_20261217_1200 all MAA scans have a 10-character zero-padded shipment_id, while earlier MAA runs and the other hubs use 7 characters. [E14: "run_20261217_1600 | MAA | 41 | 41 | 10 | 10"]
- fct_shipment_events joins on exact equality of shipment_id, so a padded id cannot match. [E07: "JOIN raw_shipments_index p ON s.shipment_id = p.shipment_id"]
- Stripping the leading zeros makes all 40 MAA scans of run_20261217_1600 match again (prediction P01 passed). [E16: "actual value = 40"]
- No row from any other hub, and no unpadded MAA row, is unmatched in run_20261217_1600 (prediction P02 passed). [E19: "actual value = 0"]
- All 40 MAA scans in each of the runs 1200 and 1600 are unmatched, while the 0800 run had none. [E26: "run_20261217_1600 | 40 | 40"]
- The MAA ingest jobs finished with state success, so no failure was visible. [E23: "success | 41 | 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the leading zeros are stripped, all 40 MAA scans in stg_scans for run_20261217_1600 match a shipment in raw_shipments_index. | == 40 | 40 | passed |
| P02 | S1 | In run_20261217_1600, every stg_scans row that has no match in raw_shipments is a zero-padded MAA scan, and no other hub loses rows. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit 6818524 only changed count(*) to count(shipment_id) in mart_revenue.sql, which is not upstream of mart_hub_sla. The prediction that stripping zeros would still leave 0 matches failed because it returned 40.

## Missing evidence
- The raw maa feed files at gs://parcel-landing/scans/maa for run_20261217_1200, to confirm what the producer sent
- Any notice from the MAA hub about a scanner or firmware change that explains the zero-padding
- Whether runs after run_20261217_1600 are also affected

## Assumptions, not proven
- The padding comes from the maa source feed, because load_scans.py does no transformation and no commit touched ingestion
- The MAA hub scanner or feed format changed shortly before 12:01 on 2026-12-17

## Proposed change (NOT APPLIED)
**MAA scan feed sends 10-char zero-padded shipment_id since run_20261217_1200: owner must confirm or revert, then rebuild affected windows** (escalate)

raw_scans is already wrong at entry: MAA shipment_ids changed from 7 characters (e.g. 7410002) to 10-character zero-padded values from run_20261217_1200. fct_shipment_events inner-joins on exact shipment_id, so none of the MAA scans match (0 of 41 exact matches, 41 of 41 after stripping zeros) and they are silently dropped. Our SQL and code did not change. The fix belongs with the owner of the maa feed: restore the 7-character format, or confirm that the padding is intentional and permanent. The data was already loaded as received, so the affected windows must be rebuilt after the feed is corrected.

1. Contact the owner of the MAA hub scan feed (the team that drops files in gs://parcel-landing/scans/maa/). Tell them that from run_20261217_1200 shipment_id arrives as 10-character zero-padded values instead of 7 characters, and ask whether this was an intentional change.
2. Ask the owner either to restore the 7-character format and re-send the windows for run_20261217_1200, run_20261217_1600 and every later MAA run, or to confirm in writing that the padded format is permanent. If it is permanent, come back to us for the stg_scans normalization described in the alternatives.
3. Before the rebuild, list the MAA runs after run_20261217_1600 with: SELECT run_id, length(shipment_id), count(*) FROM raw_scans WHERE feed='maa' AND run_id >= 'run_20261217_1200' GROUP BY 1,2 ORDER BY 1. This shows how many windows are affected, since the diagnosis only covers up to run_20261217_1600.
4. Once corrected files are in the landing bucket, re-run ingest_scans_maa for each affected window, oldest first. load_scans.py deletes the rows for that run_id and feed before appending, so a re-run does not create duplicates.
5. After each window is reloaded, rebuild stg_scans, then fct_shipment_events, then mart_hub_sla for that run_id, again oldest first. Run all the steps for one window before starting the next.
6. Tell the owners of the downstream consumers (customer_tracking_portal, export_tracking_portal, operations_dashboard) that MAA data for these windows will be back after the rebuild.

Stored data: Rebuild every MAA window from run_20261217_1200 onward (at least run_20261217_1200 and run_20261217_1600, plus any later run found by the check in the steps), oldest first. For each window, in this order: raw_scans for feed maa (re-run ingest_scans_maa with corrected files), then stg_scans, then fct_shipment_events, then mart_hub_sla. Other feeds (blr, bom, del, hyd) are unaffected and need no rebuild. Rebuild the export_tracking_portal output after mart_hub_sla.

### Risks
- The owner may take time to respond, so MAA stays missing from mart_hub_sla, the tracking portal and the operations dashboard in the meantime. Mitigation: Mark the escalation as urgent. If there is no answer, use the stg_scans fallback listed in the alternatives, which was validated on run_20261217_1200.
- Re-running a window out of order could leave mart_hub_sla built on a stale fct_shipment_events. Mitigation: Rebuild in the order raw_scans, stg_scans, fct_shipment_events, mart_hub_sla, one window at a time, oldest first.
- The corrected feed may still contain some padded ids, so the problem would repeat silently because the inner join drops the rows without any error. Mitigation: Check the id length and the match rate right after the reload (see validation) before rebuilding downstream tables.

### Validation
- After the reload: SELECT count(*) FROM raw_scans WHERE feed='maa' AND run_id='run_20261217_1200' AND length(shipment_id) <> 7 should return 0.
- After the rebuild: SELECT count(*) FROM fct_shipment_events f JOIN stg_scans s ON s.scan_id = f.scan_id WHERE s.feed='maa' AND f.run_id='run_20261217_1200' should return 40. Replaying the fix on the private copy returned 40, which excludes TEST scans from the 41 raw rows.
- The same query for run_20261217_1600 should also give a non-zero count close to the 40 lost scans.
- mart_hub_sla has a MAA row again for run_20261217_1200 and run_20261217_1600, and scan_events for run_20261217_1600 is about 202 instead of 162.

### Rollback
- No code or config is changed by this proposal, so nothing needs to be undone.
- If a re-sent file turns out to be wrong, re-run ingest_scans_maa for that run_id with the previous file and rebuild the downstream tables for that window again.

### Replayed on a private copy
- If stg_scans strips leading zeros from shipment_id, the join for run_20261217_1200 returns the 40 non-test MAA scans that are missing now. Expected == 40, got 40: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
