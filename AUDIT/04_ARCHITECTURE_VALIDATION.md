# 04 Architecture validation (sections A-G)

Auditor: architecture team member. Date: 2026-12-06. Method: read-only inspection of the repo plus experiments on a scratch copy
(`/tmp/claude-679843673/s/798929582468/scratchpad/arch/repo`, scripts `../exp_textlayer.py`, `../exp_blindaudit.py`, `../exp_det.py`).
Nothing under the repo was modified. No `.env`, no API call, no Docker, no full test suite.
Datasets inspected: `runs/full/dataset` (296 tasks, 193 images) and `runs/hard/dataset` (151 tasks, 118 images).
Anything not listed as verified is marked NOT VERIFIED.

## Verdict in one paragraph

No P0 found. The "known by construction" claim is strongly supported (exact spec diff and exact pixel confinement on all 100 faulty bases, section B).
The "independently re-derived from pixels and printed text" claim is true only in a qualified sense: label/geometry, status-threshold,
legend-swap, blank-panel and the bar/line/status probes are measured from pixels, but every printed number and string that the validator uses
comes from `RenderMeta.texts`, which is **renderer-emitted text, not OCR**. `value_mismatch` (16 audits), the four table/KPI probes (51 tasks)
and the "no value mismatch" half of every clean control are therefore re-derived from the renderer's own claim of what it printed. An
experiment (section E) shows the validator passes a task whose pixels contradict its text layer. The blind-evaluation claim holds for the evaluated
models' inputs (section F); the Console leaks the fault type before reveal (P2). Two scoring issues need attention: the `legend_swap` element
reference is a coin flip (P1) and failed API calls are scored as wrong answers by design (P2, frozen results are clean).

## Findings table

