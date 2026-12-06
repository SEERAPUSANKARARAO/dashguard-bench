# 09. Implementation changelog

Date: 2026-12-06. Backup before any change: `/home/sankararao.seerapu/Documents/own/innodata_pre_audit_20261206.tgz` (no `.env`); checksums of every tracked file before the change: `00_EVIDENCE_BASELINE.sha256`. Pre-change copies of the two documents most edited: `logs/README.pre_audit.md`, `logs/TECHNICAL_EXPLANATION.pre_audit.md`.

Integrity check after the changes: `sha256sum -c 00_EVIDENCE_BASELINE.sha256` fails for exactly the files listed under "Source files changed" below (plus documents, the Dockerfile, `pyproject.toml`, `dashguard/report/build.py`, the four regenerated report files `runs/full/report/{index.html,report.md}` and `runs/hard/report/{index.html,report.md}`, and the six decks moved to `deck/superseded/`) and for nothing else: final run `logs/baseline_integrity_final.txt` (2,434 of 2,458 listed files unchanged; 18 changed; 6 moved). Datasets, results, validator and `reference/` are untouched: the frozen datasets, all `runs/*/results/`, the reference folder and the validator are byte-identical to the baseline.

## Source files changed

| File | Change | Test |
|---|---|---|
| `dashguard/eval/scoring.py` | New `_accepted_elements(task, truth)`; the audit element sub-score accepts either swapped series name for a `legend_swap` fault, taken from the hidden fault record (`details["swapped_names"]`). Imports `FaultType`. No other fault type changes. | `tests/eval/test_scoring.py`: `test_legend_swap_accepts_either_swapped_series`, `test_legend_swap_without_pair_record_keeps_single_element`, `test_pair_acceptance_is_legend_swap_only` |
| `dashguard/web/api.py` | Unrevealed audit cards and task detail no longer carry `evidence` or `capabilities`; they are served with the reveal, in spoiler mode and for probes. The tasks export includes `evidence` only with spoilers. | `tests/report/test_web_api.py`: `test_unrevealed_audit_hides_fault_type_correlated_fields`, `test_probe_cards_keep_their_skill_tags` |
| `dashguard/web/static/app.js` | Specimen page paints the evidence and capability tags from the payload after the reveal (container `skillTags`, `paintSkillTags`); `node --check` passes | covered by the API tests; visual check by running the server |
| `Dockerfile` | `COPY constraints.txt`; `pip install -c constraints.txt ...`; `COPY app ./app` | clean `--no-cache` build, non-root demo, full suite inside the image (861 of 864 pass there; section 3) |
| `constraints.txt` (new) | 71 pinned versions taken from `pip freeze` of the verified clean image (the earlier text said 72); two more (`httpx==0.28.1`, `httpcore==1.0.9`) added after the in-image test run, see section 3 | same |
| `pyproject.toml` | `dev` extra now includes `httpx>=0.27` (needed by `fastapi.testclient`). Pre-change copies: `logs/pyproject.pre_httpx.toml`, `logs/constraints.pre_httpx.txt` | `logs/docker_pytest_full.txt` (11 more tests collected in the image) |
| `AUDIT/new_tests_proposed/test_e_console_leakage.py` | The two strict-xfail "attack succeeded" tests (E1, E2) became ordinary regression tests after the fix (they XPASSed first, which is how the fix was confirmed) | the red-team suite |

## Results of the changes

### 1. Legend-swap element scoring
Saved responses of all 23 runs (13 standard, 10 hard, incl. baselines) were scored again by the fixed scorer into `AUDIT/runs/final_validated/<tier>/<run>/` (`tools/rescore_legend_swap.py`). The script asserts identical task sets, identical `correct` flag for every task, and changes only on legend-swap audits. Result: **0 `correct` flips**; headline accuracy unchanged. What moved (element hits among detected legend-swap audits, old to new; mean partial-credit score for legend-swap audits):

| Run | Standard element | Standard mean score | Hard element | Hard mean score |
|---|---|---|---|---|
| Claude Sonnet 5.5 image | 7/16 to 16/16 | 0.944 to 1.000 | 2/11 to 11/11 | 0.918 to 1.000 |
| Claude Opus 5.5 image | 6/16 to 14/16 | 0.938 to 0.988 | 1/11 to 11/11 | 0.909 to 1.000 |
| Claude Haiku 5.5 image | 2/16 to 8/16 | 0.913 to 0.950 | 4/10 to 7/10 | 0.855 to 0.882 |
| Gemini 3.1 Flash-Lite image | 1/16 to 4/16 | 0.563 to 0.581 | 0/11 to 0/11 | unchanged |
| Gemini 2.5 Flash, Llama-4-Scout, baselines, text-layer, question-only | unchanged | unchanged | unchanged | unchanged |

Interpretation: the earlier element score penalised models for naming the other series of the swapped pair. The change makes the sub-score measurable; it is a partial-credit and error-category correction, not an accuracy change. The frozen `runs/*/results/` keep their original scores (evidence preserved); no slide reports the element score.

### 2. Console pre-reveal hints
Leave-one-out majority predictor of the audit fault type from fields visible before the reveal (`tools/console_leak_probe.py`, `console_leak_probe.json`):

| Run | Prior | Before: capabilities + difficulty + evidence | After: difficulty only | After: difficulty + theme + domain |
|---|---|---|---|---|
| standard (152 audits) | 47.4% | 90.8% | 48.7% | 38.8% |
| hard (103 audits) | 46.6% | 92.2% | 49.5% | 17.5% |

After the fix the visible fields predict the fault type no better than the class prior. Evaluated models never saw these fields (they receive only the blind pack); the Console is a viewer.

