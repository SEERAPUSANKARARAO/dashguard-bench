# 03b. Dataset, validation and deck-claim findings

Audit agent 03. Date 2026-12-06. Repo was read-only. All re-computation was done from raw artefacts (`runs/{full,hard}/dataset/*`, `validation_mutation.json`, `repro.json`, `human_review/review.csv`) or on a scratch copy of `dashguard/` and `tests/` (no `.env` copied, no Docker, no model/API call, no test run). Model accuracy was NOT recomputed (audit agent 02); `metrics.json` was only read to compare with the deck. Machine-readable numbers: `AUDIT/dataset_stats.json`. Claim-by-claim table: `AUDIT/03_PRESENTATION_CLAIM_AUDIT.csv` (135 rows: 94 Verified, 19 Misleading, 18 Not verified, 2 Failed, 2 Not completed).

## 0. What checked out (no P0 found)

| Claim | Measured | Method |
|---|---|---|
| 296 standard = 152 audit + 144 probe; 151 hard = 103 + 48; 447 total | exact; 447 unique opaque task ids | `tasks.jsonl` |
| 193 + 118 = 311 images, all exist, sha256 equals `render_meta.image_sha256`, no orphans, no exact duplicates, none shared between tiers | 311 distinct sha256 | file hashes |
| 80 faulty / 72 clean audits; 16 per fault type (12 base + 4 restyled); answer vs fault record disagreements 0 | exact | `tasks.jsonl` |
| 12 probe templates, 5 fault types, 3 domains | exact in both tiers | `tasks.jsonl` |
| Every task has a validation record; all 447 pass; manifest rejected = 0, build errors = 0 | 10 checks per record (8 error-level + 2 warn-level) | `validation/*.json` |
| Mutation test 779/779 (32 kinds) and 768/768 (34 kinds), 0 survivors, 0 baseline rejections | re-ran both suites in scratch with current code: JSON identical to the frozen files | `dashguard mutation` |
| Rebuild byte-identical | rebuilt both tiers in scratch: `tasks.jsonl`, all images, specs, render_meta, validation records, blind pack, manifest identical (also with `--workers 1`); fresh seed 777 builds 296 validated tasks, 0 rejected | `dashguard build` |
| "No task, image or answer was edited by hand" | a hand edit would break the byte equality above | rebuild |
| Blind pack: keys only `task_id,image,question,answer_kind,options`; ids opaque; order shuffled; images byte-equal to dataset; 0 leak-regex hits | exact | `blind/` |
| 859 tests | `pytest --collect-only` on the scratch copy collects 859 (static: 44 files, 540 `def test_`, 46 `parametrize`). Pass/fail NOT run | collect-only |
| Model-response image hashes | all 3,872 image-condition response rows (2,664 full + 1,208 hard, incl. baselines) carry an `image_sha256` equal to the blind image | `responses.jsonl` |
| Deck table/chart accuracy numbers | match `metrics.json` to rounding (see CSV S15-S17) | read only |

## 1. Findings

### F-01 (P1) Human review is not done: 0 of 100 verdicts, yet slides 10/13/19 cite the sheets as validation evidence
- Inspected: `runs/full/human_review/review.csv` (60 rows), `runs/hard/human_review/review.csv` (40 rows).
- Expected: Validation-evidence deliverable and `CLAUDE.md` plan call for human review of 50-100 tasks.
- Observed: all three verdict columns (`question_clear`, `evidence_sufficient`, `answer_correct`) and `notes` are empty in all 100 rows. The reference answer is shown next to the question in the sheet (reviewer sees the key first). Slide 19 lists "review sheets for 100 tasks" in the Accuracy and validation row; slide 10 lists "human-review sheets (60 + 40 tasks)"; slide 13 notes say verdicts are for the team to record (honest, but only in the notes).
- Severity: P1 (a 25% criterion row cites an artefact that has no results).
- Correction: complete and commit at least the 40 hard-tier or 60 standard rows before submitting and report the agreement rate, or reword to "sheets prepared; review pending" and remove it from the evidence column on slide 19.

