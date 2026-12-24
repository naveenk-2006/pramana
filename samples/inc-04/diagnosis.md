# inc-04: Real incident

- Signal: revenue_inr is 23010652 in run_20261209_1600, same slot yesterday was 100830.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (DEL revenue in mart_revenue is inflated by about three orders of magnitude in two consecutive runs and keeps flowing downstream, so revenue reporting is materially wrong.)
- Proposed, not applied: Escalate DEL weight_kg unit change (kg to grams) to the shipments source owner and rebuild affected windows

From run_20261209_1200 the DEL source sends weight_kg about 1000x too large, which looks like grams instead of kg. The values are already wrong in raw_shipments, before any of our SQL runs. fct_revenue multiplies weight by the rate, so DEL revenue in mart_revenue is inflated. The 11:38 commit 58f1094 only added a SQL comment and is not the cause.

## Root cause
From run_20261209_1200 the DEL hub in the shipments source delivers weight_kg values about 1000x larger (median 14910.0, min 610.0, max 23590.0), consistent with a unit change from kg to grams. Our ingestion passes the values through unchanged. The 08:00 run was clean (median 7.57).

Component: `raw_shipments`, time: 2026-12-09 12:00:20 UTC

## Causal chain
1. 2026-12-09 12:00:20 `ingest_shipments` Ingest run run_20261209_1200 started and succeeded, loading DEL bookings with the inflated weights [E18]
2. 2026-12-09 12:00:20 `raw_shipments` DEL weight_kg is far too high already in the raw table, while the other hubs are normal [E04]
3. 2026-12-09 12:00:20 `fct_revenue` Revenue is computed as weight_kg times the rate, so the inflated weight inflates revenue_inr [E14]
4. 2026-12-09 16:00:20 `mart_revenue` DEL revenue in mart_revenue is inflated; the 16:00 run shows 22934422.9, which triggered the alert [E15]

## Dependencies and impact
- First affected: `raw_shipments`
- Upstream: fct_revenue, ingest_rates, ingest_shipments, partner-api, raw_rates, shipments-db, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments_index, stg_shipments
- Started 287 minutes before the alert
- DEL revenue in mart_revenue is inflated in run_20261209_1200 (17106868.3 for 18 shipments) and run_20261209_1600 (22934422.9 for 28 shipments). Normal DEL revenue in run_20261209_0800 was 14225.4742. The 1600 total of 23010652 is far above the 100830 of yesterday's slot. Other hubs are unaffected.

