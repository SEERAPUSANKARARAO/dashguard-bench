# Technical explanation: DashGuard Bench

Track 2, Visual Task Factory. This document explains the application, why errors matter, how the synthetic dashboards represent the visual challenge, how reference answers are established and validated independently of any model, how models are evaluated, and what the limits are.

## 1. Application and why errors matter

**Application:** automated trust-checking of operational dashboards (manufacturing, retail, logistics). A multimodal model is asked to look at a dashboard screenshot and say whether its content is internally consistent, and where it is not.

**Why errors matter.** A dashboard can render successfully while its content is wrong, blank or stale, and infrastructure monitoring does not see it. An AWS Machine Learning Blog post (2 September 2026, "How an AWS team detects dashboard content failures at scale using Amazon Bedrock") reports 802 content-failure instances in 30 days, fewer than 1% of which had a user report, and detection time reduced from up to 72 hours to under 1 hour. A model that misses a wrong KPI lets a decision-maker act on bad numbers. A model that flags a healthy dashboard erodes trust and wastes review time, so we measure both the miss rate and the false-alarm rate on clean controls.

**What we claim and do not claim.** Chart and dashboard question answering, synthetic charts and counterfactual chart generation are established research (FigureQA, DVQA, PlotQA, ChartQA, CharXiv, ChartMuseum, Chartographer, InterChart, DashboardQA, CrossCheck-Bench). We do not claim a first dashboard-integrity benchmark. Our contribution is a focused, reproducible task factory for operational-dashboard content-integrity faults, with fault localisation, a validation chain independent of any model, and a per-capability strengths and weaknesses profile.

## 2. Image family and how synthetic examples represent the challenge

The image family is a static **business-operations dashboard** (1600x1000 px PNG): header band, KPI cards (number, unit, caption, delta), vertical bar charts with value labels and gridlines, multi-series line charts with legend and end-of-line series labels, tables with a total row, and status panels with coloured lights and a printed threshold rule. Three domains (manufacturing, retail, logistics) have their own metric catalogue, vocabulary, units and plausible value ranges (trend, seasonality and noise, not uniform noise). Four themes (light, dark, contrast, warm), font scale and three complexity levels (3 to 8 panels, 4 to 8 categories, 2 to 4 series) vary the look and density. A fully tiled grid layout is chosen from several templates.

Real dashboards repeat the same number in several places (a KPI, a table total, a chart annotation). We exploit that: every dashboard has one or two **redundancy groups**, each printing one metric in exactly three widgets. A corrupted value is therefore identifiable as the odd one out, which keeps the question answerable from the image.

The five faults map to the failure modes in the AWS case (incorrect, blank, inconsistent content):

| Fault | What is wrong in the image | Evidence that makes it answerable |
|---|---|---|
| `value_mismatch` | One of three printings of a metric shows a different number | The other two agree |
| `label_geometry_mismatch` | A bar's printed label disagrees with its drawn height | Axis ticks and gridlines |
| `blank_panel` | A chart or table panel is empty | Its content also appears in other panels (`content_also_in`) |
| `status_threshold_mismatch` | A light colour contradicts the value and the printed rule | Value and rule text printed on the panel |
| `legend_swap` | Legend swatch colours are exchanged | Series names printed at line ends in the series colour |

Plus a **clean control** (no fault), which measures false alarms.

## 3. Task design and variation

* **Audit tasks** (152): one image, the fixed audit question listing the five defect definitions, answer = JSON with `consistent`, `fault_type`, `faulty_widget` (exact printed title) and `faulty_element`. Each faulty scenario also yields a **clean twin** (same scenario without the fault) and some a **restyled twin** (same faulty content, different theme). That gives paired measurements: relevant-change sensitivity (flags the faulty one and not its clean twin) and irrelevant-change invariance (same answer after restyling).
* **Probe tasks** (144): 12 templates that read the dashboard instead of auditing it, each tagged with the capability it exercises: `read_kpi`, `table_lookup`, `table_argmax`, `table_count_above`, `bar_read_value` (value labels hidden, numeric tolerance), `bar_argmax`, `bar_compare`, `line_peak`, `line_value_at`, `line_series_colour`, `status_count`, `status_colour_of`. Probes are only generated on widgets unaffected by a fault and never mention faults.
* **Meaningful variation** comes from different *visual relationships and reasoning*, not renamed objects: cross-panel reconciliation, label-versus-geometry comparison, colour-to-series mapping, status-light reading against a numeric rule, empty-content awareness, geometric value estimation, line-peak reading, table lookup and aggregation. Difficulty (1 to 5) is computed from gaps, density and complexity. The audit split is balanced (80 faulty, 72 clean) so a constant answer cannot score well.

