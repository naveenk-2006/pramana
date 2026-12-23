# inc-15: Real incident

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (The customer-facing tracking portal has not refreshed since 08:10:43. No data is lost, because mart_hub_sla is fresh.)

The customer tracking portal export has failed since 12:10 with 403 Access Denied on parcel-prod marts. The cause is that the roles/bigquery.dataViewer role was removed from sa-export on parcel-prod/datasets/marts at 10:40. The marts themselves are fresh, so this is an access problem, not stale data.

## Root cause
roles/bigquery.dataViewer was removed (action REMOVE) for serviceAccount:sa-export@parcel-prod via SetIamPolicy, so sa-export lost read access to marts.mart_hub_sla

Component: `parcel-prod/datasets/marts`, time: 2026-12-17 10:40:00 UTC

## Causal chain
1. 2026-12-17 10:40:00 `parcel-prod/datasets/marts` SetIamPolicy REMOVE of roles/bigquery.dataViewer for sa-export [E07]
2. 2026-12-17 12:10:48 `export_tracking_portal` export run under sa-export starts, attempt 1 fails [E08]
3. 2026-12-17 12:11:28 `export_tracking_portal` 403 Access Denied on marts.mart_hub_sla is logged [E06]
4. 2026-12-17 12:48:00 `export_tracking_portal` support signal: portal shows data older than 4 hours [E01]

## Evidence for each claim
- On 2026-12-17 at 10:40:00, the dataViewer role was removed from sa-export on parcel-prod/datasets/marts. [E07: "roles/bigquery.dataViewer"]
- The export fails with 403 because sa-export cannot read marts.mart_hub_sla. Attempts at 12:11:28, 12:16:28 and 12:21:28 all failed. [E06: "User does not have bigquery.tables.getData permission"]
- The last successful export started at 08:10:43, and there were no successful exports after 10:40. [E08, E14: "2026-12-17 08:10:43"]
- Other scheduled jobs kept succeeding after 10:40, with 14 successful non-export runs. The outage is specific to sa-export. [E11: "actual value = 14"]
- The marts are fresh: all five hubs have 96 rows at run_20261217_1200, so the stale data is in the export, not the marts. [E09: "BLR | run_20261217_1200 | 96"]
- In a what-if where sa-export regains the role, the next export succeeds (actual value = 1). [E15: "actual value = 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | After 10:40, non-export jobs still succeed, so the access loss is specific to sa-export and not platform-wide. | > 0 | 14 | passed |
| P02 | S3 | If sa-export regains dataViewer on marts, the export task's next run succeeds, so the 403 comes only from the removed role and not from another cause. | > 0 | 1 | passed |
| P03 | S3 | No other component logs a 403 on the marts dataset, so the access loss is limited to sa-export. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S4; still open: S0, S1
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Platform-wide credential or outage. The rival prediction failed because 14 non-export jobs succeeded after 10:40.
- S4: Table rename or restructure of mart_hub_sla. The 403 names an existing table, the marts are fresh at run_20261217_1200, and the rival prediction failed.

## Missing evidence
- Live IAM policy on parcel-prod/datasets/marts to confirm the role is still absent now
- Full audit trail: only 2 audit rows exist, and the principal is redacted
- Whether other datasets or service accounts lost access in the same change
- Git history: git_show failed, so commit 1ded165 (2026-12-17 11:05:00, batch-size change in config/jobs.yaml) was not inspected directly

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
