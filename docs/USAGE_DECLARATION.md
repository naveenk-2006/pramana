# Usage declaration

Team **Trinetra**

## AI models

| Model | Used for | Access |
|---|---|---|
| `claude-sonnet-5-5` | main results, recorded runs | Claude Code command line tool, with all of its own tools switched off |
| `claude-haiku-5-5` | comparison with a small model | same |
| `gemini-3.5-flash-lite` | short test with a free API key, 2 incidents, both answers wrong | Gemini API, free plan |
| `gemini-3-flash-preview` | short test, 3 incidents, none finished because the free quota ran out | same |

## Average for one incident

Claude Sonnet 5.5, full agent, the 27 runs on unseen incidents:

| Time | Model calls | Tool calls | Tokens in | Tokens out | Cost at list price |
|---|---|---|---|---|---|
| 127 s | 11 | 28 | 134,000 | 14,900 | about $0.42 |

The time includes the proposed fix. Tokens in include cached tokens, so the real cost is lower. On our computer one run uses about 3 s of CPU and 108 MB of memory (average of the recorded runs in `samples/`). We ran several evaluations at the same time in one process, so the CPU and memory values inside `eval/results` are too high.

Exact numbers for every single run are in its `approval_package.json` under `usage`.

## Totals

| Set | Model | Runs | Model calls | Tool calls | Tokens in | Tokens out |
|---|---|---|---|---|---|---|
| version 2, eval/results | claude-haiku-5-5 | 81 | 1,016 | 2,777 | 22,490,902 | 1,201,209 |
| version 2, eval/results | claude-sonnet-5-5 | 111 | 812 | 1,983 | 10,280,092 | 1,094,241 |
| version 1, eval/results_v1 and eval/history | claude-haiku-5-5 | 180 | 1,813 | 4,880 | 36,061,968 | 2,409,029 |
| version 1, eval/results_v1 and eval/history | claude-sonnet-5-5 | 86 | 411 | 1,013 | 5,090,392 | 517,820 |

These totals contain all evaluation runs, also the comparison methods. Our small trial runs during development, the runs in `samples/` and the Gemini tests are not counted here.

## Configuration

| Setting | Value |
|---|---|
| Temperature | 0 with an API. The Claude Code tool does not let us set it, so our results use its default |
| Model seed | not available. Repeated runs can differ, that is why unseen incidents were run 3 times |
| Prompts | `pramana/prompts/investigator.md`, `pramana/prompts/remedy.md`, `pramana/playbooks/*.yaml`. The one-prompt baseline is in `eval/run.py` |
| Limits | 24 turns, 4 actions per turn, 3 repairs, 15 minutes. Fix: 8 turns, 2 repairs |
| Data seeds | `incidents` 27, `incidents_new` 58, `incidents_final` 73, `incidents_injection` 91 |
| Frozen version | SHA-256 of all agent files in `eval/FROZEN.txt`. Check it with `python -m eval.freeze` |
| Tested with | Windows 11, Python 3.14, duckdb 2.0.1, sqlglot 30.41.0, requests 2.34.2, PyYAML 6.0.5, jsonschema 4.26.0, psutil 7.2.2, fastapi 0.168.4, uvicorn 0.58.0, httpx 0.29.0, pytest 9.2.0 |

Three evaluation runs (`final-02`, `final-03` and `final-05`, third repeat, full agent) stopped while saving, because we moved a stylesheet of the report during the evaluation. We ran these three again with the same frozen agent.

Later our Claude usage limit was reached in the middle of the evaluation. Five runs (2 Sonnet runs with hidden instructions, 3 Haiku runs) ended with the provider's limit message instead of an answer, and we stopped the remaining Haiku runs. We deleted those five records and ran them again after the limit was over, with the same frozen agent. In this step we did not delete or repeat any finished answer.

## Tools of the agent

`sql`, `read_file`, `search`, `git_show`, `lineage`, `playbook`. All are our own Python functions and can only read.

## External services

Only the model provider. Masked tool results are sent to it, nothing else leaves the computer. The free Gemini plan allows Google to use the content to improve its products. All our data is synthetic, so this is fine here, but not for company data.

The Claude Code tool adds a little context of its own to each call, such as the account email. The agent masks emails in its output. An API backend does not add this.

## Help with development

We used Claude Code (Anthropic) as an AI coding assistant for the idea review, code, tests, web design, documents and slides.

## Data and licences

All data is synthetic. Names, emails and phone numbers are made up. Our code has the MIT licence.

Python: DuckDB (MIT), SQLGlot (MIT), Requests (Apache 2.0), PyYAML (MIT), jsonschema (MIT), psutil (BSD), FastAPI (MIT), Uvicorn (BSD), HTTPX (BSD), pytest (MIT). Frontend: React (MIT), Vite (MIT), Tailwind CSS (MIT), three.js (MIT), Motion (MIT), Archivo font (SIL OFL 1.1).
