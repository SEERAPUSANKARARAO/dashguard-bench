# DashGuard Bench

**A synthetic visual task factory for testing whether frontier multimodal models can find content-integrity faults in operational dashboards.**
Innodata AI Hackathon 2026, Track 2 (Visual Task Factory).

A dashboard can load perfectly while showing wrong content: a KPI that disagrees with the table total, a bar drawn at the wrong height, a panel that went blank, a status light with the wrong colour, a legend that points at the wrong series. Infrastructure monitoring does not see this. DashGuard Bench generates dashboards with exactly one such fault (or none), asks models to audit them and to read them, and scores answers against **reference answers that are known by construction and re-derived independently from the rendered pixels**.

## What the pipeline does

```
scenario  -> clean dashboard spec (3 domains, 4 themes across the two tiers, complexity 1 to 3)
faults    -> inject exactly one fault into the spec (5 fault types) + a FaultRecord
tasks     -> audit tasks (faulty, clean twin, restyled twin) + 12 perception-probe templates
render    -> Matplotlib PNG + RenderMeta (text layer, bar/point/light/swatch geometry), byte-deterministic
validate  -> independent re-derivation from PNG pixels + text layer, 8 checks per task, mutation testing
eval      -> blind pack -> models (API / Claude Code / out-of-band file) -> deterministic scoring -> metrics
report    -> self-contained HTML + Markdown report, Streamlit browser
```

* **Vision need is measured, not assumed** (official requirement (a)): 48 audit tasks are pixel-only (label vs bar height, legend colour vs series colour, status light vs value and rule). Without the image they score 0 to 15% (Haiku 0%, Sonnet 14.6%) against 95.8 to 100% with it. We do **not** claim that every task needs the picture: of the 296 standard tasks 123 are labelled *visual*, 106 *mixed* and 67 *text*, and the printed text layer alone (no pixels) still scores 65.2% (Haiku) and 62.2% (Sonnet) because table lookups, KPI reads, value mismatches and blank panels can be solved from text. Those tasks are kept as labelled reading controls. Question-only scores 19.3% and 21.3%.
* **Sufficient evidence**: the validator checks that evidence widgets exist, are visible, and the fault exceeds a pixel-measured visibility threshold.
* **Independent answer check**: reference answers come from the generation spec (`dashguard.tasks.truth`). Separate code (`dashguard.validate`) re-measures bar heights, status-light colours and legend swatches from the PNG pixels, and compares printed-text facts (KPI and table values) with the text record the renderer writes. **That text record is not OCR**, so a text-versus-pixel swap that also repairs the stored hashes would pass (internal red-team finding B11, `AUDIT/07_RED_TEAM_AND_ADVERSARIAL_TESTS.md`). An AST test enforces that the five measuring modules never import the truth or fault code. No model is ever involved in producing or checking an answer.
* **Mutation testing**: 779 (standard) + 768 (hard) sampled, deliberately corrupted tasks (about 25 distinct mutation types), all caught. These are development-set figures: the validator was hardened against earlier survivors.
* **Meaningful variation**: 5 fault types, 12 probe types, 3 domains (manufacturing, retail, logistics), paired clean/faulty/restyled variants for sensitivity and invariance measurements. Be aware of the limits: the standard tier's base scenarios use 2 of the 4 themes (dark and warm appear only as restyled manufacturing twins; the hard tier uses all 4), complexity 1 occurs only on clean controls, and 447 tasks come from 120 independent scenarios.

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

* **Vision matters most for the pixel-only faults.** Label vs bar height and legend swap score 0/16 without the image for both models tested; across all tasks the picture separates 98-100% from 62-65% (printed text layer only) and 19-21% (question only). Text-solvable tasks exist by design (see above).
* **The task sets are near ceiling for the stronger models.** Sonnet and Opus answer 447/447 across both tiers, so the benchmark cannot rank them; it can only show where weaker models fail (Haiku: 9 errors in 447, mostly a missed cross-check and table row-extremum slips, never a false alarm on the 72 standard clean dashboards). We report this as it is; the subtler hard tier is limited by what the independent validator can certify from pixels.
* **The other families read the dashboards but cannot audit them.** On the single-capability probes Gemini 2.5 Flash scores 97.9%, Flash-Lite 95.8% and Llama-4-Scout 84.0%; on the audit tasks they score 27.0%, 26.3% and 4.6%, because they report a fault on 65, 72 and 68 of the 72 clean dashboards (every Claude image run: 0 of 72). Their per-fault scores partly reflect a bias towards naming one fault type, so read the clean-control row before any per-fault number.
* **Scope of the evaluation.** Three Claude models, two Gemini models and one Llama model, one attempt each, default prompt, free-tier or small-budget access. Llama-4-Scout did not finish the hard tier (OpenRouter credit ran out) and Mistral Small, GPT-5 Nano and Groq Qwen were attempted but not completed; none of those partial runs is reported. The Anthropic and OpenAI API providers are tested only against fake servers. Every reported run has full coverage and 0 failed API calls (the report and the Console flag any run that does not).
* **Scorer correction (6 Dec).** A legend swap exchanges two series, so the audit's element sub-score now accepts either swapped series name. Headline accuracy is unchanged (0 of 23 re-scored runs changed a correct/incorrect flag); only partial-credit scores and the `wrong_element` category move (for example Sonnet's legend-swap element hits go from 7/16 to 16/16). The frozen `runs/*/results/` keep their original scores; corrected re-scores are in `AUDIT/runs/final_validated/` (`AUDIT/tools/rescore_legend_swap.py`).

