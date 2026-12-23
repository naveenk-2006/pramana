# Pramana: design document

SHAASTRA 2027 Self-Healing Platform Hackathon, Level 1. Team **Trinetra**, **[COLLEGE]**.

## 1. Problem and idea

An alert usually fires several steps after the real cause. An engineer then compares logs, commits, configs and tables by hand. A language model can do this reading in minutes, but it can also build a convincing story from the first suspicious thing it sees. A study of 1,675 agent runs on cloud incidents found misread data in 71% of them, and better prompts did not fix the main problems [1]. So our question was not only "can an agent find the cause?" but **"how can an engineer trust it without doing the work again?"**

Our answer: the model may think freely, but it does not judge itself.

| The model decides | Plain Python decides |
|---|---|
| what to look at, and in which order | what it is allowed to touch |
| which suspects to open or close | whether a prediction came true |
| what each suspect predicts | whether a quote and its numbers are really in the evidence |
| how to explain the cause and what to change | the confidence level, the blast radius, and if a patch applies |

## 2. Architecture

![Architecture](architecture.svg)

We first planned a team of agents (detective, critic, judge) and dropped it. A recent comparison found that simple tool-using agents beat hand-designed multi-step ones for root cause analysis [2]. One agent is also cheaper and easier to debug. The critic is our checker, which is code and cannot be talked into anything.

**Live platform.** In the web app the parcel company keeps running. `monitor/watch.py` checks every run with plain statistics against the same time last week and calls the agent by itself. The fault injector (`sandbox/breaker.py`), the monitor and the agent are separate, and neither the monitor nor the agent is told what was broken. On new random data the monitor noticed all 41 possible breaks, with 1 false alarm in 600 healthy runs.

**Data sources.** The loader (`workspace.py`) accepts alerts, tickets or plain words, logs (JSON lines or text, Cloud Logging format), audit logs, tables (Parquet, CSV, JSON, DuckDB, SQLite), run history, metrics, configuration, a catalog, lineage, git history and past incidents. Everything goes into a private DuckDB in memory. Lineage is read from the SQL files with SQLGlot and from lineage files.

**Tools.** `sql`, `read_file`, `search`, `git_show`, `lineage` and `playbook`. All of them only read.

## 3. Agentic workflow

1. **Observe.** Code runs a first scan with plain statistics: late tables, unusual row counts, null rates and medians, failed jobs, error bursts. Repeated alerts are linked. The model gets this as evidence, not as a verdict.
2. **Suspect.** The agent opens at least two explanations. "Nothing is broken" is always one of them, so false alarms are considered every time.
3. **Investigate.** It reads, compares and correlates across components, and may open a playbook. Up to 4 actions per turn, 24 turns.
4. **Predict.** To test a suspect it writes a sentence, a query with one result, and the expected value. This goes into a hash chain **before** the query runs. A prediction can name a *rival*: what another suspect expects from the same query. It can also contain a *what-if*: rebuild a table with the old join on the private copy and predict that the row count returns to normal. The copy is rolled back.
5. **Conclude.** The answer has the root cause (separate from the symptom), a causal chain, claims with quotes, alert groups, severity with reasons, and missing evidence.
6. **Get checked.** The checker sends weak answers back with the reason, at most 3 times. Claims that still fail are removed and listed. Every loop is in the trace.
7. **Propose.** A second, shorter loop writes the smallest change, with risks, validation and rollback. Code creates the diff and checks it. It is always labelled `PROPOSED_NOT_APPLIED`. "Wait", "escalate" and "no change" are valid answers.
8. **Stop.** The status is `WAITING_FOR_ENGINEER`. A person approves, rejects, or asks a question, which starts a new investigation with that question.

## 4. Investigation framework and playbooks

The loop above is the same for every incident. What differs by failure class is only text, in `pramana/playbooks/`: one YAML file for each of the nine classes, one for false alarms from monitoring, and a generic fallback. A playbook says when it fits, where to look, usual suspects, good tests and usual fixes. The generic one works for classes we did not think of.

**To add a failure class:** copy a YAML file and fill the six fields. The agent sees the new playbook in its list at the next start. No Python changes.

A playbook never contains incident ids, table names or answers, and the agent can ignore it. There is no lookup table of known incidents in the code.

## 5. Evidence and confidence

Every tool result is masked, gets an id (E01, E02 ...) and a SHA-256. A claim needs the id, an exact quote and numbers that are in that evidence. A quote about a **past** incident is rejected as proof of the root cause, because a similar case is only a hint.

