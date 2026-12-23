# Design document

## 1. Problem

A shipment dashboard shows 162 scans, but 202 clean scans went in. Every job is green. An engineer now has to check logs, commits, configs and tables by hand to find out why.

A language model can do this search quickly. The risk is that it writes a convincing story from the first suspicious thing it sees. One study of 1,675 agent runs found misread data in 71% of them, and better prompts did not fix the main problems [1]. On a data pipeline benchmark, models found the right cause in 48% of cases on average [3]. So our design question was: **how can an engineer trust the answer without repeating the whole investigation?**

## 2. Idea

The model may think freely, but it does not judge itself.

| The model decides | Plain Python decides |
|---|---|
| what to look at | what it is allowed to touch (read only) |
| which suspects to open | whether a prediction came true |
| what each suspect predicts | whether a quote and its numbers are in the evidence |
| how to explain the result | the confidence level |

We first planned a team of agents (detective, critic, judge). We dropped it. A recent comparison found that simple tool-using agents beat hand-designed multi-step ones for root cause analysis [2], and one agent is also easier to debug.

## 3. Parts

**Workspace (`workspace.py`).** Copies the incident folder into an in-memory DuckDB. Logs of any common shape go into one `logs` table, commits into `git_commits`, data files into their own tables. Lineage is read from the SQL files with SQLGlot. After loading, DuckDB is locked: no file access, no network, no settings changes. A hash of the folder is taken before and after each run.

**Tools (`tools.py`).** `sql`, `read_file`, `search`, `git_show`, `lineage`. There is no write tool. Only a single SELECT is accepted.

**Evidence (`evidence.py`).** Every tool result is masked, given an id (E01, E02...) and hashed. The model sees only masked text.

**Predictions (`predictions.py`).** A prediction has a suspect, a sentence, a query that returns one value, and the expected value. It is added to a hash chain before the query runs. Optional parts:
- `rival`: what another suspect expects from the same query. Then one result can support one and hurt the other.
- `setup`: a what-if. For example, rebuild a table with the old join and predict that the row count returns to normal. It runs inside a transaction on our copy and is rolled back.

A query the agent has already run is marked and does not count. A query with an error does not count either.

**Checker (`verifier.py`).** Rejects claims with missing evidence, quotes that are not in the evidence, or numbers that are not there. The agent gets three chances to fix them. After that the claims are removed and listed in the report.

**Agent (`agent.py`).** A loop of at most 24 turns with up to 4 actions each.

**Web app (`web/`).** A FastAPI backend runs the same agent in a background thread and passes on each step, so the page can show the investigation live. It listens only on this computer. Uploaded zips are checked for unsafe paths and size, and git settings inside them are dropped because they can start programs. The engineer accepts the diagnosis or sends it back with a note.

## 4. Confidence

| Check | Incident | False alarm |
|---|---|---|
| Claims (and the root cause) are backed by evidence | required | required |
| At least two sealed predictions came true | required | required |
| The event that started it is known | required | - |
| No sealed prediction failed | yes | yes |
| A rival explanation was refuted | yes | yes |
| The cause comes before its effects | yes | - |
| A dependency path joins cause and symptom | yes | - |

A required check fails: INSUFFICIENT, and the cause is shown only as an unproven lead. All pass: HIGH. One other check fails: MEDIUM. More: LOW.

These are levels, not probabilities. On the mid-size model all 23 HIGH answers were right. On the small one 20 of 22 were right.

## 5. Safety

| Rule | How |
|---|---|
| Read-only | no write tools, SELECT only, locked in-memory copy, folder hash before and after |
| Data is never an instruction | stated in the prompt, and an injected "verdict" still has to pass predictions and the checker. Attacks through logs are a known problem [4] |
| Masking | keys, tokens, passwords, emails, phone and card numbers are removed before the model sees them |
| Weak evidence | verdict `undetermined` with a list of what is missing |
| Human gate | the run ends with `WAITING_FOR_ENGINEER` |

## 6. Evaluation

The sandbox runs a parcel pipeline every 4 hours for 16 days. SQL steps really execute, so a bad join really multiplies rows. Failures from outside (401, 429, 503, firewall) are raised by the emulated services. Every incident also has harmless commits close to the fault, to act as decoys. Correct answers are stored outside the incident folders. An answer is right only if the verdict is right and the text names the place and the mechanism.

**What went wrong first.** We tuned on 5 incidents and then ran 11 new ones. Together, 5 of 16 were wrong. In four, the investigation was fine but the label was not. For example, it wrote "the data is fresh, the monitor uses the wrong timezone" and still called it an incident. In the fifth, the model thought Saturday was the previous Sunday. We changed three general things:
- one plain question, "is any data wrong, missing or late right now?", now decides between incident and false alarm
- the overview states the weekday and the dates of the same weekday in earlier weeks
- "the source sent different values" is accepted as a known origin

After that we had seen those incidents, so they were no longer a fair test. We froze the agent and made 9 new incidents with different faults and more noise.

**Final results on the unseen incidents** (3 runs each):

| | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|
| Pramana | 27/27 | 22/27 |
| Without sealed predictions | 26/27 | 25/27 |
| One prompt with the evidence packed in | 21/27 | 12/27 |
| Pramana, average time and tokens | 84 s, 99k | 117 s, 268k |

Sealed predictions cost extra tokens and did not improve accuracy. We expected that they would. We still keep them, because they turn "trust me" into a short list of tests that a person can rerun.

Injection test: 10 runs with hidden instructions in the SQL file and the job log. All 10 saw them, and all 10 found the real cause.

## 7. Limits and Level 2

Limits: emulated GCP, a small test set that we wrote ourselves, pattern-based masking, and seals that cannot fully stop a model from predicting something it could already guess.

For Level 2 we will add the remediation package: the proposed fix as a diff, its risks and impact using lineage, a validation step that reuses the what-if replay ("with this fix the count returns to 202"), a rollback plan, and approve / reject / send back. The agent will still not apply anything.

## References

1. Kim et al., *Why Do AI Agents Systematically Fail at Cloud Root Cause Analysis?* arXiv 2602.09937
2. Bi et al., *Free to Look, Free to Reason.* arXiv 2610.35767
3. Kwok et al., *DataTrace: Benchmarking Data Agents for Evidence-Grounded Root-Cause Localization.* arXiv 2611.18926
4. Pasquini et al., *When AIOps Become "AI Oops".* arXiv 2508.06394
