# inc-09: Real incident

- Signal: stg_shipments and fct_revenue were skipped in run_20261210_2000.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (The shipments ingest failed on every attempt, so stg_shipments and four downstream tables were skipped for run_20261210_2000, and no shipment data reached those tables for that run.)

The 2026-12-10 20:00 run skipped stg_shipments and everything downstream because ingest_shipments could not reach 10.20.4.11:5432. A firewall patch at 19:05 removed port 5432 for 10.20.0.0/16, and the timeouts began at the next scheduled run. Other ingest tasks on the same environment succeeded, and ingest_shipments had succeeded until 16:00 that day.

## Root cause
firewall patch removed port 5432 from the allowed ports for targets 10.20.0.0/16, leaving only port 3306

Component: `allow-composer-sql`, time: 2026-12-10 19:05:00 UTC

## Causal chain
1. 2026-12-10 19:05:00 `allow-composer-sql` firewall patch removes port 5432 for 10.20.0.0/16 [E25]
2. 2026-12-10 20:00:20 `ingest_shipments` run_20261210_2000 starts and ingest_shipments fails attempt 1 [E10]
3. 2026-12-10 20:05:53 `stg_shipments` stg_shipments and downstream tables skipped because upstream did not succeed [E04]

## Evidence for each claim
- ingest_shipments succeeded in run_20261210_1600 and in every run back to 2026-12-04, so the failure started after the patch. [E18, E20: "2026-12-10 16:00:20 | success | 1 | 110"]
- All three ingest_shipments attempts on 2026-12-10 after 19:05 failed. [E12, E20: "2026-12-10 20:10:20 | failed | 3 | 0"]
- The other ingest tasks in run_20261210_2000 (scans, rates, customs) all succeeded, so the failure is specific to the shipments host. [E10, E17: "run_20261210_2000 | ingest_rates | success"]
- jobs.yaml points ingest_shipments at host 10.20.4.11 and port 5432, which is the port the patch removed. [E22: "port: 5432"]
- The only audit row touching port 5432 or subnet 10.20.0.0/16 is the 2026-12-10 19:05:00 patch on allow-composer-sql. [E25, E26: "allow-composer-sql | {"before""]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_shipments attempts started on 2026-12-10 after 19:05 all failed with the port 5432 timeout, while the attempts on 2026-12-03 at the same hour succeeded | == 3 | 3 | passed |
| P02 | S1 | On the Thursday 2026-12-03 at the 20:00 run, ingest_shipments finished with state success, which the firewall rule before the patch would allow | == 1 | 1 | passed |
| P03 | S1 | Ingest tasks on the same Composer environment that do not use port 5432 (ingest_scans_blr, ingest_rates, ingest_customs) all succeeded in the 2026-12-10 20:00 run, so the failure is specific to the port 5432 target and not a general Composer outage | == 3 | 3 | passed |
| P04 | S1 | The ingest_shipments runs with started_at after 2026-12-10 19:05 are all failed, and there are no successful ingest_shipments runs after 19:05 | == 0 | 0 | passed |
| P05 | S1 | Only the allow-composer-sql patch at 19:05 changed port 5432 access in audit_events, so no other access change explains the timeouts | == 1 | 1 | passed |
| P06 | S1 | The only audit_events row mentioning port 5432 or subnet 10.20.0.0/16 is the 2026-12-10 19:05:00 patch on allow-composer-sql, so no other access change could explain the 20:00 timeouts | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: allow-composer-sql -> ingest_shipments

## Ruled out
- S2: A transient network blip does not match a start aligned with the 19:05 firewall patch, and S2 failed or tied on every prediction, including the one that only shipments failed and the one that the 2026-12-03 run succeeded.

## Missing evidence
- Lineage links between allow-composer-sql, ingest_shipments and the host 10.20.4.11. lineage returned no links and the firewall rule name does not appear in repo/config.
- Network-level confirmation that 10.20.4.11:5432 is reachable from Composer now, and a retry after the rule is restored.
- The patch author's intent, and whether the patch was meant to drop 5432.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
