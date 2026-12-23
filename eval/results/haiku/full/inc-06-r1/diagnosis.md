# inc-06: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261211_1600.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (ingest_rates wrote 0 rows in run_20261211_1200 and run_20261211_1600, with 6 failed attempts. Downstream rates tables were not checked.)

Commit cb1c010 (Fatima Sheikh, 2026-12-11 10:50:00) changed ingest_rates page_size from 500 to 50, so the 4200-row feed now needs 84 requests instead of 9. partner-api returns HTTP 429 at page 61 of 84, so the 12:00 and 16:00 runs on 2026-12-11 wrote 0 rows. Restoring the page size, after checking the memory concern, should unblock the next run.

## Root cause
config/jobs.yaml commit cb1c010 changed ingest_rates page_size from 500 to 50, raising requests to partner-api to 84 pages per run, which hits the partner rate limit

Component: `ingest_rates`, time: 2026-12-11 10:50:00 UTC

## Causal chain
1. 2026-12-11 10:50:00 `ingest_rates` Commit cb1c010 lowers ingest_rates page_size from 500 to 50 [E16]
2. 2026-12-11 12:01:53 `ingest_rates` Run run_20261211_1200 fetches 4200 rows at size=50 in 84 pages [E05]
3. 2026-12-11 12:02:40 `partner-api` partner-api returns HTTP 429 on page 61 of 84 for ingest_rates, limit 60/min [E17]
4. 2026-12-11 16:02:34 `ingest_rates` Run run_20261211_1600 attempt 1 fails with the same 429 at page 61 of 84 [E05]
5. 2026-12-11 16:48:00 `composer` Signal SIG-3761 raised: ingest_rates failed 3 of 3 attempts [E01]

## Evidence for each claim
- Between 2026-11-25 and 2026-12-03, ingest_rates fetched 4200 rows at size=500 in 9 pages on each run. [E08: "size=500 pages=9"]
- After the commit, the 16:00 run fetched 4200 rows at size=50 in 84 pages. [E05: "size=50 pages=84"]
- All three attempts of run_20261211_1600 failed with HTTP 429 on page 61 of 84. [E05: "on page 61 of 84"]
- The partner-api rate limit is X-RateLimit-Limit 60/min. [E05: "X-RateLimit-Limit: 60/min"]
- ingest_customs, which uses page_size 500 on the same partner-api, had zero failed runs after the commit. [E11, E12: "actual value = 0 -> passed"]
- Run run_20261211_1200 also failed three attempts with 0 rows written, each with HTTP 429 on page 61 of 84. [E06, E17: "run_20261211_1200 | failed | 1 | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Only ingest_rates runs at or after 2026-12-11 10:50 log size=50 and fail; ingest_customs runs in the same window succeed, showing the failure is specific to the page size change. | == 0 | 0 | passed |
| P02 | S1 | Only ingest_rates runs started after cb1c010 (2026-12-11 10:50:00) fetched 84 pages; the earlier 2026-12-11 runs fetched 9 pages. | == 0 | 0 | passed |
| P03 | S1 | Every ingest_rates run started at or after 2026-12-11 10:50:00 logged a failure with HTTP 429; the count of failed ingest_rates runs since then equals the count of all runs since then. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A partner-side quota change would have made ingest_customs fail after the commit too. P01 found zero ingest_customs failures, and the 429s appear only at size=50.

## Missing evidence
- Whether downstream raw_rates, stg tables or marts for 2026-12-11 are stale or short, since those were not queried.
- Partner-api documentation confirming its quota did not change on its side.
- Lineage for partner-api returned no upstream or downstream links, so the partner-api to composer path is inferred from logs.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