| ID | Sev | Area | Finding | Evidence |
|---|---|---|---|---|
| ARCH-01 | P1 | E | The "text layer" is renderer-emitted, not OCR; pixels are never compared with the text strings (only "ink present" and contrast). `value_mismatch`, `read_kpi`, `table_lookup`, `table_argmax`, `table_count_above` and the text side of clean controls are re-derived from the renderer's own claim. Experiment: faulty-pixel image with clean-twin artifacts passes; clean-pixel image with faulty text layer passes. | `validate/_text.py:1-6`, `validate/checks.py:345` (layout ink check), `render/painter.py:133-146` (text recorded at draw time), README "Limits" |
| ARCH-02 | P1 | G/B | `legend_swap` reference `faulty_element` is one of the two swapped series chosen by coin flip, but both series are equally wrong. Scorer accepts only that name. Sonnet is "wrong element" on 9/16, Opus 10/16, Haiku 14/16 legend tasks while `correct` stays true. The validator accepts either name, so validator and scorer disagree. | `faults/legend_swap.py:68`, `eval/scoring.py:109`, `validate/checks.py:365` (`_element_ok`), `runs/full/results/*/scores.jsonl` |
| ARCH-03 | P2 | A/D | Standard frozen plan uses only 2 of 4 themes for base dashboards (light, contrast). Dark and warm appear only in 13 of 152 audits, all faulty (restyled twins). Clean controls are light/contrast only. Complexity 1 occurs only in 6 clean images. Restyled twins are 20/20 manufacturing, so irrelevant-change invariance is measured on one domain. Docs say "four themes ... vary the look". | `pipeline.py:46-48` (comment admits it), counts below |
| ARCH-04 | P2 | G | A failed API call or an empty reply is scored `correct=False` in `scores.jsonl` and in the headline accuracy; it is only separated in `api_error_rate`. A unit test asserts this. This is the exact mechanism behind the false 37.2% / 9.5% that CLAUDE.md records. All frozen runs now show 0 API errors (verified), so current numbers are not affected. | `eval/scoring.py:172-194`, `tests/eval/test_scoring.py:105-115`, `eval/metrics.py:282-322` |
| ARCH-05 | P2 | F | `claude_cli` isolation is cwd-only. `Read` is allowed globally (can read any path the OS user can), and the subprocess inherits the full environment, which includes API keys when launched through `python3 -m dashguard` (`.env` is loaded into `os.environ`). A few Sonnet/Opus calls have input tokens of 12-14k vs a 7.5k median (extra turns), which I could not explain. No evidence of misuse. | `eval/claude_cli.py:_command,_run_once` (no `env=`), `envfile.py:35-42`, responses.jsonl token outliers (Sonnet 3, Opus 4 of 296 over 8k) |
| ARCH-06 | P2 | F | Console exposes fault type before reveal: unrevealed `/api/runs/{run}/tasks/{id}` returns `capabilities` (fault specific for audits) and `evidence` (`text`/`visual`/`mixed`), plus `difficulty`. Verified with TestClient on a scratch copy. The explicit filter block (`fault=`) works. Not an evaluation path. | `web/api.py:233-244,291-305`, `tasks/audit.py:AUDIT_CAPABILITIES`, `models.py:FAULT_VISUAL_DEPENDENCE` |
| ARCH-07 | P2 | E | AST independence test is name-based and cannot see shared data or conventions (list in E.4). `test_readme_states_the_independence_argument` only greps the README for words. Merely importing `dashguard.validate` loads the whole renderer package because `render/__init__.py` imports `core`. | `tests/validate/test_independence.py:40-52,62-65`, runtime `sys.modules` check |
| ARCH-08 | P2 | E | `RenderMeta` light/swatch/widget boxes are used as search regions, and `meta_consistency` (the cross-check of those hints against pixels) is severity `warn`, so a wrong hint cannot reject a task by itself. All 447 current reports have 0 warn failures. | `validate/checks.py:meta_consistency`, `validate_task` pass rule |
| ARCH-09 | P2 | E | `blank_panel` "the data should exist" evidence is generator metadata (`ext.content_also_in` -> `fault.evidence_widget_ids`). The validator only checks that the evidence panels are non-empty, not that they show the blanked panel's data. | `faults/blank_panel.py:19-30`, `validate/checks.py:_panel_content` |
| ARCH-10 | P2 | B | One-fault-or-clean is not asserted inside `inject_fault` or `build_group`. It is enforced afterwards by the validator (`spec_valid`, text and pixel audits) and by a fixture test (`test_only_the_declared_slots_change`). Verified on the real datasets (B.1) so the property holds today. | `faults/__init__.py:41-58`, `tests/tasks/test_faults.py:61-75` |
| ARCH-11 | P3 | D | Priors in probes: `bar_compare` is True in 4/13 (31%), `status_count` answer is 1 in 10/13, `table_argmax` answer is never first or last option (0/12), a side effect of `_prefer_interior`. Question-only results (19-21% overall) show no gross leak, small n per type. | `tasks/probes.py:116,217` (`_prefer_interior`), dataset counts |
| ARCH-12 | P3 | D/G | NUMBER probes accept +-6% of the axis (standard), +-5% (hard) for `bar_read_value`/`line_value_at`. Generous but disclosed in the tolerance field; validator re-derives within half of it. | task `answer.tolerance_abs` / `y_max` = 0.06 |
| ARCH-13 | P3 | C | Smallest text box is 12 px high (cap height about 8.4 px) at 1600x1000. Legible by the validator's thresholds and by Sonnet's 100%, but small after provider downscaling. Determinism verified only on this machine (Python 3.13). | render_meta scan, ARCH exp_det |

## A. Scenario generator

Inspected `scenario/generator.py`, `pipeline.py:plan_groups`, the frozen datasets, and ran regeneration.

* Seed handling: one numpy stream per concern derived from the group seed (`group_seed = cfg.seed + idx`); `build_group` salts further. Verified deterministic:
  `build_group` regenerated 10 groups (6 standard, 4 hard, with `PYTHONHASHSEED` 1 and 77) and every spec equals the stored spec; 65 specs re-rendered
  byte-identically with identical `RenderMeta` (0 mismatches). NOT VERIFIED: other Python or matplotlib versions (the Docker image uses Python 3.11).
