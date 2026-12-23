# inc-09: Real incident

- Signal: stg_shipments and fct_revenue were skipped in run_20261210_2000.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (The 20:00 shipments ingest failed on all 3 attempts and wrote 0 rows. Six downstream tasks, including fct_revenue and mart_revenue, were skipped, so shipment and revenue data stays at the 16:00 run until port 5432 is reopened.)
- Proposed, not applied: Restore TCP 5432 on firewall rule allow-composer-sql for 10.20.0.0/16 and rerun run_20261210_2000

At 19:05 the firewall rule allow-composer-sql was patched and port 5432 was removed for target 10.20.0.0/16. At 20:00 ingest_shipments timed out on all 3 attempts connecting to 10.20.4.11:5432, the host and port configured for shipments-db. The six downstream tasks were skipped as upstream_failed. Restoring port 5432 on allow-composer-sql and rerunning run_20261210_2000 should recover it. The link between the rule and the host is inferred from the address range, because no single record names both.

## Root cause
The firewall rule allow-composer-sql was patched so its ports went from 5432 and 3306 to 3306 only, for target 10.20.0.0/16. The shipments database host 10.20.4.11 is inside that range, so ingest_shipments could no longer open port 5432.

Component: `allow-composer-sql`, time: 2026-12-10 19:05:00 UTC

## Causal chain
1. 2026-12-10 19:05:00 `allow-composer-sql` Firewall patched: port 5432 removed, only 3306 left for 10.20.0.0/16 [E05]
2. 2026-12-10 20:00:55 `ingest_shipments` Attempt 1 timed out connecting to 10.20.4.11:5432, attempts 2 and 3 failed the same way [E07]
3. 2026-12-10 20:05:53 `stg_shipments` Skipped because the upstream task did not succeed, and fct_revenue and the other downstream tasks were skipped too [E07]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: raw_shipments, shipments-db
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 103 minutes before the alert
- ingest_shipments wrote 0 rows in run_20261210_2000 after 3 failed attempts. Six downstream tasks were skipped as upstream_failed: stg_shipments, fct_revenue, fct_shipment_events, mart_hub_sla, mart_revenue and export_tracking_portal. Tier 1 marts mart_hub_sla and mart_revenue stay at run_20261210_1600.