## Evidence for each claim
- DEL weights are far too high in raw_shipments from run_20261209_1200; the previous run, run_20261209_0800, was normal. [E08: "run_20261209_0800 | 28 | 7.57 | 22.19"]
- No DEL row from run_20261209_1200 onward has a kg-sized weight, and no earlier DEL row and no other hub has an inflated weight. This matches a source-side change and not our logic. [E09, E10, E11: "actual value = 0"]
- Dividing the DEL weights by 1000 puts all of them back in the normal kg range, which fits grams being sent instead of kg. [E17: "actual value = 0"]
- Our ingestion copies weight_kg through without any conversion, so the bad value comes from the source. [E13: "rows = [{c: r.get(c) for c in COLUMNS} for r in rows]"]
- Only DEL revenue is inflated in mart_revenue; the other hubs are in their normal range in the same runs. [E15: "run_20261209_1200 | DEL | 18 | 17106868.3"]
- Commit 58f1094 only appended a comment to the SELECT in mart_revenue.sql, so it cannot change any values. [E07: "-- INR"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every DEL row in runs from run_20261209_1200 onward has weight_kg of at least 500, so none look like kg values | == 0 | 0 | passed |
| P02 | S1 | The problem is confined to the DEL source: no other hub has any weight_kg above 100 in any run | == 0 | 0 | passed |
| P03 | S1 | Before run_20261209_1200 no DEL row has weight_kg above 100, so the shift starts exactly at that run | == 0 | 0 | passed |
| P04 | S1 | Divided by 1000, every DEL weight from run_20261209_1200 onward falls in the normal kg range of 0.3 to 24, consistent with grams instead of kg | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit 58f1094 only adds a SQL comment, and raw_shipments is already wrong before any SQL runs. The prediction that DEL rows with small weights would exist after the commit failed for S2 (0 such rows).

## Missing evidence
- Source-side change record or notice from the shipments-db (Cloud SQL) owner confirming a kg to grams change for DEL
- Raw source schema or unit metadata for weight_kg, to prove grams
- The log of the DEL booking system or an upstream deploy at about 12:00 UTC

## Assumptions, not proven
- The 1000x factor is a unit change (grams instead of kg), inferred from the value range, not confirmed by the source.
- Later runs after 16:00 are assumed to be affected too, since no later data was checked.

## Proposed change (NOT APPLIED)
**Escalate DEL weight_kg unit change (kg to grams) to the shipments source owner and rebuild affected windows** (escalate)

From run_20261209_1200 the DEL hub delivers weight_kg about 1000x too large (median 14910 vs 7.57 in the clean 08:00 run). The raw table is already wrong before any of our SQL runs, and other hubs are normal. Commit 58f1094 only added a SQL comment and is not the cause. Changing our SQL would hide a source defect, so the source owner must fix the feed or confirm the unit change and resend the data. We then rebuild what was derived from the bad rows.

1. Contact the owner of the DEL hub shipments feed (shipments-db / partner-api team). Tell them that from run_20261209_1200 DEL weight_kg arrives about 1000x larger (median 14910, min 610, max 23590), which looks like grams instead of kg. Other hubs are unchanged.
2. Ask the owner to confirm whether the unit change was intended. If it was a mistake, ask them to restore kg and resend DEL bookings for run_20261209_1200, run_20261209_1600 and every later run affected, until the fix is live. If it was intended, ask for a field or version flag that marks the unit so we can convert explicitly in a separate, reviewed change.
3. Until corrected data arrives, quarantine or mark DEL rows from run_20261209_1200 onward in raw_shipments, and tell the consumers finance_report, operations_dashboard and customer_tracking_portal that DEL revenue and weight figures since 12:00 on 2026-12-09 are unreliable.
4. After the corrected data is loaded, rebuild the derived tables in the order given in data_repair.
5. Separately, consider an entry check on ingest_shipments, for example a per-hub median weight_kg range check, so a unit change fails fast. Do this in a follow-up and not in this change.

Stored data: Rebuild only the DEL rows for run_20261209_1200 and run_20261209_1600, plus any later runs loaded before the source is fixed. Order: 1) raw_shipments (reload corrected DEL data from the source), 2) stg_shipments, 3) fct_revenue, 4) mart_revenue, 5) mart_hub_sla, fct_shipment_events and raw_shipments_index only if they use weight_kg. Leave run_20261209_0800 and the other hubs untouched, as they are clean.

### Risks
- The source may keep sending grams for several more runs, so new bad DEL rows keep arriving after the rebuild. Mitigation: Rebuild only after the owner confirms the fix. Re-check the DEL median weight_kg of the newest run before and after the rebuild.
- If the unit change is intentional and we only resend or rebuild, the data stays wrong. Mitigation: Get written confirmation of the unit from the owner. If grams are the new standard, make the conversion a separate reviewed change.
- Finance and operations may already have used the inflated DEL revenue (17.1M and 22.9M against about 14k normal). Mitigation: Notify the finance_report and operations_dashboard owners now and mark the affected windows as under correction.

### Validation
- After the reload: SELECT median(weight_kg) FROM raw_shipments for hub DEL in run_20261209_1200. Expect about 7 to 8 (kg), not about 14910.
- After the rebuild: DEL revenue_inr in mart_revenue for run_20261209_1200 should be in the tens of thousands, comparable to 14225 in run_20261209_0800, not 17106868.3.
- After the rebuild: the 1600 run total in mart_revenue should be near the normal level of the slot (about 100830 the day before), not 23010652.
- The weight_kg medians of the other hubs should be unchanged by the rebuild.

### Rollback
- No code or config is changed by this proposal. If the rebuilt DEL numbers look wrong, restore the previous tables from the pre-rebuild snapshot and keep the DEL windows quarantined until the owner confirms the unit.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
