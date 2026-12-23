# inc-12: False alarm

- Signal: scan_events is 64 in run_20261213_1600, same slot yesterday was 188. Drop is above the 40% limit.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (Scan data is complete and every job succeeded. The alert only compares Sunday volume with the much higher Saturday volume.)
- Proposed, not applied: Ask the data-monitor owner to compare scan_events with the same weekday and hour one week earlier

This is normal Sunday behaviour, not a data loss. Sunday 16:00 scan volume is always about a third of weekday volume, and the previous two Sundays were 66 and 66. The alert compares against Saturday, so it fires every Sunday, and raw_scans, stg_scans and mart_hub_sla all agree at 64.

## Causal chain
1. 2026-12-13 16:48:00 `mart_hub_sla` The monitor compared the Sunday 16:00 slot with Saturday's slot (188), which is a much busier day. [E01]
2. 2026-12-13 16:48:00 `mart_hub_sla` The Sunday 16:00 count of 64 is consistent with earlier Sundays, and raw, staging and mart counts match. [E07]

## Evidence for each claim
- The Sunday 16:00 total is almost the same as the average of the two previous Sundays (ratio 0.9696969696969697). [E08: "actual value = 0.9696969696969697"]
- On the earlier Sunday 2026-12-06, before the timeout commit, the 16:00 total was already only about 0.34196891191709844 of Saturday's, so the same rule would have fired. [E12: "actual value = 0.34196891191709844"]
- No rows are lost between layers on the alerting Sunday: raw_scans, stg_scans and mart_hub_sla all hold 64. [E07: "20261213 | Sun | 64 | 64 | 64"]
- Every task in the Sunday runs, including the scan ingest jobs, succeeded on the first attempt (max_attempt 1). [E13: "ingest_scans_bom | success | 5 | 93 | 1"]
- The scan timeout commit changed timeout_seconds from 600 to 540 for ingest_scans. The raw table is already complete and no job failed, so it did not remove scans. [E09: "timeout_seconds: 540"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The 16:00 scan_events total for 2026-12-13 is within 15% of the average of the two previous Sundays (2026-12-06 and 2026-11-29). | between [0.85, 1.15] | 0.9696969696969697 | passed |
| P02 | S1 | On Sunday 2026-12-06, before the timeout commit, the 16:00 scan_events total was already more than 40% below the previous day (Saturday 2026-12-05), so the same alert rule would have fired. | < 0.6 | 0.34196891191709844 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: Prediction P01 expected the Sunday total to be under 0.6 of the earlier Sundays, but it was 0.97. The previous Sunday was already low before commit 192949f, all jobs succeeded on attempt 1, and raw_scans equals stg_scans and mart_hub_sla.

## Missing evidence
- History of the alert rule definition and threshold; the rule was not found in the repo files searched.
- A check of why BOM billed_shipments in mart_revenue dropped from 9 to 3 between the two Sundays; this is a small sample and was not tested.

## Assumptions, not proven
- Low Sunday volume is a real business pattern, supported by three Sundays in the data (2026-11-29, 2026-12-06, 2026-12-13).
- The first-scan note on BOM median revenue is also driven by the small Sunday sample; this was not tested separately.

## Proposed change (NOT APPLIED)
**Ask the data-monitor owner to compare scan_events with the same weekday and hour one week earlier** (escalate)

SIG-9986 is a false alarm. The rule compares Sunday 16:00 (64) with Saturday 16:00 (188), a drop of about 66%. Sunday volume is normally about a third of weekday volume: the previous Sundays were 66 (12-06) and 66 (11-29). Raw, staging and mart all show 64, and nothing is missing or late. Against the same slot one week earlier the drop is 64 vs 66, about 3%, well under the 40% limit. The rule is not defined in the parcel-platform repo: freshness.yaml only holds max_age_minutes and timezone, and jobs.yaml, catalog.yaml and README.md have no volume rule. I cannot give an exact edit without inventing a file, so the change must be made by whoever owns the data-monitor configuration. This is the same fault as PI-125.

1. The data-platform team (owner of parcel-platform) asks the owner of the data-monitor configuration to open the volume-drop rule that raised SIG-9986 for mart_hub_sla.scan_events.
2. Change the baseline from 'same run slot yesterday' to 'same weekday and same run slot 7 days earlier', for example run_20261206_1600 for run_20261213_1600. Keep the 40% limit and the sum across hubs.
3. Check whether the same rule is shared with mart_revenue (PI-125 was a similar case). Change only the mart_hub_sla scan_events rule unless the owner decides otherwise.
4. Do not change repo/monitoring/freshness.yaml (max_age_minutes: 300), the pipeline or any stored data. Close SIG-9986 as a false positive.

Stored data: none. raw_scans, stg_scans and mart_hub_sla all agree at 64 for run_20261213_1600, so no window needs a rebuild.

### Risks
- A week-over-week baseline can miss a real drop, or fire falsely, when the earlier week was itself unusual, such as a holiday or an outage like PI-104. Mitigation: Keep the freshness check on mart_hub_sla. Consider comparing against the median of the last 3 to 4 same-weekday slots.
- The rule may be shared with other tables such as mart_revenue, and the change could alter their alerts. Mitigation: Apply the change only to the mart_hub_sla scan_events rule and check whether the rule is shared before saving.

### Validation
- Replay the new rule on run_20261213_1600: the drop vs run_20261206_1600 is about 3% (64 vs 66), below 40%, so no alert.
- Replay it on Saturday run_20261212_1600: 188 vs 193 on 12-05 is about 2.6%, so no alert.
- SELECT SUM(scan_events) FROM mart_hub_sla WHERE run_id = 'run_20261213_1600' returns 64, unchanged.

### Rollback
- Restore the previous 'same slot yesterday' baseline in the data-monitor if the new rule hides a real drop in the first weeks. Expect false alerts every Sunday and Monday again if you do.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
