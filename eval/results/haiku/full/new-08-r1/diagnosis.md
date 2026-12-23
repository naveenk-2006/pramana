# new-08: Not enough evidence

- Signal: mart_revenue has no rows for run_20261210_2000. Last good run is run_20261210_0800.
- Confidence: **INSUFFICIENT**
- Domain: auth, permissions or connectivity
- Severity: high (mart_revenue has produced no rows for three consecutive runs (12:00, 16:00, 20:00 on 2026-12-10), so revenue reporting is stale since the 08:00 run, but the impact is limited to one mart.)

Every ingest_rates and ingest_customs attempt under the sa-partner service account has failed since 12:01 on 2026-12-10, leaving raw_rates empty for run_20261210_1200 and later. fct_revenue and mart_revenue are therefore upstream_failed for the 12:00, 16:00 and 20:00 runs, and the last good mart_revenue is run_20261210_0800. The cause of the sa-partner failures is not visible in the available evidence, so this is a likely account or access fault, not a confirmed one.

## Causal chain
1. 2026-12-10 12:01:50 `sa-partner` first ingest_rates attempt under sa-partner fails with 0 rows; no sa-partner task succeeds after 12:00 in the window [E25]
2. 2026-12-10 12:02:05 `ingest_customs` ingest_customs under the same sa-partner account also fails with 0 rows [E22]
3. 2026-12-10 12:09:27 `fct_revenue` fct_revenue is marked upstream_failed for run_20261210_1200 because its raw_rates input is empty [E12]
4. 2026-12-10 12:09:57 `mart_revenue` mart_revenue is marked upstream_failed for run_20261210_1200 with 0 rows [E12]
5. 2026-12-10 20:09:39 `mart_revenue` mart_revenue for run_20261210_2000 is upstream_failed with 0 rows, which raised the signal [E04]

## Evidence for each claim
- sa-partner logged 186 successful and 18 failed task attempts from 2026-11-25 to 2026-12-10. [E29: "186 | 18"]
- sa-partner failed 18 times in the 12:00 to 21:00 window on 2026-12-10, while no other service account failed in that window except cascaded upstream_failed tasks. [E27: "sa-partner | failed | 18"]
- sa-ingest completed 18 task attempts in the same window, so the break is not general to all ingestion. [E27: "sa-ingest | success | 18"]
- The partner-api error rate at 12:00 on 2026-12-10 was 0.0036, which is normal, so the partner service itself was not erroring. [E36: "partner-api | asia-south1 | 0.0036"]
- mart_revenue's last good run was run_20261210_0800 with 124 shipments and 100255.3436 INR of revenue. [E03: "run_20261210_0800 | 5 | 124 | 100255.3436"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If ingest_rates is the origin, the 20:00 run has zero raw_rates rows while the earlier 08:00 run has 15 | == 0 | 0 | passed |
| P02 | S3 | If the shared partner feed failed from 12:00, ingest_customs has zero rows for run_20261210_1200 in raw_customs, same as raw_rates | == 0 | 0 | passed |
| P03 | S1 | If the rates-specific origin holds, raw_customs still loads for run_20261210_2000 is not required; instead the partner-side 12:00 break should leave raw_customs with zero rows for run_20261210_2000 and nonzero rows for the 08:00 run | > 0 | 12 | passed |
| P04 | S1 | If the rates-specific origin holds, the rates timeout change from 11:13 is not what fails, because ingest_rates attempts end in failed with rows_written 0 and the 240s limit is not hit; the failed attempts should show durations well under 240 seconds | == 0 | 0 | passed |
| P05 | S3 | If the shared partner-side break holds, every raw_customs and raw_rates load after 12:00 is zero, and the 12:00 customs run has no rows either, so the count of raw_customs rows for run_20261210_1600 is zero | == 0 | 0 | passed |
| P06 | S3 | If the sa-partner account lost access at 12:00, then raw_customs has rows for the 08:00 run but zero rows for the 12:00 run, so the 08:00 count is above zero while the 12:00 count is zero | > 0 | 12 | passed |
| P07 | S4 | If sa-partner lost access, the sa-ingest tasks still succeed after 12:00 on run_20261210_1200 and write rows, so the count of ingest_shipments and ingest_scans rows for that run is above zero | > 0 | 6 | passed |
| P08 | S4 | If sa-partner lost access at 12:00, no sa-partner ingest attempt succeeds after 12:00, so the count of successful sa-partner tasks since 12:00 is zero | == 0 | 0 | passed |
| P09 | S3 | If the partner feed itself is down, the service_metrics error_rate for the partner-api service is elevated (above 0.5) at 12:00 on 2026-12-10 | > 0 | 0 | failed |
| P10 | S4 | If sa-partner lost access at 12:00, the partner-api error_rate stays low (below 0.01) at 12:00 while sa-partner tasks fail, so the count of partner-api rows with error_rate above 0.01 in that hour is zero | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S3; still open: S0, S1, S2
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S3: Predicted a partner-api error rate above 0.5 at 12:00 (P09 failed, actual 0); the partner service was healthy and the failure is confined to sa-partner.
- S1: A rates-only fault cannot explain the customs ingest failing from 12:02:05 under the same account. S1 tied with S4 on every prediction and is weakened, not separated by a failed prediction.

## Missing evidence
- The logs table is empty, so the sa-partner authentication or permission error text is not visible.
- No record of key rotation, IAM policy changes or secret expiry for sa-partner around 12:00.
- Partner-side access logs to confirm whether the account was denied or the credential was revoked.
- Confirmation that the failed attempts ended well before the 240-second timeout introduced by d35b985.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
