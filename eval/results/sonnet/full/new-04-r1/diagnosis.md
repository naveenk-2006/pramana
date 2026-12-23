# new-04: Real incident

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Finance sees EXPRESS revenue sharply understated. Every 4-hourly rates run since run_20261207_1600 carries the bad rate, so the error is still ongoing.)
- Proposed, not applied: Ask the partner API owner to fix EXPRESS inr_per_kg in /v2/rates and resend 6 runs, then rebuild downstream

From the ingest_rates run run_20261207_1600, the partner API delivers EXPRESS inr_per_kg about a hundred times smaller than before (median 1.1443 instead of 100.7). FREIGHT and STANDARD rates are unchanged. fct_revenue multiplies weight by this rate, so EXPRESS revenue and mart_revenue are understated in every run since. No commit to ingestion, config or rate files was made in that window, so the change came from the source data.

## Root cause
The partner API /v2/rates started sending EXPRESS inr_per_kg values at a much smaller scale (median 1.1443 instead of 100.7) from run_20261207_1600. FREIGHT and STANDARD were unchanged and no code or config change preceded it.

Component: `raw_rates`, time: 2026-12-07 16:01:53 UTC

## Causal chain
1. 2026-12-07 16:01:53 `ingest_rates` The 16:00 pull of /v2/rates ran normally (9 pages, 4200 rows) but returned EXPRESS rates at a different scale [E07]
2. 2026-12-07 16:02:53 `raw_rates` EXPRESS median inr_per_kg is 1.1443 from run_20261207_1600, against 100.7 in run_20261207_1200 [E04]
3. 2026-12-08 12:00:00 `fct_revenue` fct_revenue multiplies weight_kg by the joined raw_rates value, so EXPRESS revenue drops to a median of 13.54 [E11, E03]
4. 2026-12-08 12:48:00 `mart_revenue` mart_revenue is low in run_20261208_1200 and finance raises the signal [E01]

## Dependencies and impact
- First affected: `raw_rates`
- Upstream: fct_revenue, ingest_rates, ingest_shipments, partner-api, raw_shipments, shipments-db, stg_shipments
- Downstream: fct_revenue, finance_report, mart_revenue
- Started 1246 minutes before the alert
- Every ingest_rates run from run_20261207_1600 to run_20261208_1200 carries EXPRESS rates of about 1.14 instead of 100.7. EXPRESS revenue in fct_revenue is heavily understated, and mart_revenue is low for all hubs (MAA 4254.15 against 25377.46 a week earlier). The signal run, run_20261208_1200, shows revenue_inr 39059 against 106207 one week earlier.

