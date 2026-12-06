# 07 Red team and adversarial tests (DashGuard Bench)

Auditor role: red team. Date 2026-12-06. Everything ran against a COPY of the code (`/tmp/claude-679843673/s/798929582468/scratchpad/redteam/repo`, `PYTHONPATH` set to the copy, `dashguard.__file__` verified to resolve inside the copy; no `.env` copied; no live API/model call; no Docker; no full test suite). The original repo was not modified by this work.

**Integrity note (not caused by the red team).** `sha256sum -c AUDIT/00_EVIDENCE_BASELINE.sha256` now reports 2 mismatches: `dashguard/eval/scoring.py` and `tests/eval/test_scoring.py` (mtime 19:51, after my copy was taken). The diff shows a new `_accepted_elements()` (legend swap: both swapped series accepted as the faulty element). I did not touch these files. All my results below were produced with the pre-change scoring.py. The change affects only the `element` component and `score`, not `correct` (correct = detection AND fault_class AND widget), but results tied to the frozen task set should be re-scored if the team keeps it.

Runnable tests: `AUDIT/new_tests_proposed/` (8 files + `redteam_lib.py` + `conftest.py`). Run from a repo root (or a copy):

```
cd <repo root>   # needs runs/full/dataset, runs/demo/dataset, runs/full/results
PYTHONPATH=$PWD DASHGUARD_DATASET=runs/full/dataset DASHGUARD_RUNS=runs \
  python3 -m pytest <path>/AUDIT/new_tests_proposed -q -p no:cacheprovider --rootdir=$PWD -rxX
```

Convention: a test that PASSES = the defence held. A test marked `xfail(strict=True)` with reason "RED-TEAM Xn SUCCEEDED" = the attack succeeded today (the suite stays green; it turns red with XPASS when the team fixes the hole and should then drop the marker). Every xfail was re-run with `--runxfail` to confirm it fails on the intended assertion, not on a setup error.

## Summary table

| ID | Group | Attack | Result | Severity |
|---|---|---|---|---|
| B11 | B | Change a printed number in the PIXELS (copy faulty KPI glyphs into the clean twin); spec, meta, answer untouched, sha repaired | **SUCCEEDED**: validator accepts a "clean" task whose picture visibly shows 129,739 while the text layer says 111,201 | **P1** (claim) |
| B12 | B | Paste one number over another in the pixels (overlap not in RenderMeta) | **SUCCEEDED**: accepted | P2 |
| H1 | shared assumptions | Palette bug: OK lights drawn red, ALERT green in every theme, re-render and validate | **SUCCEEDED**: `PASSED`; validator imports the renderer's palette (`THEMES`, `COLOR_NAMES`) | P2 |
| F1 | F | Provider failure (500/401/timeout) | **SUCCEEDED**: failed calls are scored `correct=False, score 0` (category `empty`) and sit in the accuracy denominator (6 failed calls gave `accuracy 0.0, n=6`); only `api_error_rate` and a report checklist item flag it | P2 (latent: all 13 frozen runs have 0 API errors) |
| F2 | F | 100% failed calls via CLI (401) | **SUCCEEDED**: `dashguard eval` exits 0 and prints `results: ...` | P2 |
| F3 | F | Truncated or hedged replies | **SUCCEEDED**: `{"answer": 12` -> 12.0, "Maybe 4 or 5" -> 4, "The answer is not 3, it is 7" -> 3, a truncated audit-shaped reply given to a BOOL probe -> True; `finish_reason` is never persisted | P3 (latent: 0 prose-only replies in 2,960 frozen responses) |
| C5 | C | Delete a task from the blind pack only | **SUCCEEDED** (no check; shows up only as coverage in metrics) | P2 |
| C6 | C | Duplicate task line in tasks.jsonl | **SUCCEEDED** (no check; scorer keeps the last one) | P3 |
| C10 | C | Blind image carrying the answer in a PNG tEXt chunk | **SUCCEEDED**: `audit_blind_pack` checks only that the file exists | P2 |
| C11 | C | Swap two blind-pack images between tasks | **SUCCEEDED**: not detected (pack never compared with dataset images / render_meta sha) | P2 (frozen packs verified intact, see C) |
| C12 | C | Results not bound to the task set | **SUCCEEDED**: `run_meta.json` / `metrics.json` hold no dataset or blind-pack hash | P2 |
| E1 | E | Console cards without reveal | **SUCCEEDED**: `evidence` is `text` exactly for value_mismatch audits | P2 |
| E2 | E | Console task detail without reveal | **SUCCEEDED**: `capabilities`+`difficulty`+`evidence` predict the fault type with 91% LOO accuracy (prior 47%) | P2 (viewer only; evaluated models never see it) |
| D1 | D | Theme as a shortcut | **SUCCEEDED (weak)**: dark/warm occur only on restyled FAULTY twins (13 of 80), never on a clean dashboard; base dashboards use only 2 of 4 themes | P3 |
| D2 | D | Pack-structure (twin) shortcut | **SUCCEEDED (weak, needs multi-task access)**: header shared with another image => faulty gives 60.5% vs 52.6% prior; pixel-diff of a faulty/clean pair localises the faulty panel 42/42 | P2 |
| D3 | D | Probe answer priors | **SUCCEEDED (minor)**: BOOL probes 9/13 false (69%), COUNT answer 1 is 15/28 (54%) | P3 |
| A1-A5 | A | Invalid generation inputs | **SUCCEEDED**: empty dataset reported `OK dataset` (exit 0); negative counts/workers accepted; `--n-clean 0` accepted; invalid BuildConfig values give PARTIAL or EMPTY datasets without an exception; `build` rmtrees an existing `<out>/dataset` | P2 (A1, A4), P3 (rest) |