* Coverage (standard, 152 audits): domains manufacturing 64 / retail 44 / logistics 44; themes light 70, contrast 69, dark 7, warm 6; complexity 2: 73, 3: 73, 1: 6.
  Cause: `theme_i = i + idx` makes the parity constant so 4 themes collapse to 2 (comment at `pipeline.py:46`); restyle every 3rd group hits domain index 0 (all 20 restyled
  audits are manufacturing). Complexity 1 cannot host status/legend faults so it is clean-only. Hard tier is balanced (themes 12/12/12/12 on clean, domains cycle), complexity 3 only.
* Clean/faulty balance: 72 clean, 80 faulty audits (47% clean); hard 48/55. Per fault type 16 audits (12 base + 4 restyled). Clean and faulty share structure because every faulty base has a clean twin.
* Colour shortcut: dark or warm theme implies faulty in the standard set (13/152 = 8.6% of audits). Complexity 1 implies clean (6). Small, but contradicts CLAUDE.md section 4
  ("randomise theme so a colour shortcut can't win"). Sev P2 (ARCH-03). Correction: state it in the technical doc, or rebuild the standard tier with the hard-tier plan arithmetic (changes the frozen set, so not recommended tonight).

## B. Fault injection

Each injector deep-copies the clean spec and edits a fixed set of fields (`faults/*.py`). Candidates are drawn uniformly (`rng.integers(len(cands))`).

1. "Exactly the intended defect and only that". Experiment on all 60 standard + 40 hard faulty base audits: the JSON-path diff between faulty spec and clean-twin spec equals
   `tests/tasks/test_faults.py:expected_paths` exactly (100/100), and the pixel diff between the faulty image and the clean-twin image is confined to the faulty panel box +-3 px (100/100, zero changed pixels outside).
   This is strong evidence, independent of the validator.
2. Per type: value_mismatch changes one of three copies by at least 8% (standard) with text and digit-permutation guards; label_geometry changes geometry (or label when no text evidence exists, leak rule at `label_geometry.py:78-84`),
   gap at least 22% of axis; blank_panel sets `blank` only for widgets with `content_also_in`; status flips `drawn_state` of a clean item (1 or 2 steps; equality with a threshold excluded by invariants, 0 of 754 status items sit on a threshold); legend_swap exchanges two swatch colours.
3. Invariant enforcement: in code only after the fact (ARCH-10). Tests: fixture sweep `test_only_the_declared_slots_change`; dataset-level `spec_valid` rejects other-kind violations; text and pixel audits reject any extra finding. 0 rejected on both tiers.
4. Visibility thresholds are in `tiers.py` and re-measured by the validator from pixels (label gap measured 19.7-24 px hard, swatch distance >= 60).
5. Location predictability: given the fault type the widget kind is nearly fixed (legend_swap only in a line chart, status only in the status panel, label_geometry only in bar charts), because dashboards have one or two such widgets. That is inherent, not a leak. Grid positions are spread (no widget position dominates; at most 4 of 12 on one cell). blank_panel never hits KPI or status. value_mismatch table faults always name the "Total" row. `legend_swap.element` is a coin flip (`faults/legend_swap.py:68`, ARCH-02).

## C. Renderer

* Pure Matplotlib/Agg with bundled DejaVu, `path.snap`, fixed PNG compression, no ancillary chunks (verified: every blind PNG is RGB 1600x1000 with empty `info`).
* Text layer: `Painter.text` records each string and its measured bbox at the moment it is drawn (`painter.py:133-146`), so text-layer and glyphs come from one call (a mismatch would need a clipping or overdraw bug).
* RenderMeta records: texts with roles and bboxes, widget frames, axis calibration, bar boxes with `drawn_value`, line points with `drawn_value`, light boxes with `drawn_state`, swatch boxes and end-label colours. Truth-like fields (`drawn_value`, `drawn_state`) are in the meta file, which the validator may read as hints but the AST test forbids the five re-derivation modules from naming `drawn_value`.
* Readability: no ellipsized text in either dataset; min text box 12 px high, validator enforces >= 8 px, contrast >= 3:1, no panel clipping, overlaps <= 2 px. Byte-identical re-render verified for 65 specs.

