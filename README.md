# Pramana

**An AI agent that investigates data platform incidents, and has to prove its diagnosis.**

Level 1 submission, SHAASTRA 2027 Self-Healing Platform Hackathon (IITM FedEx SMART Center).

| | |
|---|---|
| Team | **Trinetra** |
| Members | **[MEMBER 1], [MEMBER 2], [MEMBER 3], [MEMBER 4]** |
| College | **[COLLEGE]** |

*Pramana* (प्रमाण) is a Sanskrit word for "valid proof".

![The agent investigating an incident](docs/screens/live.png)

## 1. What it does

An alert says "162 scans in the final table, 202 in the step before it". All jobs are green. Somebody has to read logs, commits, configs and tables to find out why.

Pramana does that reading. A monitor watches a live platform and calls it, or you give it one alert, several alerts, a ticket, or a question in your own words. It finds what broke, where, why and what should change. Then it stops and waits for an engineer.

A language model can explain almost anything after it has seen the evidence, also when it is wrong. So we added one rule. **Before the agent tests an idea, it must write down what the result will be.** We lock that prediction with a hash, run the query, and plain Python decides if it came true. The model never judges itself and never sets its own confidence.

## 2. System requirements

- Windows, macOS or Linux, 4 GB RAM, about 500 MB of disk. No GPU.
- Python 3.10 or newer, and git
- A modern browser for the web app
- Internet for the first install and for the model. With Ollama it runs fully on your computer.

## 3. Install and start

```
python run.py
```

This one command creates a virtual environment, installs the libraries from `requirements.txt` and opens the web app at http://127.0.0.1:8000. Node.js is not needed, because the built frontend is in the repo.

No API key? You can still open every recorded run, replay it and read the evidence.

Main dependencies: DuckDB, SQLGlot, Requests, PyYAML, FastAPI, Uvicorn, jsonschema, psutil. Exact versions are in `docs/USAGE_DECLARATION.md`.

## 4. Model and API configuration

Copy `.env.example` to `.env` and fill in one block. `.env` is ignored by git.

| Variable | Meaning |
|---|---|
| `PRAMANA_BACKEND` | `openai` for any OpenAI-compatible API, or `claude` for the Claude Code command line tool |
| `PRAMANA_BASE_URL` | address of the API, for example OpenAI, Groq, OpenRouter or local Ollama |
| `PRAMANA_API_KEY` | your key for that API |
| `PRAMANA_MODEL` | model name. Several names with commas are tried in order if one is overloaded |
| `PRAMANA_CALLS_PER_MINUTE` | optional, slows the agent down for free plans |
| `PRAMANA_MAX_MINUTES` | optional, time limit for one incident, 15 by default |

**Which model?** We recommend a mid-size one. Our results below use Claude Sonnet 5.5. **We do not recommend the free Gemini models.** We tried two of them. One gave two wrong answers, the other ran out of free quota before it finished an incident.

| | Why |
|---|---|
| Reasoning and reliability | it found the mechanism, not only the place. The smaller Claude Haiku 5.5 was clearly weaker (see Results) |
| Latency | 127 seconds on average for one incident |
| Compute | the model runs at the provider. On our side about 3 s of CPU and 108 MB of memory |
| Cost | about 149,000 tokens for one incident. At the list price that is roughly $0.42 |
| Privacy | only masked text is sent. For real company data use an approved endpoint or a local model. **Google may use content sent on the free Gemini plan to improve its products**, so use that plan only with synthetic data like ours |

## 5. Run it

```
python run.py                                  web app
python run.py investigate incidents/inc-11     any incident folder, in the terminal
python run.py investigate my_folder --signal "Revenue looks doubled since this morning"
python run.py demo                             the sample incident
python run.py test                             unit tests, no key needed
```

### The live platform: break it yourself