No P0 found. Defences that held (all tested, all passed): see per-group sections.

## Group A: invalid generation inputs

Commands (CLI, smoke builds, `--out` in a temp dir; exit code and manifest inspected):

| Input | Result |
|---|---|
| `--seed abc`, `--seed 1.5`, `--tier bogus`, `--n-per-fault x` | argparse error, exit 2 (OK) |
| `--seed -5`, `--seed 0`, `--seed 99999999999999999999999` | accepted, valid dataset (51 tasks), seed stored verbatim in the manifest |
| `--n-per-fault 0 --n-clean 0` | **exit 0, "OK dataset", 0 tasks, 0 images** |
| `--n-per-fault 0 --n-clean 2` | exit 0, 4 tasks, no faulty audit at all |
| `--n-per-fault 1 --n-clean 0` | exit 0, 20 tasks, no clean control (false-alarm rate undefined) |
| `--n-per-fault -3`, `--probes -1`, `--workers 0`, `--workers -2` | accepted silently (treated as 0 / default) |
| `--smoke` together with `--n-per-fault ...` | smoke silently overrides the flags |

API (`BuildConfig` + `build_dataset(..., workers=1)`, n_per_fault=1): `domains=['bogus']`, `themes=['neon']`, `complexities=[9]` return **n_tasks=0 with 18 build errors and no exception**; `complexities=[0]` or `[-1]` return 20 tasks with 3 silent build errors (an unbalanced dataset); `fault_types=['bogus']` 2 tasks, 3 errors; `restyle_fraction=7.0` and `-1.0` accepted; `domains=[]` / `themes=[]` raise a bare `ZeroDivisionError` (uninformative). The build log prints "(N build errors)" and the manifest records `n_build_errors`, but `cmd_build` ignores both and returns 0, so a partial dataset looks like a success.

Also: `build --no-validate` writes a manifest that is indistinguishable from a validated one (no `validated` flag). `build` deletes an existing `<out>/dataset` without confirmation (`rmtree`), so `--out runs/full` destroys the frozen dataset (documented as the rebuild command, but a typo is destructive).

