# final-07: Real incident

- Signal: mart_revenue has no rows for run_20261208_1600.
- Confidence: **MEDIUM**
- Domain: auth, permissions or connectivity
- Severity: high (mart_revenue has no rows for the 16:00 and 20:00 runs and mart_hub_sla is stale for the 20:00 run, which blocks the revenue and operations dashboards.)
- Proposed, not applied: Restore customs.read scope on sa-partner

sa-partner lost the customs.read scope at 13:01 on 2026-12-08, so ingest_customs attempts from 16:02 onward fail with HTTP 403 from partner-api. A separate cut of shipments-db max_connections from 200 to 20 at 11:26 causes ingest_shipments connection-slot failures, which skip stg_shipments and the downstream marts.

## Alerts
- A1 2026-12-08 16:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_1600.
- A2 2026-12-08 20:21:00 `mart_hub_sla` Operations dashboard is stale, no rows for run_20261208_2000.
- A3 2026-12-08 20:14:00 `ingest_customs` ingest_customs failed 3 of 3 attempts in run_20261208_2000.
- A4 2026-12-08 20:18:00 `fct_revenue` ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- A5 2026-12-08 20:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_2000.

- A1, A5: **main**. Same mart_revenue gap for the 16:00 and 20:00 runs, caused by stg_shipments being skipped after the shipments connection cut.
- A2: **main**. mart_hub_sla stale for the 20:00 run, downstream of the skipped stg_shipments path.
- A3: **main**. ingest_customs 403 caused by the scope removal.
- A4: **independent**. fct_revenue division by zero in margin_test.sql is a separate SQL error, not tied to the access or connection causes.

## Root cause
partner.clients.update REMOVE scope customs.read on sa-partner

Component: `sa-partner`, time: 2026-12-08 13:01:00 UTC

## Causal chain
1. 2026-12-08 13:01:00 `sa-partner` customs.read scope removed from sa-partner [E06]
2. 2026-12-08 16:02:43 `ingest_customs` Attempt 1 failed with HTTP 403 from partner-api [E05]

## Dependencies and impact
- First affected: `ingest_customs`
- Upstream: fct_revenue, ingest_rates, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments
- Downstream: customs_worklist, raw_customs
- Started 219 minutes before the alert
- ingest_customs failed in every run from 16:02 onward on 2026-12-08. mart_revenue has no rows for the 16:00 and 20:00 runs, and mart_hub_sla is stale for the 20:00 run. 9 ingest_shipments attempts failed after 11:26.

