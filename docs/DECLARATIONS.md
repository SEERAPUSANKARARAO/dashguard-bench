# Declarations: tools, models and data

The hackathon guide requires every tool and model used to be declared. This file lists them.

## 1. Models that produce benchmark content
**None.** No AI model generates, edits or checks any image, question or reference answer.
* Images: deterministic Matplotlib rendering of a typed specification.
* Questions: fixed templates in `dashguard/tasks/` (audit question and 12 probe templates).
* Reference answers: deterministic Python (`dashguard/tasks/truth.py`) from the specification, then re-measured by separate code (`dashguard/validate/`) from the PNG pixels (bar heights, light colours, legend swatches) and compared, for printed text, with the text record the renderer wrote (not OCR; see `docs/TECHNICAL_EXPLANATION.md` section 4).
* Scoring: deterministic code (`dashguard/eval/scoring.py`). No LLM judge anywhere.

The one generative model in the repository is a text-to-speech voice for the walkthrough video (section 3). It reads fixed caption text aloud; it produces no task, image, question, answer or score.

## 2. Models that were evaluated
Run through the `claude_cli` provider (headless Claude Code, Claude Code version 2.1.336), prompt version `v1`, one attempt per task. Each call ran in a fresh temporary directory containing only that task's image, with only the Read tool enabled, a minimal custom system prompt, no MCP servers, skills or settings. Temperature cannot be set through the CLI (provider default, recorded as `-1`).

| Model id | Standard dataset `runs/full` (296 tasks) | Hard dataset `runs/hard` (151 tasks) | Date |
|---|---|---|---|
| `claude-haiku-5-5` | image, text_layer, question_only | image, text_layer | 5 Dec 2026 |
| `claude-sonnet-5-5` | image, text_layer, question_only | image, text_layer | 5 Dec 2026 |
| `claude-opus-5-5` | image only | image only | 5 Dec 2026 |
| `claude-fable-5-2` | not run (the account returned "out of usage credits") | not run | n/a |

Run through direct provider APIs (added 6 Dec 2026), prompt version `v1`, the same blind pack, image condition only, one attempt per task, temperature 0 requested. API keys are read from environment variables or a git-ignored `.env` and are never written to any output.

| Model id | Route | Standard dataset (296 tasks) | Hard dataset (151 tasks) |
|---|---|---|---|
| `gemini-2.5-flash` | Gemini API (`google-genai`) | complete | complete |
| `gemini-3.1-flash-lite` | Gemini API (`google-genai`) | complete | complete |
| `meta-llama/llama-4-scout` | OpenRouter (Chat Completions) | complete | not completed; incomplete run removed and not reported |