Fix: validate `BuildConfig` (Literal/enum fields, ge/le), make `cmd_build` return non-zero if `n_tasks == 0`, `n_build_errors > 0` or a planned stratum is empty, and record `validated: true/false` in the manifest. Tests: `test_a_invalid_inputs.py`.

## Group B: image corruption vs the validator

All attacks use a task that passes validation, with the attacker repairing `meta.image_sha256` (strong attacker; only the pixel/text re-derivation can notice). Dataset: frozen `runs/full/dataset`. **Rejected (defence held), 15 test cases (12 attack kinds):** truncated PNG, 0-byte PNG, missing file, faulty task given its clean twin's image, resize to 800x500 / 3200x2000 / 1600x999 / 1601x1000, bar moved on a clean chart (60 px), status light recoloured, legend swatches swapped, bar label painted over, content panel blanked on a clean dashboard, whole-image low contrast (60% and 85% blend toward background). (The repo's own suite covers further attacks; I did not duplicate them.)

**Succeeded, with a mutation that `validate/mutate.py` does not contain (32 kinds, 779/779 caught):**

* **B11 glyph swap.** The faulty twin's KPI value glyphs (`129,739`) are copied into the clean twin's KPI box (`111,201`), sha repaired. Result: `ValidationReport.passed == True`. I viewed the crop: the picture now shows a different number than the text layer, spec, fault record and answer ("clean"). Cause: `_audit.detect_value_mismatch`, `layout_legibility` and all text probes read printed text from `RenderMeta.texts` (written by the renderer); the only pixel link is "ink exists inside the bbox with contrast >= 3:1". There is no OCR or glyph re-check. The validator README states the table accurately ("`RenderMeta.texts` (the printed text, its role and box)") but the presentation/CLAUDE.md wording "independent pixel/text re-derivation" and "validator re-derives from the PNG pixels and the printed text layer" invites the reading that text is re-derived from pixels. For geometry and colour it is (bar heights, lights, swatches); for text it is not. The renderer is deterministic and the human-review sheet exists, so practical risk is low; the claim should be scoped. Rated P1 because the independence of validation is the 25% "accuracy and validation" criterion.
* **B12 pixel-level overlap.** Overlap/legibility checks (`layout_legibility`) run on `RenderMeta` boxes, so text pasted over other text in the pixels passes (same root cause).
* **H1 shared palette.** `validate/_measure.py` builds its colour references from `dashguard.render.palette` (`THEMES`, `COLOR_NAMES`, `STATUS_COLOR_NAMES`), the renderer's own table. Swapping the ok/alert status colours in every theme before import, re-rendering a clean dashboard and validating it returned `PASSED`, although the image shows red for OK while the printed rule says green OK. (A swap in a single theme was not tested; the validator's nearest-colour table spans all themes, so it would probably be caught by accident.)

Fix options: (1) state the limit in the technical doc and deck ("text is read from renderer metadata; geometry and colour are measured from pixels"); (2) cheap hardening: for each text item re-render the string with the bundled DejaVu font at the recorded size and compare the ink mask inside the bbox (renderer-independent only if drawn with PIL, not Matplotlib), or optional Tesseract; (3) in the validator, hard-code the six status/series reference colours as constants checked by a test instead of importing them. Tests: `test_b_image_corruption.py`, `test_h_shared_assumptions.py`.

## Group C: answer / manifest / blind-pack corruption

Dataset copy: `runs/demo/dataset` (51 tasks). Detection = `validate_dataset` fails or `audit_blind_pack` reports leaks (or raises).

Detected (held): wrong reference answer (flip consistent), wrong panel title in the answer, wrong fault category, task missing from tasks.jsonl but present in the blind pack, wrong `image_sha256` in render_meta, image/question mismatch (swapped `image_path`), extra hidden field in the blind pack (`audit_blind_pack` flags it AND `run_eval.load_items` refuses it because `BlindItem` is `extra=forbid`).

