# 01 Project discovery (audit phases 1 and 2a)

Auditor stance: try to falsify. Nothing below is copied from README, CLAUDE.md or the deck unless I re-checked it against code or an artefact. Anything I could not check is marked NOT VERIFIED.

Scope and method (all read-only on the repo):
- Read the code layout, `Makefile`, `Dockerfile`, `pyproject.toml`, README, the four docs, the three `reference/` requirement files.
- Recomputed every headline accuracy from `runs/*/results/*/scores.jsonl` (not from `metrics.json`) and checked `responses.jsonl` / `run_meta.json` for errors, parse failures, settings.
- Re-derived dataset facts (counts, balance, themes, validation reports, blind pack) straight from `runs/*/dataset/`.
- Made a scratch copy of `dashguard/ tests/ docs/ app/ pyproject.toml Makefile README.md` (no `.env`, no `runs/`) under `/tmp/claude-679843673/s/798929582468/scratchpad/inventory/copy`, and there: (a) ran 369 tests (235 + 134, listed below, all passed), (b) ran `python3 -m dashguard build --out <scratch>` for the standard tier and compared with `runs/full`.
- `pytest --collect-only` in the repo (cache and bytecode writes disabled): **859 tests collected**.
- Not done by me (lead's job): Docker build/run, the full 859-test run, `repro`, `mutation` CLI re-runs, launching the Console or Streamlit server.

Tests I ran in the scratch copy (all passed): tests/validate/{test_independence,test_blind,test_review,test_helpers,test_mutation,test_calibration,test_robustness,test_audit_probes}.py, tests/eval/{test_scoring,test_parsing,test_prompts}.py, tests/tiers/, tests/render/test_determinism.py, tests/report/{test_report_app,test_web_server,test_web_api}.py.

## 1. Headline verification (what I personally reproduced)

| Claim | Where claimed | My check | Result |
|---|---|---|---|
| Standard dataset: 296 tasks, 152 audit (80 faulty, 72 clean), 144 probe, 193 images | README, CLAUDE.md, deck | `runs/full/dataset/tasks.jsonl`, `images/` | Confirmed. 16 faulty audits per fault type, 12 probe types |
| Hard dataset: 151 tasks (103 audit: 55 faulty / 48 clean, 48 probe), 118 images | TECH s8, deck | same for `runs/hard` | Confirmed (11 faulty per type) |
| 0 rejected by validation; 8 checks per task | TECH s4 | `dataset/validation/*.json`: 296/296 and 151/151 `passed: true`; each has 10 checks, 8 severity=error, 2 (`meta_consistency`, `visual_dependence`) severity=warn | Confirmed ("8 checks" = the 8 error-level ones) |
| Mutation 779/779 (32 kinds), 768/768 (34 kinds) | README, deck "1,547" | `runs/*/validation_mutation.json` (`n_mutants`, `n_caught`, `n_kinds`, `survivors: []`) | Confirmed from the JSON. I did not re-run the CLI. tests/validate/test_mutation.py passed |
| Rebuild byte-identical | README "Same seed, same bytes" | Fresh `build` in scratch: tasks.jsonl sha256 `61949390b503...` equal to `runs/full`; 193/193 PNG hashes equal; blind questions identical | Confirmed, **on this machine/environment only** (Python 3.13.9, matplotlib 3.10.6, numpy 2.3.5) |
| Build takes about 15 s | README, deck slides 3 and 9 ("on one CPU") | Same build: 29.4 s wall, 187 s user CPU, 14 cores | Not reproduced (finding D-11) |
| Image accuracy: Haiku 98.3, Sonnet 100, Opus 100 (standard); 97.4/100/100 (hard) | README, deck | scores.jsonl: 291/296, 296/296, 296/296; 147/151, 151/151, 151/151 | Confirmed |
| Text layer Haiku 65.2 / Sonnet 62.2; question-only 19.3 / 21.3 | README | 193/296, 184/296; 57/296, 63/296. Hard text layer 101/151 (66.9), 88/151 (58.3) | Confirmed |
| Gemini 2.5 Flash 61.5/49.0, Flash-Lite 60.1/47.0, Llama-4-Scout 43.2 | README | 182/296, 74/151; 178/296, 71/151; 128/296 | Confirmed |
| Probe 97.9/95.8/84.0 vs audit 27.0/26.3/4.6 | README, deck slide 17 | probes 141/138/121 of 144; audits 41/40/7 of 152 | Confirmed |
| Baselines 29 / 20 / 13 % | README | 86, 60, 38 of 296 = 29.1, 20.3, 12.8 | Confirmed (hard: 36.4, 20.5, 8.6) |
| 0 API errors, 0 parse failures in all Claude runs; 0 errors Gemini/Llama | TECH s7 | `responses.jsonl` error field and `run_meta.json`: n_errors 0 everywhere; parse failures 0 for Claude, Gemini 2+3 (standard), 0+3 (hard), Llama 0 | Confirmed |
| Haiku errors: 9 in 447 = 5 missed faults + 3 table row-extremum + 1 false alarm | TECH s8, deck slide 17 | error categories: standard {missed_fault 3, wrong_value 2}, hard {missed_fault 2, wrong_value 1, false_alarm 1} | Confirmed (that the 3 wrong_value are table_argmax: NOT VERIFIED) |
| Pixel-only faults 0/16 without image (label gap, legend swap), status 0/16 Haiku, 7/16 Sonnet; question-only 0/80 faulty | TECH s5 | per-fault counts from scores.jsonl | Confirmed |
| Sonnet text-layer repair (116 + 154 failed calls re-run) | CLAUDE.md, DECLARATIONS | current `responses.jsonl` has 0 error rows; run_meta first/last started span 5 Dec 02:40-20:33 UTC | Consistent with a resumed run; the original failed first pass is not retained, so the 37.2%/9.5% history is NOT VERIFIED |
| Calibration "2,418 fresh tasks, 0 false rejections" | TECH s4, validate/README | tests/validate/test_calibration.py passed on its own (smaller) sample | The 2,418 figure NOT VERIFIED |
| No secrets in tree | CLAUDE.md | regex grep for AIza/sk-/gsk_/sk-ant- outside `.env`: no hits; `.env` is mode 600 and in `.gitignore` and `.dockerignore`. I did not read `.env` | OK |

## 2. Component inventory

Full table with evidence: `AUDIT/PROJECT_COMPONENT_STATUS.csv` (47 rows: 27 Implemented and verified, 9 with defects, 6 not verified, 2 Missing, 1 Partial, 2 Not applicable). Summary:

| Component | Status | One-line evidence |
|---|---|---|
| scenario, faults, probes, truth, renderer, validator, mutation suite, report, Console, Streamlit, pipeline, CLI, tiers | Implemented and verified | artefacts, tests I ran, independent rebuild |
| build plan (`pipeline.plan_groups`) | Implemented with defects | standard tier base specs use 2 of 4 themes (D-04) |
| audit task builder + scoring | Implemented with defects | legend_swap element ambiguity (D-05) |
| `claude_cli` provider | Implemented with defects | isolation not enforced beyond cwd + tool whitelist; tool use not logged (D-10) |
| pyproject / packaging | Implemented with defects | no pinned versions, httpx undeclared for tests (D-03) |
| README, TECHNICAL_EXPLANATION, DECLARATIONS, deck | Implemented with defects | see s4 and 02_REQUIREMENT_TRACEABILITY.md |
| Dockerfile, Makefile, envfile, DEMO_SCRIPT, deck build scripts | Implemented but not verified | lead runs Docker; I only read them |
| Anthropic / OpenAI / Groq providers | Implemented but not verified | no live run, fakes only (documented) |
| Human review verdicts | Missing | 0 of 100 recorded (D-01) |
| Walkthrough video | Missing | no file, link "to be added" (D-01b) |
| `runs/demo` | Partially implemented | dataset + mutation JSON only |
| `runs/probe`, superseded decks | Not applicable | development leftovers / superseded |

### CLI and quick-start consistency
`python3 -m dashguard --help` lists build, mutation, review-sheet, eval, score, export-prompts, import-answers, baselines, repro, report, serve. Every command and flag in README (quick start, "Evaluating a model", `--condition`, `--tier hard`, `--smoke` via Makefile, `--limit` in DEMO_SCRIPT) exists in `dashguard/cli.py:198-269`. `--provider` accepts anthropic|openai|gemini|groq|openrouter|claude_cli|mock|file as README says. `score` exists but is undocumented in README (cosmetic).
Makefile targets (`test`, `demo`, `console`, `dataset`, `dataset-hard`, `docker-build`, `docker-demo`) call only existing subcommands. Dockerfile `CMD ["make","demo"]` matches README ("tiny end-to-end demo -> runs/demo/report/index.html"). README `docker run --user ... -v $PWD/runs:/app/runs` matches `docker-demo`. Python: Docker uses 3.11, frozen data was built with 3.13.9, `requires-python >=3.10`.

## 3. Findings

Severity: P0 invalidates a major claim or benchmark integrity; P1 materially weakens a judging criterion or reproducibility; P2 quality; P3 optional. **No P0 found.**

### P1

**D-01 Human review has not happened (validation evidence gap).**
Inspected `runs/full/human_review/review.csv` (60 rows) and `runs/hard/human_review/review.csv` (40 rows). Expected: verdicts for 50-100 tasks (CLAUDE.md s4 lists human review as validation evidence). Observed: `question_clear(y/n)`, `evidence_sufficient(y/n)`, `answer_correct(y/n)` and `notes` are empty in 100 of 100 rows. `runs/full/report/report.md:346` says "Verdicts recorded: 0 of 60". Deck slides 10, 13, 19 say "review sheets (60 + 40 tasks)", which is accurate but a judge will read it as review evidence. Fix: have the team fill at least the 60-row sheet before submitting and regenerate the report, or keep the wording strictly "sheets prepared, review pending".

**D-01b Walkthrough video (required deliverable 5) does not exist.**
`find . -iname '*.mp4' -o -iname '*.webm' -o -iname '*.mov' -o -iname '*.mkv'` returns nothing; deck slide 10 says "Link: to be added at submission". Script exists (`docs/DEMO_SCRIPT.md`, all its commands exist). Fix: record and add the link.

**D-02 "Every task needs vision" is contradicted by the project's own data (requirement (a)).**
README line 20: "**Every task needs vision** (official requirement)". Deck slide 10 (a): "Text-only runs collapse". Observed in `tasks.jsonl` labels (standard): audit visual 48 / mixed 88 / text 16, probe visual 75 / text 51 / mixed 18, so only 123 of 296 tasks (42%) are labelled visual. Text-layer accuracy overall is 65.2% (Haiku) and 62.2% (Sonnet); at least one of the two text-only runs solved 111 of 152 audits (72 clean audits are solved by saying "consistent") and 113 of 144 probes (78%). Among the 80 faulty audits, 39 were solved by at least one text-only run; value_mismatch 16/16 and blank_panel 15-16/16 are solved from text alone. On the 123 visual-labelled tasks the text layer scores 21.1% (Haiku) and 34.1% (Sonnet), question-only 17.9% / 14.6%, image 98.4% / 100%, so the labelled-visual subset does behave visually, but 58% of tasks do not. TECH s5 also understates this ("some probes are `mixed`"; 51 probes are labelled `text`). The data and labels are honest; the headline sentence is not. Fix: reword to "123 of 296 tasks (48 audits + 75 probes) are visual-only and text-only models score 14-34% on them (chance-level); the rest are mixed/text and are reported separately", and, if time allows, report headline accuracy on the visual-only subset too (the per-subset numbers are already in `metrics.json`).

**D-03 Repeatability claim ("same seed, same bytes") is proven only inside one unpinned environment.**
`pyproject.toml` has lower bounds only, no lock/constraints file; `Dockerfile` runs `pip install -e ".[models,demo,web,dev]"` on python:3.11-slim at build time. `runs/full/dataset/manifest.json` records Python 3.13.9, matplotlib 3.10.6, numpy 2.3.5, pydantic 2.12.4. My rebuild reproduced everything on that same stack. Matplotlib/freetype/Pillow upgrades can change PNG bytes and text-box metrics, which would break `repro` against the frozen `runs/full` and possibly validator margins. Observed in container: NOT VERIFIED. Severity depends on the lead's Docker run: if `docker run ... python3 -m dashguard repro --out runs/full` reports `identical: true`, downgrade to P2 (pin anyway). Fix: pin matplotlib/numpy/pillow/pydantic (constraints file used by the Dockerfile) to the manifest versions.

### P2

**D-04 Standard tier uses 2 of 4 themes.** `pipeline.py:46` (comment: "with 12 groups per type it only uses 2 of the 4 themes"): standard base specs are only light or contrast. Manifest `by_theme` {contrast 141, light 142, dark 7, warm 6} over tasks (specs: 92/88/7/6 of 193). Dark/warm appear only as restyled twins of faulty bases, so in the standard tier all 20 dark/warm audits are faulty (theme shortcut, tiny). README, TECH s2 and deck slide 12 say "4 themes" without caveat (ARCHITECTURE.md does state it; hard tier is balanced 36-40 per theme). Fix: add the caveat to README/TECH/slide 12; do not regenerate (results are tied to the frozen set).

**D-05 legend_swap element truth accepts one of two valid names, so wrong_element is mis-scored.** `runs/full` example: `details.swapped_names ['Rail','Sea']`, `answer.faulty_element 'Sea'`. Sonnet/Opus: 9-10 of 16 standard and 9-10 of 11 hard legend_swap audits named the other swapped series, scored element-wrong (metrics key `wrong_element_on_correct` = 10 for Opus standard). `correct` ignores element (scoring.py:120), so accuracy is unaffected, but partial `score`, the `wrong_element` category and any "localisation" reading below widget level are misleading, and the "100%" headline includes these audits. Fix: document it; if rescoring, accept both swapped names in the scorer (answers file unchanged).

**D-06 Stale or contradictory documentation.** TECH s8 "820 tests pass" vs 859 collected (README, CLAUDE.md, deck say 859). DECLARATIONS s2 last paragraph: "Providers for the Anthropic, OpenAI and Gemini APIs ... were not run" contradicts its own Gemini rows (Gemini was run). TECH s2/s5 "4 themes" (D-04). DECLARATIONS does not list the deck tooling (python-pptx, Chrome PDF render) although it lists Playwright for screenshots.

**D-07 "False alarms" on clean dashboards include unparseable outputs.** README/TECH/deck: Gemini 2.5 Flash "65 of 72", Flash-Lite "72 of 72", Llama "68 of 72". scores.jsonl: false_alarm 64 / 69 / 68, plus format_error 1 / 3 / 0 on clean audits. The 3 Flash-Lite "format errors" are degenerate repetition loops that ended at max tokens (output_tokens 8188 of 8192, no final answer). TECH s7 uses both "72" and "69" for Flash-Lite. Fix: say "64 / 69 / 68 parsed false alarms, plus 1 / 3 / 0 unparseable".

**D-08 Docker image cannot run the whole test suite.** `Dockerfile` copies `pyproject.toml, dashguard, tests, Makefile, README.md, docs` but not `app/`; `tests/report/test_report_app.py:11` loads `app/streamlit_app.py` (streamlit is installed via the demo extra, so `importorskip` will not skip). `make demo` (the CMD) does not run pytest, so the default judge path is unaffected. Inferred from the Dockerfile, NOT RUN. Fix: `COPY app ./app`, or have the test skip when the file is missing.

**D-09 Settings differ across evaluated models.** Llama-4-Scout ran with `max_tokens` 2048, the other API runs 8192 (`run_meta.json`); Claude ran with temperature unset, API models at 0. Documented in part (TECH s10), but the Llama row is described as "same prompt and settings".

**D-10 `claude_cli` isolation is conventional, not enforced; tool use not logged.** `dashguard/eval/claude_cli.py:91-99`: fresh temp cwd, `--tools Read --allowedTools Read`, `--setting-sources local`. The Read tool is not path-restricted (absolute paths work), `num_turns`/tool names are captured in `ProviderResult.meta` but not persisted to `responses.jsonl`. Input tokens: image runs median 7.5k, max 14.6k (Sonnet) / 12.4-13.0k (Opus); question-only runs median 1.6k (so no ambient memory file was loaded). I found no sign of leakage, but with Sonnet and Opus at 447/447 a reviewer could ask. Fix: state it as a limitation (TECH s10 partly does); if a spare run is possible, log turns.

**D-11 Timing claim not reproduced.** Deck slide 9 "~15 s to build 296 validated tasks on one CPU", slide 3 "about 15 seconds", README "~15 s". Measured: 29.4 s wall on 14 cores, 187 s CPU. Fix: "about 30 s on 14 cores (about 3 CPU-minutes)".

**D-12 Hard-tier value_mismatch "60% digit transpositions".** TECH s8 knob table says 60%; that is the generation attempt share. In `runs/hard`, 2 of 8 unique value_mismatch corruptions are transpositions (25%); ARCHITECTURE.md says "2 of the 13". Fix: align TECH with ARCHITECTURE.

**D-13 Clean controls are not independent.** 60 of the 72 standard clean audits are clean twins of faulty bases (12 are independent clean dashboards); Wilson intervals over tasks (for example clean FPR 0/72, CI 0-5%) assume independence. Disclose as a caveat.

**D-14 Slide 10 wording.** "docker build, then docker run, builds, validates, tests and reports end to end": the CMD (`make demo`) runs build, mutation test, baselines, a mock eval and the report; it does not run pytest.

**D-15 "Frontier" and cross-family comparison are confounded by harness.** Statement asks for frontier multimodal models. Evaluated: three Claude 5.5 models via the Claude Code agent harness (image through the Read tool, Claude Code framing, temperature unset) and two small Gemini models plus Llama-4-Scout through plain API image blocks. Deck slide 15 says the benchmark "cleanly separates model families" and "98 to 100% for Claude, 43 to 61% for the others"; the gap is partly route and size, not only family. TECH s10 states "claims about frontier models mean the models listed", which is the honest framing; the slide wording is stronger. No GPT-class or Gemini Pro-class model was run.

**D-16 Submission hygiene.** Superseded decks `DashGuard_Bench_Final.*` and `DashGuard_Bench_Submission.*` sit next to the real one; `runs/probe` (dev set with mock results folders) and `runs/demo` (partial) are in `runs/`; caches (`.pytest_cache`, `.ruff_cache`, `deck/__pycache__`) and a local `.env` exist in the working tree. Deck slide 1 team name is the placeholder "DashGuard Bench" (CLAUDE.md says so); team-member names on slides 1 and 19 are NOT VERIFIED by me.

### P3
- ARCHITECTURE says "min rendered font >= 11 px"; the validator accepts text boxes of height >= 8 px (`validate/checks.py:38`, comment: cap height of an 11.5 px font). Consistent in spirit, different wording.
- Mutation catch rate 100% was reached after survivors were closed by adding checks (TECH s4 says so); it is regression evidence from team-authored mutators.
- Blind ids are deterministic (`pipeline.py:111,228`, empty salt); harmless for model-facing use.
- `score` CLI command undocumented; `runs/demo` has no report.

## 4. Cross-document consistency

| Item | README | CLAUDE.md (on disk) | TECHNICAL_EXPLANATION | DECLARATIONS | ARCHITECTURE | DEMO_SCRIPT | Verified value |
|---|---|---|---|---|---|---|---|
| tests | 859 | 859 | **820** (s8) | n/a | n/a | n/a | 859 collected |
| standard mutants | 779 / 32 kinds | 779 | 779 / 32 | n/a | n/a | 779 / 32 | 779 / 32 |
| hard mutants | n/a | 768 / 34 | 768 / 34 | n/a | 768 / 34 | n/a | 768 / 34 |
| Gemini run? | yes | yes | yes | yes in table, **"not run"** in last paragraph | n/a | n/a | run (full coverage) |
| themes | "4 themes" | n/a | "4 themes" | n/a | states 2 of 4 base themes | n/a | 2 of 4 base (standard) |
| deck to submit | not mentioned | Innodata_Template deck (20 slides) | n/a | n/a | n/a | n/a | newest file is the template deck (18:42 6 Dec); Final.pptx 02:52 |
| hard transpositions | n/a | n/a | 60% | n/a | 2 of 13 | n/a | 2 of 8 unique |
| Flash-Lite clean flagged | 72 of 72 | 72 | 72 and 69 | n/a | n/a | n/a | 69 parsed + 3 unparseable |
| "every task needs vision" | yes | partly (s4 warns) | s5 measures it | n/a | n/a | n/a | 123/296 visual-only |

Note: the CLAUDE.md copy injected into the audit session describes the 14-slide Final deck as final; the on-disk CLAUDE.md (sha256 matches `AUDIT/00_EVIDENCE_BASELINE.sha256`) says the 20-slide template deck is final. I audited the on-disk files.

## 5. Not verified
Docker build/run and non-root exit; full-suite pass (859); container `repro`; hard-tier rebuild; mutation CLI re-run; the 2,418-task calibration and 798/798 development-set mutation claims; the Console and Streamlit apps running live; claims about live Anthropic/OpenAI/Groq providers; the pre-repair 37.2%/9.5% figures; team member names; whether the 3 Haiku `wrong_value` errors are table_argmax; the chat transcript and all external citations (author names flagged in CLAUDE.md s6).
