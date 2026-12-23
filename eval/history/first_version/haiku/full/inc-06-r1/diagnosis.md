# inc-06: Real incident

- Signal: ingest_rates failed 3 of 3 attempts in run_20261211_1600.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (Ingest of partner rates has failed every attempt in the 12:00 and 16:00 UTC runs on 2026-12-11, so the afternoon rate data is stale. No data is corrupted and earlier successful runs are intact.)

The ingest_rates job has failed all attempts in the 12:00 and 16:00 UTC runs on 2026-12-11. Commit cb1c010 at 10:50 changed page_size from 500 to 50, so each run requests the partner API in many more pages and hits the rate limit on page 61. Reverting page_size to 500 in config/jobs.yaml is the fix for an engineer to consider.

## Root cause
Commit cb1c010 (Fatima Sheikh, 'rates: smaller pages to save memory') changed page_size for ingest_rates in config/jobs.yaml from 500 to 50, so each run requests the partner API in many more pages against the partner rate limit.

Component: `ingest_rates`, time: 2026-12-11 10:50:00 UTC

## Causal chain
1. 2026-12-11 10:50:00 `ingest_rates` Commit cb1c010 changes page_size from 500 to 50 in config/jobs.yaml [E20]
2. 2026-12-11 12:01:53 `ingest_rates` Run starts with GET /v2/rates at size=50 and pages=84 [E23]
3. 2026-12-11 12:02:40 `partner-api` Attempt 1 fails with HTTP 429 on page 61 of 84 [E17]

## Evidence for each claim
- Commit cb1c010 changed ingest_rates page_size from 500 to 50. [E20: "page_size: 50"]
- Six failed attempts after 12:00 on 2026-12-11 all stopped on page 61 of 84. [E19, E30: "page 61 of 84"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Runs with page_size 50 (84 pages) after 2026-12-11 10:50 all fail with 429, while runs with page_size 500 before that time succeed; the number of 429 log lines on 12-11 after 12:00 should be at least 9. | >= 9 | 6 | failed |
| P02 | S1 | Runs of ingest_rates before the 10:50 commit (size 500, 9 pages) log zero HTTP 429 lines, while the first run after it (12:01) logs 429s, so the count of 429 lines from before 10:50 should be 0. | == 0 | 0 | passed |
| P03 | S1 | Every failed ingest_rates attempt after 10:50 stops on page 61 of 84, and the 429 count per failed attempt is exactly one, so the number of distinct failed attempts on 12-11 after 12:00 should be 6. | == 6 | 6 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 2 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S3
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: A partner-side limit change would not explain the successful runs before 10:50, and its predictions P01 and P03 failed or tied.

## Missing evidence
- Partner documentation confirming the rate limit value and whether it applies per API key or per IP.
- Memory usage data showing whether page_size 500 was the memory problem the commit was meant to fix.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