**Not detected:** C5 task deleted from `blind/questions.jsonl`; C6 exact duplicate line in tasks.jsonl; C10 blind image with the answer in a PNG `tEXt` chunk; C11 two blind images swapped between tasks; C12 result files carry no dataset hash (`run_meta.json` has only `blind_dir`; `metrics.json` has none; per-response `image_sha256` exists for the image condition and is the only link).

Positive evidence for the frozen data: for `runs/full` (296) and `runs/hard` (151), every blind image sha256 equals `render_meta.image_sha256` of its spec, and every blind question/options/answer_kind equals tasks.jsonl, ids identical both ways. Fix: have `audit_blind_pack` compare each blind image to `images/<spec>.png` by sha256 and require id-set equality; write `tasks_sha256` and a blind-pack hash into `run_meta.json`/`metrics.json`; reject duplicate ids in `read_jsonl`. Tests: `test_c_manifest_corruption.py`.

## Group D: visual shortcut attacks (runs/full, 152 audit tasks: 80 faulty / 72 clean; prior 52.6% / 47.4%)

Image-free predictors (leave-one-out majority vote on the feature): task id first hex digit, image name first hex digit, blind order decile, PNG byte size (4 KiB buckets), image dimensions (all 1600x1000) all stay within +8 points of the prior (best optimistic file-size threshold fit on all data: 55.9%). Blind PNGs carry only IHDR/IDAT/IEND chunks (no text metadata). The audit question is byte-identical for all 152 audit tasks. Choice-probe answer position: max share 26% (index 2).

Weak shortcuts found:
* **D1 theme.** Clean/faulty by theme: light 36/34, contrast 36/33, dark 0/7, warm 0/6. `plan_groups` (standard tier) only ever assigns base dashboards the light/contrast themes; dark and warm appear only through restyle, which exists only for faulty groups. "dark or warm => faulty" is 100% precise on 13 tasks (+3 points overall). CLAUDE.md's "randomise theme so a colour shortcut can't win" is true only partly. The "invariance" pair test also always changes theme between base and restyled.
* **D2 pack structure.** Group sizes: 12 singletons (all clean controls), 40 pairs (faulty + clean twin), 20 triples (+ restyled). With the whole pack in view, "dashboard header shared with another image => faulty" scores 60.5% (clean controls have no twin); a faulty/clean pair differs only at the fault: the pixel-diff centroid fell inside the true faulty panel in 42 of 42 pairs found. Pure pixel pairing was weaker (47-52%: restyled twins break it). Exploitable only if a model sees several tasks together; the runner sends one task per call, so not exploitable in the reported runs.
* **D3 probes.** BOOL probes: 9/13 are false; COUNT: answer 1 for 15/28.

Impact on the headline numbers is small because the strong models score ~100% and the baselines are reported. Fix: assign themes to base dashboards round-robin independent of group index, restyle clean groups too, and add clean controls with twins. Tests: `test_d_shortcuts.py`.

## Group E: blind-evaluation leakage and the Console

Static review: `BlindItem` (`task_id, image, question, answer_kind, options`) is the only type the runner, prompts and providers touch; `build_prompt` rejects a `Task`; `to_blind_item` is the single choke point; extra fields in questions.jsonl are refused. `text_layer` is added only for the text_layer condition. The `claude_cli` provider runs in a fresh temp dir with `--tools Read --allowedTools Read --setting-sources local`. NOT VERIFIED dynamically (no live calls): `--allowedTools Read` is not path-scoped, so in principle the evaluated Claude process can `Read` any absolute path on the host (e.g. the hidden `tasks.jsonl`); it has no Glob/Bash, so it would need to guess the path. Cheap hardening: `Read(./dashboard.png)` or run in a container.

