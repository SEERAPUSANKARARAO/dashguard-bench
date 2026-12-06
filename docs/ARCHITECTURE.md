# DashGuard Bench: Architecture and module contracts

Read [`dashguard/models.py`](../dashguard/models.py) first. It is the single source of truth for all data types.
Project context: kept locally, not in this repository. Official requirement: the Track 2 (Challenge 2) problem statement on the Hack2Skill event page.

## What we are building
A **synthetic visual task factory**. It renders operational dashboards (image family) with controlled content-integrity
faults, generates questions with **deterministically derived** reference answers, validates the tasks independently of any
model, then evaluates frontier multimodal models and analyses where they fail.

Official obligations every design choice must serve: each task must (a) **require visual understanding**, (b) give
**sufficient image evidence**, (c) have a **reliable independent answer check**. Judging weights: working implementation
25, accuracy and validation 25, meaningful variation 20, originality and engineering 15, impact and clarity 15.

## Pipeline

```
scenario.generate_spec(seed, domain, complexity, theme)  -> clean DashboardSpec
faults.inject_fault(spec, fault_type, seed)              -> (faulty DashboardSpec, FaultRecord)
tasks.build_group(...)                                   -> list[TaskDraft]   (task + exact spec to render)
render.render_dashboard(spec, out_png)                   -> RenderMeta        (image + text layer + geometry)
validate.validate_task(...)                              -> ValidationReport  (independent re-derivation)
eval.*                                                   -> ModelResponse -> TaskScore -> metrics
```

The renderer draws exactly what the spec says. Faults are spec mutations, so the ground truth is known by construction.
`validate` then re-derives the answer from render artifacts (text layer plus pixel measurement), a second, independent code path.

## Dataset layout (produced by the integrator's pipeline; modules must honour it)
```
<run>/dataset/
  manifest.json            build config, versions, seeds, counts
  tasks.jsonl              Task per line (HIDDEN truth included, never shared with evaluated models)
  specs/<spec_id>.json     DashboardSpec        (hidden)
  render_meta/<spec_id>.json  RenderMeta        (hidden; text layer is also used by the text-layer baseline)
  validation/<task_id>.json   ValidationReport
  images/<spec_id>.png     rendered images (shared by tasks with the same spec)
  blind/                   shareable pack: questions.jsonl (BlindItem per line) + images/ (copied)
<run>/results/<provider>__<model>__<condition>/ responses.jsonl, scores.jsonl, metrics.json
```

## Shared engineering rules (all modules)
* Python 3.10+ compatible (`from __future__ import annotations`), type hints, pydantic v2 models from `dashguard.models`.
* **Determinism**: all randomness via `numpy.random.default_rng(seed)`. No global `random`, no time-based values in
  generated artifacts, no network in generation or rendering. Same inputs give byte-identical outputs.
* Do NOT edit `dashguard/models.py`, `dashguard/io.py`, `docs/`, `CLAUDE.md`, or any package you do not own. If the contract
  is insufficient, use the `ext`/`meta` dicts and list the request in your final report.
* Put tests in `tests/<your_module>/` (pytest). Tests must run fast (< 60 s for your module) and offline.
* Keep code small and readable. No placeholder or "TODO" implementations in the deliverable. If something is genuinely
  not done, say so in your report.
* Do not commit to git. Do not install system packages. `pip install` of small PyPI libs is fine if really needed (tell us).

## Cross-module conventions (fixed; do not reinvent)
* `widget.ext["content_also_in"]: list[str]`: set by **scenario** on every bar/line/table widget whose content (metric or per-category numbers)
  is also shown in other widgets (e.g. a KPI total, table rows, another chart). `faults.applicable(BLANK_PANEL)` is True only for widgets with a
  non-empty list whose referenced widgets exist. Scenario guarantees at complexity >= 2 at least one such widget.
* `widget.ext["metric_id"]`/`ext["metric_ids"]` are optional hints from scenario; faults/tasks must not depend on them.
* Probe variants: `tasks` makes a copy of the spec with `show_value_labels=False` on bar charts and a new `spec_id` (`<id>-nolabels`); it never touches
  the original. Both specs are rendered by the integrator (image per unique `spec_id`).
