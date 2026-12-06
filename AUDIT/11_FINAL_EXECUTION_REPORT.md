# 11. Final execution report: DashGuard Bench independent audit

Date 2026-12-06 (evening, IST). Scope: the existing project, audited without assuming that documented means implemented or that passing tests mean correct. Everything below is traceable to a file in `AUDIT/` (reports 01 to 17, `logs/`, `tools/`, `runs/final_validated/`). Where something could not be verified it says NOT VERIFIED.

## A. Verdict

**Ready with documented limitations.** No P0 finding (nothing that invalidates a major claim or the integrity of the benchmark). Seven P1 findings (`08_IMPROVEMENT_PLAN.md` items 1 to 7): five concern what the documents and the deck *claimed* and are corrected there, one (legend-swap element scoring) was behaviour and is fixed in code with regression tests, and one (a rank leak in two probe templates) is a documented limit. A further P2 behaviour finding, the Console showing fault-type hints before the reveal, is also fixed in code. What the team still has to do is human work that cannot be done by this review: record the walkthrough video, record human-review verdicts (0 of 100 exist), confirm the real team name, and submit.

The submission can honestly be described as: a deterministic, seed-driven factory that plants one content-integrity fault (or none) in synthetic operational dashboards, with answers known by construction, geometry and colour facts re-measured from the PNG by separate code, a blind evaluation protocol, deterministic scoring, and six frontier models evaluated on two frozen tiers. It cannot honestly be described as: needing vision on every task, OCR-checked, byte-identical on any machine, human-validated, first of its kind, or showing that models differ at the top of the scale (Sonnet and Opus are both 447 of 447).

## B. Verified (independently, by me or by an agent with scratch copies)

| Item | Evidence |
|---|---|
| Dataset counts: standard 296 tasks (152 audits: 80 faulty and 72 clean; 144 probes; 193 images), hard 151 (103 + 48; 118 images); 447 tasks, 311 images; 120 independent scenarios (72 + 48) | `01_PROJECT_DISCOVERY.md` s1, `dataset_stats.json` |
| 447 of 447 shipped tasks pass the eight error-severity checks; mutation suite 779 of 779 and 768 of 768 caught (a re-run on a scratch copy gave identical JSON) | `03b` s0; `runs/*/validation_mutation.json` |
| Every reported model result recomputed from the saved responses with an independent scorer (own parser, Wilson, F1, McNemar; imports nothing from `dashguard`): 23 runs, 5,358 task scores, 2,740 fields, **0 mismatches**; prompt hashes re-derived, 0 of 5,358 mismatch | `06_EXPERIMENTAL_VALIDATION.md`, `recalculated_results.json`, `tools/` |
| The 270-task repair of the two no-image Sonnet runs is corroborated by the artefacts (110/296 = 37.2% and 28/296 = 9.5% before; later timestamps on the repaired rows; 62.2% and 21.3% after) | `06` s5 |
| "Known by construction": exact spec diff and exact pixel confinement on all 100 faulty standard bases | `04` s B |
| Blind pack carries no fault names, answers or specs; evaluated models see only image and question | `04` s F, `runs/*/dataset/blind` |
| Rebuilds from the seed are identical in the build environment (tasks and PNGs) under different cwd, `PYTHONHASHSEED`, timezone, locale and worker count: 1,071 files, 0 differences. Re-run today with `dashguard repro` on scratch copies: standard 193 of 193 images identical, hard 118 of 118 identical | `07`, `logs/repro_final_scratch.txt` |
| Docker image (Python 3.11, pip wheels, dependencies pinned by `constraints.txt`): runs as non-root, demo exits 0 (51 s); three independent full-tier builds identical file by file (1,071 files); `tasks.jsonl` identical to the frozen standard and hard sets; 296 of 296 and 151 of 151 tasks validate; 0 overlapping text boxes and 0 outside the canvas in the images it renders | `logs/docker_final_series.txt`, `logs/docker_demo_final2.txt`, `logs/test_stack_comparison.txt`, `AUDIT/runs/final_validated/docker/` |
| Console (read-only FastAPI + plain JS) runs; after the fix the unrevealed API no longer returns `evidence` or `capabilities` for audits; leave-one-out fault-type prediction from the pre-reveal fields fell from 90.8% to 48.7% (prior 47.4%) | `console_leak_probe.json`, `logs/console_final.log`, tests in `tests/report/test_web_api.py` |
| AWS facts on slide 2 (802 failures in 30 days; under 1% with a user report; up to 72 h to under 1 h; failures were permission, filter and rendering errors) checked against the page text | `logs/aws_blog_verification.txt` |
| Related-work metadata (MMIR, ScreenProof, Chartographer, DashboardQA, CrossCheck-Bench, InterChart, Beyond Single Plots, others) resolves with the stated venues | `10_RESEARCH_POSITIONING.md` s2 |
| Frozen datasets, all `runs/*/results/`, the validator and `reference/` are byte-identical to the pre-audit baseline (2,434 of 2,458 listed files unchanged; 18 changed on purpose, among them the four regenerated report files; 6 decks moved) | `logs/baseline_integrity_final.txt` |

