"""Build the DashGuard Bench submission deck (PPTX, then PDF).

    python3 deck/build_pptx.py            # writes deck/DashGuard_Bench_Submission.pptx (+ .pdf if LibreOffice is found)

Every number on a slide is copied from a measured artefact in this repository
(runs/full, runs/hard, docs/TECHNICAL_EXPLANATION.md). Regenerate rather than hand-edit.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pptx.chart.data import CategoryChartData  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

from pptx_builder import (  # noqa: E402
    Theme, _fill, _p, arrow, bullets, callout, check_bounds, dbox, footer, footnote, header,
    image, kpi, new_deck, pillar, rgb, table, txt,
)

ASSETS = HERE / "assets"
OUT = HERE / "DashGuard_Bench_Submission.pptx"

# --------------------------------------------------------------------------- brand
th = Theme(
    primary="1B2A49", primary_dark="111C34", accent="F2A900",
    ink="1D2433", mute="566073", grey="C5CCD8", light="EEF2F8", light2="DCE4F0",
    white="FFFFFF", font="Arial",
    tag="Innodata AI Hackathon 2026  ·  Track 2  ·  Visual Task Factory",
)
# chart series colours, validated with the dataviz skill's validate_palette.js (light surface, all checks PASS)
C_IMAGE, C_TEXT, C_QONLY = "2457C5", "CC6A00", "2A9D8F"
MONO = "Courier New"

TEAM = [
    ("SR", "Sankara Rao Seerapu", "Team Leader"),
    ("MG", "Muni Gayathri", "Team Member"),
    ("KM", "Khan Mahmoodurrahman", "Team Member"),
]


# --------------------------------------------------------------------------- measured numbers
import json  # noqa: E402

RUNS = HERE.parent / "runs"


def metric(tier, run_dir):
    """The single model-run record from runs/<tier>/results/<run_dir>/metrics.json, or None if that run does not exist."""
    f = RUNS / tier / "results" / run_dir / "metrics.json"
    if not f.exists():
        return None
    m = json.loads(f.read_text(encoding="utf-8"))["runs"][0]
    assert m["api_error_rate"]["k"] == 0 and m["coverage"]["k"] == m["n_tasks_in_dataset"], f"{run_dir}: failed or partial run"
    assert not m["is_mock"]
    return m


def pct(m, with_ci=False):
    if m is None:
        return "–"
    o = m["overall"]
    txt_ = f"{o['accuracy'] * 100:.1f}%" if o["accuracy"] < 1 else "100%"
    return f"{txt_} ({o['ci_low'] * 100:.0f}–{o['ci_high'] * 100:.0f})" if with_ci else txt_


# --------------------------------------------------------------------------- local helpers
def rect(slide, l, t, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    sh = slide.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    _fill(sh, rgb(fill), rgb(line) if line else None, 1.0)
    return sh


def dark_bg(slide, color=None):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = rgb(color or th.primary_dark)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def label(slide, l, t, w, text, color, size=9, bold=True):
    return txt(slide, th, l, t, w, 0.26, text, size, rgb(color), bold=bold)


def picture(slide, name, l, t, w):
    pic = slide.shapes.add_picture(str(ASSETS / name), Inches(l), Inches(t), width=Inches(w))
    pic.line.color.rgb = rgb(th.grey)
    pic.line.width = Pt(0.75)
    return pic


def card_text(slide, l, t, w, h, title, body, fill=None, title_color=None):
    """A tinted card with a bold title line and body text."""
    box = rect(slide, l, t, w, h, fill or th.light, th.light2)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, Pt(7))
    _p(tf.paragraphs[0], title, 11, rgb(title_color or th.primary_dark), True, font=th.font)
    _p(tf.add_paragraph(), body, 10, rgb(th.ink), font=th.font)
    return box


def bar_chart(slide, l, t, w, h, cats, series, colors):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(l), Inches(t), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.font.size = Pt(9)
    ch.font.name = th.font
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(9)
    plot = ch.plots[0]
    plot.gap_width = 60
    plot.overlap = 0
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = '0.0"%"'
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(8.5)
    dl.font.bold = True
    dl.font.color.rgb = rgb(th.ink)
    for s, c in zip(plot.series, colors):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(c)
        s.format.line.fill.background()
    va = ch.value_axis
    va.minimum_scale, va.maximum_scale, va.major_unit = 0, 112, 25
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb("E3E8F0")
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(8.5)
    va.tick_labels.number_format = '0"%"'
    va.tick_labels.number_format_is_linked = False
    va.visible = False
    ca = ch.category_axis
    ca.format.line.color.rgb = rgb("9AA5B8")
    ca.tick_labels.font.size = Pt(10)
    ca.has_major_gridlines = False
    return gf


FOOT = "DashGuard Bench"
N_SLIDES = 17
prs, S = new_deck(N_SLIDES)

# =========================================================================== 1. Title
s = S[0]
dark_bg(s)
rect(s, 0, 0, 0.18, 5.625, th.accent)
label(s, 0.6, 0.55, 5.2, "INNODATA AI HACKATHON 2026   ·   TRACK 2   ·   VISUAL TASK FACTORY", th.accent, 8.5)
txt(s, th, 0.6, 0.95, 5.0, 0.8, "DashGuard Bench", 38, rgb(th.white), bold=True)
txt(s, th, 0.6, 1.8, 4.7, 1.0,
    "A synthetic visual task factory that tests whether frontier multimodal models can catch wrong dashboards",
    14.5, rgb(th.light2))
rect(s, 0.62, 3.0, 1.4, 0.05, th.accent)
label(s, 0.6, 3.2, 3.0, "TEAM", th.accent, 8.5)
y = 3.48
for i, (_, name, role) in enumerate(TEAM):
    txt(s, th, 0.6, y, 3.1, 0.3, name, 12.5, rgb(th.white), bold=(i == 0))
    txt(s, th, 3.15, y + 0.012, 1.9, 0.3, role, 10, rgb(th.grey))
    y += 0.34
txt(s, th, 0.6, 4.95, 4.5, 0.3, "Submission  ·  December 2026", 9, rgb(th.grey))
# hero image + metric chips
picture(s, "hero_dark.png", 5.5, 0.75, 4.0)
txt(s, th, 5.5, 3.3, 4.0, 0.25, "A dashboard rendered by the pipeline, with one injected fault", 8.5, rgb(th.grey), italic=True)
chips = [("447", "validated tasks"), ("100%", "mutants caught"), ("6", "models tested")]
x = 5.5
for big, small in chips:
    c = rect(s, x, 3.75, 1.26, 0.95, th.primary, "3A4A6B", MSO_SHAPE.ROUNDED_RECTANGLE)
    tf = c.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    _p(tf.paragraphs[0], big, 20, rgb(th.accent), True, PP_ALIGN.CENTER, font=th.font)
    _p(tf.add_paragraph(), small, 8.5, rgb(th.light2), align=PP_ALIGN.CENTER, font=th.font)
    x += 1.37
notes(s, "DashGuard Bench: a task factory that renders operational dashboards with exactly one injected content-integrity fault "
         "(or none), then measures whether frontier models can detect, classify and localise it. Team: Sankara Rao Seerapu (leader), "
         "Muni Gayathri, Khan Mahmoodurrahman.")

# =========================================================================== 2. Problem
s = S[1]
header(s, th, "Dashboards can load fine and still be wrong")
for i, (big, small) in enumerate([
    ("802", "content failures in 30 days (one team)"),
    ("< 1%", "of them were reported by a user"),
    ("72 h → < 1 h", "detection time after automated checking"),
]):
    kpi(s, th, 0.5 + i * 3.075, 1.25, 2.85, 1.0, big, small)
bullets(s, th, 0.5, 2.5, 4.5, 2.3, [
    "A KPI disagrees with its table total",
    "A bar is drawn at the wrong height",
    "A panel goes blank, a status light shows the wrong colour",
    "Nothing crashes and nothing alerts, so people act on bad numbers",
], size=12.5, gap=8)
callout(s, th, 5.3, 2.5, 4.2, 1.0, "Why a miss matters",
        "A wrong KPI that nobody catches drives a real decision on bad data.")
callout(s, th, 5.3, 3.65, 4.2, 1.0, "Why a false alarm matters",
        "A model that cries wolf on healthy dashboards wastes review time and erodes trust, so we measure both.")
footnote(s, th, "Source: AWS Machine Learning Blog, “How an AWS team detects dashboard content failures at scale using Amazon Bedrock”, 2 Sep 2026.")
footer(s, th, FOOT, 2)
notes(s, "Application: automated trust-checking of operational dashboards in manufacturing, retail and logistics. The real-world evidence is the AWS "
         "blog post: 802 content failures in 30 days, under 1% reported by users. We test whether a multimodal model can find such faults from a screenshot.")

# =========================================================================== 3. Pipeline
s = S[2]
header(s, th, "One pipeline from synthetic scenario to scored model")
stages = [
    ("Scenario", "Typed dashboard spec: 3 domains, 4 themes, 3 levels"),
    ("Fault", "Exactly one injected fault, or none (clean control)"),
    ("Tasks", "Audit and probe questions plus reference answers"),
    ("Render", "Deterministic PNG plus printed-text layer"),
    ("Validate", "Re-derive every answer from the pixels"),
    ("Evaluate", "Blind pack to the models, image or text only"),
    ("Report", "Deterministic scores, intervals, evidence"),
]
bw, gap, x0 = 1.08, 0.2, 0.62
for i, (name, desc) in enumerate(stages):
    x = x0 + i * (bw + gap)
    dbox(s, th, x, 1.3, bw, 0.62, name, fill=rgb(th.primary), txtc=rgb(th.white), size=11.5, bold=True, line=rgb(th.primary))
    txt(s, th, x - 0.05, 2.02, bw + 0.1, 1.0, desc, 8.8, rgb(th.mute), align=PP_ALIGN.CENTER)
    if i < len(stages) - 1:
        arrow(s, th, x + bw + 0.01, 1.51, 0.18, 0.2)
callout(s, th, 0.5, 3.2, 4.4, 1.55, "The key idea",
        "Reference answers come from the generator’s spec. The validator re-derives them from the image pixels and printed text only: "
        "two independent code paths, and no model anywhere in the factory.")
callout(s, th, 5.1, 3.2, 4.4, 1.55, "Built to repeat",
        "Python, Pydantic, NumPy and Matplotlib with a bundled font. No browser is needed, a fixed seed gives byte-identical images, "
        "and one command runs each stage.")
footer(s, th, FOOT, 3)
notes(s, "Seven stages. Truth is established at generation time from the spec, and then independently re-measured from the rendered PNG by code "
         "that is forbidden (by an automated test) from importing the truth or fault code. No LLM writes, checks or judges any answer.")

# =========================================================================== 4. Fault catalogue
s = S[3]
header(s, th, "Five visual faults plus a clean control")
rows = [
    ["Fault", "What is wrong in the image", "Evidence that makes it answerable", "Needs the picture?"],
    ["Value mismatch", "One of three printings of a metric differs", "The other two agree", "No (text)"],
    ["Label vs bar height", "A bar’s label disagrees with its height", "Axis ticks and gridlines", "Yes"],
    ["Blank panel", "A chart or table panel is empty", "Its content appears in other panels", "Partly"],
    ["Status vs threshold", "Light colour contradicts value and rule", "Value and rule printed on the panel", "Yes"],
    ["Legend swap", "Two legend colours are exchanged", "Series names at line ends, in colour", "Yes"],
    ["Clean control", "Nothing is wrong", "Measures false alarms", "n/a"],
]
table(s, th, rows, 0.5, 1.25, 9.0, [1.6, 3.2, 3.0, 1.2], row_h=0.44)
callout(s, th, 0.5, 4.5, 9.0, 0.55, "In plain terms",
        "Each fault is something a person scanning a dashboard could catch, and each is provably identifiable from the image alone.", size=10)
footer(s, th, FOOT, 4)
notes(s, "Faults map to the failure modes in the AWS case: incorrect, blank and inconsistent content. Each fault keeps the evidence needed to identify it, "
         "so every task is answerable from the image. The picture-needed labels are assigned at generation time and later tested with text-only conditions.")

# =========================================================================== 5. Example
s = S[4]
header(s, th, "What a model sees: one fault, visible only in pixels")
W = 5.9
picture(s, "example.png", 0.5, 1.2, W)
k = W / 1600.0  # image px -> inches (the source image is 1600 x 1000)
hl = rect(s, 0.5 + 540 * k, 1.2 + 735 * k, 92 * k, 211 * k, th.white)
hl.fill.background()
hl.line.color.rgb = rgb(th.accent)
hl.line.width = Pt(2.5)
callout(s, th, 6.65, 1.2, 2.85, 1.12, "The fault",
        "Chicago-Dallas is labelled 7,122 but its bar reaches about 9,700, taller than the 8,760 bar beside it.", size=9.5)
callout(s, th, 6.65, 2.42, 2.85, 1.12, "Why it needs the picture",
        "The printed labels still add up to the panel total (34,969), so text alone cannot reveal it.", size=9.5)
callout(s, th, 6.65, 3.64, 2.85, 1.12, "Expected answer",
        "Faulty · label_geometry_mismatch · panel “Pallets split by lane”", size=9.5)
footnote(s, th, "Generated by the pipeline (seed 20261204, spec d20261218). The orange box was added for this slide.")
footer(s, th, FOOT, 5)
notes(s, "A concrete audit task. The bar for Chicago-Dallas was drawn at about 9,700 while its printed label says 7,122 (a 25% gap of the axis range). "
         "Because the printed labels still sum to the annotated total, a model reading only text cannot find this; it must compare the bar against the gridlines.")

# =========================================================================== 6. Variation
s = S[5]
header(s, th, "Meaningful variation, not renamed objects")
thumbs = [("t_logistics_light.png", "Logistics · light"), ("t_retail_contrast.png", "Retail · high contrast"),
          ("t_mfg_dark.png", "Manufacturing · dark"), ("t_mfg_warm.png", "Manufacturing · warm")]
for i, (f, cap) in enumerate(thumbs):
    x = 0.5 + i * 2.3
    picture(s, f, x, 1.15, 2.1)
    txt(s, th, x, 2.47, 2.1, 0.24, cap, 8.5, rgb(th.mute), align=PP_ALIGN.CENTER)
pw = 2.9
pillar(s, th, 0.5, 2.8, pw, 1.78, "Audit tasks (152)",
       ["Is it consistent? Which fault, which panel?", "Clean twin: same scenario, no fault", "Restyled twin: new theme, same content"],
       "Measures sensitivity and invariance")
pillar(s, th, 3.55, 2.8, pw, 1.78, "Probe tasks (144)",
       ["12 perception templates", "Bar value, line peak, table maximum, status colour", "Never mention faults"],
       "Pinpoints which capability fails")
pillar(s, th, 6.6, 2.8, pw, 1.78, "Variation axes",
       ["3 domains, 4 themes, 3 complexity levels", "5 faults plus clean: 80 faulty, 72 clean audits", "Difficulty 1 to 5 from gaps and density"],
       "No colour or layout shortcut wins")
footer(s, th, FOOT, 6)
notes(s, "Variation comes from different visual relationships (reconciliation across panels, label versus geometry, colour-to-series mapping, status light versus rule, "
         "empty content) and from paired twins that let us measure sensitivity (faulty versus clean twin) and invariance (same answer after a pure restyle).")

# =========================================================================== 7. Independence
s = S[6]
header(s, th, "Answers known by construction, re-derived independently", size=20)
label(s, 0.5, 1.2, 6.5, "PATH A  ·  CONSTRUCTION  (tasks and faults code)", th.primary, 8.5)
label(s, 0.5, 2.62, 6.5, "PATH B  ·  INDEPENDENT RE-DERIVATION  (validate code, never imports path A)", "9A6B00", 8.5)
laneA, laneB = 1.5, 2.92
for y, items, fill in ((laneA, ["Generator spec", "Fault record and truth functions", "Reference answer"], th.primary),
                       (laneB, ["PNG pixels and printed text layer", "Re-measure bars, colours, text", "Re-derived answer"], "7A5A00")):
    xs = [0.5, 2.7, 4.9]
    ws = [1.8, 1.9, 1.7]
    for j, (xx, ww, it) in enumerate(zip(xs, ws, items)):
        dbox(s, th, xx, y, ww, 0.8, it, fill=rgb(fill), txtc=rgb(th.white), size=10, bold=True, line=rgb(fill))
        if j < 2:
            arrow(s, th, xx + ww + 0.04, y + 0.3, 0.2, 0.2)
    arrow(s, th, 6.64, y + 0.3, 0.22, 0.2)
cmp_box = dbox(s, th, 6.95, 1.5, 2.55, 2.22, "Compare", fill=rgb(th.light), txtc=rgb(th.primary_dark), size=16, bold=True, line=rgb(th.accent))
_cp = cmp_box.text_frame.add_paragraph()
_p(_cp, "The two answers must match, or the task is rejected", 11, rgb(th.ink), align=PP_ALIGN.CENTER, font=th.font)
_cp.space_before = Pt(6)
callout(s, th, 0.5, 4.0, 4.4, 0.85, "Independence is enforced",
        "An automated test fails if the validator imports the truth or fault code.", size=9.5)
callout(s, th, 5.1, 4.0, 4.4, 0.85, "No model, ever",
        "No LLM writes, checks or judges an answer. Scoring is plain deterministic code.", size=9.5)
footer(s, th, FOOT, 7)
notes(s, "This answers the statement's requirement that reference answers be validated independently of the evaluated model. Path A knows the answer because it built the fault. "
         "Path B only sees the PNG and the printed text and re-measures bar heights, light colours, swatches and text. A disagreement rejects the task.")

# =========================================================================== 8. Validation evidence
s = S[7]
header(s, th, "Validation evidence: checked three ways")
for i, (big, small) in enumerate([
    ("447", "tasks pass all eight checks"),
    ("1,547", "corrupted tasks all caught"),
    ("311 images", "rebuilt byte for byte"),
    ("859", "offline tests pass"),
]):
    kpi(s, th, 0.5 + i * 2.283, 1.2, 2.15, 1.0, big, small)
txt(s, th, 0.5, 2.38, 5.0, 0.28, "Defects the validation found, and we fixed", 11.5, rgb(th.primary_dark), bold=True)
bullets(s, th, 0.5, 2.7, 5.0, 2.2, [
    "3.4% of one fault family was solvable from text alone, so the generator now makes only the pixels reveal it",
    "A probe’s answer marker was hidden under another series, so the generator now requires separation",
    "One mutation “survivor” was a no-op in our own test, not a validator gap, so the test was fixed",
], size=10.5, gap=6)
rect(s, 5.75, 2.4, 3.75, 2.5, th.light, th.light2)
txt(s, th, 5.9, 2.46, 3.5, 0.28, "Eight checks per task", 11.5, rgb(th.primary_dark), bold=True)
bullets(s, th, 5.9, 2.78, 3.5, 2.1, [
    "Spec and declared fault agree", "Image integrity and hashes", "Legibility: no clipping or overlap",
    "Text-layer re-derivation", "Pixel re-derivation", "Evidence is sufficient and visible",
    "Answer format sane", "Blind pack leaks nothing",
], size=9.5, gap=2)
footnote(s, th, "447 = 296 standard + 151 hard tasks; 1,547 = 779 + 768 mutants (32 to 34 kinds: wrong answers, swapped images, tampered pixels or specs, too-subtle faults).")
footer(s, th, FOOT, 8)
notes(s, "Three independent lines of evidence: independent re-derivation (all 447 shipped tasks pass), mutation testing (every corrupted task rejected) and reproducibility "
         "(rebuilding from the seed gives identical tasks and images: 193 standard plus 118 hard). We list defects the validation caught and what we changed.")

# =========================================================================== 9. Evaluation protocol
s = S[8]
header(s, th, "Blind, deterministic, reproducible evaluation")
pw, gp = 2.15, 0.133
specs = [
    ("Blind pack", ["Opaque task ids and file names", "Shuffled order", "Question and image only: never the spec, fault record or answer"], "Models cannot look answers up"),
    ("Three conditions", ["Image and question", "Printed text layer only (an OCR upper bound)", "Question only"], "Shows what needs vision"),
    ("Scoring", ["No LLM judge", "Audit: detection 0.4, class 0.2, panel 0.3, element 0.1", "Numbers within tolerance"], "Same answer, same score"),
    ("Metrics", ["Accuracy with 95% Wilson intervals", "Detection F1, localisation, false alarms", "Sensitivity and invariance on twins"], "Honest about uncertainty"),
]
for i, (title, items, ben) in enumerate(specs):
    pillar(s, th, 0.5 + i * (pw + gp), 1.2, pw, 2.1, title, items, ben)
callout(s, th, 0.5, 3.95, 9.0, 0.95, "Models evaluated",
        "Claude Haiku, Sonnet and Opus 5.5 through headless Claude Code (v2.1.336), each call in a fresh folder holding only the image; "
        "Gemini 2.5 Flash, Gemini 3.1 Flash-Lite and Llama-4-Scout through their provider APIs. One attempt per task; "
        "every run records model id, prompt hash and image hash.", size=10)
footer(s, th, FOOT, 9)
notes(s, "Evaluated models see only the blind pack. We ran each model under image, text-layer and question-only conditions to measure how much of the benchmark needs vision. "
         "No Anthropic API key was available, so the Claude models ran through headless Claude Code with per-call isolation. Gemini and OpenRouter keys were found late and used for three more models, image condition only. "
         "The OpenAI and Anthropic API providers are implemented and tested only against fake servers; incomplete runs are not reported.")

# =========================================================================== 10. Results table
s = S[9]
header(s, th, "Results: strong with the image, weak without it")
def _rd(provider, model, cond="image"):
    return f"{provider}__{model}__{cond}"


MODELS = [
    ("Claude Haiku 5.5", "claude_cli", "claude-haiku-5-5"),
    ("Claude Sonnet 5.5", "claude_cli", "claude-sonnet-5-5"),
    ("Claude Opus 5.5", "claude_cli", "claude-opus-5-5"),
    ("Gemini 2.5 Flash", "gemini", "gemini-2.5-flash"),
    ("Gemini 3.1 Flash-Lite", "gemini", "gemini-3.1-flash-lite"),
    ("Llama-4-Scout", "openrouter", "meta-llama-llama-4-scout"),
]
rows = [["Model", "Standard · image (296)", "Hard · image (151)", "Text layer only", "Question only"]]
for name, prov, mid in MODELS:
    std, hard = metric("full", _rd(prov, mid)), metric("hard", _rd(prov, mid))
    rows.append([name, pct(std, True), pct(hard, True) if hard else "not completed",
                 pct(metric("full", _rd(prov, mid, "text_layer"))), pct(metric("full", _rd(prov, mid, "question_only")))])
HARD_TEXT = {n: pct(metric("hard", _rd("claude_cli", mid, "text_layer"))) for n, _, mid in MODELS[:2]}
table(s, th, rows, 0.5, 1.15, 9.0, [2.2, 2.3, 1.9, 1.3, 1.3], row_h=0.33)
callout(s, th, 0.5, 3.6, 2.9, 1.3, "Ceiling effect, stated plainly",
        "Sonnet and Opus answer 447 of 447 tasks across both tiers (95% lower bound 99.1%), so this task set cannot rank them.", size=9)
callout(s, th, 3.55, 3.6, 2.9, 1.3, "Not guessable",
        "No-model baselines score 29% (always “consistent”), 20% (random) and 13% (always “faulty”) on the standard tier.", size=9)
callout(s, th, 6.6, 3.6, 2.9, 1.3, "Read, but cannot audit",
        "The three non-Claude models score 84 to 98% on reading probes but 5 to 27% on audits: they flag 65, 72 and 68 of 72 clean dashboards.", size=9)
footnote(s, th, f"95% Wilson intervals in brackets; – = not run; prompt v1, one attempt per task, 0 API errors. Hard-tier text layer: Haiku {HARD_TEXT['Claude Haiku 5.5']}, Sonnet {HARD_TEXT['Claude Sonnet 5.5']}.")
footer(s, th, FOOT, 10)
notes(s, "Headline numbers. With the image, the stronger models are perfect on both tiers; Haiku makes five errors on the standard tier and four on the hard tier. "
         "We state the ceiling effect openly: the benchmark cannot separate Sonnet from Opus, but it cleanly shows that vision is what produces the score. "
         "The Gemini and Llama rows were run once with the default prompt; they describe this protocol, not a ranking of model families. Llama did not finish the hard tier because the OpenRouter credit ran out.")

# =========================================================================== 11. Vision necessity charts
s = S[10]
header(s, th, "Remove the picture and accuracy collapses")
txt(s, th, 0.5, 1.2, 4.4, 0.28, "All 296 standard tasks", 11.5, rgb(th.primary_dark), bold=True)
bar_chart(s, 0.5, 1.45, 4.4, 2.6, ["Haiku 5.5", "Sonnet 5.5"],
          [("Image", (98.3, 100.0)), ("Text layer only", (65.2, 62.2)), ("Question only", (19.3, 21.3))],
          [C_IMAGE, C_TEXT, C_QONLY])
txt(s, th, 5.1, 1.2, 4.4, 0.28, "Faults visible only in the pixels (48 audits)", 11.5, rgb(th.primary_dark), bold=True)
bar_chart(s, 5.1, 1.45, 4.4, 2.6, ["Haiku 5.5", "Sonnet 5.5"],
          [("Image", (95.8, 100.0)), ("Text layer only", (0.0, 14.6)), ("Question only", (0.0, 0.0))],
          [C_IMAGE, C_TEXT, C_QONLY])
callout(s, th, 0.5, 4.2, 9.0, 0.7, "In plain terms",
        "Label-versus-bar-height and legend-swap faults scored 0 of 16 without the image for both models: that information exists only in the pixels.", size=10)
footer(s, th, FOOT, 11)
notes(s, "This is the evidence for requirement (a), that every task needs visual understanding. The text layer is an upper bound for what OCR could extract. "
         "The pixel-only faults are label versus bar height, legend swap and status light versus rule; the only non-zero text-layer result there is Sonnet on status lights (7 of 48).")

# =========================================================================== 12. Strengths / weaknesses / hard tier
s = S[11]
header(s, th, "Strengths, weaknesses and the hard tier")
pw = 2.9
pillar(s, th, 0.5, 1.2, pw, 2.25, "Strengths",
       ["Sonnet and Opus: 447 of 447 across audits, bar and line reading, status colours",
        "Haiku: 0 false alarms on 72 clean standard dashboards",
        "Sensitivity and invariance 100% for the stronger models"],
       "Reliable within certified margins")
pillar(s, th, 3.55, 1.2, pw, 2.25, "Weaknesses (Haiku)",
       ["9 errors in 447 tasks",
        "5 missed faults, each answered “consistent” with a confident explanation",
        "3 table row-extremum slips and 1 false alarm"],
       "Confident misses are the risk")
pillar(s, th, 6.6, 1.2, pw, 2.25, "The hard tier",
       ["Value gaps 2 to 5%, bar gaps 10 to 14% of the axis",
        "Status values near the threshold, closest legend colours",
        "Haiku 98.3% to 97.4%; Sonnet and Opus still 100%"],
       "Stopped at the validator’s limit")
callout(s, th, 0.5, 4.08, 9.0, 0.85, "What this means",
        "Current Claude models audit dashboards reliably down to the margins our independent validator can certify. Going subtler would "
        "break requirement (c), a reliable answer check, so we report the ceiling instead of hiding it.", size=10)
footer(s, th, FOOT, 12)
notes(s, "Strengths and weaknesses. Haiku's five misses were a 25% value mismatch, a bar gap of 33% of the axis, a one-step status error, a 13% bar gap and a legend swap. "
         "The hard tier floors sit at least three times above the pixel measurement error of the validator; we did not go below that line.")

# =========================================================================== 13. Runnable
s = S[12]
header(s, th, "Runs unattended and rebuilds byte for byte")
code = rect(s, 0.5, 1.2, 5.0, 3.15, th.primary_dark)
tf = code.text_frame
tf.word_wrap = True
tf.vertical_anchor = MSO_ANCHOR.TOP
for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
    setattr(tf, m, Pt(9))
cmds = [
    ("# one-command demo in Docker", th.grey),
    ("docker build -t dashguard .", th.white),
    ('docker run --rm --user "$(id -u):$(id -g)" \\', th.white),
    ('  -v "$PWD/runs:/app/runs" dashguard', th.white),
    ("", th.white),
    ("# the full benchmark, step by step", th.grey),
    ("python3 -m dashguard build    --out runs/full", th.white),
    ("python3 -m dashguard mutation --out runs/full", th.white),
    ("python3 -m dashguard repro    --out runs/full", th.white),
    ("python3 -m dashguard eval     --out runs/full \\", th.white),
    ("  --provider claude_cli --model claude-sonnet-5-5", th.white),
    ("python3 -m dashguard report   --out runs/full", th.white),
    ("", th.white),
    ("# browse tasks, results and proof", th.grey),
    ("python3 -m dashguard serve    --runs runs", th.white),
]
for i, (line, col) in enumerate(cmds):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    _p(p, line, 8.6, rgb(col), font=MONO)
bullets(s, th, 5.75, 1.2, 3.75, 3.2, [
    "Pure Matplotlib with a bundled font: no browser, byte-identical images",
    "One seed gives the same tasks hash every time",
    "859 offline tests, run by one command",
    "The Docker image runs as a normal user and ends in a full HTML report",
    "A read-only Console to browse every task, result and check",
], size=11, gap=9)
callout(s, th, 0.5, 4.42, 9.0, 0.66, "Deliverables",
        "Code (this repository) · sample outputs (runs/full, runs/hard) · validation evidence (the two reports) · docs/TECHNICAL_EXPLANATION.md", size=9)
footer(s, th, FOOT, 13)
notes(s, "Judges run submissions in a standard Docker environment. The demo target builds a small dataset, validates it, runs mutation testing and baselines, "
         "evaluates a clearly labelled mock model and writes the report. It exits 0 as a non-root user.")

# =========================================================================== 14. Console
s = S[13]
header(s, th, "Try it yourself: the DashGuard Console")
picture(s, "console_overview.png", 0.5, 1.15, 3.7)
txt(s, th, 0.5, 2.72, 3.7, 0.22, "Overview: find the planted fault, then reveal it", 8, rgb(th.mute), italic=True)
bullets(s, th, 0.5, 2.98, 3.7, 1.5, [
    "Spot the planted fault first; the answer key stays hidden until you reveal it",
    "Pixel rulers and a colour readout let you check the evidence yourself",
    "Proof page: validator pass rates, mutation results, rebuild hashes",
    "Models page flags ceiling effects and failed calls",
], size=9, gap=3)
picture(s, "console_models.png", 4.5, 1.15, 5.0)
txt(s, th, 4.5, 4.2, 5.0, 0.22, "Models: 95% intervals, audit versus probe accuracy, false alarms, baselines", 8, rgb(th.mute), italic=True)
callout(s, th, 0.5, 4.55, 9.0, 0.62, "Run it locally",
        "python3 -m dashguard serve --runs runs  (or make console), then open http://127.0.0.1:8765. Read-only and offline: no CDN, no network calls.", size=9)
footer(s, th, FOOT, 14)
notes(s, "The Console is a read-only local web app over the runs folder, built so a reviewer can try to spot a planted fault, reveal the answer key, and then check how that key was validated "
         "and how each model did. The answer key is only sent when a request asks for it, every page works offline, and the Models page flags the ceiling effect and any run with failed calls.")

# =========================================================================== 15. Criteria
s = S[14]
header(s, th, "Evidence mapped to the judging criteria")
rows = [
    ["Criterion (weight)", "Evidence"],
    ["Working implementation (25%)", "Docker demo exits 0 as a non-root user; one command per stage; 859 tests; byte-identical rebuilds"],
    ["Accuracy and validation (25%)", "Independent pixel and text re-derivation; 447 of 447 tasks pass; 1,547 of 1,547 mutants rejected; review sheets for 100 tasks"],
    ["Meaningful variation (20%)", "3 domains, 4 themes, 3 levels; 5 faults plus clean; 12 probe types; paired twins; a second, harder tier"],
    ["Originality and engineering (15%)", "Independence enforced by test; vision necessity measured with text-only and question-only runs; blind pack; deterministic scoring"],
    ["Practical impact and clarity (15%)", "Grounded in AWS’s published dashboard-failure data; strengths and weaknesses by capability; a read-only Console and a plain-language report"],
]
table(s, th, rows, 0.5, 1.25, 9.0, [2.5, 6.5], row_h=0.62)
footer(s, th, FOOT, 15)
notes(s, "Each judging criterion with its concrete evidence. Review sheets exist for 100 stratified tasks (60 standard, 40 hard); human verdicts are recorded by the team in the review CSV files.")

# =========================================================================== 16. Declarations + limits
s = S[15]
header(s, th, "Declared tools and models, and honest limits")
pillar(s, th, 0.5, 1.2, 4.4, 2.5, "Declared",
       ["Factory: no generative model. Matplotlib rendering, deterministic Python truth, fixed question templates",
        "Evaluated: Claude Haiku, Sonnet, Opus 5.5 (Claude Code 2.1.336); Gemini 2.5 Flash, 3.1 Flash-Lite; Llama-4-Scout",
        "Built with Claude Code subagents under human direction; Python, Pydantic, NumPy, Matplotlib, pytest, FastAPI (Console)",
        "No external datasets or images"],
       "Full list in docs/DECLARATIONS.md")
pillar(s, th, 5.1, 1.2, 4.4, 2.5, "Limits",
       ["Synthetic, static images; transfer to real dashboards is not tested",
        "Six models, one attempt each; Gemini and Llama rows are image-only",
        "Runs that did not finish (Llama on the hard tier, Mistral, Groq) are not reported",
        "Ceiling effect: Sonnet and Opus cannot be ranked",
        "The text layer is cleaner than real OCR output"],
       "Stated in the technical explanation")
footer(s, th, FOOT, 16)
notes(s, "Everything used is declared. No model generates, edits or checks any image, question or answer. Limitations are stated in the technical explanation, "
         "including that the tier tag is trusted metadata and that tool use per call was not logged for the Claude Code route.")

# =========================================================================== 17. Team / close
s = S[16]
dark_bg(s)
rect(s, 0, 0, 0.18, 5.625, th.accent)
label(s, 0.6, 0.6, 6.0, "THE TEAM", th.accent, 9)
txt(s, th, 0.6, 0.95, 8.6, 0.8, "Thank you", 36, rgb(th.white), bold=True)
txt(s, th, 0.6, 1.75, 8.6, 0.6, "DashGuard Bench: a visual task factory for trustworthy dashboards", 15, rgb(th.light2))
for i, (ini, name, role) in enumerate(TEAM):
    x = 0.6 + i * 3.0
    rect(s, x, 2.75, 2.8, 1.35, th.primary, "3A4A6B", MSO_SHAPE.ROUNDED_RECTANGLE)
    circ = rect(s, x + 0.18, 3.07, 0.62, 0.62, th.accent, None, MSO_SHAPE.OVAL)
    ctf = circ.text_frame
    ctf.vertical_anchor = MSO_ANCHOR.MIDDLE
    _p(ctf.paragraphs[0], ini, 14, rgb(th.primary_dark), True, PP_ALIGN.CENTER, font=th.font)
    txt(s, th, x + 0.9, 3.0, 1.88, 0.38, name, 10.5, rgb(th.white), bold=True, anchor=MSO_ANCHOR.BOTTOM)
    txt(s, th, x + 0.9, 3.39, 1.88, 0.3, role, 9.5, rgb(th.accent))
txt(s, th, 0.6, 4.5, 8.8, 0.3, "README.md  ·  docs/TECHNICAL_EXPLANATION.md  ·  runs/full/report  ·  runs/hard/report", 9.5, rgb(th.grey))
txt(s, th, 0.6, 4.95, 8.8, 0.3, "Innodata AI Hackathon 2026  ·  Track 2  ·  Visual Task Factory", 9, rgb(th.grey))
notes(s, "Team: Sankara Rao Seerapu (Team Leader), Muni Gayathri, Khan Mahmoodurrahman. Thank you.")

# --------------------------------------------------------------------------- save, check, export
prs.save(str(OUT))
bad = check_bounds(prs)
assert not bad, f"shapes off-slide: {bad}"
print("saved", OUT)

try:
    from pptx_builder import export_pdf
    print("pdf", export_pdf(str(OUT)))
except Exception as exc:  # no LibreOffice available: the PPTX is still complete
    print("PDF export skipped:", str(exc).splitlines()[0])