## Evidence for each claim
- The firewall patch on allow-composer-sql removed port 5432 and left only 3306 for 10.20.0.0/16 at 19:05. [E05: "allow-composer-sql"]
- The 16:00 ingest_shipments run succeeded, and all 3 attempts in the 20:00 run failed with 0 rows written. [E04: "run_20261210_2000 | ingest_shipments | sa-ingest | 2026-12-10 20:10:20"]
- ingest_shipments is configured to reach shipments-db at host 10.20.4.11 on port 5432, the same endpoint that timed out. A timeout points to a blocked network path, not to an identity or rights problem. [E15: "host: 10.20.4.11"]
- No ingest_shipments attempt failed before the patch, and 6 runs succeeded in the 24 hours before it. [E13: "actual value = 6"]
- The other ingest tasks in the same run succeeded, and only the dependents of ingest_shipments were skipped, so the failure is confined to the one blocked connection. [E09: "ingest_scans_blr | sa-ingest | success"]
- Commit 31a5741 at 18:45 only reworded a docstring, so it cannot cause a connection timeout. [E08: "Pull all new bookings from shipments-db"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_shipments never failed before the 19:05 firewall patch, and every failed attempt started after it. | == 0 | 0 | passed |
| P02 | S1 | Tasks in run_20261210_2000 that do not need the shipments Postgres on port 5432 all succeeded, so the failure is limited to the one blocked connection. | == 0 | 0 | passed |
| P03 | S1 | ingest_shipments succeeded in every run in the 24 hours before the patch, so earlier connections to 10.20.4.11:5432 worked. | >= 3 | 6 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit 31a5741 only changed a docstring in load_shipments.py, and the host and port in jobs.yaml are unchanged. The error is a network timeout, not a code error.

## Missing evidence
- A record that names both allow-composer-sql and 10.20.4.11, such as a firewall or VPC flow log showing dropped traffic to port 5432
- Who requested the firewall change and why
- A later run showing recovery after port 5432 is restored

## Assumptions, not proven
- 10.20.4.11 lies inside the patched target range 10.20.0.0/16, from the CIDR alone
- The Composer workers reach the database through allow-composer-sql
- The shipments database itself is up and the only change is the blocked port

## Proposed change (NOT APPLIED)
**Restore TCP 5432 on firewall rule allow-composer-sql for 10.20.0.0/16 and rerun run_20261210_2000** (infrastructure_change)

The 19:05 patch of allow-composer-sql changed its ports from [5432, 3306] to [3306] for 10.20.0.0/16. The shipments-db host 10.20.4.11 (jobs.yaml, ingest_shipments, port 5432) is inside that range. From 20:00 ingest_shipments timed out on all 3 attempts, which fits a closed port. Giving back only port 5432 removes the cause. The link between the rule and the host is inferred from the address range, so the engineer should confirm it with a connectivity test after the change.

1. Ask the owner of the firewall rule allow-composer-sql, or the author of the 19:05 compute.firewalls.patch, whether removing 5432 was intended. If it was a deliberate hardening, escalate to them before changing anything, because ingest_shipments still needs this path.
2. The owner patches allow-composer-sql so its ports are again ["5432", "3306"]. Keep the target at 10.20.0.0/16 and do not add other ports, ranges or rules.
3. From the Composer environment, test a TCP connection to 10.20.4.11:5432 and confirm it opens.
4. Rerun run_20261210_2000, starting with ingest_shipments.

Stored data: ingest_shipments wrote 0 rows in run_20261210_2000, so rebuild that run in dependency order: ingest_shipments, then stg_shipments, then fct_shipment_events and fct_revenue, then mart_hub_sla and mart_revenue, then export_tracking_portal. If later scheduled runs (after 20:00) were also skipped or failed on ingest_shipments, rebuild them in chronological order after run_20261210_2000, so Tier 1 marts mart_hub_sla and mart_revenue move on from run_20261210_1600. Check that the raw_shipments window for the 16:00 to 20:00 interval is complete after the rerun.

### Risks
- The port 5432 removal may have been intentional, for example a security hardening, and restoring it would undo that decision. Mitigation: Confirm with the owner or author of the 19:05 change before applying, and escalate if it was deliberate.
- The rule is shared (name suggests Composer to SQL), so the 5432 restore reopens 5432 for all of 10.20.0.0/16, not just 10.20.4.11. Mitigation: This only gives back what was removed. Do not widen it further. If tighter scope is wanted, the owner can decide that separately.
- The rule-to-host link is inferred from the address range only, so the restore may not fix the timeouts. Mitigation: Run the TCP test to 10.20.4.11:5432 before the rerun. If it still fails, re-open the diagnosis and check other network paths to shipments-db.
- The rerun of several downstream tasks at once may load the e2-standard-4 workers and delay other scheduled runs. Mitigation: Rerun run_20261210_2000 first and any later runs one at a time, in order.

### Validation
- Audit event for allow-composer-sql shows after.ports = ["5432", "3306"] with targets 10.20.0.0/16.
- A TCP connection from Composer to 10.20.4.11:5432 opens, with no timeout.
- ingest_shipments in run_20261210_2000 succeeds on attempt 1, and its row count is greater than 0 (it was 0).
- The six skipped tasks (stg_shipments, fct_revenue, fct_shipment_events, mart_hub_sla, mart_revenue, export_tracking_portal) end as success in run_20261210_2000.
- mart_hub_sla and mart_revenue now show run_20261210_2000 or later instead of run_20261210_1600.

### Rollback
- If the 5432 restore was not intended or causes a problem, the owner can patch allow-composer-sql back to ports ["3306"]. Do this only if the owner confirms the 19:05 change was deliberate, and first move ingest_shipments to an approved path to shipments-db.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
