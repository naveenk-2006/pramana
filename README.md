# Pramana

An AI agent that finds out why a data pipeline broke, and has to prove it. *Pramana* is Sanskrit for "valid proof".

Made for the SHAASTRA 2027 Self-Healing Platform Hackathon (IITM FedEx SMART Center), Level 1.

**Team Trinetra:** [MEMBER 1], [MEMBER 2], [MEMBER 3], [MEMBER 4], [COLLEGE]

![Live investigation](docs/screens/live.png)

## What it does

We built a small parcel company with a real SQL pipeline. You break something, a monitor notices it, and the agent starts investigating. It reads logs, tables, code and config, and finds what broke, where and why.

The main idea: before the agent tests a guess, it has to write down what the result will be. We lock that prediction, run the query, and normal Python code checks if it came true. The model does not decide its own confidence.

It only reads. It suggests a fix and then waits for a person to approve or reject it.

## Setup

You need Python 3.10+, git and a browser. 4 GB RAM is enough, no GPU.

```
python run.py
```

This installs everything from `requirements.txt` and opens the app at http://127.0.0.1:8000.

For new investigations you need a model. Copy `.env.example` to `.env` and fill in:

| Variable | Example |
|---|---|
| `PRAMANA_BACKEND` | `openai` for any OpenAI-compatible API, or `claude` for the Claude Code CLI |
| `PRAMANA_BASE_URL` | `https://api.openai.com/v1` |
| `PRAMANA_API_KEY` | your key |
| `PRAMANA_MODEL` | model name |

Use a mid-size model. We used Claude Sonnet 5.5. The free Gemini models gave wrong answers or ran out of quota for us. Without a key you can still open the recorded runs.

## How to run

```
python run.py                                  web app
python run.py investigate incidents/inc-03     one incident in the terminal
python run.py test                             tests, no key needed
```

Try this one first: open **Ready-made cases**, pick **Case 3, "40 scans went missing"** and start the investigation. After 1 to 3 minutes it should say that the Chennai hub started sending ids with extra zeros, so the join dropped its scans.

Or choose **Break something** and break the live platform yourself. In **Auto mode** it breaks by itself.

## Input

A folder or a zip. Every file is optional:

```
signal.json          the alert (alert.txt or ticket.txt also work)
logs/                .jsonl, .log, .txt
data/                .parquet, .csv, .json, .duckdb, .sqlite
config/              .yaml, .json
repo.bundle          git history, or a normal git folder
past_incidents.json  old incidents
```

## Output

Saved in `runs/<incident>/`:

- `report.html`: the report for people
- `approval_package.json`: the same for machines ([schema](docs/approval_package.schema.json))
- `trace.jsonl`: every step the agent took
- `diagnosis.md` and `diagnosis.json`: short version

`samples/` has one recorded run for every incident in this repo.

## Results

9 incidents the agent had never seen, 3 runs each:

| Model | Pramana | Without predictions | One big prompt |
|---|---|---|---|
| Claude Sonnet 5.5 | 24/27 | 23/27 | 18/27 |
| Claude Haiku 5.5 | 19/27 | 24/27 | 15/27 |

The predictions did not make it more accurate, and with the small model it got worse. We kept them because they make the answer easy to check. All runs, also the wrong ones, are in `eval/results.json`.

## Known limits

- Google Cloud is only simulated, there is no real cloud project behind it.
- We made both the faults and the agent, and 9 incidents is a small test.
- The 3 wrong Sonnet answers still said HIGH confidence. The checker can prove a claim, but it cannot see that something is missing.
- Secrets are masked with patterns, so an unusual one could get through.
- The suggested fix is checked but not tested on a real system.

## Folders

```
pramana/     the agent
sandbox/     the parcel company and the faults
monitor/     raises the alerts
web/         backend and frontend
incidents*/  test incidents
samples/     recorded runs
eval/        evaluation
docs/        design document and usage declaration
```

The agent, checker, playbooks, parcel company, monitor and web app are our own work. The language models and libraries are not.

More details are in the [design document](docs/DESIGN.md). Models, tokens, libraries and the AI help we used are in the [usage declaration](docs/USAGE_DECLARATION.md).

MIT licence.