### F-02 (P1) "4 themes, 3 complexity levels, no colour or layout shortcut wins" is not true of the frozen standard tier
- Inspected: `tasks.jsonl` cross-tabs; `dashguard/pipeline.py:plan_groups`.
- Observed (standard, tasks): theme light 142, contrast 141, **dark 7, warm 6**. Dark and warm appear only in the 20 restyled twins (all 20 are **manufacturing**; retail/logistics have no restyled twin). In the audit set every dark (7) and warm (6) audit is faulty (0 clean). Complexity: level 1 exists only on 12 clean base images (6 audits, all clean); every faulty audit is complexity 2 or 3. Manufacturing audits are 40 faulty / 24 clean; retail and logistics 20 / 24. Probes use only light/contrast. Hard tier: balanced themes (27-34 images each) but complexity 3 only, 8 widgets everywhere.
- Cause: `plan_groups` standard branch: `dom_i, theme_i = i, i + idx` and `restyle = (i % 3 == 0)`, so restyle always lands on domain index 0; the code comment itself says the frozen plan "only uses 2 of the 4 themes". The docs (`TECHNICAL_EXPLANATION.md` s2) and slides 4/12/19 do not.
- Consequences: a theme or size cue is perfectly predictive for 19 of 152 standard audits; the irrelevant-change invariance metric rests on 20 pairs, all one domain (hard: 15 pairs over three domains).
- Severity: P1 for the Meaningful variation (20%) criterion and for the slide-12 sentence "No colour or layout shortcut wins".
- Correction: do not regenerate (results are tied to this set). Reword slides 4/12/19 and docs: "4 themes: 2 in the standard base set, all 4 in the hard tier; restyle pairs are manufacturing-only in the standard tier; complexity 1 is clean-only", and lead with the hard tier as the balanced one.

### F-03 (P1) Requirement (a), "every task needs vision", is not met by the project's own labels; wording overstates
- Inspected: `visual_dependence` in `tasks.jsonl`; `metrics.json` text_layer / question_only runs (read only).
- Observed (standard, 296 tasks): visual 123 (41.6%), mixed 106, text 67 (22.6%). Text layer, Sonnet: table_lookup 14/14, table_argmax 12/12, table_count_above 15/15, read_kpi 10/10, status_colour_of 5/5, status_count 13/13, value_mismatch 16/16, blank_panel 16/16. Overall text layer 65.2% (Haiku) / 62.2% (Sonnet). Even tasks labelled `visual` are solved at 26/123 (Haiku) and 42/123 (Sonnet) from text. The `visual_dependence` validator check is warn-only and reports "nothing to confirm" for 173 of 296 tasks. `README.md:20` says "Every task needs vision (official requirement)"; slides 3/10/16 say text-only runs "collapse".
- What is solid: the three pixel-only audit families (label vs bar height 0/16, legend swap 0/16 without the image for both models; status 0/16 Haiku, 7/16 Sonnet). Question-only does collapse (19-21%).
- Severity: P1 (a judge reading the official requirement will test this).
- Correction: replace "every task needs vision" with the measured split (123 visual / 106 mixed / 67 text) and "the 48 pixel-only audits"; change "collapse" to "drops from 98-100% to 62-65% with the printed text and to 19-21% with the question only". The deck's own honest limit ("text layer is cleaner than real OCR") should sit next to it.

### F-04 (P1) The "re-derived from pixels" independence claim holds for geometry/colour facts, not for printed-text facts
- Inspected: `dashguard/validate/_text.py`, `checks.py` (`layout_legibility`, `meta_consistency`), `validate/README.md`, `test_independence.py`.
- Observed: the text half of the re-derivation reads `RenderMeta.texts`, which the renderer (path A) writes; no step OCRs or glyph-matches the PNG against those strings (legibility checks box height, contrast and ink presence only; `meta_consistency` covers axes/bars/lights/swatches, not text). Affected truth: value_mismatch audits (27 across tiers), the text cue of blank_panel, 65 text probes (51 + 14) and the 18+8 status probes that are answered from printed value and rule. `checks.py` also imports `dashguard.scenario.check_clean_invariants` (generator code) for `spec_valid`, and `validate_task` receives the spec and fault record, so "never imports path A code" (slide 7) is true only for the five re-derivation modules. `TECHNICAL_EXPLANATION.md` says "rendered text layer" and lists "text layer generated by our renderer" as a limit; slides 2, 7, 19 and README say "re-derived independently from the rendered pixels".
- Severity: P1 (central validity claim; affects roughly a third of tasks).
- Correction: state it precisely on slides 2/7: "geometry and colour answers are re-measured from the PNG; printed-text answers are re-derived from the renderer's own text record (no OCR cross-check)". Optional if time: add a cheap check that rendered text boxes contain ink in the expected glyph widths (already partly there) and say it is not OCR.