## D. Task builder

* Ids: 296/296 unique; opaque ids `t` + 10 hex from sha256(salt|id) with an explicit collision check (`pipeline.py:230-233`).
* Question/answer: audit question is the shared `AUDIT_QUESTION` for every audit (no per-image text); probes name the widget and element in quotes. The validator re-derives the probe answer from the question's quoted names and the image, never reading the answer (`rederive(probe_type, question, meta, arr, tl, th)`), so wrong questions are caught (mutation kinds `question_renamed`, `duplicate_label`, `tie`).
* Leakage: audit question lists all five fault names (needed for classification) and says "exactly one"; `blind_leaks` scans question, options, ids and image names for fault words, spec ids, variant words, answer strings (0 leaks in both blind packs). CHOICE options legitimately contain the answer. Priors noted in ARCH-11.
* Ambiguity: top-2 gaps >= 12 px (9 px hard), table gap >= 1%, count margin >= 1.5%, duplicate labels rejected. `legend_swap` element ambiguity is the exception (ARCH-02).

## E. Independent validator (critical)

### E.1 Inputs actually used

| Input | Source | Used for |
|---|---|---|
| PNG pixels | decoded file (`_img.load_rgb`) | bar tops, line markers, light colour, swatch colour, end-label ink colour, panel emptiness, ink/contrast |
| `RenderMeta.texts` (string, role, bbox) | **renderer-emitted at draw time, not OCR** | every printed number and string: KPI, table cells, annotations, tick labels (axis calibration), bar labels, status values, rule text, titles, legend and end-label names |
| `RenderMeta.widgets` boxes | renderer | panel frames (search regions) |
| `RenderMeta.lights` / `swatches` boxes | renderer | search regions; colour is then sampled from pixels (`_measure.light_colour`, `swatch_colour`) |
| `RenderMeta.bars` / `axes` / `line_points` | renderer | not used to answer; compared in `meta_consistency` (warn) |
| `render.palette` THEMES / COLOR_NAMES / STATUS_COLOR_NAMES | shared with the renderer | colour word classification (nearest palette colour across all themes) |
| `tiers.TIERS` thresholds | shared | passed in as parameters |
| Task answer / FaultRecord / spec | task files | compared afterwards (`_audit_agreement`, `_fault_details_vs_pixels`, `_spec_vs_pixels`), also `spec_valid` and `answer_format` consistency checks |

Re-derivation functions have no spec, fault or answer parameter: `audit_artifacts(meta, arr, tl)` and `rederive(probe_type, question, meta, arr, tl, th)`.

### E.2 Imports and shared helpers (validate/ vs generator code)

* Static imports: `dashguard.models` (types; also `apply_rep`, `to_blind_item`, `FAULT_VISUAL_DEPENDENCE`, `AUDIT_QUESTION`, `CAPABILITIES` in `checks.py`), `dashguard.render.palette`, `dashguard.tiers`.
* Lazy: `dashguard.scenario.check_clean_invariants` in `spec_valid` (generator-side invariant code, used to validate the spec), `mutate.py` uses `dashguard.faults` and `dashguard.render` (the attacker).
* Never imported anywhere in `validate/`: `dashguard.tasks`, `tasks.truth`. `dashguard.faults` only in `mutate.py`. Runtime check: after `validate_task`, `sys.modules` holds `dashguard.scenario.*` but no `dashguard.tasks` or `dashguard.faults`.
* Duplicated conventions rather than imports: rule text format, thousands separators and `fmt_number` behaviour, "total row" naming, axis geometry assumptions.

### E.3 The AST test (`tests/validate/test_independence.py`)