## Evidence for each claim
- EXPRESS inr_per_kg changed from a median of 100.7 in run_20261207_1200 to 1.1443 in run_20261207_1600, while FREIGHT (32.86) and STANDARD (50.88) stayed the same. [E04: "run_20261207_1600 | EXPRESS | 5 | 1.0795 | 1.1443 | 1.2091"]
- The average EXPRESS rate from run_20261207_1600 onward is about 0.011363455809334656 of the earlier average, a consistent scale factor. [E13: "actual value = 0.011363455809334656"]
- No commit touching ingestion, config or rate files landed between the two pulls on 2026-12-07 (count 0), so our own code did not change the values. The only nearby commit, 2b3983b, added a comment to fct_revenue.sql. [E14, E09: "+-- reviewed 26"]
- fct_revenue computes revenue as weight times the joined raw_rates value, so a much smaller EXPRESS rate gives proportionally smaller EXPRESS revenue. [E11: "p.weight_kg * r.inr_per_kg AS revenue_inr"]
- The ingest_rates jobs succeeded with 15 rows each, so no job failure marked the change. [E16: "run_20261207_1600 | ingest_rates | success | 15 | 1"]
- The effect shows in mart_revenue: the MAA median is 4254.15 in run_20261208_1200 against 25377.46 one week earlier, and the EXPRESS fct_revenue median is 13.54 against 1143.04. [E03: "mart_revenue: median revenue_inr for hub=MAA is 4254.15 in run_20261208_1200, 25377.46 one week earlier"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The source switched EXPRESS rates to a different currency unit: the average EXPRESS inr_per_kg from run_20261207_1600 onward is about 1/88 (0.0110 to 0.0117) of the average up to run_20261207_1200. | between [0.011, 0.0117] | 0.011363455809334656 | passed |
| P02 | S1 | No commit touching ingestion, config or rate files landed between the 12:01 and 16:01 rate pulls on 2026-12-07, so our code did not change the values. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: P02 found 0 commits to ingestion, config or rate files in the window between the two pulls (E14), and the rate ratio matched a source-scale pattern (E13).
- S0: Revenue is wrong in every run since run_20261207_1600 and EXPRESS rates are far too low, so this is real data harm and not normal weekly variation.

## Missing evidence
- The raw partner API response or a change notice from the partner, to confirm what the source changed (unit, currency or scale)
- Any contract or changelog for the /v2/rates schema
- Confirmation of the correct EXPRESS rate from the partner or finance

## Assumptions, not proven
- The scale change is a source-side unit or currency change, but the exact reason is not shown in the data
- Revenue in mart_revenue for runs before run_20261207_1600 is correct

## Proposed change (NOT APPLIED)
**Ask the partner API owner to fix EXPRESS inr_per_kg in /v2/rates and resend 6 runs, then rebuild downstream** (escalate)

The raw_rates table is already wrong before any of our logic. EXPRESS inr_per_kg dropped by a constant factor of 88 (median 1.1443 vs 100.7) from run_20261207_1600, while FREIGHT and STANDARD are unchanged. No commit to ingestion, config or SQL preceded it. fct_revenue only multiplies weight_kg by this rate, so the fix has to come from the source. Changing our SQL or rescaling in production would hide a partner change we do not understand, and could double-correct once the partner fixes it. A replay on the private copy shows that restoring the rates (x88) brings the EXPRESS median in run_20261208_1200 back to 100.7.

1. Contact the partner API owner. Tell them that since the 2026-12-07 16:00 pull (run_20261207_1600), /v2/rates returns EXPRESS inr_per_kg about 88 times too small (median 1.1443, range 1.0795-1.2091, instead of 100.7, range 95.0-106.4). FREIGHT and STANDARD are unchanged.
2. Ask them whether this is an unannounced unit or scale change (for example a unit change) or a defect. Ask them to restore the previous scale, or to confirm the new scale and a date, in writing.
3. Ask them to resend the data for the 6 affected pulls: run_20261207_1600, run_20261207_2000, run_20261208_0000, run_20261208_0400, run_20261208_0800, run_20261208_1200. That is 30 bad rows (6 runs x 5 zones).
4. Until the partner answers, do not rescale in production and do not edit raw_rates by hand. Tell finance that mart_revenue for these runs is understated for EXPRESS and should not be used.
5. Check the runs after run_20261208_1200 up to today. Run: SELECT run_id, MEDIAN(inr_per_kg) FROM raw_rates WHERE service = 'EXPRESS' GROUP BY run_id ORDER BY run_id. If later runs are still near 1.14, the partner has not fixed the source and the repair window below must be extended.
6. Once the corrected rates are loaded, run the rebuilds listed in data_repair.

Stored data: Rebuild in this order, only after the partner resend is loaded: (1) raw_rates for the 6 runs run_20261207_1600, run_20261207_2000, run_20261208_0000, run_20261208_0400, run_20261208_0800, run_20261208_1200, replacing the 30 EXPRESS rows. (2) fct_revenue for the same 6 runs, since it joins raw_rates on run_id, service and zone. (3) mart_revenue for the same 6 runs. (4) Refresh finance_report from mart_revenue. Do not rebuild runs up to run_20261207_1200, which are correct. Extend the window if later runs also show EXPRESS rates below 10.

### Risks
- The partner says the new scale is intentional (for example a unit change), so a plain resend would give the same values. Mitigation: Get the new unit and its start date in writing. If it is real, fix the rate handling in a separate change, and do not apply a blind x88 rescale.
- Rebuilding fct_revenue and mart_revenue before raw_rates is corrected would store wrong values again. Mitigation: Follow the order in data_repair and check raw_rates first with the validation query.
- Later runs may also be affected, because the diagnosis lists the last bad run as run_20261208_1200 but no check has been made past it. Mitigation: Run the per-run median query on EXPRESS up to the latest run before fixing the repair window.
- Finance may use the understated mart_revenue figures until the repair is done. Mitigation: Notify finance now that the figures from run_20261207_1600 onward are not reliable for EXPRESS.

### Validation
- SELECT COUNT(*) FROM raw_rates WHERE service = 'EXPRESS' AND inr_per_kg < 10 -> expect 0 (currently 30).
- SELECT ROUND(MEDIAN(inr_per_kg), 1) FROM raw_rates WHERE service = 'EXPRESS' AND run_id = 'run_20261208_1200' -> expect 100.7.
- mart_revenue for run_20261208_1200 should return to the level of one week earlier (106207 in the comparable run) instead of 39059. Hub MAA should return to about the level of 25377, not 4254.15.
- FREIGHT and STANDARD median rates stay at 32.86 and 50.88 in all six runs.

### Rollback
- If rebuilt values look wrong, for example EXPRESS median not near 100.7 after the resend, stop the rebuild and restore the previous fct_revenue and mart_revenue partitions for those run_ids, then ask the partner to resend again.
- No code or config is changed by this proposal, so there is nothing to revert on our side.

### Replayed on a private copy
- If the partner resends the six affected runs with correct EXPRESS rates (the bad values times 88), the EXPRESS median rate in run_20261208_1200 returns to 100.7. Expected == 100.7, got 100.7: passed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