### F-05 (P2) "~15 s to build 296 validated tasks on one CPU" is false; "~15 s" holds only with several idle cores
- Measured on a 14-core machine under load (load avg 10-19): standard build, 8 workers: 58 s wall (244 s CPU); `--workers 1`: 117 s wall (112 s CPU); hard tier 8 workers: 16 s wall (93 s CPU); fresh seed 777, 8 workers: 28 s wall. README says "~15 s" without "one CPU"; slide 9 says "on one CPU".
- Correction: slide 9: "~15 to 60 s on 8 cores (about 2 min on one core)".

### F-06 (P2) Cross-environment byte-identity and Docker scope are unverified
- Observed: `pyproject.toml` has only lower bounds (`matplotlib>=3.8`, `numpy>=1.26`, ...); the Dockerfile is `python:3.11-slim` with no pins; the frozen sets were built with Python 3.13.9 / matplotlib 3.10.6 / numpy 2.3.5 (`manifest.json` versions). `repro` was only ever run on the build machine. `make demo` (the container CMD) builds a 51-task smoke set (`runs/demo`), never the frozen 296/151, and runs no pytest. Slide 10 says docker "builds, validates, tests and reports"; no USER directive exists (non-root works only with `--user`).
- Not verified (Docker forbidden here). Severity P2 (P1 if `repro` differs in the image).
- Correction: before submitting, run `docker run ... python3 -m dashguard repro --out runs/full` inside the image, or add a constraints file pinning matplotlib/numpy/pillow; reword slide 10 to drop "tests" or add `make test` to the demo.

### F-07 (P2) Mutation test: strong but narrower than "1,547 corrupted tasks, 32-34 kinds" suggests
- Observed: `validate/mutate.py` registry has 27 mutators + `missed_fault[...]` x5 + 2 hard-only, so 32 and 34 "kinds" count 5 parametrisations of one mutator and 3 hash-fixed variants; about 25 distinct ideas. 15 of the 32 kinds are answer/record corruptions (wrong option, flipped bool, wrong fault type, swapped answers, renamed title) that any independent re-derivation catches by construction; 8 tamper pixels/specs/meta (3 of them with repaired hashes); 9 re-render a genuinely broken dashboard. Mutants are capped at 30 per kind (12 for re-render kinds), so 779 are drawn from the same ~300 tasks. `caught_by` shows `blind_safety` as first-failing check for 0 mutants (no mutator targets it). Per `TECHNICAL_EXPLANATION.md` s5 the validator was hardened against earlier survivors (98.5% then 99.5% of 376 mutants) and the mutator was changed after a survivor, so 100% is a development-set figure (the doc also reports 798/798 on two fresh dev sets). No mutation of the generator/renderer itself (a renderer bug that mislabels both image and meta consistently would pass).
- Severity: P2. Correction: say "about 25 distinct mutation types, 1,547 sampled mutants", and keep the "fresh dev sets" sentence on the slide.

### F-08 (P2) Probe family: guessable and text-solvable items, tiny per-template n
- Observed: `bar_compare` answers are 9 False / 4 True (69% False) on standard; question-only Haiku gets 10/13, Sonnet 7/13 on it. Per-template counts: standard 5-18, hard 1-8 (`line_peak` n=1, `bar_read_value` n=3). 69 of 144 standard probes (51 text + 18 status 'mixed') are solved 100% from the text layer by both models.
- Severity: P2. Correction: do not quote per-template accuracies; drop or rebalance only if regenerating (not advised).