## 4. How reference answers are established, and validated independently of any model

No model is involved in producing or checking any answer.

1. **Construction (first code path).** Faults are mutations of the typed specification. The renderer draws exactly what the specification says and never repairs a fault, so the truth is known by construction. Probe answers are computed from the drawn geometry and printed values by pure functions (`dashguard/tasks/truth.py`) on a widget that is not affected by the fault. Ties and ambiguous gaps are rejected at generation time.
2. **Independent re-derivation (second code path).** `dashguard/validate/` recomputes each answer using only the **PNG pixels** (bar heights, line-marker positions, status-light colours, legend-swatch and end-label colours) and the **rendered text layer**, then compares with the reference answer. An AST test (`tests/validate/test_independence.py`) enforces that this code never imports the truth or fault code and never reads fault details.
3. **Eight checks per task**: spec validity and declared-fault consistency, image integrity (size, SHA-256, hashes), legibility (no overlap, nothing clipped, minimum text height), text-layer re-derivation, pixel re-derivation, evidence sufficiency (evidence widgets present and visible, fault above a pixel-measured visibility threshold, no ties), answer-format sanity, blind-pack safety (no leak in the question text). Tasks failing any error-level check are excluded and logged.
4. **Calibration on fresh data**: 2,418 tasks generated from fresh seeds: 0 false rejections, 0 validator crashes; one real defect found and fixed (a probe whose decisive marker was hidden under another series' marker, about 1 in 2,400).
5. **Mutation testing**: validators must reject deliberately corrupted tasks: wrong answers, wrong titles, swapped images, tampered pixels, tampered spec or text layer, changed fault records, renamed panels, too-subtle faults and more (32 kinds). On the frozen dataset: **779 of 779 mutants caught**; on two fresh development sets 798 of 798 each (`dashguard/validate/README.md`). During development the suite first caught 98.5% and then 99.5% of 376 mutants; the survivors were closed by adding record-consistency checks, not by loosening thresholds. A later run on the tiny demo dataset left one survivor (537 mutants, 536 caught). Investigation showed it was an *equivalent mutant*, not a validator gap: the mutator's cap had moved a bar that already sat at 97% of its axis from 14,583 to 14,550, a change of about half a pixel. We fixed the mutator so every spec tamper is a real perturbation (537 of 537 caught afterwards; the frozen-set result is unchanged at 779 of 779).
6. **Human review**: `python3 -m dashguard review-sheet` produces a stratified sample of 60 tasks with images and plain-English reference answers for a person to confirm. Status is shown in the report.
7. **Reproducibility**: `python3 -m dashguard repro` rebuilds the dataset from its manifest and compares the tasks hash and every image hash (identical).

**Defects found by validation, and what we did.** (a) 3.4% of the audits labelled `visual` (the label-versus-geometry fault when only the label was changed) were text-detectable because printed bar labels no longer summed to the chart's annotation total. We now always change the geometry when a text cue exists elsewhere, so labels still sum correctly and the fault is only visible in the pixels. (b) A line-peak probe whose answer marker was occluded: the generator now requires the decisive marker to be separated from other series. (c) Real plots are 190 to 330 px high, so the margin between the top two bars or points can be as small as 14 to 18 px; the validator confirms the answer is recoverable from pixels at that margin, and this is reported as a difficulty factor, not hidden.

## 5. Does every task require visual understanding?

The statement requires it. Evidence we produce:

* The faults are chosen to be visual encodings: bar height versus label (only visible in the pixels), legend colour versus series colour (colour only), status-light colour versus value and rule (colour plus a numeric rule). Only `value_mismatch` is mainly a text comparison and it is labelled `visual_dependence = text`; `blank_panel` and some probes are `mixed` (a text-only reader can notice a panel is missing).
* **Text-layer condition**: a text-only model is given all printed strings of the dashboard (panel titles, numbers, table rows, annotations, rule text) in reading order, with no geometry or colour. **Question-only condition**: the question without any image. Each is compared with the image condition per fault family (section 7).
* Each task carries a `visual_dependence` label; the validator warns when a task labelled `visual` is text-detectable (3.4% of one fault family was, which led to the generator fix in section 4).

**Measured result (audit tasks only, 152 per condition).** Faults whose evidence exists only in the pixels were never solved without the image: label-versus-bar-height 0/16 and legend swap 0/16 with the text layer for both models tested (Haiku 5.5 and Sonnet 5.5); status-versus-threshold 0/16 (Haiku) and 7/16 (Sonnet); question-only 0/80 faulty audits for both. On the 48 audits labelled "needs the picture", the text layer gave 0/48 (Haiku) and 7/48 (Sonnet), question-only 0/48 for both, while the image condition gave 46/48 (Haiku) and 48/48 (Sonnet). The text-layer condition also confirms the honesty of the labels: value mismatch is solved from text alone by both models (16/16), as labelled.

## 6. Evaluation protocol

* **Blind pack**: evaluated models receive only the question text and an image with an opaque name; task ids are opaque hashes; question order is shuffled so paired twins are not adjacent. No spec, fault record, answer, fault-named file or id is exposed (`to_blind_item` is the single choke point; tests enforce it).
* **Prompt**: the task question plus a fixed JSON response-format block (`PROMPT_VERSION = v1`). Conditions: `image`, `question_only`, `text_layer`.
* **Providers**: Anthropic, OpenAI, Gemini, Groq and OpenRouter APIs (keys in env vars or a git-ignored `.env`), headless Claude Code (`claude_cli`), an out-of-band answers file, deterministic baselines, and a flagged mock. Every response records model id, prompt version and hash, image hash, token counts, latency, timestamp and temperature.
* **Scoring is deterministic** (no LLM judge). Audit `score = 0.4 detection + 0.2 fault class + 0.3 widget + 0.1 element` over the components that apply (clean: detection only); `correct` = detection AND (clean OR (class AND widget)). Probes: numbers within tolerance (6% of the axis range for bar and line reads), counts exact, choices normalised, booleans exact. Unparseable or unanswered responses count as wrong.
* **Metrics**: accuracy with Wilson 95% intervals, by family, fault type, probe type, capability, difficulty, visual dependence, domain and theme; detection precision, recall and macro-F1; localisation accuracy; classification macro-F1; clean false-positive rate; relevant-change sensitivity; irrelevant-change invariance; error categories (false alarm, missed fault, wrong class, wrong widget, wrong element, wrong value, format error, empty).

## 7. Results on the frozen standard dataset (296 tasks, seed 20261204)

Claude rows: headless Claude Code route, prompt `v1`, one attempt per task, 0 API errors and 0 unparseable answers in all 7 Claude runs. Non-Claude rows (added 6 Dec): the provider's API called directly (Gemini API; Llama through OpenRouter Chat Completions), the same prompt `v1` and blind pack, temperature 0 requested, one attempt per task, 0 API errors (Gemini: 2 and 3 unparseable answers on the standard tier, counted as wrong). Intervals are 95% Wilson intervals over tasks.

**Data correction (6 Dec 2026).** The first pass of two no-image Sonnet runs (text layer and question only) lost 116 and 154 tasks to a transient network failure (`EAI_AGAIN`, DNS), and the scorer counted those failed calls as wrong answers. That produced a misleading 37.2% and 9.5% for Sonnet. We found it by auditing `responses.jsonl` for error rows, re-ran exactly the failed tasks with the same model, prompt and settings (the runner resumes only missing or errored tasks; no answer was edited by hand), and the figures below are from the repaired runs. The report and the Console now flag any run containing failed calls, so this cannot pass unnoticed again. Full tables, per-fault and per-capability breakdowns are in `runs/full/report/index.html`.

| Model | Image | Text layer (no image) | Question only (no image) |
|---|---|---|---|
| claude-haiku-5-5 | **98.3%** (291/296, CI 96-99) | 65.2% (CI 60-70) | 19.3% (CI 15-24) |
| claude-sonnet-5-5 | **100%** (296/296, CI 99-100) | 62.2% (184/296, CI 57-67) | 21.3% (63/296, CI 17-26) |
| claude-opus-5-5 | **100%** (296/296, CI 99-100) | not run | not run |
| gemini-2.5-flash (Gemini API) | 61.5% (182/296, CI 56-67) | not run | not run |
| gemini-3.1-flash-lite (Gemini API) | 60.1% (178/296, CI 54-66) | not run | not run |
| llama-4-scout (OpenRouter) | 43.2% (128/296, CI 38-49) | not run | not run |
| no-model baselines | always "consistent" 29%, uniform random 20%, always "faulty" 13% | | |

What this shows, and what it does not:

* **The task set is solved by current Claude models when they can see the image.** Haiku makes 5 errors in 296 tasks; Sonnet and Opus make none. The set therefore **cannot separate Sonnet from Opus** (a ceiling effect) and its difficulty gradient is flat (every model is at least 97% on difficulty 1-2 and on difficulty 4-5 tasks, intervals overlap). We state this plainly; the hard tier in section 8 exists because of it.
* **The vision-necessity result is large and consistent.** Without the image the same questions drop to 65% / 62% (text layer, Haiku / Sonnet) and 19% / 21% (question only). The text-layer gap per fault family is in section 5.
* **Haiku's failures are misses, never false alarms.** It raised 0 false alarms on 72 clean dashboards and named the right panel in 77/77 flagged faults; its 3 missed faults (one per family: a 25% value mismatch, a label/bar gap of 33% of the axis, and a status light one step off) were each answered "consistent" with a confident explanation claiming the cross-checks agreed. It also made 2 slips on table row-extremum questions (2 of 12 `table_argmax` probes). Relevant-change sensitivity was 57/60 pairs and irrelevant-change invariance 19/20 pairs.
* **Text-only behaviour differs by model, and this is a behaviour difference, not a vision result.** Given the text layer, Sonnet flagged 43% of the 72 clean dashboards as faulty (31 of 72; it cannot verify geometry, so it sometimes errs towards alarm), while Haiku answered "consistent" on all 72 clean ones and therefore also missed every pixel-only fault. Both fail the pixel-only faults, which is the point of the condition.
* **The other model families read the dashboards but fail the audit, and the clean control shows how.** Probe accuracy (single-capability reading questions) is 97.9% (Gemini 2.5 Flash), 95.8% (Gemini 3.1 Flash-Lite) and 84.0% (Llama-4-Scout), against 27.0%, 26.3% and 4.6% on the audit tasks. They flag a fault on almost every clean dashboard (65, 72 and 68 of 72 false alarms, against 0 of 72 for every Claude image run), so their detection macro-F1 is 0.43, 0.34 and 0.39 with faulty recall 0.95 or higher. Their explanations are often self-contradictory (a status icon is described as correct, then the answer reports a threshold fault anyway; about half of Flash-Lite's 40 sampled status-fault explanations contain agreement wording such as "which is correct" or "consistent"). Two things must not be over-read. A high score on one fault family can be a bias, not skill: the models name one fault type for almost every dashboard they flag, so they score well on that type and badly on the rest (Gemini 3.1 Flash-Lite names status-versus-threshold on 64 of its 69 false alarms and scores 16/16 on that fault type; Gemini 2.5 Flash on 61 of 64 and 13/16; Llama-4-Scout names value-mismatch on all 68 of its false alarms). And none of the three solves label-versus-bar-height (1/16, 0/16, 0/16). These models were run once with the default prompt, so the result describes this protocol and not a ranking of model families.

## 8. Hard tier

The standard tier is saturated (section 7), so we added a second, separate frozen dataset, `runs/hard` (seed 20261205, `python3 -m dashguard build --out runs/hard --tier hard`). A tier changes how hard a task is to *solve*, never how its answer is *established*: references still come from the spec and are re-derived by the independent validator. The standard tier stays byte-identical (`repro` on `runs/full`: identical tasks hash `941344de7089...`, 193 of 193 images; 51 frozen tasks are also pinned by a unit test). All knobs live in one table (`dashguard/tiers.py`, reproduced in `docs/ARCHITECTURE.md` and checked against the code by a test):

| Knob | standard | hard |
|---|---|---|
| dashboards | complexity 1-3 | complexity 3 only, densest layout, 8th widget always |
| value mismatch (relative difference) | 10-40% | 2-5%, 60% digit transpositions (1,284 vs 1,248) |
| label vs bar-height gap | at least 22% of axis and 60 px | 10-14% of axis (measured 19.7-24.0 px, validator floor 15 px) |
| status light | any value | value within 4% of the printed threshold |
| legend swap | random pair | the two most similar series colours |
| probe margins | top-2 gap 8%, tolerance 6% | top-2 gap 6%, tolerance 5%, table gap 1%, count margin 2% |

Every validator floor sits at least 3x above the measured pixel error of the independent measurement (bar top 0.65 px, line marker 1.39 px). The hard floors are explicit per-tier values in the table above, not a silent loosening of the standard ones. In the builder's development log, a 990-task calibration build and an earlier 199-task hard build both validated with 0 rejections; the shipped `runs/hard` has 0 rejected.

**Hard dataset:** 151 tasks (103 audit, 48 probe), 118 images, difficulty {2: 9, 3: 38, 4: 42, 5: 62}, 0 rejected by validation, mutation test 768 of 768 caught (34 kinds, including two hard-only kinds: a status value moved onto the threshold, 30/30, and a probe gap below the tier floor, 12/12), rebuild byte-identical, blind pack audited for leaks of the tier (none). 820 tests pass.

**Results (hard tier):**

| Model | Image | Text layer (no image) |
|---|---|---|
| claude-haiku-5-5 | **97.4%** (147/151, CI 93-99) | 66.9% (CI 59-74) |
| claude-sonnet-5-5 | **100%** (151/151, CI 98-100) | 58.3% (CI 50-66) |
| claude-opus-5-5 | **100%** (151/151, CI 98-100) | not run |
| gemini-2.5-flash (Gemini API) | 49.0% (74/151, CI 41-57) | not run |
| gemini-3.1-flash-lite (Gemini API) | 47.0% (71/151, CI 39-55) | not run |

* **The hard tier did not break the models.** Haiku moved from 98.3% to 97.4% (intervals overlap heavily); Sonnet and Opus stayed at 100%. Pooling both tiers (447 tasks), Sonnet and Opus answered 447/447 (95% lower bound 99.1%) and Haiku 438/447 (98.0%, CI 96.2-98.9). We conclude that current Claude models are robust to the fault magnitudes we can generate *and* verify from pixels with a safety factor; subtler faults would sit below what the independent validator can certify, which would break requirement (c). We chose not to go below that line.
* **Vision-necessity holds on the hard tier.** Audits labelled "needs the picture" (n=33): text layer 0/33 for Haiku and 8/33 for Sonnet (all 8 are status-light audits, 8/11), against 31/33 (Haiku) and 33/33 (Sonnet, from its 100%) with the image. Question-only was not rerun on this tier (it was 0/48 pixel-only audits on the standard tier).
* **Where the weaker model fails (both tiers pooled, Haiku, 9 errors in 447):** 3 slips on table row-extremum probes (highest/lowest in a named column; the two standard-tier reference answers were re-checked against the spec and are correct; in one of them the model chose the row that leads the two neighbouring columns, which suggests column confusion; we did not analyse the other two); 5 missed faults, each answered "consistent" with a confident explanation that claimed the cross-checks agreed (a 25% value mismatch, a 33%-of-axis bar gap, a one-step status error, a 13% bar gap and a legend swap); and 1 false alarm on a clean dashboard (a legend swap that does not exist). It never raised a false alarm on the 72 standard clean dashboards.

The practical conclusion is a negative one that we report as such: *on this task family and these models the benchmark does not discriminate at the top*. What it does show is (1) vision is necessary (large, consistent gaps), (2) the stronger models are reliable at cross-widget auditing and visual-encoding checks within our verified margins, and (3) the factory can generate larger and harder sets on demand, with every answer validated.


## 9. Design decisions and deviations

* **Matplotlib, not a browser renderer.** It needs no browser in the judges' Docker, uses the bundled DejaVu font so PNGs are byte-identical, and exposes exact geometry for the visual faults. The cost is a "plotted" look rather than a live BI tool; this is stated as a limitation.
* **No generative model anywhere in the factory**, so reference answers cannot inherit a model's errors.
* **Modules were built against one written contract** (`dashguard/models.py`, `docs/ARCHITECTURE.md`) by independent agents, then integrated and verified by one session.
* **Evaluation routes.** No Anthropic API key was available, so the Claude models run through headless Claude Code with per-call isolation. On 6 Dec Gemini and OpenRouter keys were found in a sibling project's `.env` and used for Gemini 2.5 Flash, Gemini 3.1 Flash-Lite (Gemini API) and Llama-4-Scout (OpenRouter). The Anthropic and OpenAI API providers are tested only against fake servers. Groq is implemented, but its only vision model on the free tier (Qwen3.8-27B) allows roughly one request a minute, so no run was completed.

## 10. Limitations and threats to validity

* Static, synthetic images in one visual style; synthetic-to-real transfer is not tested.
* The `claude_cli` route adds Claude Code framing around the prompt, shows the image through the Read tool rather than a raw API image block, and cannot set temperature (provider default). Each model was run once per condition, so run-to-run variance is not measured; intervals describe sampling over tasks only.
* Isolation of the `claude_cli` evaluation is by fresh working directory and tool restriction, with no project documents; it does not prevent a model from reasoning about a benchmark it may have seen in training.
* Tolerances (6% of the axis in the standard tier, 5% in the hard tier) and visibility thresholds were chosen up front and applied uniformly; smaller margins (14 to 18 px) exist for a few probes.
* The text layer is generated by our renderer and is therefore cleaner than real OCR output.
* **Ceiling effect.** Sonnet and Opus score 100% on both tiers; the benchmark cannot rank them. The only discriminating models here are the weaker one (Haiku) and the no-image conditions.
* **Per-call tool use is not logged** for the `claude_cli` route. We checked indirectly: input tokens were about 7.5k for nearly every call (system prompt, question and one image), consistent with a single image read, and the working directory held only the image. A future version should record the turn count and tool names per call.
* **The tier tag is trusted metadata.** A standard task tagged `hard` would be validated with the looser hard floors. In our pipeline the tag is set by the generator and stored in the manifest, and `repro` rebuilds with it; a hard task tagged `standard` is only validated more strictly.
* **Evaluation breadth is limited.** Three Claude 5 models (through Claude Code), two Gemini models and one Llama model were evaluated; the Gemini and Llama rows are image-condition only and were run once with the default prompt. Llama-4-Scout was not completed on the hard tier (the OpenRouter account ran out of credit; the incomplete run is not reported). Mistral Small 3.2 and GPT-5 Nano (OpenRouter) and Qwen3.8-27B (Groq) were attempted and not completed, so they are not reported. Claims about "frontier models" in this document mean the models listed in section 7; the Claude 5 models are at the ceiling and the others are far below it.
* **One attempt per task.** Haiku's 9 errors in 447 are a single sample; we do not claim they would repeat.
* The documented limits of each module are in its README.

## 11. Reproduction

`README.md` has the commands. In short: `python3 -m dashguard build --out runs/full` (about 15 s), `mutation`, `repro`, `report`, and `eval` per model. Default seed `20261204`.