* Colour names for colour questions come from one palette table in `dashguard/render/palette.py` (`COLOR_NAMES: dict[theme][slot] -> "blue"...`,
  and `STATUS_COLOR_NAMES: {"ok": "green", "warn": "amber", "alert": "red"}`). `tasks` imports them from there.
* The status light colours and series colours must be nameable by simple colour words that are distinct within one dashboard.

## Module contracts

### `dashguard.scenario` (owner: scenario agent)
```python
def generate_spec(seed: int, domain: str | None = None, complexity: int = 2,
                  theme: str | None = None, tier: str = "standard") -> DashboardSpec: ...   # tier: see "Difficulty tiers"
def restyle(spec: DashboardSpec, theme: str, font_scale: float | None = None, style_seed: int | None = None,
            new_spec_id: str | None = None) -> DashboardSpec: ...   # irrelevant-change twin: content untouched
def check_clean_invariants(spec: DashboardSpec) -> list[str]: ...  # [] when consistent
```
Clean-spec invariants (all must hold; `check_clean_invariants` verifies):
unique widget ids and titles; no widget overlaps on the grid; every widget in `grid_rows x grid_cols`;
every redundancy group has exactly 3 reps in 3 different widgets and `rep.value == metric.value` and the printed
text equals `rep_text(rep)`; bar `printed_labels[i] == fmt_number(drawn_values[i], label_decimals)` when labels shown;
`len(categories) == len(drawn_values) == len(printed_labels)`; line `legend` equals the `(name, color_key)` pairs of `series`
and `end_labels` is True for any line chart (legend-swap needs independent evidence); every status item has
`true_state == derive_state(item) == drawn_state`; no widget `blank`; every `y_max` >= max drawn value with at least 3 y ticks;
bar/line chart totals referenced by annotations are the real sums. Three domains (manufacturing, retail, logistics) with
different metric sets, titles and vocab. Complexity 1..3 controls widget count/density (3 to 8 widgets), number of
categories (4 to 8), series (2 to 4), table rows. Realistic, plausible values (not uniform noise: trends, seasonality, noise).
Must contain, for every complexity: at least 1 KPI redundancy group; at complexity >= 2 at least one bar chart, a line chart
with >= 2 series, a status panel and a table. Widgets must be arranged so every fault type is applicable at complexity >= 2.
Panel titles must be unique and <= 36 chars. Numbers must be legible when rendered at 1600x1000 (limit text lengths).

### `dashguard.render` (owner: renderer agent)
```python
def render_dashboard(spec: DashboardSpec, out_path: str | Path) -> RenderMeta: ...
```
Matplotlib (Agg backend), fonts: the DejaVu Sans bundled with matplotlib ONLY (determinism). Canvas from `spec.canvas`.
Draws all five widget kinds on the grid with a header (title, subtitle), 4 themes (`light`, `dark`, `contrast`, `warm`),
`theme.font_scale`, palette slots `s1..s4` + status colours (green/amber/red must be distinguishable in all themes and for
common colour-vision deficiencies; add subtle shape differences if possible, but NEVER print the state as text).
Byte-identical PNG for identical spec (strip metadata). Fills the full `RenderMeta`: every printed string as a `TextItem`
with pixel bbox (text-layer), widget boxes, axis calibration, bar boxes, line points, status lights, legend swatches, end-label
colours. Faults must be reproduced faithfully: bar height from `drawn_values` but label from `printed_labels`; blank widget =
frame + title only; light colour from `drawn_state`; legend swatch colour from `legend[i].color_key` while line colour comes
from `series[i].color_key`; end labels printed in the series colour.
Legibility: min rendered font >= 11 px at 1600 px width; no clipped/overlapping text for any generated spec; y ticks and light
gridlines visible so bar heights are readable; when `show_value_labels` is False no value text is printed on bars.
Call the `dataviz` skill (Skill tool) before writing chart code for colour/mark guidance, then adapt to our needs.

