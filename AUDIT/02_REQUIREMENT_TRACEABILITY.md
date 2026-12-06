# 02 Requirement traceability

Sources read in full: `reference/track2_problem_statement.txt`, `reference/participant_guide.txt`, `reference/hack2skill_event_page.txt`. Deck checked: `deck/DashGuard_Bench_Innodata_Template.pptx` (20 slides; slide text extracted with python-pptx, then compared with artefacts). Finding ids (D-xx) refer to `AUDIT/01_PROJECT_DISCOVERY.md`.

Legend for "Implemented": Yes = I saw code and an artefact; Partial = something is missing or contradicted; No = not present. "Tested" lists test files that exercise it; I ran those marked (ran) in a scratch copy, the others exist but were not run by me.

## A. Official requirements

### A1. Five required deliverables (guide, both tracks)

| # | Requirement | Relevant | Implemented | Where | Tested | Evidence / gap | Deck slide and accuracy |
|---|---|---|---|---|---|---|---|
| 1 | Runnable source, clean repo, full setup and run instructions | Yes | Yes (Partial on environment pinning) | README.md quick start, Makefile, Dockerfile, pyproject.toml | tests/tiers/test_pipeline_tier.py (CLI build + repro on hard); tests/report/conftest.py (CLI build) | CLI commands in README all exist (verified with `--help`). Independent rebuild reproduced tasks and 193/193 images. No pinned dependency versions (D-03). Docker not run by me | Slide 10 row 1: accurate except "tests" in "builds, validates, tests and reports" (D-14); `docker build/run` claims NOT VERIFIED (lead) |
| 2 | Sample outputs: generated tasks and model evaluation findings (Track 2) | Yes | Yes | `runs/full`, `runs/hard` (tasks.jsonl, images, blind packs, responses, scores, metrics, HTML reports) | tests/report/* (ran test_report_app, test_web_*) | All 17 non-baseline result folders (10 + 7) have full coverage, 0 response errors. Headline numbers recomputed from scores.jsonl and match. `runs/demo` is a stale partial and `runs/probe` is a dev set with mock folders (D-16) | Slide 10 row 2: accurate (296/193 and 151/118 confirmed) |
| 3 | Validation evidence: test logs, metrics, failure cases, documented manual fixes; mutation testing strongly recommended | Yes | Partial | `dashguard/validate/`, `runs/*/dataset/validation/`, `runs/*/validation_mutation.json`, report "Validation evidence", TECH s4 and DECLARATIONS s5 | tests/validate/* (ran 8 files), tests/tiers | 296/296 and 151/151 validation reports passed; mutation 779/779 and 768/768 (from JSON). Failure cases and fixes documented (3 defects, Sonnet data repair). **Human review: 0 of 100 verdicts (D-01)**. No stored test log file (the lead's run will produce one) | Slides 10 row 3, 13: numbers confirmed; "human-review sheets (60 + 40 tasks)" true but no review result exists (D-01); "859 offline tests pass" NOT VERIFIED here |
| 4 | Technical explanation: design decisions, assumptions, reused components, model choices, variation strategy | Yes | Yes (with stale spots) | docs/TECHNICAL_EXPLANATION.md, docs/DECLARATIONS.md, docs/ARCHITECTURE.md | tests/tiers/test_tiers.py (ran; keeps the knob table in ARCHITECTURE in sync) | All five elements present. Stale or inconsistent: 820 vs 859 tests, DECLARATIONS "Gemini not run", knob table 60% transpositions (D-06, D-12) | Slides 8, 12 and 14; see section C |
| 5 | Walkthrough demo video of the pipeline end to end | Yes | **No** | script only: docs/DEMO_SCRIPT.md | n/a | No video file anywhere in the repo; slide 10 says link "to be added" (D-01b) | Slide 10 row 5: accurate (admits it is missing) |

### A2. Track 2 statement obligations

| Requirement (verbatim idea) | Relevant | Implemented | Where | Tested | Evidence / gap | Deck |
|---|---|---|---|---|---|---|
| Team chooses image family, domain and generation approach | Yes | Yes | Static ops dashboards, 3 domains, Matplotlib | tests/scenario, tests/render | dataset facts verified | 1, 2, 5, 8: accurate |
| Automated pipeline generates synthetic images, questions and verifiable reference answers | Yes | Yes | scenario, faults, tasks, render, `pipeline.py` | tests/tasks, tests/scenario, tests/tiers/test_pipeline_tier.py | Fresh build in scratch: 296 tasks, 193 images, 0 rejected, no network, no model. Questions are fixed templates (no LLM import in `dashguard/tasks`) | 5, 8: accurate |
| Explain the application, why errors matter, how synthetic examples represent the visual challenges | Yes | Yes | TECH s1-s3; report "problem" section | tests/report/test_report_describe.py | AWS figures (802 / <1% / 72 h to <1 h) are cited from an external blog post: NOT VERIFIED by me | 2, 4, 11, 12: accurate to the repo; slide 2 AWS numbers NOT VERIFIED |
| (a) Every task must require visual understanding | Yes | **Partial** | `visual_dependence` labels on every task; text-layer and question-only conditions (`dashguard/eval/textlayer.py`, `--condition`) | tests/eval/test_textlayer.py; tests/validate/test_audit_probes.py (ran) | Labelled visual-only: 123 of 296 standard tasks (48 audits + 75 probes), 58% are text or mixed. Text-layer accuracy overall 65.2% / 62.2%; on the 123 visual tasks 21.1% / 34.1% (chance-level for boolean and choice probes), question-only 17.9% / 14.6%, image 98.4% / 100%. value_mismatch (16 audits) is solved 16/16 from text. README says "Every task needs vision" (D-02) | 10 (a), 16: pixel-only 0/16 is true; "text-only runs collapse" is true for the labelled-visual subset (to ~21-34%) but overall they only fall to 62-65% |
| (b) Sufficient image evidence to answer | Yes | Yes | validator `evidence_sufficiency` check (evidence widgets exist and are visible, fault above pixel-measured threshold, no ties); `content_also_in` redundancy design | tests/validate/test_audit_probes.py, test_robustness.py (ran); mutation kinds `fault_magnitude_below_threshold`, `blank_target_panel`, `duplicate_tied_probe` | evidence_sufficiency passed for 296/296 and 151/151. Human confirmation absent (D-01) | 10 (b), 11, 13: accurate |
| (c) Reliable answer-checking method | Yes | Yes (with one scoring defect) | `dashguard/eval/scoring.py` deterministic, no LLM judge; hard tolerance table in `tiers.py` | tests/eval/test_scoring.py, test_parsing.py (ran) | `correct` ignores the element; legend_swap element truth accepts one of two valid names (D-05). NUMBER probes accept abs OR rel tolerance (scoring.py:145-148) | 10 (c), 14: accurate; slide 14 weights confirmed (0.4/0.2/0.3/0.1) |
| Explain how reference answers are established and validated independently of the evaluated model | Yes | Yes (renderer is shared) | truth in `dashguard/tasks/truth.py`; re-derivation in `dashguard/validate/` from PNG pixels + text layer; AST test | tests/validate/test_independence.py (ran), test_mutation.py (ran) | Independent of every evaluated model: yes. Independent of the renderer: no (RenderMeta used as search regions, `render.palette` colour table imported, text layer comes from the renderer). `checks.py` imports `scenario.check_clean_invariants` for the spec-side check | 7: "never imports path A code" is slightly overbroad (palette and scenario helper are imported, both whitelisted in the test) |
| Use the tasks to evaluate frontier multimodal models and investigate strengths and weaknesses | Yes | Yes (breadth limited) | eval providers, runs, report "Findings", TECH s7-s8 | tests/eval/*, tests/report/* | 3 Claude 5.5 models (via Claude Code), 2 small Gemini models, Llama-4-Scout. No GPT-class or Pro-class flagship. Strength/weakness analysis exists (probe vs audit, per fault, text layer). Claude and non-Claude routes differ (D-15, D-09, D-10) | 14, 15, 16, 17: numbers confirmed; "cleanly separates model families" over-reads a route confound |

### A3. Rules from the guide and event page

| Requirement | Relevant | Implemented | Where | Tested | Evidence / gap | Deck |
|---|---|---|---|---|---|---|
| Declare all tools and models in the technical doc, including any LLM that wrote question wording | Yes | Partial | DECLARATIONS.md (models evaluated, none generate content, build tools) | none | No LLM writes questions (verified). Stale sentence says Gemini not run; deck tooling (python-pptx, Chrome PDF) not listed (D-06) | 8, 18: accurate |
| Manual corrections allowed if documented; pipeline automation beats manual output fixes | Yes | Yes | DECLARATIONS s5, TECH s7 "Data correction" | tests/eval/test_runner.py (resume only errored tasks) | No hand-edited tasks found: tasks.jsonl rebuilds byte-identically from the seed. Sonnet repair re-ran failed tasks only; original failed pass not retained so the 37.2%/9.5% history is NOT VERIFIED | 18: accurate as far as checkable |
| Judges run in a standardized Docker environment; implementation and repeatability (25%) | Yes | Yes (NOT VERIFIED by me) | Dockerfile (python:3.11-slim, `make demo`) | none (lead runs Docker) | Image copies no `app/` so the full test suite cannot pass inside it (D-08); unpinned installs (D-03) | 5, 10, 19: "exits 0 as non-root" NOT VERIFIED here |
| API keys in environment variables, within event usage limits | Yes | Yes | `dashguard/envfile.py`, `.env.example`, providers read env vars | tests/eval/test_envfile.py, test_providers.py | No key-like string in the tree outside `.env` (regex grep); `.env` mode 600 and excluded from git and Docker; must also be left out of the submission archive | 9: "OpenRouter about $0.20, nothing purchased" cannot be checked |
| Team 1-4, solo allowed; deadline 6 Dec 2026 11:59 PM IST | Yes | n/a | deck slide 1 and 19 list 3 members | n/a | Names NOT VERIFIED; team name on slide 1 is the placeholder "DashGuard Bench" (D-16) | 1, 19 |
| Track 1 items (Harbor, click/zod/jsoncpp, oracle checks) | No | n/a | n/a | n/a | Not applicable to Track 2 | n/a |

### A4. Judging criteria and weights (event page)

| Criterion | Weight | Evidence the repo offers | Main weaknesses found | Deck slide 19 claim and slides |
|---|---|---|---|---|
| Working implementation (implementation and repeatability) | 25% | One command per stage; independent rebuild identical; CLI complete; Docker demo (not run by me) | Unpinned deps (D-03); video missing (D-01b); Docker cannot run all tests (D-08); build time claim (D-11) | "Docker demo exits 0 as non-root; one command per stage; 859 tests; byte-identical rebuilds" (slides 5, 6, 10): CLI and rebuild confirmed, Docker and 859 pass NOT VERIFIED |
| Accuracy and validation (validity, validation evidence) | 25% | 296/296 + 151/151 validated; mutation 1,547/1,547; independence AST test; recomputed accuracies | Human review 0 of 100 (D-01); renderer shared by both paths; mutators team-authored; calibration figures NOT VERIFIED; legend_swap element (D-05) | "447 of 447 pass; 1,547 of 1,547 caught; review sheets for 100 tasks" (slides 7, 13): confirmed except review has no result |
| Meaningful variation | 20% | 5 faults + clean, 12 probes, 3 domains, paired twins, two tiers | Standard tier 2 of 4 base themes (D-04); 58% of tasks text or mixed (D-02); ceiling effect (stated) | "3 domains, 4 themes, 3 levels ... 12 probe types" (slides 11, 12): themes caveat missing |
| Originality and engineering judgement | 15% | Independence test, vision-necessity conditions, honest stop at validator limit, data-repair detection | Related work heavily overlaps (stated); author names unverified (CLAUDE.md s6) | "(slides 3, 7, 16)": accurate |
| Practical impact and clarity | 15% | Real-world motivation, probe vs audit finding (false alarms), Console | External AWS figures NOT VERIFIED; model-family comparison confounded (D-15) | "(slides 2, 15, 17)": numbers confirmed, D-07 wording |

## B. Per-slide verdicts (deck/DashGuard_Bench_Innodata_Template.pptx)

| Slide | Content | Verdict (as far as I can tell) |
|---|---|---|
| 1 | Team name, problem statement, leader, members | Team name is a placeholder; members NOT VERIFIED |
| 2 | Brief, AWS 802 / <1% / 72 h to <1 h | Repo-consistent; external figures NOT VERIFIED |
| 3 | Differentiation, USP | "1,547 of 1,547 rejected" confirmed; "fresh validated set in about 15 seconds" not reproduced (29.4 s wall on 14 cores, D-11); "text-only runs collapse" see D-02 |
| 4 | Features and example task | Example verified in `runs/full` (Chicago-Dallas bar drawn 9,670.7, label 7,122, 25% of axis, `text_detectable: false`); "Eight checks" confirmed |
| 5 | Process flow, users | Stage list matches `pipeline.py`; "exits 0 as a normal user" NOT VERIFIED |
| 6 | Wireframes | "Console for triggering generation pipelines" is wrong: every route in `dashguard/web/server.py` is a GET (lines 66-136); the CLI triggers stages (the slide notes say so). Screenshots exist in `deck/assets/` |
| 7 | Architecture, independent path B | Mostly accurate; "never imports path A code" overbroad (renderer palette and `scenario.check_clean_invariants` are imported) |
| 8 | Technologies | 859 tests collected (confirmed), mutation "32 to 34 kinds" confirmed, models list matches run_meta |
| 9 | Cost | "~15 s ... on one CPU" false (187 CPU-seconds); "$0 paid credit", "$0.20 OpenRouter" NOT VERIFIED; "~3 min for 859 tests" NOT VERIFIED (my 369-test subset took about 2 min) |
| 10 | Deliverables and (a)(b)(c) | See A1 and A2; video link missing |
| 11 | Fault table | Matches TECH s2 and the visual_dependence labels |
| 12 | Variation | Counts confirmed (152/144, 80/72, difficulty 1-5); "4 themes" and "no colour or layout shortcut wins" need the D-04 caveat |
| 13 | Validation | 447, 1,547, 311 confirmed from JSON/repro.json (hard rebuild not re-run by me); "859 offline tests pass" NOT VERIFIED here |
| 14 | Protocol, scoring | Confirmed (weights, conditions, 6 models) |
| 15 | Results table and notes | All 6 rows, both tiers, text layer, question-only, baselines confirmed from scores.jsonl; "separates model families" over-reads (D-15) |
| 16 | Remove the picture | 0 of 16 for label gap and legend swap confirmed (both models); chart image not inspected |
| 17 | Reading vs auditing | Probe/audit splits confirmed; "72 of 72" for Flash-Lite includes 3 unparseable loops (D-07) |
| 18 | Limits and fixes | Accurate; the 270-task Sonnet repair cannot be re-checked because the first pass is not retained |
| 19 | Criteria mapping | Slide numbers point to the right slides; wording issues per A4 |
| 20 | Thank you | Template slide |

## C. Coverage gaps, ranked
1. Video (D-01b) and human review (D-01): two named evidence items with nothing behind them.
2. Requirement (a) wording (D-02): rewrite README line 20, slide 10 and TECH s5 to match the measured 42% visual-only share.
3. Environment pinning (D-03) and Docker test coverage (D-08).
4. Small factual fixes: slide 6 "triggering", slide 9 timing, slide 7 "never imports", D-06, D-07, D-12.