### F-09 (P2) Effective sample size: 447 tasks come from 120 independent scenarios
- Observed: 72 (standard) + 48 (hard) scenario groups. 60 clean twins share spec content with their faulty base except 1-3 fields; faulty vs clean twin images differ in a median 0.04% of pixels (max 9.8%). Only 12 distinct (domain, title) pairs per tier, but 72 and 44 distinct layouts and no duplicate scenario content, so variation in layout and data is real. All images are 1600x1000. Wilson intervals treat tasks as independent.
- Severity: P2 (disclose). Correction: add one sentence "447 tasks, 120 scenarios, 311 images" to slide 12/15 footnote.

### F-10 (P2) Claude-model isolation is not verifiable
- Observed: `claude_cli.py` runs each call in a fresh temp dir with `--tools Read --allowedTools Read`; the Read tool is not path-restricted and no transcripts are kept. Evidence against answer-key reads: max input tokens 14.6k (median 7.5k) vs a 474 KB `tasks.jsonl`.
- Severity: P2 (cannot be proven or refuted from artefacts). Correction: state it as a residual limit in docs.

### F-11 (P3) Parse failures and slide-internal count mismatch
- Gemini 2.5 Flash 2, Flash-Lite 3 (standard) and 3 (hard) truncated JSON replies are scored wrong ("format_error"); `metrics.json` counts the truncated clean-audit replies as false alarms, so slide 17 shows "Flash-Lite 72 of 72" and "64 of 69 false alarms" together (parsed false alarms 64 / 69 / 68 for Flash / Flash-Lite / Llama vs metric 65 / 72 / 68). README and slide 15 say "0 API errors" (true) but not the parse failures. Haiku has one false alarm on the hard tier (1/48); slide 17's "no Claude image run raises a false alarm on the 72 clean dashboards" is about the standard tier only.
- Correction: one footnote.

### F-12 (P3) Stale or conflicting documentation
- `docs/TECHNICAL_EXPLANATION.md` s6 says "820 tests pass"; README/deck say 859. `CLAUDE.md` s0b names `deck/DashGuard_Bench_Final.pptx` (14 slides) as the final deck and says not to submit two; the audited file `deck/DashGuard_Bench_Innodata_Template.pptx` (20 slides, newest, 6 Dec 18:42) is not mentioned there. Decide which one is submitted.

### F-13 (P3) No audit trail for the data-correction and the dropped runs
- The 270 Sonnet no-image tasks were re-run (timestamps: 116 rows at 2026-12-05T20:25-20:29Z in the text-layer run, 154 at 20:29-20:33Z in the question-only run, rest from the first pass), which supports the counts on slide 18. The original failed rows (37.2% / 9.5%) and the incomplete Groq/Llama-hard/Mistral runs are not preserved in the repo, so those two statements cannot be verified.

### F-14 (P3) Protocol confound across model families
- Claude: Claude Code harness, Read tool, temperature unset (-1). Gemini: direct image, temperature 0.0. Llama (OpenRouter): max_tokens 2048 vs 8192 elsewhere. Slide 15 notes already say it is a protocol, not a family ranking.

## 2. Deck claims that FAILED or are Misleading (full list in the CSV)
- Failed: slide 9 "~15 s ... on one CPU" (117 s on one worker); README.md:20 "Every task needs vision".
- Misleading: slide 2/7 (pixel independence incl. text), slide 3/10/16 ("collapse"), slides 4/12/19 (4 themes, 3 levels, no shortcut), slide 10 row 1 ("tests" in Docker run), slides 10/19 (review sheets as evidence), slide 11 (blank panel "Partly", status "Yes"), slide 15 footnote (parse failures), slide 17 (72 of 72 vs 64 of 69).

## 3. Not verified by this audit
AWS blog figures (802 / <1% / 72 h, external); $0 paid credit and $0.20 OpenRouter usage; "~3 min" test run and test pass/fail; Docker build/run, non-root exit 0 and `repro` inside the image; the historic development events (3.4% text leak, hidden marker, 2,418-task calibration); original 37.2% / 9.5% figures; that Claude calls never read files outside their temp dir; team membership; model accuracy recomputation (audit agent 02).
