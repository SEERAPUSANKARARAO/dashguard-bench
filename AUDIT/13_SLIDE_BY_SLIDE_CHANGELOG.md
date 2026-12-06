# 13. Slide-by-slide changelog

> **Update, 6 Dec 2026 (late evening):** at the team's request the former slide 19 ("Evidence mapped to the judging criteria", including its "still to do" strip) was removed. The final deck has 19 slides: slides 1 to 18 are unchanged and the Thank-you slide, formerly slide 20, is now slide 19. References below to "slide 19" and to a 20-slide deck describe the state at audit time.

> **Update, 6 Dec 2026 (late evening), slide 18:** at the team's request slide 18 is now limits-only, titled "Scope and limits, with next steps" (three cards: scope today, evaluation protocol, validation status; all earlier limits kept with the same numbers). The "Documented fixes" and "Integrity rules" cards were removed from the deck; the fixes stay logged in `docs/TECHNICAL_EXPLANATION.md`, `AUDIT/` and on slide 13, and the integrity rules in `docs/DECLARATIONS.md`.

Baseline: `deck/DashGuard_Bench_Innodata_Template.pptx` (20 slides, built by `deck/build_template_deck.py`, unchanged). Final: `deck/DashGuard_Bench_Innodata_Final.pptx` and `.pdf` (20 slides, built by `deck/build_final_deck.py`). Both sit on the organisers' Innodata x H2S template: backgrounds, headings, League Spartan fonts and the gradient bar are the template's own. Team name ("DashGuard Bench"), Track 2, leader and members are unchanged. Finding IDs refer to `03_PRESENTATION_CLAIM_AUDIT.csv`, `03b`, `04` to `07`, `10`.

| Slide | Heading (template) | What changed | Why (finding) |
|---|---|---|---|
| 1 | Cover | Problem statement: "re-derived independently from pixels" becomes "known by construction and re-checked by independent code"; shortened to fit | F-04, ARCH-01 |
| 2 | Brief about the Idea | AWS cards: "up to 72 h → < 1 h", "found by one AWS team", "had a corresponding user report"; body no longer says answers are re-derived from pixels; source line names the authors and says the AWS failures were permission, filter and rendering errors, ours synthetic stand-ins | AWS verification, research audit, F-04 |
| 3 | Opportunity | Related work now leads with the closest neighbours (MMIR, ScreenProof) and keeps the others; "we do not claim to be first to plant faults, use clean controls or derive answers from data"; USP: separate code re-measures the PNG and printed text, "same files in the pinned Docker image", "about a minute on 8 cores" (was "15 seconds"), vision need stated as the measured 48 pixel-only audits (was "text-only runs collapse"); footnote lists authors and venues; notes add the hedge "in a limited search" | 10_RESEARCH_POSITIONING, F-03, F-05, D-03 |
| 4 | Features | "4 themes across the two tiers (standard base set: 2)" replaces "4 themes, 3 complexity levels"; independent answers rephrased; "same seed, same files in the pinned Docker image"; Console called read-only | F-02, F-04, D-03 |
| 5 | Process flow | Stage 5 reads "Re-measure PNG and text"; judge card says "a 51-task demo ... exits 0 with --user" | F-06, D-14 |
| 6 | Wireframes | Intro no longer says the Console triggers pipelines (it is read-only; the CLI runs the stages); notes mention that evidence and capability tags are withheld before the reveal | red-team E1/E2, Console fix |
| 7 | Architecture | Path B label: "re-measures the PNG; its five measuring modules never import the generator"; node "PNG + printed text, inputs of the re-measurement"; bottom strip says printed-text answers are compared with the renderer's own record, not OCR; notes disclose the glyph-swap red-team result | F-04, ARCH-01, B11 |
| 8 | Technologies | Test count; "about 25 mutation types, 1,547 mutants"; "human-review sheets (verdicts pending)"; Docker "Python 3.11, pinned dependencies, run with --user" | F-07, F-01, D-03 |
| 9 | Cost | KPIs: "~1 min to build 296 validated tasks (8 cores; ~2 min on one)" replaces "~15 s on one CPU"; "~3–6 min to run all 864 tests (14 cores)" replaces "~3 min"; OpenRouter cost marked "account figures, not independently auditable" | F-05, D-11 |
| 10 | Requirements | Row 1: Docker builds a 51-task demo, `make test` runs the suite (was "tests ... end to end"); row 3: "1,547 sampled mutants", review sheets "prepared; verdicts pending (0 of 100)"; row 5: video "to be recorded by the team"; (a) rewritten to the measured numbers; (c) states the text-record caveat | F-01, D-14, F-03, F-04 |
| 11 | Task design | Needs the picture: blank panel "No (text cue)" (was "Partly"), status "Mostly" (was "Yes"); explanatory strip says only label-vs-bar and legend swap are strictly pixel-only | F-03, VIS |
| 12 | Variation | Variation axes: themes stated honestly (4 across the two tiers; standard base light and contrast), "447 tasks from 120 independent scenarios" replaces "No colour or layout shortcut wins" | F-02, F-09 |
| 13 | Validation evidence | "sampled corrupted tasks", "rebuilt byte for byte on the build machine", test count; fourth defect bullet (internal audit found two more, fixed); checks list says printed text is checked against the renderer's record (not OCR); footnote: about 25 mutation types, pixels identical only within one stack | F-07, F-04, D-03 |
| 14 | Protocol | Models card adds isolation by construction (Read tool not path-restricted) and "routes differ in temperature and token limit, so rows are not a family ranking" | F-10, F-14, EV-02 |
| 15 | Results table | "so they cannot be ranked"; "not a family ranking"; footnote: tasks treated as independent (120 scenarios), 8 truncated Gemini replies count as wrong | EV-01, EV-02, EV-04, F-11 |
| 16 | Vision necessity | Title "Without the picture, pixel-only faults vanish" (was "Remove the picture and accuracy collapses"); new "honest split" card (123 visual, 106 mixed, 67 text; text-solvable tasks are reading controls); notes give the text-layer figures | F-03, VIS-F1 |
| 17 | Reading vs auditing | Footnote on truncated replies (Flash 65 includes 1, Flash-Lite 72 includes 3; parsed 64 and 69) and Haiku's one hard-tier false alarm; "standard clean dashboards" | F-11, EV-01 |
| 18 | Limits and fixes | Limits card expanded to eight items (text record not OCR, 2 of 4 base themes, 120 scenarios, isolation, unfinished runs, human review); fixes card adds the 6 Dec audit and the legend-swap rescore (0 flips in 23 runs); "first-pass" marker on 37.2% and 9.5% | F-02, F-04, F-10, F-13 |
| 19 | Criteria | Evidence column rewritten to match the corrected claims; team strip removed (team is on the cover) and replaced with the three items only the team can finish (video, review verdicts, team name); "internal audit" wording | F-01, F-02, F-04 |
| 20 | Thank you | Unchanged (template slide) | none |

