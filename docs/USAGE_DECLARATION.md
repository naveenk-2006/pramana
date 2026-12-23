# Usage declaration

## Models used by the agent

| Model | Runs | Model calls | Tool calls | Tokens in | Tokens out |
|---|---|---|---|---|---|
| claude-haiku-5-5 | 180 | 1,813 | 4,880 | 36,061,968 | 2,409,029 |
| claude-sonnet-5-5 | 86 | 411 | 1,013 | 5,090,392 | 517,820 |

These are totals for all evaluation runs in `eval/results` and `eval/history`, including the comparison methods. The six runs in `samples/` and our early trial runs are not in the totals. Input tokens include cached tokens.
Totals for a single investigation are in its `diagnosis.json` under `run`.

## Configuration

| Setting | Value |
|---|---|
| Backend | Claude Code command line tool with all of its own tools switched off |
| Temperature | default of the tool (it cannot be set there). With an API backend it is 0 |
| Model seed | not available, so repeated runs can differ. That is why we ran unseen incidents 3 times |
| Prompt | `pramana/prompts/investigator.md`, the only prompt of the agent |
| Baseline prompts | in `eval/run.py` and `_without_predictions` in `pramana/agent.py` |
| Limits | 24 turns, 4 actions per turn, 3 repairs |
| Data seeds | `incidents` 27, `incidents_new` 58, `incidents_injection` 91 |
| Tested with | Python 3.14.6, duckdb 2.0.1, sqlglot 30.41.0, requests 2.34.2, PyYAML 6.0.5, pytest 9.2.0, fastapi 0.168.4, uvicorn 0.58.0, httpx 0.29.0, Windows 11 |

The OpenAI-compatible backend was tested against a local mock server, not yet against a paid API.

The command line tool adds a little context of its own to each call, such as the account email. In one baseline run (`haiku/one_prompt/new-09-r2`) the model repeated part of it. We redacted that text in the saved result; the score is unchanged. An API backend does not add this.

## External services

Only the model provider. Masked tool results are sent to it. Nothing else leaves the machine.

## Development help

We used Claude Code (Anthropic) as an AI coding assistant for the idea review, code, tests, web design, documents and slides.

## Data and licences

All data is synthetic. Names, emails and phone numbers are made up. Our code is under the MIT licence. Libraries: DuckDB (MIT), SQLGlot (MIT), Requests (Apache 2.0), PyYAML (MIT), FastAPI (MIT), Uvicorn (BSD), HTTPX (BSD), pytest (MIT). Design: Tailwind CSS (MIT), Archivo font (SIL OFL 1.1).
