# inc-16: Real incident

- Signal: ERROR log seen in ingest_customs during run_20261208_1600.
- Confidence: **HIGH**
- Domain: API, rate limit or dependency
- Severity: low (A single HTTP 502 from partner-api on attempt 1 was recovered by the retry, and all 12 rows were written with no loss. The cleared count (10 of 12) is within the historical range.)

At 16:02:59 partner-api returned HTTP 502 to ingest_customs on attempt 1 of run_20261208_1600. The retry at 16:07:05 succeeded and wrote all 12 rows with 12 distinct shipment_ids, so no data was lost. This was an isolated partner-side outage, not a pipeline fault, and no action is needed beyond noting the partner error.

## Root cause
HTTP 502 Bad Gateway from partner-api on the first attempt of ingest_customs run_20261208_1600 (GET /v2/customs), an external partner-side failure. partner-api error_rate was 0.0061 at 16:00, against 0.001 for the other services in asia-south1.

Component: `partner-api`, time: 2026-12-08 16:02:59 UTC

## Causal chain
1. 2026-12-08 16:02:59 `partner-api` partner-api returned HTTP 502 Bad Gateway to ingest_customs on attempt 1 [E03]
2. 2026-12-08 16:07:05 `ingest_customs` retry started as attempt 2 of 3 and the job state was recorded as success [E04, E12]
3. 2026-12-08 16:07:59 `ingest_customs` retry finished with rows_written=12 [E12]
4. 2026-12-08 16:09:00 `ingest_customs` alert raised on the ERROR log from the failed attempt 1 for run_20261208_1600 [E01]

## Evidence for each claim
- Only one failed attempt-1 record exists for ingest_customs in the last 40 customs runs, which is the 16:00 run on 2026-12-08. [E13, E15: "actual value = 1 -> passed"]
- The 16:00 run wrote exactly 12 distinct shipment_ids in raw_customs, so the retry did not drop or duplicate rows. [E19, E21: "actual value = 12 -> passed"]
- The 16:00 run has 10 cleared rows out of 12, within the historical range of 8 to 12 cleared per run (average 10.67). [E05, E20: "min_cleared | max_cleared | avg_cleared"]
- The partner-side semantics-change hypothesis is not supported: the cleared rate after 00:00 on 2026-12-08 is only about 4.1 points below the earlier rate, not the more than 10 points predicted. [E18: "actual value = -4.10256410256411 -> failed"]
- partner-api error_rate was 0.0061 at 2026-12-08 16:00, higher than cloud-storage, shipments-db and bigquery at 0.001 to 0.0015 in the same window. [E10: "partner-api | asia-south1 | 0.0061"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Over the last 40 customs runs, only the 2026-12-08 16:00 run has a failed attempt-1 record, so the 502 is an isolated event. | == 1 | 1 | passed |
| P02 | S2 | If the partner changed cleared semantics on 2026-12-08, the cleared rate in runs from 2026-12-08 00:00 onward is below the rate in runs before that, by more than 10 percentage points. | < -10 | -4.10256410256411 | failed |
| P03 | S1 | The 16:00 run wrote exactly 12 distinct shipment_ids, so the retry did not drop or duplicate any rows. | == 12 | 12 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: external_event
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Predicted a cleared-rate drop of more than 10 points after 2026-12-08 00:00 if the partner changed semantics. The observed drop was about 4.1 points, so the prediction failed and the cleared shortfall is normal variation.

## Missing evidence
- The partner's own status or incident record for 2026-12-08 16:00 UTC, to confirm the 502 was a partner outage.
- Logs for other partner-api tasks (for example ingest_shipments or ingest_rates) around 16:00, to see whether the 502 affected more than customs.
- Whether the team treats a recovered single 502 as normal, which would make this a false alarm (S0).

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