## What did not change
Every number in the results table, both charts and slide 17 is read from `runs/*/results/*/metrics.json` by the build script, which asserts that no run is failed, partial or mock. No result was altered: the legend-swap rescore changes only partial-credit element scores, which no slide reports.

## Deck inputs (added after the in-image test run)
`deck/deck_inputs.json` now holds the team name, a confirmed flag, the video link or file; the builder reads them. The human-review count is computed from the verdict columns of the two review sheets (a task counts when all three y/n columns are filled), so slides 8, 10, 13 (notes), 18 and 19 can no longer disagree with the sheets; with 0 verdicts the text is unchanged from the version reviewed above.

## Open items on the deck (team)
* Slide 10: the walkthrough-video link (not recorded) and, if the portal wants a link, an upload to Google Slides or Drive (Google Slides cannot be edited from this environment).
* Slide 1: confirm the real team name (placeholder "DashGuard Bench").
* Slide 19 / 13 / 10: update "0 of 100" once the review verdicts are recorded.
* League Spartan must be installed for PowerPoint; the PDF is an approximation made by `deck/render_pdf.py` (LibreOffice is not installed here), so a PowerPoint or Google Slides export is authoritative if available.

## Late changes (after the in-image test run, 6 Dec evening)
The Docker image was found to pass 861 of the 864 tests (3 text-geometry tests are FreeType-sensitive; `09_IMPLEMENTATION_CHANGELOG.md` section 3). The deck was rebuilt (`deck/build_final_deck.py`, PDF 20 pages) with these wording changes only; no number from a model run changed:

| Slide | Change |
|---|---|
| 5 (notes) | "byte-identical tasks and images" became "identical tasks, and identical images within one pinned software stack" |
| 10 | Row 1: "make test (864 pass; 861 inside the image, see slide 18)" |
| 13 | Test KPI "864 offline tests; 861 pass in the Docker image"; footnote adds the 3 FreeType-sensitive tests, thresholds kept, data built in the image validates |
| 18 | Limits card: unfinished runs and human review merged into one item; new item "In Docker 861 of 864 tests pass; 3 text-geometry tests are FreeType-sensitive (data unaffected)" |
| 19 | Working-implementation row: "864 tests pass (861 inside the image)" |
| 14 | Title "Blind, deterministic, reproducible evaluation" became "Blind evaluation with deterministic scoring" (model responses are one attempt each and not re-run; saved responses re-score identically, which is what the claim should say); "an OCR upper bound" became "a perfect-OCR upper bound" |

The baseline deck `DashGuard_Bench_Innodata_Template.pptx/.pdf` was moved into `deck/superseded/` (moved, not edited or deleted). `00_EVIDENCE_BASELINE.sha256` still lists it at the old path, so a checksum run reports it as missing, which is expected.