### `dashguard.faults` (owner: tasks agent)
```python
def applicable(spec: DashboardSpec, fault_type: FaultType, tier: str = "standard") -> bool: ...
def inject_fault(spec: DashboardSpec, fault_type: FaultType, seed: int,
                 tier: str = "standard") -> tuple[DashboardSpec, FaultRecord]: ...
```
Never mutates the input. New `spec_id` = `f"{spec.spec_id}-{fault_type.value}"`. Per type (details keys in `FaultRecord.details`):
* `value_mismatch`: pick a redundancy group, corrupt exactly ONE rep via `apply_rep` with a plausible but clearly different value
  (>= 8% relative difference, same digit count where possible, not a transposition that is hard to see). Other two stay equal.
  details: `metric_id, true_value, shown_value, agreeing_widget_ids`. `widget_id/title` = corrupted widget; `evidence_widget_ids` = the two agreeing ones.
* `label_geometry_mismatch`: in a bar chart pick a bar and change EITHER `drawn_values[i]` or `printed_labels[i]` so label and drawn
  height differ by >= 22% of the axis range AND >= 60 px at render size, keep `y_max` valid. Annotation/table totals are left
  unchanged. details: `index, category, drawn_value, printed_value, gap_frac_of_axis, changed: "geometry"|"label"`. `element` = category.
* `blank_panel`: set `blank=True` on a bar/line/table widget whose metric/content appears elsewhere (evidence widgets = those). details: `metric_ids, widget_kind`.
* `status_threshold_mismatch`: change `drawn_state` of ONE item to a different state than `true_state` (prefer the 2-step error
  ok<->alert half the time). details: `item, value, thresholds, true_state, drawn_state`. `element` = item name.
* `legend_swap`: swap the `color_key` of two legend entries of a line chart (only if the series colours differ). details: `swapped_names`. `element` = one swapped series name.
`magnitude` in [0,1] expresses visibility. `applicable()` must be exact (inject never fails when applicable is True).

### `dashguard.tasks` (owner: tasks agent)
```python
def build_group(group_seed: int, fault_type: FaultType, domain: str, complexity: int, theme: str,
                n_probes: int = 2, restyle: bool = False, tier: str = "standard") -> list[TaskDraft]: ...
```
Returns, for one base scenario: (1) the **audit** task on the (faulty or clean) base spec, `variant="base"`;
(2) if `fault_type != NONE`, an audit task on the *clean twin* (same scenario, fault absent), `variant="clean_twin"`;
(3) if `restyle`, an audit task on the faulty spec re-themed via `scenario.restyle`, `variant="restyled"`;
(4) `n_probes` **probe** tasks (distinct probe types) on specs where the probed widget is NOT affected by the fault
(probes may use a variant spec with `show_value_labels=False` for bar charts). All share `group_id=f"g{group_seed}"`.
`task_id` unique and stable: `f"{group_id}-{variant}-audit"` / `f"{group_id}-probe{k}-{probe_type}"`.
Audit question is `models.AUDIT_QUESTION`; answer is `AnswerKind.AUDIT` with `AuditTruth` (widget title exact, element name,
aliases like the title without trailing words are optional). Audit tasks set `visual_dependence` from `FAULT_VISUAL_DEPENDENCE`.
**Probe templates** (each returns question + AnswerSpec + capability tags + difficulty), at least these 9, each with a pure-Python truth function:
`read_kpi` (text_reading, exact), `table_lookup` (table_lookup, exact), `table_argmax` (table_lookup+comparison), `bar_read_value`
(bar_height_estimation, NUMBER, tolerance 6% of axis range, value labels hidden), `bar_argmax` (comparison, labels hidden, CHOICE),
`bar_compare` (comparison, BOOL, controlled gap), `line_peak` (line_trend_reading, CHOICE of x label), `line_series_colour`
(legend_colour_mapping, CHOICE of colour name from the end-label colour), `status_count` (status_colour_reading+counting, COUNT of
red/alert lights), `status_colour_of` (status_colour_reading, CHOICE amber/green/red), `count_panels` optional.
Probe truth is computed from `drawn_*` values (what is actually visible) on a spec in which the probed widget is unfaulted.
Difficulty from gaps/density/complexity. The `question` text must be self-contained and mention exact printed titles.
Answers must be unambiguous: ties are forbidden (choose another widget or skip), tolerance explicit.