Console (FastAPI `TestClient` on a copy of `runs/`, every GET route, query variants): filters `fault=`/`variant=` without `spoilers` return 400; `q=` matches only the opaque id (value_mismatch, clean_twin, orig id, spec id all return 0); unrevealed task detail has no answer/fault/boxes/validation/models; export without spoilers has no fault/variant columns; every route is GET only (POST/PUT/DELETE/PATCH give 404/405); path traversal on `/media`, `/api/runs/..`, `/fonts`, `/static` is blocked (7 variants); `limit=10**9`, `limit=-5`, `offset=-1`, `offset=10**9`, `difficulty=x` do not crash. `/api/health` exposes only the runs folder name.

**E1/E2 (succeeded):** the claim "answer key hidden until revealed" is not strictly true. Each unrevealed card and task detail still show `evidence` (`text`/`visual`/`mixed`, derived from the fault type: `text` is exactly value_mismatch), `capabilities` (a tuple unique to each fault family, e.g. "Label vs geometry + Bar height estimation") and `difficulty`. A leave-one-out majority predictor on `(capabilities, difficulty, evidence)` recovers the audit fault type for 138/152 tasks (91%, prior 47%); singleton clean controls carry a five-capability tuple. A judge using the Console live could read the answers off the cards. Evaluated models never see these fields. Fix: hide `evidence`, `capabilities`, `difficulty` and `theme` for audit tasks until reveal. Tests: `test_e_console_leakage.py`.

## Group F: provider failures (local fake OpenAI-compatible server, real `openai` SDK, OpenRouter adapter)

Held: HTTP 500 retried to `max_attempts` (3 requests per task) then recorded; 429 with `Retry-After: 0` retried; 401 not retried (1 request per task); 400 "image input not supported" not retried; malformed non-JSON 200 body, empty content, timeout (retried), connection refused (retried) all recorded as `ModelResponse.error` with `raw_text=""`, `parsed=None`, `parse_ok=False` (nothing fabricated); a transient 429 followed by 200 yields an answer with 0 errors; truncated reply (`finish_reason=length`) is recorded with `error=None` (a parse failure for audit items); resume re-requests exactly the errored tasks and leaves the successful responses byte-identical; resume refuses to mix another model in the same directory.

**Succeeded:** F1 (scorer counts a failed call as a wrong answer: `scores.jsonl` `correct=false`, `error_category="empty"`, `api_error=true`; `overall` accuracy over all tasks, e.g. 0.0 with n=6). The team already hit this (the 37.2% / 9.5% episode in CLAUDE.md). It is flagged (`api_error_rate`, report checklist "Every model call answered", Console `api_error` column) but not excluded. F2 exit code 0 on a fully failed run. F3 parser leniency (above). Verified for the frozen runs: all 13 runs in `runs/full/results` have `api_error_rate.k = 0`, coverage 296/296; parse failures only Gemini 2.5 Flash 2 and Flash-Lite 3; prose-only fallback parses 0 times; 16 (Sonnet image) and 22 (Sonnet text-layer) replies embed the JSON in prose or fences and are parsed correctly.

Fix: report accuracy over answered tasks plus coverage, make `eval` exit non-zero when `n_errors > 0` (or print a loud banner), persist `finish_reason` and treat `length` as incomplete. Tests: `test_f_provider_failures.py`.

## Group G: reproducibility

Two full builds of the documented standard seed (20261204) into separate directories in the copy, compared file by file (sha256) with each other and with the frozen `runs/full/dataset`:

| Build | PYTHONHASHSEED | cwd | TZ | LC_ALL | workers | wall time |
|---|---|---|---|---|---|---|
| A | 0 | repo copy | UTC | C.UTF-8 | 4 | 83 s |
| B | 12345 | another dir | Pacific/Kiritimati (UTC+14) | en_AU.utf8 | 3 | 104 s |