Attempted and not reported: `qwen/qwen3.8-27b` through Groq (free-tier rate limit of roughly one request a minute), `mistralai/mistral-small-3.2-24b-instruct` and `openai/gpt-5-nano` through OpenRouter (the account's credit ran out; the OpenRouter account recorded about $0.20 of usage in total across all attempts).

The exact models, conditions, dates and prompt hashes of every run are recorded in `runs/full/results/*/run_meta.json` and `runs/hard/results/*/run_meta.json` and repeated in the "Declarations" section of the generated report. The Anthropic and OpenAI API providers exist but were never run live (no keys were available); they are tested only against fake servers and clients. The Gemini and OpenRouter providers were run live (table above).

Deterministic no-API baselines (`always_consistent`, `always_faulty_majority_class`, `uniform_random`) are reported as reference rows. `mock` runs are synthetic, flagged `is_mock`, and are never included in any reported result.

## 3. Tools used to build the project
* Claude Code (VS Code extension) with Claude Sonnet 5.5 as the lead model. The modules (scenario, renderer, faults/tasks, evaluation, validation, report) were implemented by Claude Code subagents under human direction against a shared written contract (`dashguard/models.py`, `docs/ARCHITECTURE.md`), then integrated, reviewed and tested by the lead session.
* **ElevenLabs text-to-speech, for the walkthrough video's voice-over only** (added 6 Dec 2026). Model `eleven_v4`, voice "Karan - Calm and Authoritative" (`gWtQcILcL6LhSLaUvZWx`, ElevenLabs voice library), default settings, no voice cloning, through the ElevenLabs MCP connector of the Claude Code session (no API key of ours or of another project was used). The speech is synthetic. It is declared here, in `demo/README.md`, `demo/voiceover/README.md` and in the deck (slide 8 and the submission table); the video itself does not announce it on screen (on 6 Dec 2026 its original title card was replaced, at the team's request, by a plain team card and a closing thank-you card, `demo/trim_intro.py`, `demo/add_bookends.py`). The text sent for each cue, the generation ids, the credits used (5,998 across 54 generations for 39 clips; 4,152 of them are in the clips used) and every raw clip, including the 15 superseded takes, are in `demo/voiceover/` (`cues.json`, `elevenlabs_raw/`). The voice is not used anywhere else. ffmpeg (`atempo`, `silenceremove`, `amix`) places the clips on the video; Playwright with headless Chromium records the screens (`demo/make_walkthrough.py`).
* Libraries: Python 3.10+, pydantic, numpy, pandas, matplotlib (bundled DejaVu Sans font), Pillow, tenacity, tqdm, pytest, streamlit, plotly (demo only), FastAPI and uvicorn (the DashGuard Console, optional `web` extra), httpx (tests). Playwright with Google Chrome was used only to take screenshots while developing the Console; it is not a dependency. Exact versions are written to `manifest.json` for each build.

## 4. Data and sources
* No external dataset is used and no external image is included. All dashboard content (domain vocabulary, panel titles, numbers) is synthetic and generated from a seed.
* Public work is cited for context only (CLEVR, FigureQA, DVQA, PlotQA, ChartQA, CharXiv, ChartMuseum, Chartographer, InterChart, DashboardQA, Beyond Single Plots, CrossCheck-Bench, MMIR, ScreenProof, Misleading ChartQA, Misviz) and the AWS Machine Learning Blog post of 2 September 2026 (Yokoo, Sajonz and Hovhannisyan) for the real-world motivation. Titles, authors, venues and links were checked against ACL Anthology, arXiv, Crossref and the AWS page on 6 December 2026; the table is in `docs/TECHNICAL_EXPLANATION.md` section 1.

## 5. Manual interventions
No generated task, image or answer was edited by hand.

**Re-runs and removals (6 Dec 2026).** (1) Two no-image Sonnet runs on the standard dataset had 116 and 154 tasks lost to a transient network failure that the scorer counted as wrong answers; exactly those tasks were re-run with identical settings and the corrected runs replaced the originals (the first-pass figures 37.2% and 9.5% were wrong and are not used anywhere). (2) Runs that could not be completed were removed from `runs/*/results/` before reporting: Groq Qwen (hard), Llama-4-Scout (hard, 117 of 151 answered, 34 failed on the credit limit), and an 8-task Mistral run. No partial or failed-call run appears in any reported number. Human review of a stratified sample is supported by `python3 -m dashguard review-sheet`; its status is shown in the report.

## 6. The 6 December 2026 review
Seven Claude Code subagents (Claude Sonnet 5.5 and the lead session), run under human-set rules, audited the finished project (`AUDIT/`): inventory, claim and data checks, independent metric recalculation, architecture and validity review, red-team tests against local copies and fake servers, and a literature check using public web pages. They made **no model evaluation**, produced no benchmark content and judged no model answer; their outputs are documents, test files and re-scores of saved responses by the deterministic scorer. Changes made as a result are listed in `AUDIT/09_IMPLEMENTATION_CHANGELOG.md` (scorer rule for legend swaps, Console hints, Dockerfile pins, documentation and deck wording).