## C. Found wrong, misleading or unsupported (and what was done)

| ID | Sev | Finding | Action |
|---|---|---|---|
| VIS-F1, F-03 | P1 | "Every task needs vision" is contradicted by the team's own labels: 123 visual, 106 mixed, 67 text of 296 standard tasks; the 48 pixel-only audits score 0 to 15% without the image, but the printed text alone scores 62 to 65% | Claim replaced by the measured split in README, technical doc, slides 3, 10, 11, 16; text-solvable tasks are labelled reading controls |
| ARCH-01, F-04 | P1 | The validator's "text layer" is renderer-emitted, not OCR; a task whose pixels show a different number than its text record passes (red-team B11) | Wording corrected everywhere ("compared with the renderer's record, not OCR"); limit declared on slides 7, 13, 18; no OCR step was added (could not be verified in time) |
| ARCH-02, D-05 | P1 | Legend-swap changes two series but the element sub-score accepted only one | **Fixed in `dashguard/eval/scoring.py`** with 3 tests; all 23 saved runs re-scored into `runs/final_validated/`: 0 `correct` flips, headline accuracy unchanged, originals untouched |
| ARCH-03, F-02 | P1 | "4 themes, 3 complexity levels, no shortcut wins" is not true of the standard tier (2 of 4 base themes; complexity 1 only on clean controls; 13 restyled twins carry dark and warm) | Disclosed on slides 4, 12, 18, 19 and in the docs; hard tier is balanced |
| F-06, D-03 | P1 | "Same seed, same bytes" proven in one environment only; Docker dependencies unpinned; PNG pixels differ across FreeType builds (measured: 0 of 20 images identical across stacks) | `constraints.txt` and Dockerfile pin; claim scoped to one pinned stack; tasks identical across stacks |
| VIS-F2 | P1 | Rank leak makes `bar_argmax` and `bar_compare` partly text-solvable | Documented limit; per-template probe accuracies are not quoted; generator not changed (would invalidate the frozen set) |
| F-01 | P1 | Human review sheets exist (100 tasks), 0 verdicts, yet slides cited them as validation evidence | Wording changed to "sheets prepared, verdicts pending (0 of 100)"; team item |
| ARCH-06 | P2 | Console served fault-type-correlated fields before the reveal | **Fixed** (`api.py`, `app.js`) with 2 tests; red-team E1 and E2 became regression tests |
| D-08 | P2 | Dockerfile omitted `app/`; `httpx` missing from the `dev` extra, so 11 Console HTTP tests were silently skipped in the image | **Fixed**: `COPY app`; `httpx` added and pinned; image rebuilt and verified |
| D-13 (new) | P2 | **3 of 864 tests fail inside the Docker image** (text-geometry tests tuned on FreeType 2.13.3; the image's FreeType 2.14.3 shifts text 2 to 4 px) | **Not fixed on purpose** (loosening thresholds or skipping tests would hide a real stack sensitivity); documented in README, technical doc s10, `CLAUDE.md`, slides 10, 13, 18, 19, report 09 s3; data built in the image is unaffected |
| F-05, D-11 | P2 | "~15 s on one CPU" and "~3 min tests" not reproduced | Replaced by measured timings (about 1 min on 8 workers; tests 3 to 6 min) |
| F-07 | P2 | "32 or 34 mutation kinds" counts parametrisations; 100% is a development-set figure | "about 25 distinct mutation types, 1,547 sampled mutants" everywhere |
| EV-01, EV-02, F-11 | P2 | Unparseable Gemini replies sit inside false-alarm counts; the family comparison is confounded by route, temperature and token limit | Footnotes on slides 15 and 17; "not a family ranking" on slides 14, 15, 17 |
| F-09 | P2 | 447 tasks come from 120 independent scenarios; intervals treat tasks as independent | Stated on slides 12, 15, 18 |
| ARCH-04, red-team F1 to F3 | P2 | Failed API calls are scored as wrong answers by design (0 in all frozen runs); `eval` exits 0 when every call failed; the parser accepts truncated replies | Limit declared; report and Console flag runs with failed calls; recommended guard in 08 |
| (video check) | P2 | The Console and the generated reports still said "checked a second time from the pixels", "re-derived from the PNG pixels and printed text" and "byte for byte" / "byte-identical images" | **Fixed** in `app.js`, `api.py`, `report/build.py`; both reports regenerated (rebuild on unchanged code had reproduced them byte for byte, so only wording differs); video re-recorded; `09` "Late wording fix" |
| Research | P3 | Related work omitted the closest neighbours (MMIR, ScreenProof, Misleading ChartQA, Misviz); "first" language | Added; no "first" claim remains on the slides |

The full list (135 claim rows: 94 verified, 19 misleading, 18 not verified, 2 failed, 2 not completed) is in `03_PRESENTATION_CLAIM_AUDIT.csv`; the improvement plan with status per item is `08_IMPROVEMENT_PLAN.md`.

## D. Changed

* **Code (2 behaviour fixes, with tests):** `dashguard/eval/scoring.py`; `dashguard/web/api.py` and `dashguard/web/static/app.js`. **Wording only:** three Console strings, one API string and seven report-generator strings (reports regenerated), `09` "Late wording fix".
* **New:** `demo/` (captioned walkthrough video, no voice-over at audit time; an ElevenLabs AI voice-over version was added later on 6 Dec, see `demo/voiceover/`), `deck/deck_inputs.json` (team name, video link, review count source), static League Spartan TTFs in `deck/template/fonts/`.
* **Packaging:** `Dockerfile` (pinned install, `app/`), `constraints.txt` (73 pins), `pyproject.toml` (`dev` extra includes `httpx`).
* **Documents:** README, `docs/TECHNICAL_EXPLANATION.md` (new s12), `docs/DECLARATIONS.md` (new s6), `docs/ARCHITECTURE.md`, `docs/DEMO_SCRIPT.md`, `CLAUDE.md` (change log in `12_DOCUMENTATION_CHANGELOG.md`).
* **Deck:** `deck/build_final_deck.py` builds `DashGuard_Bench_Innodata_Final.pptx` and `.pdf` on the organisers' template; the baseline and earlier decks are in `deck/superseded/` (`13`, `14`).
* **Not changed on purpose:** generator, renderer, validator, thresholds, task files, images, answers, frozen results, model runs (`08` "Deliberately not done").
* Details and checks: `09_IMPLEMENTATION_CHANGELOG.md`.

## E. Tests and checks run

| Check | Result | Log |
|---|---|---|
| Unit and integration suite, build environment, before changes | 859 passed | `logs/pytest_baseline.txt` |
| Same, after changes (864 = +3 scoring, +2 Console) | 864 passed, 0 failed, 0 skipped | `logs/pytest_final.txt`; repeated (`logs/pytest_final_rerun.txt`) and once more after the late Console and report wording fix (3 min, 21:39 IST): 864 passed, `logs/pytest_after_wording.txt` |
| Same suite inside the Docker image, non-root | 864 run, **861 passed, 3 failed** (see C, D-13) | `logs/docker_pytest_full.txt`, `.summary.txt`; first run without `httpx` collected 853 (`docker_pytest_full_v1_without_httpx.txt`) |
| Same three tests under Matplotlib 3.10.6 with its wheel FreeType 2.6.1 | 2 of 3 fail | `logs/test_stack_comparison.txt` |
| Red-team suite (8 groups, 93 tests) on final code | 67 pass, 26 expected-fail (attacks still succeed and are documented), 0 failed, 0 unexpected pass | `logs/redteam_suite_final.txt`, report 07 addendum |
| Mutation suite | 779 of 779 and 768 of 768 caught in the frozen JSON; identical on a scratch re-run | `03b`; not re-run on the originals (it would overwrite evidence) |
| `dashguard repro` on scratch copies of both tiers | identical (193 of 193 and 118 of 118 images) | `logs/repro_final_scratch.txt` |
| Independent recomputation of all model metrics | 0 mismatches | `06`, `recalculated_results.json` |
| Docker non-root demo, three full builds, hard-tier build | exit 0; identical; validated | `logs/docker_*` |
| Console served and probed live; leakage probe | fixed; 48.7% against a 47.4% prior | `logs/console_final.log`, `console_leak_probe.json` |
| Legend-swap re-score of 23 saved runs | 0 `correct` flips | `runs/final_validated/legend_swap_rescore_summary.json` |
| Deck: build, fit check, PDF (20 pages), visual look at every slide | done; one template text box flagged by the conservative metric, fits in the image | `15` |

## F. Could not complete (and why)

* **Human review: 0 of 100 verdicts.** Only the team can review; not simulated.
* **Voiced walkthrough video:** no voice-over existed at audit time (update 6 Dec evening: `demo/dashguard_walkthrough_voiced.mp4` now has an AI voice-over made with ElevenLabs text-to-speech, see `demo/voiceover/`). A captioned screen recording of real runs (about 5 min 20 s, 1280x720, subtitles burned in, `.srt`/`.vtt` and a narration text for a later voice) was produced and verified: `demo/`. No ElevenLabs tool or local text-to-speech was available in this session, so no audio was made or faked. The team may add a voice (`demo/README.md`) or record its own from `docs/DEMO_SCRIPT.md`; the deck points at the file until a link is set.
* **Live Anthropic and OpenAI provider adapters:** no API keys exist; only the OpenAI-compatible adapter was exercised against a fake server. The Claude results come from headless Claude Code.
* **Model re-runs, a harder tier, a Sonnet-versus-Opus separation, Llama-4-Scout on the hard tier:** no credentials or quota (and the standard and hard tiers are at ceiling for the top models).
* **OCR or glyph check in the validator:** not added; a redesign could not be verified before the deadline.
* **Cross-machine determinism beyond the pinned image:** NOT VERIFIED. Pixels depend on the FreeType build.
* **Isolation of the Claude calls:** by construction (fresh folder, Read tool only); Read is not path-restricted and tool use was not logged. Token counts are consistent with one image per call (10 of 1,347 image calls above 8k input tokens). NOT VERIFIED beyond that.
* **Original first-pass failed rows and the unfinished runs (Llama hard, Mistral, Groq):** not retained; cannot be audited.
* **Google Slides version of the deck:** cannot be edited from this environment.

## G. Presentation changes

Twenty slides on the template; slide-by-slide record in `13_SLIDE_BY_SLIDE_CHANGELOG.md`, claim-to-evidence in `14_PRESENTATION_CLAIM_TRACEABILITY.md`, judge-style review in `15_FINAL_PRESENTATION_REVIEW.md`. Main changes: AWS wording and scope (slide 2); related work with MMIR and ScreenProof and no "first" (3); text-record-not-OCR strip (7); measured timings (9); deliverables with review and video marked as pending (10); needs-the-picture column corrected (11); variation limits stated (12); evidence scoped (13); title on slide 14 no longer claims reproducible model runs; honest vision-need split (16); truncated-reply footnotes (17); limits expanded and the 861-of-864 note (18); criteria rewritten and a "still to do (team)" strip (19). No result number changed; all are read from `metrics.json` by the builder.

## H. Remaining risks (ranked)

1. **Open team items** (voice-over or video link, human review, team name) are the most visible gaps against "practical impact and clarity" and "accuracy and validation".
2. **Top-of-scale saturation:** both tiers cannot separate Sonnet from Opus. The deck says so; a judge may still ask what the benchmark adds at the top.
3. **Text-record independence:** a judge reading `docs/TECHNICAL_EXPLANATION.md` s4 will see that printed-text answers are compared with the renderer's record and that a glyph swap would pass. It is conceded, not hidden.
4. **Container test result:** a judge who runs `pytest` in the container sees 3 failures. It is stated in the README and slides; the explanation (FreeType build) and the evidence that the data is unaffected are in `logs/test_stack_comparison.txt`.
5. **Statistical independence:** 447 tasks from 120 scenarios; intervals are optimistic.
6. **Provider confounds:** the family comparison is protocol-bound (route, temperature, token limit, one attempt).
7. **Latent scoring behaviour:** failed API calls count as wrong by design; none exist in the frozen runs.
8. **Fonts:** the PDF is an approximation; an export from PowerPoint may shift text on the densest slides (13, 15, 18).

## I. Jury assessment against the published criteria (no score given)

| Criterion (weight) | Strengths a judge can verify | Weaknesses a judge can find |
|---|---|---|
| Working implementation (25%) | One command per stage; deterministic seeded pipeline; non-root Docker demo exits 0; 864 tests (861 in the image); about a minute to build a validated set | 3 in-image test failures (explained); no video |
| Accuracy and validation (25%) | Answers by construction; geometry and colour re-measured from the PNG; 1,547 of 1,547 sampled mutants caught; independent recomputation of every metric; frozen artefacts verified | Printed text not OCR-checked; mutation is a development-set figure; 0 of 100 human verdicts |
| Meaningful variation (20%) | Five faults plus clean, twelve probes, three domains, twins, two tiers | Standard tier uses 2 of 4 base themes; 120 independent scenarios |
| Originality and engineering judgement (15%) | Reading versus auditing; false-alarm control; honest stop at the validator's floor; narrowed, cited positioning | Closest prior work (MMIR, ScreenProof, Chartographer) overlaps the concept; novelty is the combination |
| Practical impact and clarity (15%) | Grounded in cited AWS data; clear family split explained by false alarms; limits on one slide | Synthetic only; transfer untested; top models at ceiling |

## J. Final submission checklist

- [ ] Walkthrough: see `demo/` (captioned screen recording of a real run; the `_voiced` file has an AI voice-over, if present) or record your own from `docs/DEMO_SCRIPT.md` (check the Docker image with a command first). Put the URL in `video_link` in `deck/deck_inputs.json`.
- [x] Team name on slide 1: "DashGuard Bench", with the same leader and members, as in every earlier deck (confirmed from them on the user's instruction, 6 Dec). If the portal registration uses a different team name, change `team_name` in `deck/deck_inputs.json` and rebuild.
- [ ] Human review: fill the three y/n columns of `runs/full/human_review/review.csv` (60) and `runs/hard/human_review/review.csv` (40) if you can. The deck counts the completed rows itself (slides 8, 10, 13 notes, 18, 19), so no number needs editing by hand. Do not claim more than the sheets show.
- [ ] After any of those: `python3 deck/build_final_deck.py` and `python3 deck/render_pdf.py deck/DashGuard_Bench_Innodata_Final.pptx deck/DashGuard_Bench_Innodata_Final.pdf`.
- [ ] Fonts: static League Spartan TTFs (Regular, Medium, Bold; made from the template's bundled font, SIL OFL) are in `deck/template/fonts/`; install them on the machine that opens the `.pptx` (done on this Linux account in `~/.local/share/fonts`). Open the `.pptx` once in PowerPoint or Google Slides and look at slides 13, 15 and 18; that cannot be done from this environment.
- [ ] Keep `.env` out of the submission archive (it is git- and docker-ignored; check the zip or upload listing).
- [ ] Final sanity before upload: `make test` (864 pass, 3 to 6 min), `docker build -t dashguard .`, run a command in the image, then `docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" dashguard` (exit 0). Do not overwrite `runs/full` or `runs/hard`.
- [ ] Submit on Hack2Skill before **Sun 6 Dec 2026, 11:59 PM IST**, ideally two hours earlier. Files: deck (`.pptx` and `.pdf`), repository, `docs/`, `runs/full` and `runs/hard` outputs, `AUDIT/` (optional but supports the validation-evidence deliverable), video link.
- [ ] Keep `AUDIT/17_JURY_QA_PREPARATION.md` open for the Q&A; update Q19 and Q20 when review and video are done.
