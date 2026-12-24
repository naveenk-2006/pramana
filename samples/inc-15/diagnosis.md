# inc-15: Real incident

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (The customer-facing tracking portal has had no refresh since 08:10 and all 3 export attempts at 12:10 failed, so the data was over 4 hours old when the ticket came in. Nothing fixes it until the role is restored.)
- Proposed, not applied: Restore roles/bigquery.dataViewer for sa-export on parcel-prod marts dataset

At 10:40 the roles/bigquery.dataViewer role was removed from sa-export on the parcel-prod marts dataset. The next export_tracking_portal run at 12:10 got 403 on mart_hub_sla in all 3 attempts and wrote 0 rows, so the portal went stale. The batch-size commit at 11:05 is not the cause, because the errors are permission errors and other service accounts are unaffected.

## Root cause
SetIamPolicy REMOVE of roles/bigquery.dataViewer for serviceAccount:sa-export@parcel-prod on parcel-prod/datasets/marts, so sa-export lost bigquery.tables.getData on mart_hub_sla

Component: `parcel-prod/datasets/marts`, time: 2026-12-17 10:40:00 UTC

## Causal chain
1. 2026-12-17 10:40:00 `parcel-prod/datasets/marts` dataViewer role removed for sa-export via SetIamPolicy [E04]
2. 2026-12-17 12:11:28 `export_tracking_portal` Attempt 1 failed with 403 Access Denied on marts.mart_hub_sla (missing bigquery.tables.getData) [E12]
3. 2026-12-17 12:21:28 `export_tracking_portal` Attempt 3 of 3 failed, job ended failed with 0 rows written, portal not refreshed [E12]

## Dependencies and impact
- First affected: `export_tracking_portal`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, mart_hub_sla, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal
- Started 128 minutes before the alert
- export_tracking_portal failed in 3 of 3 attempts at run_20261217_1200 (12:10:48 to 12:21:28) with 0 rows written. The portal has had no update since the 08:10 run. Other service accounts are unaffected.

## Evidence for each claim
- The audit log shows roles/bigquery.dataViewer was removed from sa-export on the marts dataset at 10:40 on 2026-12-17. [E04: "REMOVE"]
- All three export attempts failed with a 403 permission error on mart_hub_sla, and no error mentioned batch size or timeout. [E12, E09: "403 Access Denied"]
- After 10:40 only sa-export runs failed (3 failures); sa-ingest, sa-partner and sa-transform runs succeeded. [E10: "sa-ingest | success | 6"]
- No export_tracking_portal run failed before the role removal, so the first failure is the first run after it. [E11: "actual value = 0"]
- The batch_rows change from 2000 to 1000 at 11:05 cannot produce a permission error; the S2 test failed. [E07, E09: "batch_rows: 1000"]
- The last successful export started at 08:10:43 and the failed runs wrote 0 rows, which explains the stale portal. [E08: "2026-12-17 08:10:43"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every error logged by export_tracking_portal is a 403 permission error; none mention batch size or timeout. | == 0 | 0 | passed |
| P02 | S1 | No export_tracking_portal run failed before the IAM role removal at 10:40, including the runs after the 2026-12-12 batch commit, so the first failure is the first run after the removal. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The batch_rows 2000 to 1000 change in commit af0f059 does not explain a 403 bigquery.tables.getData error. All export errors were 403 and none mentioned batch size or timeout (P01), so S2 failed.

## Missing evidence
- Who removed the role and why (the principal is redacted in the audit event)
- Confirmation that restoring the role makes the next export succeed

## Assumptions, not proven
- The export runs every 4 hours (00:10, 04:10, 08:10, 12:10), so no run happened between the 10:40 removal and 12:10
- The audit event is accurate and was not reverted before 12:10

## Proposed change (NOT APPLIED)
**Restore roles/bigquery.dataViewer for sa-export on parcel-prod marts dataset** (permission_change)

At 10:40 the SetIamPolicy REMOVE took roles/bigquery.dataViewer from sa-export on the marts dataset (E04). sa-export therefore lost bigquery.tables.getData on mart_hub_sla, and export_tracking_portal got 403 in 3 of 3 attempts at 12:10 and wrote 0 rows. Restoring only that role removes the cause. The 11:05 batch-size commit is not involved, so no code change is proposed.

1. Owner of the parcel-prod IAM policy: check in the audit log (E04) who made the 10:40 change and whether it was intentional, for example a least-privilege clean-up or a mistake. If it was a deliberate clean-up, confirm with that person before restoring.
2. Owner: grant roles/bigquery.dataViewer to serviceAccount:sa-export@parcel-prod on the dataset parcel-prod:marts only, at dataset level. Do not grant it at project level and do not add any other role.
3. If sa-export has no bigquery.jobUser role in the project, do not add one. It was not removed, and the failure was getData on the table, not job creation.
4. Find out why the policy was changed. If an automation or Terraform removed the binding, fix that source so it does not remove the role again at the next apply.
5. After the role is back, have the engineer trigger export_tracking_portal again (see data_repair) and run the validation checks.

Stored data: No wrong rows are stored, since the failed run wrote 0 rows. The portal is missing every update since the 08:10 run. After the role is restored, rerun export_tracking_portal for run_20261217_1200 first. Then rerun any scheduled runs after 12:10 that were skipped or failed, in time order, oldest first. If the export reads the current state of mart_hub_sla, one successful run is enough to bring the portal up to date. Check that mart_hub_sla itself is fresh before the rerun.

### Risks
- The role removal was intentional (security review) and restoring it reverses that decision. Mitigation: Confirm with the author of the 10:40 change before granting it. Grant only dataViewer on the marts dataset, which is the least right the export needs.
- The binding is managed by Terraform or another automation and a manual grant gets reverted at the next apply. Mitigation: Make the change in the source of truth, or update it there as well, and check the policy again after the next apply.
- The rerun may still fail if other rights are also missing, for example on the portal destination. Mitigation: Read the error of the rerun. A new 403 on a different resource means a second missing right, which should be reported to the owner and not widened broadly.

### Validation
- Dataset marts IAM policy lists roles/bigquery.dataViewer for serviceAccount:sa-export@parcel-prod (expect 1 binding).
- The rerun of export_tracking_portal finishes with status success on attempt 1, with no 403 in its logs (expect 0 errors).
- Rows written by the rerun are greater than 0 and match the row count of mart_hub_sla for the exported window.
- customer_tracking_portal shows a last-updated time after the rerun, no longer the 08:10 run.
- The next scheduled export_tracking_portal run succeeds on its own.

### Rollback
- If the role should not have been restored (confirmed intentional removal), remove the roles/bigquery.dataViewer binding for sa-export on marts again and find another approved way to give the export read access.
- Roll back also if the rerun shows sa-export reading tables other than the ones the export needs. In that case, narrow the grant to the specific table instead.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
