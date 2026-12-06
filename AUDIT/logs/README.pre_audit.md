# DashGuard Bench

**A synthetic visual task factory for testing whether frontier multimodal models can find content-integrity faults in operational dashboards.**
Innodata AI Hackathon 2026, Track 2 (Visual Task Factory).

A dashboard can load perfectly while showing wrong content: a KPI that disagrees with the table total, a bar drawn at the wrong height, a panel that went blank, a status light with the wrong colour, a legend that points at the wrong series. Infrastructure monitoring does not see this. DashGuard Bench generates dashboards with exactly one such fault (or none), asks models to audit them and to read them, and scores answers against **reference answers that are known by construction and re-derived independently from the rendered pixels**.

## What the pipeline does

```
scenario  -> clean dashboard spec (3 domains, 4 themes, 3 complexity levels)
faults    -> inject exactly one fault into the spec (5 fault types) + a FaultRecord
tasks     -> audit tasks (faulty, clean twin, restyled twin) + 12 perception-probe templates
render    -> Matplotlib PNG + RenderMeta (text layer, bar/point/light/swatch geometry), byte-deterministic
validate  -> independent re-derivation from PNG pixels + text layer, 8 checks per task, mutation testing
eval      -> blind pack -> models (API / Claude Code / out-of-band file) -> deterministic scoring -> metrics
report    -> self-contained HTML + Markdown report, Streamlit browser
```

* **Every task needs vision** (official requirement): faults are mostly *visual encodings* (bar height vs its printed label, legend colour vs series colour, status-light colour vs value and rule). A text-layer baseline (all printed text, no pixels) is run per fault family to measure how much is solvable without the image.
* **Sufficient evidence**: the validator checks that evidence widgets exist, are visible, and the fault exceeds a pixel-measured visibility threshold.
* **Independent answer check**: reference answers come from the generation spec (`dashguard.tasks.truth`); the validator re-derives them from PNG pixels and the text layer only (an AST test enforces that `dashguard.validate` never imports the truth or fault code). No model is ever involved in producing or checking an answer.
* **Mutation testing**: 779 deliberately corrupted tasks (32 mutation kinds), all caught.
* **Meaningful variation**: 5 fault types, 12 probe types, 3 domains (manufacturing, retail, logistics), 4 themes, 3 complexity levels, paired clean/faulty/restyled variants for sensitivity and invariance measurements.

## Headline results (measured 5-6 Dec 2026; full tables in `runs/*/report/index.html` and the Console)

| Model (one attempt per task, default prompt) | Standard, image (296 tasks) | Hard, image (151 tasks) | Standard text layer / question only (no image) |
|---|---|---|---|
| claude-haiku-5-5 (Claude Code) | 98.3% | 97.4% | 65.2% / 19.3% |
| claude-sonnet-5-5 (Claude Code) | 100% | 100% | 62.2% / 21.3% |
| claude-opus-5-5 (Claude Code) | 100% | 100% | not run |
| gemini-2.5-flash (Gemini API) | 61.5% | 49.0% | not run |
| gemini-3.1-flash-lite (Gemini API) | 60.1% | 47.0% | not run |
| llama-4-scout (OpenRouter) | 43.2% | not completed | not run |
| no-model baselines | always "consistent" 29%, random 20%, always "faulty" 13% | | |

* **Vision is necessary.** Faults visible only in the pixels (label vs bar height, legend swap) score 0/16 without the image for both models tested; the picture is what separates 98-100% from 19-65%.
* **The task sets are near ceiling for the stronger models.** Sonnet and Opus answer 447/447 across both tiers, so the benchmark cannot rank them; it can only show where weaker models fail (Haiku: 9 errors in 447, mostly a missed cross-check and table row-extremum slips, never a false alarm on the 72 standard clean dashboards). We report this as it is; the subtler hard tier is limited by what the independent validator can certify from pixels.
* **The other families read the dashboards but cannot audit them.** On the single-capability probes Gemini 2.5 Flash scores 97.9%, Flash-Lite 95.8% and Llama-4-Scout 84.0%; on the audit tasks they score 27.0%, 26.3% and 4.6%, because they report a fault on 65, 72 and 68 of the 72 clean dashboards (every Claude image run: 0 of 72). Their per-fault scores partly reflect a bias towards naming one fault type, so read the clean-control row before any per-fault number.
* **Scope of the evaluation.** Three Claude models, two Gemini models and one Llama model, one attempt each, default prompt, free-tier or small-budget access. Llama-4-Scout did not finish the hard tier (OpenRouter credit ran out) and Mistral Small, GPT-5 Nano and Groq Qwen were attempted but not completed; none of those partial runs is reported. The Anthropic and OpenAI API providers are tested only against fake servers. Every reported run has full coverage and 0 failed API calls (the report and the Console flag any run that does not).

## Quick start

Docker (recommended, no browser needed, rendering is pure Matplotlib with the bundled DejaVu font):
```bash
docker build -t dashguard .
mkdir -p runs && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" dashguard   # tiny end-to-end demo -> runs/demo/report/index.html
```
Local:
```bash
python3 -m pip install -e ".[models,demo,web,dev]"
make test                                                    # full test-suite (about 3 min)
python3 -m dashguard build --out runs/full                   # 296 tasks, 193 images, validated, ~15 s
python3 -m dashguard mutation --out runs/full                # mutation test of the validators
python3 -m dashguard repro --out runs/full                   # rebuild from seed and compare hashes
python3 -m dashguard review-sheet --out runs/full --n 60     # human-review sheet
python3 -m dashguard build --out runs/hard --tier hard       # hard tier: 151 subtler, denser tasks (see docs/ARCHITECTURE.md, Difficulty tiers)
python3 -m dashguard baselines --out runs/full               # no-API reference baselines
python3 -m dashguard report --out runs/full                  # runs/full/report/index.html
python3 -m dashguard serve --runs runs                       # the DashGuard Console: http://127.0.0.1:8765
```