Checks: (1) no validate file except `mutate.py` imports `dashguard.tasks` or `dashguard.faults`, and no module path ending in `truth`; (2) `mutate.py` does not import `dashguard.tasks`;
(3) the five re-derivation modules import from `dashguard.models` only `RenderMeta`/`TextItem`, and from dashguard only `models` and `render.palette`, and do not contain the words `FaultRecord`, `DashboardSpec`, `drawn_value`, `true_value`, `fault.details`;
(4) `checks.py` uses `scenario` only through `check_clean_invariants`; (5) README mentions the independence argument.
It does a good job at forbidding the specific import of the truth code and spec/fault types by name.

### E.4 What the AST test cannot detect

1. Shared constants and data: the palette (explicitly allowed), tier thresholds, status colour tables. A wrong palette entry is wrong in both.
2. Shared RenderMeta: the text layer and the boxes come from the same renderer run as the pixels. A renderer bug that changes glyphs and text layer together, or a text layer that disagrees with the glyphs, is invisible (experiment below).
3. Shared rendering library and conventions: Matplotlib/Agg/DejaVu, marker size 7.6 px and line width 2.8 px baked into `_measure`, "tick label centre minus 0.5 is the gridline row", "end-label colour equals line colour", "value label sits above its bar".
   The thresholds are calibrated on this generator's themes and fonts (README says so). The validator never reads gridline pixels, only tick-label positions.
4. Shared semantic formats: `parse_rule` regexes match the scenario's rule template; both sides assume the same boundary semantics (only equality differs and equality is excluded).
5. Dynamic data flow: anything passed through function arguments (it checks the five modules never name a spec, but not the callers in `checks.py`, which also hold spec and fault).
6. `importlib` / `__import__` / `import dashguard.models as m; m.X` tricks (partly covered by the word ban).
7. Behaviour: it is a static test; it does not show that changing the fault record or answer leaves the derived result unchanged. My blind-audit run (below) does show that behaviourally.

### E.5 Experiments (scratch copy)

1. Blind artifact audit: `audit_artifacts(meta, pixels)` with no spec, fault or answer, run on every audit task. Standard: 152/152 agree on fault type and panel title (72 clean give zero findings, 16 per type). Hard: 99/99. No misses, no false positives. This is genuine positive evidence of re-derivation.
2. Text-layer trust, direction B: clean-twin task/spec/meta with the image replaced by the faulty `value_mismatch` image (sha fixed): `validate_task` PASSED (3/3 tasks tried). The picture shows three different numbers; the validator confirms "consistent".
3. Text-layer trust, direction C: faulty task/spec/text layer with the clean-twin image: PASSED (3/3). The validator confirms a value mismatch that is not in the picture.
4. For pixel faults the same swap is rejected by the pixel checks (mutation kinds `fault_removed_from_image`, `image_swapped_*_hashfixed`), consistent with the code.
5. The mutation suite (779/779 standard, 768/768 hard) has `meta_text_tampered` and `pixel_tamper` kinds, including "printed text erased from the image (text layer still lists it)", but no mutant that redraws different glyphs while the text layer is unchanged. I did not re-run the suite (NOT VERIFIED, read only). A 100% catch rate measures the mutants the authors thought of.

### E.6 Per fault type: what is re-derived from what

| Fault type | Pixels | Renderer text layer | Renderer metadata / generator data | Verdict |
|---|---|---|---|---|
| label_geometry_mismatch | bar top measured, baseline drawn | printed label string; tick values and positions (axis calibration) | bar search region only | Pixel-derived geometry, printed number trusted. Strongest. |
| status_threshold_mismatch | light colour sampled | status value, rule text | light box location, palette | Pixel colour, printed value and rule trusted. Strong. |
| legend_swap | swatch and end-label ink colours, line markers confirm colour | series names, positions | swatch box location, palette words | Pixel-derived, palette shared. Strong. |
| blank_panel | body ink fraction <= 0.2% | no content strings | evidence panels from `content_also_in` | Pixels plus text agree on emptiness; "data exists elsewhere" is generator metadata (ARCH-09). |
| value_mismatch | none | KPI, table cells and sums, annotation | none | Text layer only. Independent of fault/truth code, **not** of the renderer. Not pixel-verified (ARCH-01). |
| clean control | no pixel finding | no text finding | none | Absence of pixel faults is pixel-checked; absence of value mismatch is text-layer only. |
| Probes bar/line/status/colour | measured from pixels | names from question and text layer | none | Pixel-derived. |
| Probes read_kpi, table_* | none | text layer | none | Text layer only (51 tasks). |