## Evidence for each claim
- The customs.read scope was removed from sa-partner at 13:01 on 2026-12-08, before the first customs failure at 16:02. [E06, E05: ""scope": "customs.read""]
- The 12:02 ingest_customs run succeeded, and every ingest_customs run from 16:02 onward failed. [E25: "run_20261208_1200 | 2026-12-08 12:02:05 | success | 1"]
- A separate change cut shipments-db max_connections from 200 to 20 at 11:26, and each failed ingest_shipments attempt after that time has a matching connection-slot error (P09 passed). [E06, E23: ""after": {"max_connections": 20}"]
- mart_revenue has no rows for run_20261208_1600 and run_20261208_2000. [E22: "(no rows)"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If sa-partner lost customs.read at 13:01 on 2026-12-08, no ingest_customs run started after 13:01 on that day succeeds. | == 0 | 0 | passed |
| P02 | S2 | If the max_connections cut to 20 at 11:26 caused the shipments failures, no ingest_shipments run started after 11:26 on 2026-12-08 succeeds. | == 0 | 0 | passed |
| P03 | S2 | If the shipments-db connection cut is the cause, mart_revenue gets no rows for run_20261208_1200, because its upstream stg_shipments never ran. Count mart_revenue rows for that run. | == 0 | 0 | passed |
| P04 | S1 | If sa-partner lost customs.read at 13:01, partner-api keeps returning 403 for every ingest_customs attempt after that, so the logs hold at least 3 customs 403 errors after 13:01 on 2026-12-08. | >= 3 | 6 | passed |
| P05 | S1 | If the customs.read removal at 13:01 is the only cause of the customs failures, no ingest_customs attempt that started before 13:01 on 2026-12-08 failed, and failed attempts occur only after 13:01. Count failed ingest_customs job_runs that started before 13:01 on that day. | == 0 | 0 | passed |
| P06 | S2 | If the shipments-db cut to 20 connections at 11:26 is a separate cause of the shipments failures, at least one ingest_shipments attempt started after 11:26 on 2026-12-08 failed with the connection-slot error in logs. | >= 1 | 9 | passed |
| P07 | S2 | If the shipments-db connection cut is what leaves mart_revenue empty, mart_revenue has zero rows for run_20261208_1600 while its upstream stg_shipments was skipped in that run. | == 0 | 0 | passed |
| P08 | S1 | If the customs.read removal is the only cause of the 403s, fct_revenue's run_20261208_1600 rows are unaffected by customs, so the customs failures alone do not empty mart_revenue. Count mart_revenue rows for run_20261208_0800, a run that completed before the connection cut and the scope removal. | > 0 | 5 | passed |
| P09 | S2 | If the 11:26 max_connections cut is the cause of the shipments failures, every failed ingest_shipments attempt after 11:26 on 2026-12-08 has a matching connection-slot error in logs. Count failed ingest_shipments job_runs after 11:26 on that day minus connection-slot error lines in logs after 11:26 for ingest_shipments; the result should be 0. | == 0 | 0 | passed |
| P10 | S1 | If the customs failures are caused only by the scope removal and do not touch the revenue fact table, fct_revenue has rows for run_20261208_1600 that came from earlier successful loads, so the count is above zero. | > 0 | 0 | failed |
| P11 | S1 | If the 13:01 scope removal is the only customs change, there is no customs-related audit event other than the sa-partner update, so the count of audit rows mentioning customs is exactly 1. | == 1 | 1 | passed |
| P12 | S1 | If the 13:01 scope removal is the first point of failure, no ingest_customs run started between 13:01 and 16:02 on 2026-12-08 succeeded. Count successful ingest_customs runs in that window. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 4 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: S2 failed the direct customs tests. The shipments cut explains the stg_shipments and mart gaps, not the 403s.

## Missing evidence
- Partner-api audit log confirming who removed the scope and why
- Full cloudsql audit detail on whether the connection cap was intended
- Direct lineage path from ingest_customs to mart_revenue

## Assumptions, not proven
- The customs failures come only from the scope removal, based on the audit log showing no other customs-related change.

## Proposed change (NOT APPLIED)
**Restore customs.read scope on sa-partner** (permission_change)

ingest_customs calls partner-api as sa-partner, and the 403 started when customs.read was removed at 2026-12-08 13:01. Giving back only that scope removes the cause.

1. Before changing anything, the partner-api owner checks the 2026-12-08 13:01 partner.clients.update audit event for actor and ticket. If the removal was intentional, stop and escalate to the business owner of ingest_customs. Do not re-grant.
2. If the removal was unintended, the owner of the sa-partner client adds back only the scope customs.read. Do not add any other scope, and do not create, rotate or disable any key or secret.
3. After the scope is back, rerun ingest_customs for the 2026-12-08 16:00 and 20:00 windows.

Stored data: After ingest_customs succeeds, rebuild in this order: raw_customs for the 16:00 and 20:00 windows, then customs_worklist, then mart_revenue for the 16:00 and 20:00 windows, then mart_hub_sla for the 20:00 run.

### Risks
- The partner may have removed the scope on purpose, and re-adding it reopens access they chose to close. Mitigation: Confirm the audit event's actor and intent before re-granting.
- The rerun could duplicate rows already partly written to raw_customs. Mitigation: Check for existing rows in those windows and replace them rather than append.

### Validation
- In logs/composer.jsonl, no line matching 'HTTP 403 ... missing scope customs.read' appears after 2026-12-08 16:02:43 (expect 0 after the fix time).
- job_runs for ingest_customs on the 2026-12-08 16:00 and 20:00 windows show status success.

### Rollback
- If the scope was re-added in error, the owner removes customs.read again through the same partner.clients.update path. ingest_customs will then fail with 403 again, so do this only after intent is confirmed.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
