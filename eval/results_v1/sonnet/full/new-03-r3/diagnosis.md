# new-03: False alarm

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The pipeline ran normally and the alert came from comparing Sunday against Saturday.)

billed_shipments of 38 in run_20261213_2000 is normal Sunday volume. The previous Sunday (2026-12-06) had 43 in the same slot and 2026-11-29 had 40. The alert compared against Saturday's 135. All jobs succeeded and scans reconcile with shipments, so nothing was lost.

## Causal chain
1. 2026-12-13 20:00:20 `ingest_shipments` Run ingested 38 shipments for the Sunday 20:00 slot and finished successfully, consistent with earlier Sundays [E12]
2. 2026-12-13 20:48:00 `mart_revenue` Monitor flagged 38 against Saturday's 135 for the same slot and raised SIG-9078 [E01]

## Evidence for each claim
- On the earlier Sunday 2026-12-06 the 0400, 0800 and 2000 runs billed 25, 46 and 43, the same low level as today's 21, 40 and 38. [E21: "20261206 | Sun | 117 | 25 | 46 | 43"]
- On Sunday 2026-11-29 the 20:00 run billed 40 shipments, in the same range as today's 38. [E25: "actual value = 40"]
- On Sunday 2026-11-29 the 0400 to 2000 runs together billed 189 shipments, close to today's 0400 to 2000 total. [E26: "actual value = 189"]
- No shipments were lost between tables. Every shipment referenced by scans in the 20:00 run exists in raw_shipments. [E17: "run_20261213_2000 | 61 | 0"]
- The ingest_shipments job for the 20:00 slot succeeded on attempt 1 with 38 rows. The error-level logs show no related failure. [E12: "run_20261213_2000 | success | 38 | 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S0 | On the earlier Sunday 2026-11-29 the 20:00 run also billed far fewer shipments than a weekday, in the same range as 38. | between [20, 70] | 40 | passed |
| P02 | S0 | On Sunday 2026-11-29 the daytime runs 0400 to 2000 together billed a small total, close to today's 183. | between [100, 260] | 189 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S0
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S3

## Ruled out
- S1: The source feed did not shrink abnormally. Earlier Sundays show the same low volume, and the prediction expecting more than 100 on 2026-11-29 failed (actual 40).
- S2: The commits and jobs.yaml changes on 2026-12-13 only add comments (for example a724978 adds '# reviewed 24'). The prediction expecting more than 400 on 2026-11-29 daytime runs failed (actual 189).

## Missing evidence
- The data-monitor rule definition (its comparison baseline) is not in the available files, so the Saturday-vs-Sunday baseline is inferred from the alert text.
- Monday 2026-12-07 0000 run (47) and 2026-11-30 (38) also look low, which was not investigated and may follow the same weekday pattern.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