Result: **1071 files in each, 0 differing**: `tasks.jsonl`, `manifest.json`, 193 specs, 193 `render_meta`, 193 PNGs, 296 validation reports, 194 blind-pack files, all identical between A, B and the frozen dataset. There are no timestamps in the dataset, so nothing is expected to differ on this machine. A fast pytest (`test_g_reproducibility.py`, smoke-size, hashseed + cwd + TZ + locale + workers 1 vs 3) also passes.

NOT VERIFIED: another machine, another Matplotlib/FreeType/NumPy/Pillow build, or the judges' Python 3.11 container (no Docker allowed). Pixel identity across FreeType versions is the most plausible failure; `manifest.json` records `versions.platform/python/matplotlib/numpy/pydantic`, so a byte-compare of manifests across machines WILL differ in `versions`; `dashguard repro` compares only `tasks_sha256` and image hashes, so it is unaffected. The hard tier repro was not re-run (relied on `runs/hard/repro.json`).

## Defeating the validator and shared assumptions: summary

Shared by generator and validator: `RenderMeta` (texts, boxes, lights/swatch locations, axis hints) produced by the renderer; the palette table; `scenario.check_clean_invariants` (used in `spec_valid`); `dashguard.models` helpers. The AST test keeps `faults`/`tasks` out of the re-derivation modules, but the renderer's metadata is the common root, which is why B11, B12 and H1 pass. New mutations proposed and tested (not in the suite): glyph swap (B11), pixel-level text overlap (B12), consistent palette swap (H1). Proposed, not run: (a) swap the tick labels of two axes in meta only; (b) drawing an extra decoy bar of the wrong height outside the labelled set; (c) a second status light recoloured on a clean dashboard where the value is within 3x measurement error of a threshold; (d) removing a panel's frame (blank detector keys on non-background pixels).

## Not tested

Docker/Python 3.11 repeatability; cross-machine determinism; live provider adapters (Anthropic, OpenAI, Gemini SDK paths: only the OpenAI-compatible adapter was exercised with real SDK against a fake server); `claude_cli` behaviour (static read only); the Streamlit app; `report` builder end to end under failures (only the metric that feeds the "Every model call answered" item); hard tier shortcuts (analysed on `runs/full` only).

## Addendum, 6 Dec evening: re-run after the fixes

The red-team suite was run again on the final code (`logs/redteam_suite_final.txt`, exit 0): **93 tests, 67 pass, 26 expected-fail (attack still succeeds, documented above), 0 failed, 0 unexpected pass**.

* E1 and E2 (Console showing fault-type hints before the reveal) were fixed in `dashguard/web/api.py` and `app.js`; the strict-xfail tests XPASSed, which confirmed the fix, and were converted into ordinary regression tests that now pass (`new_tests_proposed/test_e_console_leakage.py`; two more regression tests in `tests/report/test_web_api.py`). The pre-fix table rows above are kept as the record of what was found. Leave-one-out prediction of the fault type from the pre-reveal fields fell from 90.8% to 48.7% (prior 47.4%): `console_leak_probe.json`.
* The legend-swap scoring rule (found by the claims review, not by this suite) is fixed and re-scored: see `09_IMPLEMENTATION_CHANGELOG.md`.
* The other 26 expected-fail tests are the attacks that still succeed (A1 to A5, B11, B12, C5, C6, C10 to C12, D1 to D3, F1 to F3, H1, and the weak shortcut checks). None was fixed on 6 Dec on purpose (`08_IMPROVEMENT_PLAN.md`, "Deliberately not done"): each would change the validator, the generator or the frozen results, and none changes a reported number. They are declared as limits on slide 18 and in `docs/TECHNICAL_EXPLANATION.md`.
* The earlier "Not tested: Docker / Python 3.11 repeatability" line is superseded: the pinned image was built and run on 6 Dec (`09_IMPLEMENTATION_CHANGELOG.md` section 3, `11_FINAL_EXECUTION_REPORT.md`). Cross-machine determinism is still not tested beyond that image.