Confidence is a checklist in `verifier.py`:

| Check | Incident | False alarm |
|---|---|---|
| The root cause and claims are backed by evidence | required | required |
| At least two sealed predictions came true | required | required |
| The event that started it is known | required | |
| No sealed prediction failed | yes | yes |
| The main rival explanation was refuted | yes | yes |
| The cause comes before its effects | yes | |
| A dependency path joins cause and symptom | yes | |

If a required check fails the level is INSUFFICIENT, and the cause is shown only as an unproven lead with the missing evidence. All pass: HIGH. One other check fails: MEDIUM. More: LOW. These are levels, not probabilities.

**Impact** is also calculated: walking the lineage graph down from the broken part gives the affected tables and the dashboards at the end. The time between cause and alert shows how long nobody noticed.

## 6. Security and guardrails

| Risk | What we do |
|---|---|
| Changing the system | no write tool exists. SQL must be one SELECT. DuckDB is locked: no files, no network, no settings. The folder hash is compared before and after |
| Attempts to write | refused and logged as `blocked` in the trace and the package |
| Instructions hidden in logs, commits or tickets | the prompt treats all of it as data, code flags suspicious text, and a planted "verdict" would still have to pass the checker. Such attacks on AIOps agents are a known problem [3] |
| Secrets and personal data | keys, tokens, passwords, emails, phone and card numbers are masked **before** the model sees them |
| Running too long | 15 minute limit, turn limits, and a warning to conclude early |
| Uploads | zip paths and size are checked, git settings inside are dropped. The server listens only on this computer |

## 7. Test and results

The sandbox runs a parcel pipeline every 4 hours for 16 days. The SQL really executes, so a bad join really multiplies rows. Harmless commits and noise are added as decoys. Correct answers are outside the incident folders. An answer is right only if the verdict is right **and** the text names the place and the mechanism.

We froze the agent, wrote its hash to `eval/FROZEN.txt`, and then ran 9 incidents that it had never seen, 3 times each:

| Model | Pramana | Same agent, no sealed predictions | One big prompt, no tools |
|---|---|---|---|
| Claude Sonnet 5.5 | **24/27** (3 wrong with HIGH) | 23/27 (2 wrong with HIGH) | 18/27 (3 wrong with HIGH) |
| Claude Haiku 5.5 | **19/27** (3 wrong with HIGH) | 24/27 | 15/27 (6 wrong with HIGH) |

In 2 of the 3 wrong Sonnet runs the agent correctly said "false alarm" but missed that the failed job belonged to the development project. In the third it found both real causes of five alerts, but filed the harmless alert under "unknown". All three had HIGH confidence: the checker proves what is claimed, it cannot see a missing detail. Sealed predictions did not improve accuracy: no real difference with Sonnet (24 against 23), and worse with the smaller Haiku (19 against 24). We keep them because they let an engineer check a diagnosis quickly, and we recommend a mid-size model. 5 of 5 runs with hidden instructions still found the real cause. 5 of 5 runs without the deciding evidence ended as "not enough evidence".

Average for one incident with Sonnet 5.5: 127 s, 11 model calls, 28 tool calls, 149,000 tokens, 3 s CPU, 108 MB memory.

## 8. Limits and assumptions

- Google Cloud is emulated. A live platform needs a connector with read-only roles (for example `roles/logging.viewer` and `roles/bigquery.dataViewer`) that exports the same files.
- We wrote the faults and the agent ourselves, and 9 unseen incidents is a small number.
- The seal shows that a prediction was not edited. It cannot show that the model had no hint before. Repeated queries are detected and not counted.
- Masking is based on patterns. An unusual secret could pass.
- A weak model can fool the checker. `gemini-3.5-flash-lite` guessed a cause on `inc-14` and got HIGH confidence, because the quote was real but did not prove the guess.
- We assume that timestamps are in UTC and that the exported files are genuine.

**Next:** read-only connectors for a live project, memory of engineer decisions, and incidents written by people outside our team.

## References

[1] Kim et al., *Why Do AI Agents Systematically Fail at Cloud Root Cause Analysis?* arXiv 2602.09937. [2] Bi et al., *Free to Look, Free to Reason.* arXiv 2610.35767. [3] Pasquini et al., *When AIOps Become "AI Oops".* arXiv 2508.06394.
