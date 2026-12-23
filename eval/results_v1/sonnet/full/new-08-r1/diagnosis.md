# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (Revenue mart data has been missing for three consecutive runs (1200, 1600, 2000) and every retry fails, so the problem is still ongoing.)

ingest_rates and ingest_customs, both run as sa-partner against partner-api, have failed on every attempt since the 12:00 run. fct_revenue and mart_revenue were then skipped as upstream_failed, so mart_revenue has no rows after run_20261210_0800. The lowered rates timeout (240s) is ruled out. The logs table is empty and nothing shows why the shared partner access fails, so the origin is unknown.

## Causal chain
1. 2026-12-10 12:01:50 `ingest_rates` First failed attempt of ingest_rates under sa-partner; ingest_customs fails right after. [E04]
2. 2026-12-10 12:09:27 `fct_revenue` fct_revenue is skipped as upstream_failed because the rates and customs inputs are missing. [E04]
3. 2026-12-10 20:09:39 `mart_revenue` mart_revenue is skipped as upstream_failed again in run_20261210_2000, which raised the signal. [E06]

## Evidence for each claim
- ingest_customs failed on all 9 attempts since 12:00, with no success, and ingest_rates shows the same pattern. [E28: "ingest_customs | failed | 9 | 2026-12-10 12:02:05"]
- Failed ingest_rates attempts last only 32 to 42 seconds, far below the 240s timeout, so a timeout is not the failure mode. [E16: "ingest_rates | failed | 32 | 42 | 9"]
- ingest_customs, whose timeout was not changed, also failed on all 9 attempts, so the shared sa-partner/partner-api path is affected, not just rates. [E29: "actual value = 9"]
- No partner data was loaded after 08:00: raw_rates and raw_customs have 0 rows for runs from run_20261210_1200 onward, so the calls fail before any page is written. [E27: "actual value = 0"]
- partner-api service metrics show no error or latency spike at the failure time, so there is no sign of a partner-side outage in the data available. [E15: "2026-12-10 12:00:00 | 0.0036 | 119.4"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the 240s timeout is the cause, failed ingest_rates attempts run for about 240 seconds or longer before failing. | >= 240 | 42 | failed |
| P02 | S2 | If a shared sa-partner or partner-api access fault is the cause, the partner calls fail before any page is loaded, so raw_rates and raw_customs have zero rows for every run from run_20261210_1200 onward. | == 0 | 0 | passed |
| P03 | S2 | If a shared sa-partner or partner-api fault is the cause, ingest_customs, whose timeout was not changed, also fails on every attempt since 12:00, with no success. | == 9 | 9 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The failed ingest_rates attempts end after at most 42s, not 240s, and ingest_customs (timeout unchanged) fails identically on all 9 attempts.

## Missing evidence
- The logs table is empty, so there are no error messages or HTTP status codes from the failed ingest_rates and ingest_customs attempts.
- IAM, credential or key-expiry history for sa-partner around 2026-12-10 08:00-12:00.
- Partner API-side access logs, or network and firewall changes between the pipeline and partner-api.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
