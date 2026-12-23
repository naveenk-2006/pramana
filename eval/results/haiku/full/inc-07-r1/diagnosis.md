# inc-07: Real incident

- Signal: mart_hub_sla was not updated in run_20261216_0800 and run_20261216_1200.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (mart_hub_sla has not been refreshed for the 08:00 and 12:00 runs, and fct_shipment_events fails on every attempt, so the hub SLA numbers are stale for the Wednesday reporting window.)

Commit 8f2cafd ("tune job limits", 2026-12-16 06:25:00) cut the fct_shipment_events timeout from 900s to 90s, and the parcel-platform deploy went out at 06:27. Normal runs take 140 to 190 seconds, so every fct_shipment_events attempt since 08:06 has been terminated at the 90s deadline, and mart_hub_sla was skipped in the 08:00 and 12:00 runs. The data is stale until fct_shipment_events gets its timeout back above normal runtime.

## Root cause
Commit 8f2cafd (Fatima Sheikh, "tune job limits") changed config/jobs.yaml so fct_shipment_events timeout_seconds went from 900 to 90, and the parcel-platform deploy went out at 06:27.

Component: `fct_shipment_events`, time: 2026-12-16 06:25:00 UTC

## Causal chain
1. 2026-12-16 06:25:00 `fct_shipment_events` Commit 8f2cafd lowers the fct_shipment_events timeout from 900s to 90s in config/jobs.yaml. [E11, E13]
2. 2026-12-16 06:27:00 `parcel-platform` Cloud Build deploys parcel-platform with the 'tune job limits' change. [E05]
3. 2026-12-16 08:06:19 `fct_shipment_events` The 08:00 run starts fct_shipment_events attempt 1 under the new 90s limit. [E07]
4. 2026-12-16 08:07:49 `fct_shipment_events` Attempt 1 is terminated at the deadline after 90s, and attempts 2 and 3 fail the same way. [E05]
5. 2026-12-16 08:10:10 `mart_hub_sla` mart_hub_sla is skipped because its upstream fct_shipment_events did not succeed. [E05, E10]
6. 2026-12-16 12:48:00 `mart_hub_sla` The monitor raises SIG-6093: mart_hub_sla was not updated in the 08:00 and 12:00 runs. [E01]

## Evidence for each claim
- Commit 8f2cafd cut the fct_shipment_events timeout from 900 seconds to 90 seconds. [E13: "timeout_seconds: 90"]
- All six fct_shipment_events attempts in the 08:00 and 12:00 runs failed with the 90s deadline, the last one at 12:16:30. [E07: "run_20261216_1200 | failed | 3 | 2026-12-16 12:16:30"]
- Before the change, 92 successful fct_shipment_events runs since 2026-12-01 took longer than 90 seconds. [E15: "actual value = 92"]
- The fastest successful fct_shipment_events run since 2026-12-01 took 140 seconds, so the 90s limit is below normal runtime. [E16: "actual value = 140"]
- Input volume did not spike: the 08:00 run staged 187 scans, against 194 at 12:00 and 207 at 2026-12-15 16:00. [E08: "run_20261216_0800 | 187"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the 'tune job limits' change lowered the fct_shipment_events limit to 90s from a higher value, then successful runs from 2026-12-01 up to 2026-12-16 06:00 still ran longer than 90 seconds, because they were allowed the old, higher limit. | > 0 | 92 | passed |
| P02 | S1 | If the 8f2cafd change cut the fct_shipment_events limit from 900s to 90s, then the fastest successful run from 2026-12-01 up to 06:00 on 2026-12-16 still took at least 120 seconds, since no earlier limit forced it to finish sooner. | between [120, 300] | 140 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 6 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: The signal is real: fct_shipment_events failed all six attempts and mart_hub_sla was skipped in both runs.
- S2: Input volume was normal (187 staged scans at 08:00, 194 at 12:00), and the rival prediction against the 90s limit failed where S1 passed.

## Missing evidence
- The full 12:00 run log after 12:08, to confirm nothing else failed there.
- Whether any run after 12:18 succeeded, which would show whether the job recovered on its own.
- Evidence that the deploy changed no other timeout, to confirm the change is limited to fct_shipment_events.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