Roughly 67 of 296 tasks (16 value_mismatch audits plus 51 text probes) are decided only by the renderer's text layer; a further 72 clean controls and 16 blank panels depend on it for one side.

### E.7 Common-mode assumptions that could be wrong in generator and validator alike

* Printed text equals glyphs (no OCR in the loop). Realistic failure: a clipped, overdrawn or font-substituted glyph. The layout check bounds this (no overlap, no clip, ink present) but cannot read digits.
* The palette words: if two palette entries rendered nearly alike, both sides would misjudge. Partly guarded by the RGB distance floors (measured on pixels, not on palette).
* Axis reading convention (tick-label centre minus 0.5): a human reads gridlines. If gridlines and tick labels were offset the validator would still agree with the renderer.
* The definition of faults (which copy is "odd", which swapped series is "faulty") is one convention shared by both sides. For `value_mismatch` the consensus rule (table body sum is the truth) is a design assumption.
* Hard-tier floors are justified by pixel measurement error (3x), not by human perception.

## F. Blind evaluation

Inspected `runs/*/dataset/blind`, `pipeline.export_blind_pack`, `eval/runner.py`, `eval/prompts.py`, `eval/claude_cli.py`, `eval/textlayer.py`, grep of `eval/providers.py`.

* Blind files: `blind/questions.jsonl` with exactly `{task_id, image, question, answer_kind, options}` (checked all 296 lines), images `images/<14 hex>.png` (sha256 of salt|img|spec id), items shuffled (`random.Random(7)`), mean position of clean 149 vs faulty 159 of 296 (no ordering signal). 296 tasks share 193 images. Blind PNGs are byte-identical copies of dataset images: RGB 1600x1000, no text chunks or EXIF, identical encoder settings.
* Per-class PNG size differs (blank_panel mean 121.7 kB vs about 135 kB others) but file size is not visible to a model that receives pixels.
* Prompt: built only from `BlindItem` (`prompts.py`: "never from a Task"), the format block lists the fault names (same as the question). Provider adapters get the item (opaque id), prompt, image bytes; `task_id` appears nowhere in the payload code I grepped (messages are role/content/parts only). NOT VERIFIED: a line-by-line review of the Gemini, OpenRouter, Anthropic and OpenAI adapters.
* `claude_cli`: fresh temp dir with `dashboard.png` only, `--tools Read`, system prompt replaced, `--setting-sources local`, empty MCP. Residual risk in ARCH-05.
* `question_only` has no image; `text_layer` pack (`dataset/../text_layer_pack`) contains printed strings only, with no geometry, colours or ids, and orders data-dependent labels by category order, never pixel position. The text layer of a faulty pixel-fault image equals that of its clean twin (the fault changes no text), so no leak. Results confirm: 0/16 label and legend faults solved from text.
* The text layer is "perfect OCR" (renderer-emitted), which is a conservative upper bound for a text-only reader.
* Console (`web/server.py`, `web/api.py`): all routes are GET; `?reveal=1`, `?spoilers=1` gate answers, and filtering by fault/variant without `spoilers` returns HTTP 400 (verified). Gap: unrevealed task payload and cards carry `capabilities`, `evidence`, `difficulty`, which identify the fault type of faulty audits (ARCH-06). The reveal flag is a plain query parameter, not authentication; fine for a local demo.

## G. Scoring