### 3. Docker
* First rebuild produced a damaged image (no `/bin/sh`; layer export wrote almost nothing although the log said success). Log kept as `logs/docker_build_final_attempt1_broken_image.txt`; the image was removed and rebuilt with `--no-cache` (`logs/docker_build_final.txt`, exit 0). Lesson recorded: after a build, run a command in the image before trusting it.
* Verification on the rebuilt image (`logs/docker_final_series.txt`, `AUDIT/runs/final_validated/docker/`): non-root demo exit 0 (uid 679843673); two independent full-tier builds identical file by file; both validate 296 of 296 with 0 rejected (27.6 s and 28.4 s wall); `tasks.jsonl` identical to the frozen standard dataset; the 193 PNGs are not (Matplotlib 3.11.2 wheel with FreeType 2.14.3 against the conda build's FreeType 2.13.3). Same finding with a pip environment pinned to the frozen set's Matplotlib 3.10.6, NumPy and Pillow (wheel FreeType 2.6.1): 0 of 20 images identical. Pinning therefore makes the image stable over time, but cannot reproduce the frozen pixels.
* **Full test suite inside the image (`logs/docker_pytest_full.txt`, `.summary.txt`): 864 run, 861 passed, 3 failed.** The first in-image run (`logs/docker_pytest_full_v1_without_httpx.txt`) collected only 853 tests: `tests/report/test_web_server.py` (11 tests) was skipped silently because `httpx` was not in the `dev` extra. It was added and pinned, the image rebuilt (`logs/docker_build_final2.txt`, checked by running a command in it), and the suite re-run. Rebuilt image: standard tier built again gives 1,071 files identical to the earlier Docker build; non-root demo exits 0 (`logs/docker_demo_final2.txt`).
* **The 3 failures** (`test_no_text_text_overlap`, `test_sweep_no_overlap_nothing_outside_canvas_or_panel`, `test_line_points_and_end_label_colours`) assert pixel-level text geometry on test-generated specs (a stress spec; the 60-spec sweep, spec `d323`; one test render whose last line point is not located, `None` against "estimated" in the build environment). Same Matplotlib 3.10.6 passes with the conda FreeType 2.13.3 and fails two of the three with its wheel FreeType 2.6.1; the image (Matplotlib 3.11.2, FreeType 2.14.3) fails all three (`logs/test_stack_comparison.txt`). Cause: the FreeType build shifts text extents by 2 to 4 px against thresholds set on the build environment. **Not fixed on purpose:** loosening the thresholds or skipping the tests would hide a real stack sensitivity, and the shipped data is unaffected: both tiers built in the image validate (296 of 296 and 151 of 151), `tasks.jsonl` is identical to the frozen files, and the same overlap rule applied to all 311 rendered images (18,754 text boxes in the standard set alone) finds 0 overlaps and 0 boxes outside the canvas (`tools/overlap_scan.py`). Effect on claims: "864 tests pass" is stated for the build environment only; "the image runs the suite" is not claimed.

## Late wording fix: Console and report text (found while checking the walkthrough video)
The video agent noticed that the Console, which judges and the video both show, still said "checked a second time from the pixels", "re-derived from the PNG pixels and printed text" and "anyone can rebuild it byte for byte", and that the generated reports said "re-derives each answer from what was actually drawn" and "byte-identical images". These are the same over-claims the audit narrowed in the deck and documents (printed text is compared with the renderer's record, not OCR; identical only on one pinned stack).

| File | Change |
|---|---|
| `dashguard/web/static/app.js` | 3 strings: the Specimens lede, the Proof page "Independent validation" and "Reproducibility" notes |
| `dashguard/web/api.py` | 1 string: the "integrity" list served to the Console |
| `dashguard/report/build.py` | 7 strings: the evidence table row, the independence paragraph, the two-lane box and its markdown twin, the reproducibility result, the answer-key-risk line |

No number, task, threshold or result changed. Checks: a rebuild of both reports on the unchanged code reproduced the existing `runs/*/report` files byte for byte (scratch copy), so after the edit only the wording differs; the text diff of the regenerated `index.html` shows only the lines above; `tests/report` passes; `node --check` passes on `app.js`. The regenerated `runs/full/report` and `runs/hard/report` replace the old ones; the old ones are in `logs/reports_pre_wording_fix.tgz` and the old source files in `logs/wording_pre/`. The walkthrough video was re-recorded after this fix so it shows the corrected Console text.

## Documents changed (details in `12_DOCUMENTATION_CHANGELOG.md`)
README.md, docs/TECHNICAL_EXPLANATION.md, docs/DECLARATIONS.md, docs/ARCHITECTURE.md, docs/DEMO_SCRIPT.md, CLAUDE.md.

## Deck
`deck/build_final_deck.py` (new, derived from the baseline builder), `deck/DashGuard_Bench_Innodata_Final.pptx` and `.pdf`; baseline and earlier decks moved to `deck/superseded/` (moved, not edited or deleted). See `13_SLIDE_BY_SLIDE_CHANGELOG.md`.

## Tests
Baseline 859 passed (`logs/pytest_baseline.txt`). After the changes 864 passed, 0 failed, 0 skipped in the build environment (`logs/pytest_final.txt`; again after the late wording fix: `logs/pytest_after_wording.txt`, 864 passed): +3 scoring, +2 Console. Inside the Docker image 861 of the same 864 pass and 3 fail (section 3). The red-team suite in `AUDIT/new_tests_proposed/` is run separately (it reads `runs/`): see report 11.

## Not changed on purpose
Generator, renderer, validator, thresholds, task files, images, answers, frozen results, model runs. See `08_IMPROVEMENT_PLAN.md` "Deliberately not done".
