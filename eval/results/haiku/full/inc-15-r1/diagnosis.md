# inc-15: Real incident

- Signal: Customer tracking portal shows data older than 4 hours.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (The customer-facing tracking portal has shown data older than 4 hours since the 08:11 export, and each retry of the 12:10 run failed with 403 on marts.mart_hub_sla.)

The sa-export service account lost roles/bigquery.dataViewer on the marts dataset at 10:40 UTC on 2026-12-17. The export_tracking_portal runs from 12:10 onward fail with 403 Access Denied on marts.mart_hub_sla, so the portal has not received an export since the 08:11 success. Upstream marts and the other tasks are still succeeding.

## Root cause
IAM REMOVE of roles/bigquery.dataViewer on parcel-prod/datasets/marts for serviceAccount:sa-export@parcel-prod, by [EMAIL-7129]

Component: `export_tracking_portal`, time: 2026-12-17 10:40:00 UTC

## Causal chain
1. 2026-12-17 10:40:00 `export_tracking_portal` roles/bigquery.dataViewer removed from sa-export on the marts dataset [E06]
2. 2026-12-17 12:11:28 `export_tracking_portal` Attempt 1 of run_20261217_1200 fails with 403 on marts.mart_hub_sla [E08]
3. 2026-12-17 12:21:28 `export_tracking_portal` Attempt 3 of run_20261217_1200 fails; no export is written and the portal stays at the 08:11 state [E07]

## Evidence for each claim
- The 10:40 UTC role removal precedes the first 403 at 12:11 UTC. [E06, E08: "2026-12-17T12:11:28Z"]
- All three attempts of the 12:10 export run failed with zero rows written. [E07: "failed | 0 | 1"]
- Other tasks, including mart_hub_sla under sa-transform, succeeded in the 12:00 window. [E18: "mart_hub_sla | sa-transform | success"]
- No export_tracking_portal run succeeded after the 12:21:28 failed attempt (prediction P06 passed). [E24, E26: "(no rows)"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every export_tracking_portal run that started after the 10:40 role removal failed, and the 08:10 run that started before it succeeded. | == 0 | 0 | passed |
| P02 | S1 | The failed 12:10 run wrote zero rows, so the portal's last successful export remains the 08:10 run with 5 rows. | == 0 | 14 | failed |
| P03 | S1 | After the 10:40 role removal, every job_runs row for service_account sa-export with state failed has attempts on or after 12:10, and no sa-export run succeeds after 10:40. | == 0 | 0 | passed |
| P04 | S1 | On the earlier Thursday 2026-12-10, no export_tracking_portal run failed, so failures start only after the 2026-12-17 10:40 role removal. | == 0 | 0 | passed |
| P05 | S1 | The portal's last successful export is the 2026-12-17 08:10:43 run, so no successful export.task exists between 08:11 and 13:00 on 2026-12-17. | == 0 | 0 | passed |
| P06 | S1 | No export_tracking_portal run succeeded after the 12:21:28 failed attempt on 2026-12-17, so the portal stayed at the 08:11 export. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S2; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Stale upstream marts would have shown old mart_hub_sla rows at 12:00, but E10 shows fresh 12:00 rows (for example BLR 42 scan_events). Its predictions P02 (E11), P03 (E17), P04 (E20), P05 (E23) and P06 (E26) failed or did not match. P02 was a misreading of mine, not evidence against S1 (see notes).

## Missing evidence
- The full audit log of IAM changes on parcel-prod/datasets/marts, since the audit table has only 2 rows
- The identity and reason for the 10:40 REMOVE by [EMAIL-7129]
- Whether a later export succeeded after 13:00 UTC on 2026-12-17

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