## Quick start

Docker (recommended, no browser needed, rendering is pure Matplotlib with the bundled DejaVu font):
```bash
docker build -t dashguard .
mkdir -p runs && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" dashguard   # tiny end-to-end demo -> runs/demo/report/index.html
```
Local:
```bash
python3 -m pip install -e ".[models,demo,web,dev]"
make test                                                    # full test-suite (about 3 to 6 min on a 14-core machine, depending on load)
python3 -m dashguard build --out runs/full                   # 296 tasks, 193 images, validated (~1 min with 8 workers, ~2 min on one core)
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
| `tests/` | 864 offline tests (`make test`); all pass in the build environment, 861 pass in the Docker image (see Determinism and repeatability) |
| `demo/` | Walkthrough video of real runs: `dashguard_walkthrough_voiced.mp4` (subtitles plus an AI voice-over made with ElevenLabs text-to-speech) and the silent subtitles-only `dashguard_walkthrough.mp4`, their `.srt`/`.vtt`, the narration text, the ElevenLabs clips and manifest (`demo/voiceover/`) and the scripts that regenerate both |
| `AUDIT/` | Independent review of 6 Dec 2026: findings, red-team tests, recalculated results, changelog (start at `AUDIT/11_FINAL_EXECUTION_REPORT.md`) |
| `reference/` | Not in this repository (kept locally: the organisers' documents and a private research chat export) |

## Determinism and repeatability

Same seed gives identical tasks and images **within one pinned software stack**: rebuilds are byte-identical on the build machine and between two runs of the pinned Docker image (`constraints.txt`), and `python3 -m dashguard repro` checks this against a frozen dataset. Across stacks the *task files* (`tasks.jsonl`: questions, answers, fault records) are identical, but the *pixels* differ: the frozen datasets were rendered with a conda Matplotlib built against the system FreeType 2.13.3, whereas pip wheels bundle their own FreeType (2.6.1 in the Matplotlib 3.10.6 wheel, 2.14.3 in the 3.11.2 wheel the Docker image pins), and even a pip environment pinned to the frozen set's Matplotlib, NumPy and Pillow versions gives different PNG bytes (measured: 0 of 20 images identical). Validation still passes on Docker-rendered data (`AUDIT/runs/final_validated/docker/`): both tiers built in the image give `tasks.jsonl` identical to the frozen sets, 296 of 296 and 151 of 151 tasks validate, and no text box overlaps or leaves the canvas.

**Known limitation: 3 of the 864 tests fail inside the Docker image** (861 pass): `tests/render/test_meta.py::test_no_text_text_overlap`, `tests/render/test_sweep.py::test_sweep_no_overlap_nothing_outside_canvas_or_panel` and `tests/validate/test_helpers.py::test_line_points_and_end_label_colours`. They assert pixel-level text geometry on test-generated specs (a 60-spec sweep, a stress spec and one test render), and the image's pip-wheel FreeType 2.14.3 lays text out 2 to 4 px differently from the conda FreeType 2.13.3 the thresholds were set on. The same Matplotlib 3.10.6 with its bundled FreeType 2.6.1 also fails two of them, so the cause is the FreeType build, not the Matplotlib version. We did not loosen the thresholds or skip the tests; the shipped datasets are not affected (the same overlap rule applied to every rendered dataset image finds 0 violations). Log: `AUDIT/logs/test_stack_comparison.txt`. Run the suite with `make test` in the build environment; inside the image it is `docker run --rm dashguard python3 -m pytest` and ends with these 3 failures. Default seed `20261204`. All randomness comes from `numpy.random.default_rng(seed)`; generation and rendering use no network and no clock.