### `dashguard.validate` (owner: validate agent)
```python
def validate_task(task: Task, spec: DashboardSpec, meta: RenderMeta, image_path: str | Path,
                  fault: FaultRecord | None = None) -> ValidationReport: ...   # thresholds_for(task): tier from task.meta
def run_mutation_suite(items: list[tuple[Task, DashboardSpec, RenderMeta, Path]], seed: int = 0) -> dict: ...
def build_review_sheet(items, out_dir: str | Path, n: int, seed: int) -> Path: ...   # human-review CSV + contact images
```
Checks (each its own `CheckResult`): schema/spec invariants for the spec in question (faulty spec differs from clean only by the
declared fault, i.e. re-derive the fault from the spec and compare with `FaultRecord`); image file exists, size, sha256 equals
`meta.image_sha256`; `meta.spec_pixel_hash == spec.pixel_hash()`; all text inside canvas, no text-text bbox overlap, min text
height; **text-layer re-derivation**: from `meta.texts` alone (no spec truth) recompute whatever is derivable
(value mismatch from printed numbers, blank panel from absent content, probe text answers) and compare with `task.answer`;
**pixel re-derivation**: measure bar heights, status-light colours, line-end/legend swatch colours from the PNG pixels (PIL/numpy,
using the bboxes in meta only as search regions) and compare with spec geometry and with `task.answer` (bar_read within tolerance,
status colours, legend swap, label/geometry gap >= visibility threshold); sufficiency (evidence widgets exist, are non-blank and
visible; ambiguity guards: no ties, probe widget not faulty, fault magnitude >= threshold); answer-format sanity.
`run_mutation_suite` deliberately corrupts tasks (wrong answer value, wrong widget title, answer from another task, image swapped for
another spec's, fault record flipped, bar drawn_value tweaked after render, etc.), runs `validate_task`, and returns
`{"n_mutants", "n_caught", "catch_rate", "by_mutation": {...}, "survivors": [...]}`. Target catch rate >= 95% and report any survivor honestly.

### `dashguard.eval` (owner: eval agent)
```python
PROMPT_VERSION = "v1"
def build_prompt(item: BlindItem, condition: str = "image") -> str: ...
def parse_answer(raw: str, item: BlindItem) -> dict | None: ...           # tolerant JSON extraction
def get_provider(name: str, **kw) -> Provider: ...                         # anthropic | openai | gemini | file | mock
def run_eval(blind_dir, provider, model, out_dir, condition="image", limit=None, concurrency=4, resume=True) -> Path: ...
def export_text_layer_pack(dataset_dir, out_dir) -> Path: ...             # blind text-only pack (text layer, no image)
def score_responses(tasks_jsonl, responses_jsonl, out_dir) -> Path: ...   # writes scores.jsonl + metrics.json
def compute_metrics(tasks, scores) -> dict: ...
```
Providers: `anthropic` (Messages API via `anthropic` SDK, image as base64), `openai` (Responses/Chat vision), `gemini` (`google-genai`),
all lazily imported and reading keys from env vars (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`); temperature 0; retries
with backoff (tenacity); resume support; every `ModelResponse` records model id, prompt version+sha, image sha, tokens, latency, timestamp.
`file` provider imports answers collected out of band (JSONL of `{task_id, raw_text}`), so real runs can be done without keys.
`mock` provider is a deterministic synthetic responder for pipeline tests and demos. It must set `is_mock=True` on every response,
and `score_responses`/`compute_metrics` must keep mock results separate (never merged into real-model tables).
Prompt: task `question` plus a fixed response-format block (JSON). For AUDIT: `{"consistent": bool, "fault_type": "<value>|none",
"faulty_widget": str|null, "faulty_element": str|null, "explanation": str}`. For probes: `{"answer": ...}` with the type spelled out
(number plain, choice must be one of `options`, bool true/false, count integer). Conditions: `image`, `question_only` (no image), `text_layer`
(no image, the text layer dump of the dashboard in reading order).
Scoring (deterministic, never an LLM judge): audit components `detection` (consistent flag), `fault_class`, `widget` (normalised title
match incl. aliases), `element`, plus `score` (detection 0.4 + class 0.2 + widget 0.3 + element 0.1 when applicable; clean tasks: detection only) and
`correct` = detection AND (clean OR (class AND widget)). Probe: NUMBER within tolerance, COUNT exact, CHOICE/TEXT normalised match
(+ accepted), BOOL. `error_category` among `false_alarm, missed_fault, wrong_class, wrong_widget, wrong_element, wrong_value,
format_error, empty`.
Metrics (per provider/model/condition, never mixing mock with real): overall accuracy, accuracy by family / fault type / probe type / capability /
difficulty / visual_dependence / domain / theme; detection precision, recall, macro-F1; localisation accuracy; classification macro-F1;
clean-dashboard false-positive rate; **relevant-change sensitivity** (answer on faulty != answer on clean twin, i.e. flags only the faulty);
**irrelevant-change invariance** (answer on restyled == answer on its base); Wilson 95% CIs for accuracies; parse-failure rate.
Deterministic baselines needing no API: `always_consistent`, `always_faulty_majority_class`, `uniform_random(seed)`.

### `dashguard.web` (the DashGuard Console)

A local, read-only web app over a `runs/` folder: `python3 -m dashguard serve --runs runs` (needs the `web` extra: FastAPI and uvicorn).

* `api.py`: pure functions that turn `dashguard.report` data into JSON (`runs_payload`, `overview_payload`, `tasks_payload`, `task_payload`, `models_payload`, `proof_payload`, `export_rows`) and a `Workspace` that finds and caches run directories. It adds no metrics of its own: every number comes from the same loader, definitions and wording as the static report.
* `server.py`: `create_app(runs_root)`. GET routes only; run ids must match `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$` and resolve to a direct child of the runs folder; images are served by opaque task id (the file names contain the fault type), thumbnails are generated and cached in memory; fonts come from Matplotlib's data directory; every response carries a strict Content-Security-Policy.
* `static/`: `index.html`, `app.css`, and ES modules (`app.js` router and views, `charts.js`, `viewer.js`, `ui.js`). No build step, no CDN, no remote font. Data is inserted with `textContent`; `innerHTML` is used only for constant icon paths (a test enforces both).
* Answer-key rule: a task list and a task detail never contain the fault type, variant, expected answer, evidence, validation, fault box or model correctness unless the request asks (`spoilers=true` for lists, `reveal=true` for one task). Filtering by fault type or variant without `spoilers` is a 400. Tests: `tests/report/test_web_api.py`, `tests/report/test_web_server.py`.
* Integrity surfaces: partial runs (`n_scored < n_tasks`) and runs containing failed API calls (`api_error_rate.k > 0`, scored as wrong) are flagged on the Overview, Models page and in the static report's evidence checklist ("Every model call answered").

## Visual dependence (answers requirement (a))
Each audit task is labelled `visual_dependence`. The text-layer baseline sends only the dashboard's printed text (in reading order,
with panel titles, no geometry or colours) to a text-only model. If the faults labelled "visual" are not solved by text-only solvers while
the image-based models solve them, the benchmark demonstrably requires vision. This is reported per fault type.

## Difficulty tiers (standard and hard)

`python3 -m dashguard build --out runs/<name> --tier standard|hard` (default `standard`). The **standard** tier is the frozen
`runs/full` dataset and its generator paths are byte-identical to the build that produced it, in the build environment (`python3 -m dashguard repro --out
runs/full` must report `identical: true` there; other rendering stacks give identical task files but different PNG bytes, see `docs/TECHNICAL_EXPLANATION.md` section 10; `tests/tiers/test_standard_unchanged.py` pins 51 frozen tasks by hash). The **hard** tier is
a second, separate dataset (`runs/hard`) for models that saturate the standard one: complexity 3 only, denser dashboards, subtler
faults, tighter probe geometry. A tier changes how hard a task is to *solve*, never how its answer is *established*: reference answers
still come from the spec (`dashguard.tasks.truth`) and are re-measured from the PNG pixels (geometry, colour) and compared with the renderer's text record (printed text, not OCR) by `dashguard.validate`.

Where things live (one source of truth, `dashguard/tiers.py`):
* **Table** `TIERS[...]`: plan defaults, density, generation knobs (`faults`, `probes`) and the validator's acceptance thresholds
  (`accept`). The table below is generated from it (`tier_table_markdown()`); `tests/tiers/test_tiers.py` fails if the docs drift.
* **Task tag**: `task.meta["tier"] == "hard"` for hard tasks only. Standard tasks carry no tier key, `DashboardSpec`/`RenderMeta`/
  `FaultRecord` gained no field, so every standard artefact serialises exactly as before. `BuildConfig.tier` (default `standard`) is
  recorded in the manifest only for `hard` (`repro` rebuilds with the recorded tier).
* **Plumbing**: `generate_spec(..., tier)`, `applicable/inject_fault(..., tier)`, probe templates `fn(spec, rng, excluded, complexity, tier)`,
  `build_group(..., tier)`. Standard code paths consume the random streams exactly as before; every hard branch is guarded by the tier.
* **Validator**: `validate.checks.thresholds_for(task)` merges the tier's `accept` row over `T`. The re-derivation modules stay free of
  `tasks`/`faults` imports (the thresholds reach `_probes.rederive` as a parameter). The tier tag is trusted like any dataset metadata;
  a hard task mis-tagged `standard` is only validated *more strictly*.
* **Floors**: every acceptance floor sits below the generation range and at least `3x` above the pixel-measurement error
  (`tiers.accept_floors_ok`, tested). Measured error of the independent validator on the standard dataset: bar top
  0.65 px, line marker 1.39 px, end-label ink 12 RGB units; smallest real plot height 169 px.

<!-- tier-table:start -->
| Knob | standard | hard | note |
|---|---|---|---|
| build: complexities | 1, 2, 3 | 3 | groups per complexity level |
| build: n_per_fault / n_clean / probes_per_group | 12 / 12 / 2 | 8 / 8 / 1 | CLI defaults of `build` |
| density: n_cat, n_series, n_t, table_rows, n_status (complexity 3) | n_cat 6-8; n_series 3-4; n_t 10-12; table_rows 5-6; n_status 5-6 | n_cat 8; n_series 4; n_t 12; table_rows 5-6; n_status 6 | ranges of `scenario.CPLX[3]` |
| density: probability of the optional 8th widget | 0.6 | 1 |  |
| value_mismatch: relative difference | 0.1 to 0.4 | 0.02 to 0.05 | also the sampling range |
| value_mismatch: minimum relative difference | 0.08 | 0.02 | vs true value and printed text |
| value_mismatch: share of digit transpositions | 0 | 0.6 | 1,284 vs 1,248 |
| value_mismatch: relative difference of a transposition | 0 to 0 | 0.015 to 0.06 | used only inside this range |
| label_geometry: gap >= (share of axis range) | 0.22 | 0.1 |  |
| label_geometry: gap <= (share of axis range) | - | 0.14 |  |
| label_geometry: gap >= px on an assumed 550 px axis | 60 | 0 | 0 = off |
| status: value at least this far from a threshold | - | 0.2 | - = uniform in the band |
| status: ... and at most abs + rel x threshold | 0 | 0.04 |  |
| legend_swap: swapped pair | random | closest | closest = nearest palette colours |
| probes: top-2 gap (share of axis range) | 0.08 | 0.06 | bar_argmax, bar_compare, line_peak |
| probes: NUMBER tolerance (share of axis range) | 0.06 | 0.05 | bar_read_value, line_value_at |
| probes: table_argmax top-2 relative gap | 0.02 | 0.01 |  |
| probes: table_count_above margin (share of column range) | 0.03 | 0.02 |  |
| probes: bar_compare largest target gap | 0.35 | 0.18 | share of the axis range |
| probes: prefer instances with a top-2 gap below | - | 0.12 | bar_argmax, line_peak; - = off |
| validator: value_mismatch min relative difference | 0.079999 | 0.015 |  |
| validator: label gap min px | 30 | 15 | real pixels |
| validator: label gap min share of axis | 0.12 | 0.09 |  |
| validator: legend swatch distance (RGB) | 60 | 60 |  |
| validator: probe top-2 gap min px | 12 | 9 | measured pixels |
| validator: table top-2 relative gap | 0.01 | 0.005 |  |
| validator: count-above margin (share of range) | 0.015 | 0.01 |  |
| validator: NUMBER probe measured vs tolerance | 0.5 | 0.5 | share of the stated tolerance |
| validator: status value margin to thresholds | 0 | 0.1 | 0 = not checked |
<!-- tier-table:end -->

Hard-tier specifics. `value_mismatch`: 2-5% off, 60% of the corruptions tried as an adjacent-digit transposition (`1,284` vs `1,248`; used
only where one lands in 1.5-6%, otherwise a random 2-5% offset). `label_geometry_mismatch`: gap 10-14% of the axis range (always
geometry-changed when text evidence exists elsewhere, as in the standard tier). `status_threshold_mismatch`: every status value of a hard
dashboard sits 0.2 to 0.2 + 4% of the threshold inside its band, next to a printed threshold. `legend_swap`: the swapped pair is the one with
the smallest palette distance among the chart's series (blue/cyan, RGB distance about 80, still told apart by the end-of-line labels).
Probes: top-2 gaps from 6% of the axis range (and instances below 12% are preferred), NUMBER tolerance 5% instead of 6%, table gaps halved.

**`runs/hard`** (`python3 -m dashguard build --out runs/hard --tier hard`, seed 20261205, deterministic, `repro --out runs/hard` identical):
151 tasks (103 audit, 48 probe) on 118 unique images, 8 base audits per fault type plus 8 clean, 40 clean twins, 15 restyled twins, all
complexity 3, 3 domains (51/52/48 tasks) and 4 themes (36-40 each), difficulty `{2: 9, 3: 38, 4: 42, 5: 62}`. 0 rejected by validation.
Mutation test: 768/768 caught, 34 kinds (the 32 standard kinds plus two hard-only: `status_value_on_threshold` and
`probe_gap_below_tier_floor`), no survivors. Measured margins of the final set against the validator floors: label gap 19.7-24.0 px (floor 15),
value difference 2.1-5.8% (floor 1.5%), legend swatch distance 77-83 (floor 60), status margin min 0.2 (floor 0.1), probe top-2 gaps
bar_argmax >= 12 px, bar_compare >= 14, line_peak >= 15.2 (floor 9), line_value_at >= 16 (floor 8).

Known limits of the hard tier: tables stay at 5-6 body rows (with 8 panels every table sits in a one-row panel, capped at 5 rows by the
layout; more rows would need a layout change that the standard tier forbids); only a minority of hard value mismatches are digit
transpositions (2 of the 13 value-mismatch task records in `runs/hard`, about 18-25% on larger calibration builds; a random adjacent swap rarely lands
in the 1.5-6% window, so most corruptions fall back to a random 2-5% offset); the
standard `plan_groups` gives base specs only the `light`/`contrast` themes and a 112/92/92 domain split (frozen, unchanged), the hard
plan assigns domain and theme by index so they are balanced.

## Definition of done (every module)
Own tests green (`python3 -m pytest tests/<module> -q`), public functions match the signatures above, determinism test present,
a short `README.md` inside your package folder (what it does, how to run, limits), and a final report (< 300 words): what exists, what deviates
from this doc, known issues, requests to the integrator.

## Scoring note: legend swap (changed 6 Dec 2026)
A `legend_swap` fault exchanges the colours of two series, so the picture does not say which of the pair is "the" faulty one. The audit element sub-score (weight 0.1; it never affects `correct`) therefore accepts either swapped name, taken from the hidden fault record (`details["swapped_names"]`) by `dashguard.eval.scoring._accepted_elements`. Other fault types are unchanged. Re-scores of the saved responses are in `AUDIT/runs/final_validated/`; the frozen `runs/*/results/` keep their original scores.

## Console answer-key hygiene (changed 6 Dec 2026)
Without `reveal`, an audit task's payload carries no `evidence` class and no `capabilities` (both predicted the fault type). They are served with the reveal, in spoiler mode, and always for probes. See `tests/report/test_web_api.py`.