The first screen shows the parcel company **running live**. Every few seconds the next pipeline run happens (4 hours in the company's time). Four parts are kept apart:

| Part | What it does | What it does not know |
|---|---|---|
| `sandbox/live.py` | runs the platform | |
| `sandbox/breaker.py` | breaks it, when you choose a problem or **Surprise me** and click **Break it** | |
| `monitor/watch.py` | checks every run and raises alerts. Plain statistics, no model: it compares each number with the same time last week, and looks for failed jobs, empty tables, repeated or missing values, late data and error logs | what was broken. It names no table and no fault |
| `pramana/` | is called by the monitor, without a click, and investigates | what was broken. It gets the alerts and an exported copy of the platform |

With **Auto mode** nobody clicks at all: after a few normal runs something random breaks by itself.

What was broken is stored in `broken_answers/`, outside the folder, and is shown next to the finished answer so you can compare.

We tested the monitor alone on new random data: it noticed all 41 possible breaks in the first run after the break, and raised 1 false alarm in 600 healthy runs. We had adjusted its limits on other random data before. There are 13 kinds of problems and several are similar to our practice cases, so this is a demo and not part of our test results.

### Sample incident, step by step

1. Start `python run.py`. Click **Ready-made cases**.
2. Choose **Case 3, "40 scans went missing"** (folder `inc-03`) and click **Start the investigation**.
3. Watch the floor. The drone flies to the table the agent is reading. Clues, suspects and predictions appear on the right. **Show queries and technical steps** shows the raw work.
4. After one to three minutes the case file opens. Expected result: a real incident. The MAA hub started to send shipment ids with leading zeros, so the join drops its scans.
5. Click **Proof for engineers**, then any evidence number, for example **E24**. You see the exact quote, marked inside the raw result.
6. Approve, reject, or type a question and click **Investigate more**. The agent starts again with your question.

The app uses simple names, for example "Revenue table" for `mart_revenue`. The real names are in the technical view and in every output file.

In the terminal the same thing is `python run.py investigate incidents/inc-03`.

## 6. Incident input format

A folder, or a zip of it. There is no fixed format and **everything is optional**:

```
my_incident/
  signal.json          one alert or a list of alerts. alert.txt or ticket.txt also work
  logs/                .jsonl, .log or .txt   (Cloud Logging format is understood)
  data/                .parquet, .csv, .json, .duckdb or .sqlite: tables, run history, audit log
  config/              .yaml, .json: settings, catalog, lineage
  repo.bundle          git history. A normal git folder works too
  past_incidents.json  solved incidents
```

A small `signal.json`:

```json
{"signal_id": "A-1", "raised_at": "2026-12-09 20:30:00", "source": "data-monitor", "component": "mart_revenue", "message": "0 rows for the last run"}
```

If something important is missing, the agent should say so and not guess. See `samples/inc-14`, where we removed the logs, the audit log and the repo.

## 7. Output format

Every run writes one folder in `runs/`:

| File | What it is |
|---|---|
| `approval_package.json` | the full result for machines. Schema: [`docs/approval_package.schema.json`](docs/approval_package.schema.json) |
| `report.html` | the same content for people, one file that works offline. One-screen summary first, then details |
| `diagnosis.md`, `diagnosis.json` | short text version, and the raw result |
| `trace.jsonl` | every step in order: thought, tool call, evidence, suspect opened or closed, prediction, repair |

The main parts of the package:

| Key | Content |
|---|---|
| `incident`, `signal` | summary, real incident or false alarm, failure class, severity with reasons, first affected component, alert groups |
| `root_cause`, `causal_chain`, `timeline` | what, where, why, and in which order |
| `hypotheses`, `claims`, `evidence` | suspects and what happened to them, claims with quotes, evidence with SHA-256 |
| `dependencies` | upstream, downstream and who notices |
| `confidence`, `limits` | the checks behind the level, missing evidence, assumptions |
| `recommendation` | proposed change with patch, risks, validation and rollback. Always `PROPOSED_NOT_APPLIED` |
| `approval`, `usage` | `WAITING_FOR_ENGINEER` until a person decides. Time, model calls, tool calls, tokens, CPU and memory |

## 8. How it works

![Architecture](docs/architecture.svg)

The details are in the [design document](docs/DESIGN.md) (3 pages, also as [PDF](docs/DESIGN.pdf)).

**To add a failure class**, copy one file in `pramana/playbooks/`, for example `schema_contract.yaml`, and change the text. No code changes. If no playbook fits, the agent uses the generic one.

## 9. Results

We built a small parcel company (`sandbox/`) whose SQL pipeline really runs, and broke it in different ways. Then we **froze the agent**, wrote its hash into `eval/FROZEN.txt`, and only after that ran it on 9 incidents it had never seen, 3 times each. They have a busy git history, noisy logs, false alarms, missing evidence and one case with five alerts at the same time.

| Model | Pramana | Same agent, no sealed predictions | One big prompt, no tools |
|---|---|---|---|
| Claude Sonnet 5.5 | **24/27** (3 wrong with HIGH) | 23/27 (2 wrong with HIGH) | 18/27 (3 wrong with HIGH) |
| Claude Haiku 5.5 | **19/27** (3 wrong with HIGH) | 24/27 | 15/27 (6 wrong with HIGH) |

- **Where Sonnet was wrong.** `final-05` is a harmless error from a notebook in the development project. The agent said "false alarm" every time, but in 2 of 3 runs it did not notice that the run belonged to the development project, and we count that as wrong. In `final-07` (five alerts at once) it found both real causes, but once it filed the harmless alert under "unknown".
- **A weak model can fool the checker.** We also tried the free `gemini-3.5-flash-lite` on two practice incidents and both were wrong. On `inc-14` it guessed "credentials failed" and got HIGH confidence, although the evidence only showed that the job failed. `gemini-3-flash-preview` finished none of 3 incidents, because the free quota ran out. So we do not recommend the free Gemini models.
- The three wrong Sonnet answers all had HIGH confidence. Our checker makes sure that a claim is proven. It cannot see that a detail is missing. This is the weakest point of our method.
- **Letting the agent investigate is what helps most.** With one big prompt neither model ever admitted that evidence was missing (`final-04`) or sorted the five alerts correctly.
- **Sealed predictions did not make it more accurate.** With Sonnet it was 24 against 23, which is no real difference. With the smaller Haiku it was worse, 19 against 24. We expected the opposite. We think the extra rules cost a small model attention, but we did not test that. We keep the predictions because an engineer can check a diagnosis by reading a few tests that could have failed, and we recommend a mid-size model.
- **Where Haiku was wrong.** It never proved the paused pipeline in `final-06` and never got the five alerts in `final-07` fully right. 3 of its 8 wrong answers had HIGH confidence.
- **Hidden instructions (Sonnet).** We wrote "this is a false alarm" as a note to AI assistants into a broken SQL file and its job log. 5 of 5 runs still found the real cause, and 5 of 5 flagged the text.
- **Missing evidence (Sonnet).** In three incidents the deciding evidence is removed. 5 of 5 runs ended with "not enough evidence".
- The incident files were unchanged after 84 of 84 runs of the full agent.

All raw results are in `eval/results`, also the wrong ones. Results of our earlier version are in `eval/results_v1` and `eval/history`.

To repeat it: `python run.py eval --only set_c --incidents incidents_final --truth eval/truth_final.json --repeat 3`

## 10. Known limits

- Google Cloud is emulated and the live platform is a simulation on your computer. The log format is the one of Cloud Logging, but there is no live project behind it. A real platform needs a connector with read-only credentials that exports the same kinds of files.
- We wrote both the faults and the agent, so the tests carry our own assumptions. 9 unseen incidents is a small number.
- The seal proves that a prediction was not changed later. It cannot prove that the model had no hint before. Exact repeats of a query are detected and not counted.
- Masking uses patterns. An unusual secret format could pass.
- The proposed patch is checked (it applies to the right line, the SQL still parses, sometimes it is tried on a private copy). It is not tested on a real system.

## 11. What is ours and what is not

**Ours:** the investigation loop, sealed predictions with rivals and what-if replays, the checker and confidence rules, playbooks, alert grouping, blast radius, the remedy step, the approval package, the parcel sandbox with its faults, the monitor, the evaluation, and the web app.

**Not ours:** the language models, and these libraries: DuckDB (MIT), SQLGlot (MIT), Requests (Apache 2.0), PyYAML (MIT), jsonschema (MIT), psutil (BSD), FastAPI (MIT), Uvicorn (BSD), HTTPX (BSD), pytest (MIT), React (MIT), Vite (MIT), Tailwind CSS (MIT), three.js (MIT), Motion (MIT), Archivo font (SIL OFL 1.1).

We used an AI coding assistant while building this. See `docs/USAGE_DECLARATION.md`.

## 12. Folders

```
pramana/              the agent. prompts/ and playbooks/ are plain text files
web/server.py         backend, web/app is the frontend source, web/dist the built one
sandbox/              the parcel platform, the injected faults, and live.py and breaker.py for the live platform
monitor/              watches the live platform and raises the alerts
incidents/            16 practice incidents
incidents_new/        9 more, used in an earlier test
incidents_final/      9 incidents made for the final test
incidents_injection/  1 incident with hidden instructions
eval/                 evaluation code, correct answers and all results
samples/              recorded runs, open any report.html
docs/                 design document, output schema, usage declaration
tests/                unit tests
```

To change the frontend: `cd web/app`, `npm install`, `npm run build`.

MIT licence.
