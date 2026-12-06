# 15. Final presentation review (judge's read of `deck/DashGuard_Bench_Innodata_Final.pptx`)

> **Update, 6 Dec 2026 (late evening):** at the team's request the former slide 19 ("Evidence mapped to the judging criteria", including its "still to do" strip) was removed. The final deck has 19 slides: slides 1 to 18 are unchanged and the Thank-you slide, formerly slide 20, is now slide 19. References below to "slide 19" and to a 20-slide deck describe the state at audit time.

> **Update, 6 Dec 2026 (late evening), slide 18:** at the team's request slide 18 is now limits-only, titled "Scope and limits, with next steps" (three cards: scope today, evaluation protocol, validation status; all earlier limits kept with the same numbers). The "Documented fixes" and "Integrity rules" cards were removed from the deck; the fixes stay logged in `docs/TECHNICAL_EXPLANATION.md`, `AUDIT/` and on slide 13, and the integrity rules in `docs/DECLARATIONS.md`.

Date 2026-12-06. Reviewer stance: a hackathon judge who has the five weighted criteria, the Track 2 statement and 20 minutes, and who distrusts a polished deck. All 20 slides of the final PDF were looked at as images (slides 1, 10, 13, 14, 18, 19 again after the last rebuild); text overflow was checked with `deck/fitcheck.py` (one remaining flag, slide 1, is the template's own text box with a conservative font metric; the image shows the text fits). No score is given: the weights are published, the scoring rubric is not, and any number would be invented.

## 1. Format and compliance
| Check | Result |
|---|---|
| Built on the organisers' Innodata x H2S template | Yes: slides 1 to 10 keep the template's own sections in order, slides 11 to 19 are clones of its content slide, slide 20 is its Thank-you slide |
| Page count | 20 slides, PDF 20 pages (`pdfinfo`) |
| Every claim traceable | `14_PRESENTATION_CLAIM_TRACEABILITY.md` (every quantitative or evidential claim, with evidence and status); changes in `13_SLIDE_BY_SLIDE_CHANGELOG.md` |
| Numbers read from artefacts | Results table, charts and slide 17 are read from `runs/*/results/*/metrics.json` by the builder, which asserts no failed, partial or mock run; independent recalculation: 0 mismatches |
| Speaker notes | Present on slides 1 to 19 |
| Font | League Spartan must be installed for PowerPoint; the PDF is an approximation (`deck/render_pdf.py`), so a PowerPoint or Google Slides export is authoritative |
| Placeholders still open | the walkthrough-video link (slide 10 pointed at `demo/dashguard_walkthrough.mp4`, a captioned recording with no voice-over, at review time; it now points at `demo/dashguard_walkthrough_voiced.mp4`, which adds an ElevenLabs AI voice-over, until a link is set), human-review verdicts (slides 10, 13, 18, 19) |

## 2. Against the five criteria (what a judge can find on the slides, and what they will push on)
**Working implementation (25%).** Evidence on slides 5, 6, 9, 10, 19: eight-stage pipeline, one command per stage, Docker demo that exits 0 as a non-root user, 864 tests (861 inside the image, stated on slides 10, 13, 18, 19), about a minute to build 296 validated tasks on 8 cores. Pushback to expect: "does the container run the tests?" (answer: it does, 861 of 864 pass, 3 text-geometry tests are FreeType-sensitive, thresholds kept; `17_JURY_QA_PREPARATION.md` Q13) and "where is the video?" (open, team item).

**Accuracy and validation (25%).** Slides 7, 13, 14: answers by construction, a separate code path re-measures bars, light colours and swatches from the PNG, printed text is compared with the renderer's record and the slide says it is not OCR, 447 of 447 shipped tasks pass eight checks, 1,547 of 1,547 sampled mutants rejected (development-set figure, about 25 mutation types), 0 of 100 human verdicts recorded. Pushback to expect: the text-record independence limit (conceded on the slide and in Q2) and "mutation testing is self-graded" (conceded in Q15).

**Meaningful variation (20%).** Slides 11, 12: three domains, five fault types plus clean controls, twelve probe templates, paired twins for sensitivity and invariance, a standard and a hard tier. The deck no longer says "four themes, three complexity levels, no shortcut wins": it states two of four base themes in the standard tier, complexity 1 on clean controls only, and 447 tasks from 120 independent scenarios. This is the weakest criterion on the evidence and the deck says so; the hard tier is the balanced one.

**Originality and engineering judgement (15%).** Slides 3, 16, 17, 18: reading is separated from auditing, vision need and false alarms are measured, and the team stopped making the benchmark harder when the next step would have broken the validator's measurement-error floor. Positioning is narrowed to the combination (operational dashboards, five-fault taxonomy, panel localisation, no model anywhere in producing or scoring answers) and cites MMIR, ScreenProof, Chartographer, DashboardQA, CrossCheck-Bench, InterChart and Beyond Single Plots; no "first" claim remains. Pushback to expect: "MMIR already plants inconsistencies" (Q5) and "Claude helped build it and Claude scores 100%" (Q10).

**Practical impact and clarity (15%).** Slides 2, 15 to 17: AWS dashboard-failure data (802 failures in 30 days by one team, under 1% reported by users, detection time from up to 72 hours to under 1 hour; their failures were permission, filter and rendering errors, ours are synthetic stand-ins). Results show a clear family split (Claude 98 to 100%; Gemini and Llama 43 to 62%) explained by false alarms on clean dashboards, not by reading ability. Pushback to expect: "Sonnet and Opus both 100%, so what does it separate?" (Q8: it cannot rank them, and says so on slides 15 and 18) and "is the family comparison fair?" (no: routes differ, slide 14).

## 3. Slide-level notes a reviewer would write
| Slide | Strength | Remaining weakness |
|---|---|---|
| 1 | Team and track stated | Team name is a placeholder |
| 2 | One real, cited number set; scope of the AWS failures stated | AWS figures are one team's, one month |
| 3 | Honest related-work table, no "first" | A limited search, not a systematic review; stated |
| 4 | Real generated example with the planted fault boxed | One example only |
| 5 to 7 | Clear pipeline and the two paths (build, check) | Path B checks printed text against the renderer's record, not pixels; strip says so |
| 8, 9 | Everything declared; $0 paid credit | Account-cost figures are not independently auditable (worded that way) |
| 10 | Maps deliverables to files, states the (a), (b), (c) argument | Video and human review are open |
| 11, 12 | Fault taxonomy with a "needs the picture" column that does not oversell | Standard-tier variation is narrower than the old deck claimed |
| 13 | Three lines of evidence with scope on each | In-image tests 861 of 864; mutation figure is development-set |
| 14 | Blind pack, three conditions, deterministic scoring, route differences | Isolation of the Claude calls is by construction, not proven |
| 15 | Six models, intervals, ceiling stated | Tasks are not independent (120 scenarios); intervals optimistic |
| 16 | Splits visual, mixed and text tasks and shows the 48 pixel-only audits fall to 0 to 15% without the image | Text layer alone still scores 62 to 65%; stated |
| 17 | Reading versus auditing; false alarms 65, 72 and 68 of 72 for the weaker models | Per-fault scores partly reflect a bias to one fault label; stated |
| 18 | Limits and documented fixes on one page, including the 270-task repair | Dense; eight-pt text |
| 19 | Criteria mapped to evidence and slides; "still to do" strip | None beyond the open team items |

## 4. Things the deck does not claim (checked)
Human validation; a voiced walkthrough; OCR; byte-identical output on any machine; that every task needs vision; "first" at planting faults, clean controls or answers-from-data; transfer to real dashboards; a ranking of Sonnet against Opus; a ranking of model families; that the full test suite passes in Docker; that model runs are repeatable.

## 5. What would raise the deck's credibility fastest (all team actions)
1. Record the demo using `docs/DEMO_SCRIPT.md` and put the link on slide 10.
2. Fill in even 20 human-review verdicts and update "0 of 100" to the true number (do not round up).
3. Replace the placeholder team name if the portal needs one.
4. Export from PowerPoint or Google Slides once and look at slides 13, 15 and 18 (densest) for font substitution.
