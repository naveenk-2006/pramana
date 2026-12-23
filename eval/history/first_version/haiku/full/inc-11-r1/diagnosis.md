# inc-11: Real incident

- Signal: mart_revenue has no rows for run_20261215_1600. Last good run is run_20261215_0400.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (Revenue mart has no rows for three consecutive runs (08:00, 12:00, 16:00 UTC) on a Tuesday, and every partner-api ingest is blocked until the credential is replaced.)

The sa-partner service account key k-51f0 reached its validBeforeTime at 2026-12-15 07:25:00. From 08:02 onward, ingest_rates and ingest_customs got HTTP 401 invalid_grant from partner-api, so fct_revenue and mart_revenue were skipped for the 08:00, 12:00 and 16:00 runs. The last good mart run is run_20261215_0400.

## Root cause
Key k-51f0 for sa-partner expired: validBeforeTime 2026-12-15 07:25:00, so partner-api rejects it with invalid_grant.

Component: `sa-partner (service account key k-51f0)`, time: 2026-12-15 07:25:00 UTC

## Causal chain
1. 2026-12-15 07:25:00 `sa-partner` Key k-51f0 reaches validBeforeTime and stops being valid [E08]
2. 2026-12-15 08:02:34 `ingest_rates` Attempt fails with HTTP 401 invalid_grant from partner-api; ingest_customs fails the same way at 08:02:50 [E05, E15]
3. 2026-12-15 08:09:23 `fct_revenue` Skipped because the upstream ingest task did not succeed [E05]
4. 2026-12-15 08:10:05 `mart_revenue` Skipped because fct_revenue did not succeed [E05]
5. 2026-12-15 16:10:05 `mart_revenue` run_20261215_1600 ends upstream_failed with 0 rows written, so mart_revenue has no rows for that run [E04]

## Evidence for each claim
- The sa-partner key k-51f0 had validBeforeTime 2026-12-15 07:25:00. [E08: "2026-12-15 07:25:00"]
- The first HTTP 401 in the logs is at 08:02:34. [E15: "2026-12-15 08:02:34"]
- Only the two sa-partner ingest tasks failed: ingest_customs and ingest_rates each had 9 failed runs. [E18: "ingest_customs | sa-partner | 9"]
- The last good mart_revenue run is run_20261215_0400, with 5 rows and 69 billed shipments. [E03: "run_20261215_0400 | 5 | 69"]
- The timeout commit e6b2697 is ruled out: no timeout errors appear after 07:25, and all ingest errors after 08:00 are invalid_grant. [E19, E20: "non_invalid_grant_ingest_errors"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_rates runs that started after the sa-partner key expiry (2026-12-15 07:25:00) all failed, and none succeeded after that time. | == 0 | 0 | passed |
| P02 | S2 | ingest_rates run at 04:01 (before commit e6b2697 at 07:13) succeeded with rows written, and no 401 error is logged before 08:02 for ingest_rates. | == 0 | 0 | passed |
| P03 | S1 | No ingest_customs run started after the sa-partner key expiry (2026-12-15 07:25:00) succeeded. The commit e6b2697 did not touch ingest_customs, so under S2 it would still succeed. | == 0 | 0 | passed |
| P04 | S1 | Every sa-ingest run started after 07:25 on 2026-12-15 succeeded, because the expired key k-51f0 belongs only to sa-partner. | == 0 | 0 | passed |
| P05 | S1 | The first sa-partner run to fail with a 401 started after the key validBeforeTime of 2026-12-15 07:25:00, and no sa-partner run started before 07:25:00 on 2026-12-15 failed. | == 0 | 0 | passed |
| P06 | S1 | The ingest_rates and ingest_customs runs that succeeded before expiry (started 2026-12-15 00:00 to 04:59) are the only sa-partner successes on 2026-12-15, so the sa-partner account stopped producing successes after 07:25. | == 0 | 0 | passed |
| P07 | S1 | After 07:25 on 2026-12-15, no job outside the two sa-partner ingest tasks failed, so the expired key did not affect other service accounts. | == 0 | 0 | passed |
| P08 | S1 | Every ingest_customs and ingest_rates failure after 08:00 on 2026-12-15 is logged with invalid_grant, so no failure is a different error. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 0 failed for S1
- [ ] No sealed prediction failed: 0 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: expiry
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The timeout change in e6b2697 (E07, deployed at 07:15 per E17) failed every rival test: the ingest_rates 401s are invalid_grant, not timeouts, and the customs task failed too, which that commit does not touch. The sa-partner expiry predicted all of these and passed.

## Missing evidence
- Lineage output confirming ingest_rates and ingest_customs feed fct_revenue (not queried).
- No audit record of a replacement key for sa-partner after k-51f0 (E22 shows only the 2026-09-16 create for k-51f0).
- partner-api side logs confirming the key was rejected for expiry and not revoked.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