* Audit: detection (`consistent` flag), fault_class, widget (title or alias via token-run match), element (only if the truth names one). `correct = detection and fault_class and widget`; element is partial credit (weight 0.1). Clean: detection only.
* Probes: NUMBER within `tolerance_abs` or `tolerance_rel` (either), COUNT exact, BOOL equality, CHOICE/TEXT normalised match against value or `accepted`.
* Failure handling: no reply text and an error gives `error_category="empty"`, `components.api_error=True`, `correct=False` (`scoring.py:172-194`; asserted by `tests/eval/test_scoring.py:112`). Unparseable text gives `format_error`, `correct=False`. Last response wins for duplicates (`load_responses`, `compute_run_metrics`); unknown task ids are listed. Metrics report `api_error_rate`, `parse_failure_rate`, `coverage`; the HTML report marks a run with failed calls as "partial"; `deck/build_final.py:62` asserts no failed or partial run. So a failure is never hidden, but it is scored as an incorrect answer and stays in the headline accuracy (ARCH-04).
* Verified on all frozen results: every run has `api_error_rate.k == 0` and coverage n == n_tasks. Parse failures: Gemini 2.5 Flash 2 (standard), Flash-Lite 3 (standard) and 3 (hard), counted as wrong.
* Element scoring: ARCH-02. Correction: accept any of the swapped names (or store both in `AuditTruth.widget_aliases`-style field), re-score existing `responses.jsonl` (no model re-run needed because only the scorer changes), regenerate report and deck numbers if element rates are quoted.
* Mock runs are kept in `mock_runs`, never in `runs`.

## Honest independence statement (for the technical document)

"Reference answers are known by construction: each task's faulty image is rendered from a spec that differs from its clean twin's spec in exactly the fields the fault record names
(checked on all 100 faulty tasks), and pixel differences lie only inside the named panel. They are then re-derived by a second code path in `dashguard/validate`, which receives the rendered PNG
and the renderer's text layer, never the spec, fault record or answer, and never imports the truth or fault code (static test plus a runtime check). For label-versus-bar-height, status-light-versus-rule,
legend-versus-line colour, blank panels and the bar, line and status probes the decisive quantity (bar height, light colour, swatch colour, ink fraction) is measured from the pixels. The numbers and
strings that quantity is compared with come from the renderer's text layer, which is what the renderer drew, not the output of an OCR system. `value_mismatch` and the KPI and table probes are therefore verified
against the text layer only, and the validator would not notice a renderer bug that changed the visible digits without changing the text layer. The re-derivation shares the renderer's palette, its Matplotlib/Agg rendering, and
calibration constants (marker size, tick-label offsets) with the generator, so a systematic rendering bug that moves picture and text layer together is outside what it can detect. The mutation suite (779/779 and 768/768) measures
how well the validator rejects the corruptions its authors imagined, and does not include a glyph-versus-text mutant. Human review of the 60 + 40 sampled tasks is the check for the remaining common-mode risk and has not been completed."

## Corrections ranked for tonight

1. Add the honest statement above to `docs/TECHNICAL_EXPLANATION.md` section 2 (replace "pixels and printed text" with "pixels and the renderer's text layer", add the limitation). No code change.
2. Fix legend-swap element scoring (rescore only) or state that element accuracy for legend swap is not meaningful and exclude it from any localisation claim.
3. State in the technical doc that the standard tier uses two themes for base dashboards and that dark/warm appear only in restyled faulty twins; point to the hard tier for balanced themes.
4. Optional: add one mutant that redraws a printed number with a different glyph (text layer unchanged) and report it as a surviving mutant, which is more convincing than 100%.
5. Optional: mark runs with failed calls `valid: false` in `metrics.json` and exclude them from accuracy; scrub the environment passed to the `claude` subprocess; drop `capabilities`/`evidence` from unrevealed Console payloads.

## Not verified

Docker or Python 3.11 reproducibility; full mutation suite re-run; Streamlit app; adapters other than a grep; whether any Claude call used `Read` outside `dashboard.png`; human review; hard-tier model behaviour beyond reading metrics; `report/` and `deck/` numbers.