## The DashGuard Console

A local, read-only web app over the `runs/` folder (`python3 -m dashguard serve --runs runs`, or `make console`). It is built for a reviewer who has ten minutes: try to spot a planted fault yourself, reveal the answer key, then check how the answer key was validated and how each model did.

| Page | What it is for |
|---|---|
| Overview | The thesis in one specimen you can reveal, an evidence ledger (validation, mutation test, reproducibility, human review, failed model calls), results with 95% intervals, dataset balance, and what not to over-read |
| Specimens | Filter and browse every task. The viewer has pixel rulers, a live pixel and colour readout, zoom, and a fault/evidence overlay. The answer key, validation checks and every model response stay hidden until you reveal them (key `R`; `←`/`→` move between specimens) |
| Models | Leaderboard with Wilson intervals, accuracy heatmaps by fault, question type and capability, image vs text-layer vs question-only per model, and the generated findings. Partial runs and runs with failed API calls are flagged |
| Proof | Claims and the evidence for each, per-check validator pass rates, mutation testing by kind, build record |
| Reproduce | The exact commands for the selected dataset, plus CSV/JSON exports |

Design constraints: no network access, CDN or build step (plain HTML, CSS and ES modules; fonts are the renderer's own DejaVu pair); every route is a GET; images are served by opaque task id; the answer key is only returned when a request asks for it; a strict Content-Security-Policy; data is inserted with `textContent` only. The Streamlit browser in `app/` still works and shows the same numbers.

## Evaluating a model

Evaluated models only ever receive a **blind pack** (`runs/full/dataset/blind/`): opaque task ids, opaque image file names, shuffled order, the question text. Never the spec, fault record, answer or any id that names a fault.

```bash
# Keys: either export them, or copy .env.example to .env (git-ignored, docker-ignored, never submit it);
# `python3 -m dashguard ...` loads ./.env automatically and shell variables win over the file.
# with API keys (organiser-provided), one run directory per (provider, model, condition)
export ANTHROPIC_API_KEY=...   # or OPENAI_API_KEY / GEMINI_API_KEY
python3 -m dashguard eval --out runs/full --provider anthropic --model <model-id>
python3 -m dashguard eval --out runs/full --provider openai    --model <model-id>
python3 -m dashguard eval --out runs/full --provider gemini    --model <model-id>
# OpenAI-compatible hosted services (own provider names, own key variables, Chat Completions)
export GROQ_API_KEY=...        # or OPENROUTER_API_KEY=...
python3 -m dashguard eval --out runs/full --provider groq       --model <vision-model-id>
python3 -m dashguard eval --out runs/full --provider openrouter --model <vendor/vision-model-id>

# through Claude Code (no Anthropic API key needed; each call runs in a fresh directory holding only the image, Read tool only)
python3 -m dashguard eval --out runs/full --provider claude_cli --model claude-sonnet-5-5

# conditions that test whether vision is needed
python3 -m dashguard eval ... --condition text_layer      # printed text only, no image
python3 -m dashguard eval ... --condition question_only   # no image at all

# answers collected anywhere else ({"task_id", "raw_text"} JSONL)
python3 -m dashguard export-prompts --out runs/full --dest prompts.jsonl
python3 -m dashguard import-answers --out runs/full --answers answers.jsonl --model <name>
```
Scoring is deterministic (no LLM judge). `mock` runs exist only to test the plumbing: they are flagged `is_mock`, kept in a separate bucket and never appear in any reported table.

## Repository layout

| Path | Purpose |
|---|---|
| `dashguard/models.py` | The data contract shared by all modules (read this first) |
| `dashguard/scenario/` | Clean dashboard generator (3 domains, realistic data, validated invariants) |
| `dashguard/render/` | Deterministic Matplotlib renderer + render metadata |
| `dashguard/faults/` | The 5 fault injectors (spec mutations) |
| `dashguard/tasks/` | Audit and probe task builders + deterministic truth functions |
| `dashguard/validate/` | Independent validators, mutation suite, human-review sheet |
| `dashguard/eval/` | Prompts, parsing, providers, scoring, metrics, baselines |
| `dashguard/report/`, `app/` | Report generator and Streamlit browser |
| `dashguard/web/` | The DashGuard Console: FastAPI JSON API + static front end (`api.py`, `server.py`, `static/`) |
| `dashguard/pipeline.py`, `dashguard/cli.py` | Orchestration and CLI |
| `docs/ARCHITECTURE.md` | Module contracts and engineering rules |
| `docs/TECHNICAL_EXPLANATION.md` | Design decisions, assumptions, validation argument, limits |
| `docs/DECLARATIONS.md` | Tools and models used |
| `tests/` | 859 offline tests (`make test`) |
| `reference/` | Official problem statement, participant guide, event page |

## Determinism and repeatability

Same seed gives byte-identical tasks and images (`python3 -m dashguard repro`). Default seed `20261204`. All randomness comes from `numpy.random.default_rng(seed)`; generation and rendering use no network and no clock.
