"""Build the FINAL, audit-corrected DashGuard Bench deck ON THE ORGANISERS' Innodata AI Hackathon template.

    python3 deck/build_final_deck.py
    python3 deck/render_pdf.py deck/DashGuard_Bench_Innodata_Final.pptx deck/DashGuard_Bench_Innodata_Final.pdf

Derived from build_template_deck.py (the pre-audit baseline, kept unchanged). Every wording change traces to a finding in
AUDIT/03_PRESENTATION_CLAIM_AUDIT.csv; the slide-by-slide record is AUDIT/13_SLIDE_BY_SLIDE_CHANGELOG.md.

The template (deck/template/Innodata_AI_Hackathon_Template.pptx, downloaded from the organisers' Google Slides file) is opened
and filled IN PLACE: slides 1 to 10 keep their background pictures, headings, fonts (League Spartan) and gradient bar; the
"Thank you" slide is kept as the last slide. Extra evidence slides are cloned from the template's own content-slide design and
inserted before it. Every number comes from a measured artefact in this repository (runs/full, runs/hard, docs/).
Regenerate rather than hand-edit.
"""
from __future__ import annotations

import copy
import io
import json
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = HERE / "assets"
TEMPLATE = HERE / "template" / "Innodata_AI_Hackathon_Template.pptx"
OUT = HERE / "DashGuard_Bench_Innodata_Final.pptx"
N_TESTS = "864"   # replaced by the number of tests in the final run (AUDIT/logs/pytest_final.txt)
RUNS = ROOT / "runs"

# ----------------------------------------------------------------------------- brand (from the template's own bottom bar)
BLUE, ORANGE = "176EB8", "DC8335"
BLUE_D = "0F4C82"          # strong blue for emphasis text
INK, MUTE = "111111", "555B66"
TINT, LINE = "F2F6FB", "D3DDE8"
WHITE = "FFFFFF"
SP, SPM = "League Spartan", "League Spartan Medium"
MONO = "Courier New"
# chart series colours: blue, orange, teal. Validated with the dataviz skill (all checks pass; orange is below 3:1 on white,
# so every bar carries a printed value label).
C_IMAGE, C_TEXT, C_QONLY = BLUE, ORANGE, "2A9D8F"

TEAM = [("Sankara Rao Seerapu", "Team Leader"), ("Muni Gayathri", "Team Member"), ("Khan Mahmoodurrahman", "Team Member")]
# Team name, video link and the human-review count are inputs, never typed into slide text (see deck/deck_inputs.json).
_INPUTS_PATH = HERE / "deck_inputs.json"
INPUTS = json.loads(_INPUTS_PATH.read_text(encoding="utf-8")) if _INPUTS_PATH.exists() else {}
TEAM_NAME = (INPUTS.get("team_name") or "DashGuard Bench").strip()
TEAM_NAME_CONFIRMED = bool(INPUTS.get("team_name_confirmed"))
VIDEO_LINK = (INPUTS.get("video_link") or "").strip()
REPO_URL = (INPUTS.get("repo_url") or "").strip()
VIDEO_FILE = (INPUTS.get("video_file") or "").strip()
_REVIEW_COLS = ("question_clear(y/n)", "evidence_sufficient(y/n)", "answer_correct(y/n)")


def review_status():
    """(tasks fully reviewed, tasks on the sheets, tasks with at least one 'n') counted from the two review sheets."""
    import csv
    done = total = flagged = 0
    for tier in ("full", "hard"):
        p = ROOT / "runs" / tier / "human_review" / "review.csv"
        if not p.exists():
            continue
        with p.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                total += 1
                v = [(row.get(c) or "").strip().lower() for c in _REVIEW_COLS]
                if all(v):
                    done += 1
                    flagged += any(x.startswith("n") for x in v)
    return done, total, flagged


REVIEW_DONE, REVIEW_TOTAL, REVIEW_FLAGGED = review_status()
if REVIEW_DONE == 0:
    REVIEW_SHORT = "verdicts pending (0 of %d)" % REVIEW_TOTAL
    REVIEW_ROW = f"Human-review sheets (60 + 40 tasks) are prepared; verdicts pending (0 of {REVIEW_TOTAL})."
else:
    REVIEW_SHORT = f"{REVIEW_DONE} of {REVIEW_TOTAL} tasks reviewed by the team ({REVIEW_FLAGGED} flagged)"
    REVIEW_ROW = f"Human review by the team: {REVIEW_DONE} of {REVIEW_TOTAL} tasks reviewed, {REVIEW_FLAGGED} flagged (sheets in runs/*/human_review)."
VIDEO_PRESENT = bool(VIDEO_LINK) or bool(VIDEO_FILE and (ROOT / VIDEO_FILE).exists())
_VOICE = "subtitles and an AI voice-over from ElevenLabs" if "voiced" in VIDEO_FILE else "subtitles, no voice-over"
if VIDEO_LINK:
    VIDEO_ROW = f"Captioned screen recording of a real run ({_VOICE}): {VIDEO_LINK}"
elif VIDEO_PRESENT:
    VIDEO_ROW = (f"Captioned screen recording of a real run ({_VOICE}): {VIDEO_FILE} in the submission archive; "
                 "script in docs/DEMO_SCRIPT.md.")
else:
    VIDEO_ROW = "Video of the pipeline running end to end: to be recorded by the team (script in docs/DEMO_SCRIPT.md) and linked here before submission."
_PENDING = []
if not VIDEO_PRESENT:
    _PENDING.append("record the walkthrough video and add its link on slide 10")
if REVIEW_DONE < REVIEW_TOTAL:
    _PENDING.append(f"record human-review verdicts ({REVIEW_DONE} of {REVIEW_TOTAL} so far)")
if not TEAM_NAME_CONFIRMED:
    _PENDING.append("confirm the team name")
STRIP_TEXT = ("; ".join(_PENDING) + ".") if _PENDING else "nothing open on the team side; see AUDIT/11_FINAL_EXECUTION_REPORT.md."
X0, XW = 0.44, 9.12   # content left edge and width (heading text starts at 0.44 because of the 0.1in text inset)


# ----------------------------------------------------------------------------- measured numbers
def metric(tier, run_dir):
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
    t = f"{o['accuracy'] * 100:.1f}%" if o["accuracy"] < 1 else "100%"
    return f"{t} ({o['ci_low'] * 100:.0f}–{o['ci_high'] * 100:.0f})" if with_ci else t


# ----------------------------------------------------------------------------- text primitives
def rgb(h):
    return RGBColor.from_string(h)


def _fonts(rPr, face):
    for tag in ("a:latin", "a:ea", "a:cs", "a:sym"):
        for e in rPr.findall(qn(tag)):
            rPr.remove(e)
    for tag in ("a:latin", "a:ea", "a:cs", "a:sym"):
        etree.SubElement(rPr, qn(tag)).set("typeface", face)


def add_run(p, text, face=SP, size=10.5, color=INK):
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.color.rgb = rgb(color)
    rPr = r._r.get_or_add_rPr()
    rPr.set("lang", "en-GB")
    _fonts(rPr, face)
    return r


def P(*runs, size=10.5, color=INK, before=0, after=0, bullet=None, align="l", line=1.08, bcolor=BLUE, face=SP):
    """A paragraph spec. A run is 'text' or (text, 'm'|'r'[, colour[, size]])."""
    return dict(runs=runs, size=size, color=color, before=before, after=after, bullet=bullet, align=align, line=line,
                bcolor=bcolor, face=face)


def _run_spec(r, spec):
    if isinstance(r, str):
        return r, spec["face"], spec["color"], spec["size"]
    text, face = r[0], r[1]
    face = SPM if face == "m" else (MONO if face == "mono" else SP)
    color = r[2] if len(r) > 2 and r[2] else spec["color"]
    size = r[3] if len(r) > 3 and r[3] else spec["size"]
    return text, face, color, size


def fill_tf(tf, paras):
    """Write paragraph specs into a text frame (its first paragraph must be empty)."""
    for i, spec in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[spec["align"]]
        p.line_spacing = spec["line"]
        p.space_before = Pt(spec["before"])
        p.space_after = Pt(spec["after"])
        pPr = p._p.get_or_add_pPr()
        if spec["bullet"]:
            hang = int(0.15 * 914400)
            pPr.set("marL", str(hang))
            pPr.set("indent", str(-hang))
            etree.SubElement(etree.SubElement(pPr, qn("a:buClr")), qn("a:srgbClr")).set("val", spec["bcolor"])
            etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
            etree.SubElement(pPr, qn("a:buChar")).set("char", spec["bullet"])
        else:
            pPr.set("marL", "0")
            pPr.set("indent", "0")
            etree.SubElement(pPr, qn("a:buNone"))
        for r in spec["runs"]:
            text, face, color, size = _run_spec(r, spec)
            add_run(p, text, face, size, color)


ANCH = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}


def tbox(slide, x, y, w, h, paras, anchor="t", inset=0.0, name=None):
    sh = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        sh.name = name
    tf = sh.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(inset)
    tf.vertical_anchor = ANCH[anchor]
    fill_tf(tf, paras)
    return sh


def rect(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, lw=0.75, radius=None, name=None):
    sh = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        sh.name = name
    sh.shadow.inherit = False
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
    else:
        sh.line.fill.background()
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    return sh


def shape_text(sh, paras, anchor="m", margins=(0.1, 0.06, 0.1, 0.06)):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (Inches(m) for m in margins)
    tf.vertical_anchor = ANCH[anchor]
    fill_tf(tf, paras)


def card(slide, x, y, w, h, title, body, accent=BLUE, fill=TINT, tsize=11, bsize=9.5, bullets=False, anchor="t"):
    """Tinted card with a coloured left rule, a Medium title and body text (str or list of str)."""
    box = rect(slide, x, y, w, h, fill, LINE)
    rect(slide, x, y, 0.06, h, accent)
    items = [body] if isinstance(body, str) else list(body)
    paras = [P((title, "m", BLUE_D), size=tsize, after=3, line=1.05)]
    for it in items:
        paras.append(P(it, size=bsize, bullet="•" if bullets else None, after=2.5 if bullets else 0, line=1.08))
    shape_text(box, paras, anchor=anchor, margins=(0.17, 0.09, 0.1, 0.07))
    return box


def kpi(slide, x, y, w, h, big, small, bigsize=22):
    box = rect(slide, x, y, w, h, TINT, LINE)
    rect(slide, x, y, w, 0.05, ORANGE)
    shape_text(box, [P((big, "m", BLUE), size=bigsize, align="c", line=1.0),
                     P(small, size=9, color=MUTE, align="c", before=2, line=1.05)], anchor="m", margins=(0.06, 0.08, 0.06, 0.05))
    return box


def node(slide, x, y, w, h, title, sub=None, fill=WHITE, line=BLUE, tcolor=BLUE_D, scolor=MUTE, tsize=10, ssize=8.5):
    sh = rect(slide, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, lw=1.25, radius=0.1)
    paras = [P((title, "m", tcolor), size=tsize, align="c", line=1.02)]
    if sub:
        paras.append(P(sub, size=ssize, color=scolor, align="c", before=1.5, line=1.04))
    shape_text(sh, paras, anchor="m", margins=(0.07, 0.04, 0.07, 0.04))
    return sh


def arrow(slide, cx, cy, length=0.22, thick=0.18, rot=0, color=ORANGE):
    """A block arrow centred on (cx, cy); rot 0 right, 90 down, 180 left, 270 up."""
    sh = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(cx - length / 2), Inches(cy - thick / 2), Inches(length), Inches(thick))
    sh.shadow.inherit = False
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(color)
    sh.line.fill.background()
    if rot:
        sh.rotation = rot
    return sh


def label(slide, x, y, w, text, color=BLUE, size=8.5):
    return tbox(slide, x, y, w, 0.22, [P((text, "m", color), size=size, line=1.0)])


def footnote(slide, text, y=5.12):
    return tbox(slide, X0, y, 8.45, 0.32, [P(text, size=7.5, color=MUTE, line=1.05)], anchor="b")


def pic(slide, name, x, y, w, descr, border=True):
    p = slide.shapes.add_picture(str(ASSETS / name), Inches(x), Inches(y), width=Inches(w))
    p._element.nvPicPr.cNvPr.set("descr", descr)
    if border:
        p.line.color.rgb = rgb(LINE)
        p.line.width = Pt(0.75)
    return p


def table(slide, x, y, col_w, rows, row_h, size=9.5, head_size=9.5, first_col_medium=True, row_hs=None):
    nr, nc = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(sum(col_w)), Inches(row_h * nr))
    t = gf.table
    t.first_row, t.horz_banding = True, False
    for j, w in enumerate(col_w):
        t.columns[j].width = Inches(w)
    for i in range(nr):
        t.rows[i].height = Inches(row_hs[i] if row_hs else row_h)
        for j in range(nc):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.035)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tcPr = c._tc.get_or_add_tcPr()
            for side in ("a:lnL", "a:lnR", "a:lnT"):
                ln = etree.SubElement(tcPr, qn(side))
                ln.set("w", "0")
                etree.SubElement(ln, qn("a:noFill"))
            lnb = etree.SubElement(tcPr, qn("a:lnB"))
            lnb.set("w", "9525")
            etree.SubElement(etree.SubElement(lnb, qn("a:solidFill")), qn("a:srgbClr")).set("val", LINE)
            c.fill.solid()
            head = i == 0
            c.fill.fore_color.rgb = rgb(BLUE if head else (WHITE if i % 2 else TINT))
            tf = c.text_frame
            tf.word_wrap = True
            medium = head or (j == 0 and first_col_medium)
            fill_tf(tf, [P((rows[i][j], "m" if medium else "r", WHITE if head else (BLUE_D if medium else INK)),
                           size=head_size if head else size, line=1.02)])
    return gf


def bar_chart(slide, x, y, w, h, cats, series, colors, cat_size=10, label_fmt='0.0"%"', label_size=8.5):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.font.size = Pt(9)
    ch.font.name = SP
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(9)
    plot = ch.plots[0]
    plot.gap_width = 60
    plot.overlap = 0
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = label_fmt
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(label_size)
    dl.font.bold = True
    dl.font.color.rgb = rgb(INK)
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
    ca.tick_labels.font.size = Pt(cat_size)
    ca.has_major_gridlines = False
    return gf


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def page_no(slide, n):
    tbox(slide, 9.0, 5.17, 0.56, 0.22, [P((str(n), "m", MUTE), size=8.5, align="r", line=1.0)], name="Slide number")


# ----------------------------------------------------------------------------- template helpers
def set_heading(tb, text, x=0.34, y=0.70, w=9.32, h=0.55):
    """Keep the template's own heading run (League Spartan Medium 18, theme black) and drop everything else in the box."""
    body = tb.text_frame._txBody
    ps = body.findall(qn("a:p"))
    p0 = ps[0]
    proto = None
    for r in p0.findall(qn("a:r")):
        lat = r.find(qn("a:rPr")).find(qn("a:latin"))
        if lat is not None and "Medium" in lat.get("typeface", "") and (r.find(qn("a:t")).text or "").strip():
            proto = copy.deepcopy(r)
            break
    assert proto is not None, "no heading run found in template text box"
    for p in ps[1:]:
        body.remove(p)
    for ch in list(p0):
        if ch.tag != qn("a:pPr"):
            p0.remove(ch)
    proto.find(qn("a:t")).text = text
    p0.append(proto)
    pPr = p0.find(qn("a:pPr"))
    for old in pPr.findall(qn("a:spcBef")):
        pPr.remove(old)
    sb = etree.Element(qn("a:spcBef"))
    etree.SubElement(sb, qn("a:spcPts")).set("val", "0")
    anchor = pPr.find(qn("a:lnSpc"))
    if anchor is not None:
        anchor.addnext(sb)
    else:
        pPr.insert(0, sb)
    for old in pPr.findall(qn("a:spcAft")):
        pPr.remove(old)
    sa = etree.Element(qn("a:spcAft"))
    etree.SubElement(sa, qn("a:spcPts")).set("val", "0")
    sb.addnext(sa)
    tb.left, tb.top, tb.width, tb.height = Inches(x), Inches(y), Inches(w), Inches(h)


def clear_tf(tf):
    body = tf._txBody
    ps = body.findall(qn("a:p"))
    for p in ps[1:]:
        body.remove(p)
    for ch in list(ps[0]):
        body.find(qn("a:p")).remove(ch)


def shape_by_id(slide, sid):
    return next(sh for sh in slide.shapes if sh.shape_id == sid)


def clone_content_slide(prs, proto):
    """A new slide with the template's content-slide design: background picture and gradient bar copied from `proto`."""
    s = prs.slides.add_slide(proto.slide_layout)
    for sh in list(s.shapes):
        sh._element.getparent().remove(sh._element)
    src_pic = next(sh for sh in proto.shapes if sh.shape_type == 13)
    _, rid = s.part.get_or_add_image_part(io.BytesIO(src_pic.image.blob))
    new_pic = copy.deepcopy(src_pic._element)
    new_pic.find(".//" + qn("a:blip")).set(qn("r:embed"), rid)
    new_pic.find(".//" + qn("p:cNvPr")).set("id", "2")
    s.shapes._spTree.append(new_pic)
    src_bar = next(sh for sh in proto.shapes if sh.shape_type == 1 and sh.top > Inches(5.4))
    new_bar = copy.deepcopy(src_bar._element)
    new_bar.find(".//" + qn("p:cNvPr")).set("id", "3")
    s.shapes._spTree.append(new_bar)
    return s


def new_heading(slide, text):
    """A heading box in the template's heading style (League Spartan Medium 18, black) for a cloned slide."""
    tb = tbox(slide, 0.34, 0.70, 9.32, 0.55, [P((text, "m", "000000"), size=18, line=1.15)], inset=0.1, name="Heading")
    return tb


# =============================================================================
prs = Presentation(str(TEMPLATE))
T = list(prs.slides)
assert len(T) == 11, "unexpected template: expected 10 content slides + Thank-you"
thanks = T[10]
proto = T[9]

# ============================================================================= 1. Cover
s = T[0]
name_box, ps_box, lead_box = (shape_by_id(s, i) for i in (56, 57, 59))


def cover_line(sh, y, label_text, value, vsize=18, h=0.5):
    p = sh.text_frame.paragraphs[0]
    p.line_spacing = 1.15
    lab = p.runs[0]
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)
    lab.text = label_text
    val = copy.deepcopy(lab._r)
    val.find(qn("a:t")).text = " " + value
    rPr = val.find(qn("a:rPr"))
    rPr.set("sz", str(int(vsize * 100)))
    _fonts(rPr, SP)
    p._p.append(val)
    sh.left, sh.top, sh.width, sh.height = Inches(0.34), Inches(y), Inches(9.32), Inches(h)


cover_line(name_box, 2.98, "Team Name :", TEAM_NAME)
cover_line(lead_box, 3.36, "Team Leader Name :", TEAM[0][0])
members = copy.deepcopy(lead_box._element)
members.find(".//" + qn("p:cNvPr")).set("id", "200")
members.find(".//" + qn("p:cNvPr")).set("name", "Team Members")
s.shapes._spTree.append(members)
mem_box = shape_by_id(s, 200)
cover_line(mem_box, 3.74, "Team Members :", " · ".join(n for n, r in TEAM[1:]))
cover_line(ps_box, 4.12, "Problem Statement :",
           "Track 2, Visual Task Factory. Synthetic dashboards with one planted integrity fault (or none), answers "
           "known by construction and re-checked by independent code, and a test of whether frontier models can detect, classify and localise it.",
           vsize=11.5, h=1.3)
notes(s, "DashGuard Bench: a task factory that renders operational dashboards with exactly one injected content-integrity fault (or none), "
         "then measures whether frontier models can detect, classify and localise it. Team: Sankara Rao Seerapu (leader), Muni Gayathri, "
         "Khan Mahmoodurrahman. Track 2, Visual Task Factory (Challenge 2).")

# ============================================================================= 2. Brief about the Idea
s = T[1]
set_heading(shape_by_id(s, 65), "Brief about the Idea:")
body = shape_by_id(s, 67)
clear_tf(body.text_frame)
body.left, body.top, body.width, body.height = Inches(0.34), Inches(1.15), Inches(9.32), Inches(1.5)
body.text_frame.auto_size = MSO_AUTO_SIZE.NONE
fill_tf(body.text_frame, [
    P("A dashboard can load perfectly and still show wrong content: a KPI that disagrees with its table total, a bar drawn at the wrong "
      "height, a blank panel, a status light in the wrong colour. Nothing crashes, so nobody is alerted.", size=12, line=1.1),
    P(("DashGuard Bench ", "m", BLUE_D),
      "is an automated visual task factory. It renders realistic dashboards (manufacturing, retail, logistics) with exactly one planted "
      "fault or none, asks frontier multimodal models to detect, classify and localise it, and scores them against reference answers "
      "known by construction. Separate code then re-measures the rendered image and its printed text. No model writes, checks or judges an answer.",
      size=12, before=6, line=1.1),
])
for i, (big, small) in enumerate([("802", "content failures found in 30 days by one AWS team"),
                                  ("< 1%", "of them had a corresponding user report"),
                                  ("up to 72 h → < 1 h", "mean time to detection after automated checks")]):
    kpi(s, 0.44 + i * 3.06, 2.78, 2.94, 0.95, big, small, bigsize=20)
card(s, 0.44, 3.9, 4.5, 1.0, "Why a miss matters",
     "A wrong KPI that nobody catches drives a real decision on bad data.", accent=ORANGE, bsize=11, tsize=12)
card(s, 5.06, 3.9, 4.5, 1.0, "Why a false alarm matters",
     "A checker that cries wolf on healthy dashboards wastes review time and erodes trust, so we measure both.", accent=ORANGE, bsize=11, tsize=12)
footnote(s, "Source: Yokoo, Sajonz and Hovhannisyan, AWS Machine Learning Blog, “How an AWS team detects dashboard content failures at scale using Amazon Bedrock”, "
            "2 Sep 2026. Their failures were permission, filter and rendering errors; our five fault types are synthetic stand-ins for the same class of problem.")
page_no(s, 2)
notes(s, "Application: automated trust-checking of operational dashboards in manufacturing, retail and logistics. The real-world evidence is the AWS "
         "blog post: 802 content failures found by one AWS team in 30 days, fewer than 1% with a user report, and detection time cut from up to 72 hours to under an hour. "
         "We test whether a multimodal model can find faults of this class from a screenshot; our faults are synthetic and differ from theirs.")

# ============================================================================= 3. Opportunity
s = T[2]
set_heading(shape_by_id(s, 73), "Opportunity should be able to explain the following:")
cw, gap = 2.95, 0.135
card(s, 0.44, 1.28, cw, 3.08, "How different is it from any of the other existing ideas?", [
    "Chart benchmarks (FigureQA, DVQA, PlotQA, ChartQA, CharXiv, ChartMuseum) ask what a chart shows.",
    "Closest prior work plants inconsistencies for models to find: MMIR (webpages, slides, charts) and ScreenProof (UI faults, clean pages). Also Chartographer, DashboardQA, InterChart, CrossCheck-Bench.",
    "DashGuard narrows this to operational dashboards: one planted fault of five types (or none), panel-level localisation, reading-versus-auditing probes.",
    "We do not claim to be first to plant faults, use clean controls or derive answers from data.",
], bullets=True, bsize=9.5)
card(s, 0.44 + cw + gap, 1.28, cw, 3.08, "How will it be able to solve the problem?", [
    "Each task asks: is anything wrong, what kind, and in which panel?",
    "Clean dashboards in the mix measure false alarms, the cost of a checker that cries wolf.",
    "12 single-reading probes show whether a failure is reading or auditing.",
    "The output is a per-fault, per-capability profile of which models can be trusted as automated dashboard checkers.",
], bullets=True, bsize=9.5)
card(s, 0.44 + 2 * (cw + gap), 1.28, cw, 3.08, "USP of the proposed solution", [
    "Reference answers are known by construction. Separate code re-measures the PNG (bars, colours, swatches) and its printed text; 1,547 of 1,547 corrupted tasks were rejected.",
    "Same seed, same files in the pinned Docker image. A new seed builds a fresh validated set in about a minute on 8 cores.",
    "Vision need is measured: the 48 pixel-only audits score 0 to 15% without the image; question-only scores 19 to 21%.",
], bullets=True, bsize=9.5, accent=ORANGE)
box = rect(s, 0.44, 4.4, XW, 0.66, BLUE)
shape_text(box, [P(("Unlike manual benchmark creation, ", "m", WHITE),
                   ("the factory dynamically produces diverse, repeatable tasks with automated validation and regression testing. "
                    "A fresh seed gives unseen tasks, which limits test-data leakage.", "r", WHITE), size=10.5, line=1.08)],
           anchor="m", margins=(0.18, 0.05, 0.15, 0.05))
footnote(s, "Related work: MMIR (Findings of ACL 2025), ScreenProof (arXiv 2026), Chartographer (EMNLP 2026), DashboardQA (EACL Findings 2026), CrossCheck-Bench (AAAI 2026), "
            "InterChart, Beyond Single Plots; authors, venues and links in docs/TECHNICAL_EXPLANATION.md.")
page_no(s, 3)
notes(s, "Chart and dashboard question answering, counterfactual chart generation, planted-inconsistency detection (MMIR) and UI fault localisation with clean-page false alarms (ScreenProof) are established research, "
         "so we cite them and do not claim to be first at any of those ideas. Our contribution is the narrower combination: a focused, reproducible task factory for operational-dashboard content-integrity faults, "
         "with a fixed fault taxonomy, panel-level localisation, clean controls, reading-versus-auditing probes and a validation chain that never involves a model. "
         "In a literature search on 6 December 2026 we did not find this exact combination; that is absence of evidence from a limited search, not proof.")

# ============================================================================= 4. Features (+ visual)
s = T[3]
set_heading(shape_by_id(s, 80), "List of features offered by the solution")
tbox(s, 0.44, 1.28, 4.75, 3.8, [
    P(("Planted faults. ", "m", BLUE_D), "Exactly one of five fault types, or none. 3 domains, 2 difficulty tiers, 4 themes across the two tiers (standard base set: 2).", size=10, bullet="•", after=4),
    P(("Two task families. ", "m", BLUE_D), "Audit tasks (is it consistent, which fault, which panel) and 12 single-reading probes.", size=10, bullet="•", after=4),
    P(("Independent answers. ", "m", BLUE_D), "Reference answers by construction. Separate code re-measures the PNG and compares printed text with the renderer’s record: 8 checks per task.", size=10, bullet="•", after=4),
    P(("Mutation testing. ", "m", BLUE_D), "1,547 deliberately corrupted tasks, all rejected by the validators.", size=10, bullet="•", after=4),
    P(("Blind evaluation. ", "m", BLUE_D), "Opaque ids, shuffled pack, image and question only. Deterministic scoring, no LLM judge.", size=10, bullet="•", after=4),
    P(("Vision necessity. ", "m", BLUE_D), "Text-layer-only and question-only conditions show which tasks need the picture.", size=10, bullet="•", after=4),
    P(("Repeatable and browsable. ", "m", BLUE_D), "Same seed, same files in the pinned Docker image; a read-only DashGuard Console to try tasks and check the evidence.", size=10, bullet="•"),
])
W = 4.2
IX, IY = 5.36, 1.3
pic(s, "example.png", IX, IY, W, "A generated manufacturing dashboard with one bar drawn at the wrong height; the faulty bar is boxed in orange.")
k = W / 1600.0
hl = rect(s, IX + 540 * k, IY + 735 * k, 92 * k, 211 * k, None, ORANGE, lw=2.25)
card(s, IX, IY + 2.62, W, 1.1, "One generated task",
     ["The Chicago-Dallas bar is labelled 7,122 but reaches about 9,700. The printed labels still add up to the panel total (34,969), "
      "so text alone cannot reveal it. Answer: faulty · label_geometry_mismatch · “Pallets split by lane”."], bsize=8.5, accent=ORANGE)
footnote(s, "Generated by the pipeline (seed 20261204). The orange box was added for this slide.")
page_no(s, 4)
notes(s, "Features of the solution, with one concrete task. The bar for Chicago-Dallas was drawn at about 9,700 while its printed label says 7,122 (a 25% gap of the axis range). "
         "Because the printed labels still sum to the annotated total, a model reading only text cannot find this; it must compare the bar against the gridlines.")

# ============================================================================= 5. Process flow
s = T[4]
set_heading(shape_by_id(s, 87), "Process flow diagram or Use-case diagram")
tbox(s, 0.44, 1.12, 9.1, 0.4, [P("The pipeline turns one seed into validated tasks, runs target models blind on them, and reports scored results. "
                                "One command per stage.", size=10.5, color=MUTE, line=1.08)])
stages = [
    ("1  Scenario", "Seeded clean dashboard spec: 3 domains, 4 themes"),
    ("2  Fault injection", "Exactly one fault, or none, plus a FaultRecord"),
    ("3  Task builder", "Audit tasks and 12 probe templates; answers by construction"),
    ("4  Render", "Deterministic Matplotlib PNG and geometry metadata"),
    ("5  Validate", "Re-measure PNG and text, 8 checks, mutation test"),
    ("6  Blind pack", "Opaque ids, shuffled; image and question only"),
    ("7  Evaluate", "Claude Code or APIs; image, text-layer, question-only"),
    ("8  Score and report", "Deterministic scoring, HTML report, Console"),
]
nw, nh, ng = 2.0, 1.0, 0.373
row_y = (1.62, 2.86)
for i, (t_, sub) in enumerate(stages):
    r, c = divmod(i, 4)
    cx = 0.44 + (c if r == 0 else 3 - c) * (nw + ng)
    node(s, cx, row_y[r], nw, nh, t_, sub, fill=WHITE if r == 0 else TINT, line=BLUE if r == 0 else ORANGE,
         tcolor=BLUE_D, tsize=10.5, ssize=8.5)
for r in (0, 1):
    for c in range(3):
        gx = 0.44 + (c if r == 0 else 2 - c) * (nw + ng) + nw + ng / 2
        arrow(s, gx, row_y[r] + nh / 2, 0.25, 0.2, rot=0 if r == 0 else 180)
arrow(s, 0.44 + 3 * (nw + ng) + nw / 2, row_y[0] + nh + 0.12, 0.22, 0.2, rot=90)
label(s, 0.44, 4.02, 4, "WHO USES IT", BLUE, 8.5)
for i, (who, what) in enumerate([("Benchmark builder", "Any seed, one command per stage; a new seed gives a new validated set"),
                                 ("Judge or reviewer", "docker build and run: a 51-task demo that builds, validates and reports; exits 0 with --user"),
                                 ("Researcher", "DashGuard Console: spot the planted fault, reveal it, then read the evidence")]):
    card(s, 0.44 + i * 3.06, 4.24, 2.94, 0.84, who, what, tsize=10, bsize=8.5, accent=BLUE if i != 1 else ORANGE)
page_no(s, 5)
notes(s, "The eight stages of the pipeline. Stages 1 to 4 build tasks from a seed, stage 5 checks them independently, stages 6 to 8 evaluate and report. "
         "Everything before stage 7 is deterministic and needs no network: the same seed always gives identical tasks, and identical images within one pinned software stack.")

# ============================================================================= 6. Wireframes (Console)
s = T[5]
set_heading(shape_by_id(s, 94), "Wireframes/Mock diagrams of the proposed solution (optional)")
tbox(s, 0.44, 1.12, 9.1, 0.4, [P("A command line runs every stage (build, validate, evaluate, report); the read-only DashGuard Console inspects task packages, "
                                "evidence and evaluation reports.", size=10.5, color=MUTE, line=1.08)])
pic(s, "console_overview.png", 0.44, 1.62, 4.5, "DashGuard Console overview page: a specimen to inspect and an evidence ledger.")
tbox(s, 0.44, 3.5, 4.5, 0.2, [P("Overview: one specimen to inspect, then the evidence ledger", size=8, color=MUTE, line=1.0)])
code = rect(s, 0.44, 3.78, 4.5, 1.28, "14233B")
cmds = [("# every stage is one command", "9FB3C8"), ("python3 -m dashguard build  --out runs/full", WHITE),
        ("python3 -m dashguard eval   --out runs/full \\", WHITE), ("    --provider claude_cli --model claude-sonnet-5-5", WHITE),
        ("python3 -m dashguard report --out runs/full", WHITE), ("python3 -m dashguard serve  --runs runs", WHITE)]
shape_text(code, [P((ln, "mono", col), size=7.6, line=1.1) for ln, col in cmds], anchor="m", margins=(0.12, 0.06, 0.06, 0.06))
pic(s, "console_models.png", 5.1, 1.62, 4.46, "DashGuard Console models page: leaderboard, heatmaps and conditions.")
tbox(s, 5.1, 4.32, 4.46, 0.2, [P("Models: leaderboard with 95% intervals, heatmaps, image vs text-only", size=8, color=MUTE, line=1.0)])
tbox(s, 5.1, 4.56, 4.46, 0.5, [P(("Pages: ", "m", BLUE_D), "Overview · Specimens · Models · Proof · Reproduce. Read-only, no network; the answer key stays hidden until revealed.",
                                size=8.5, line=1.08)])
page_no(s, 6)
notes(s, "The DashGuard Console is a local, read-only web app over the runs folder. The answer key, and the evidence and capability tags that would hint at the fault type, are only sent when a request asks for the reveal; "
         "every route is a GET and it makes no network calls. The command-line interface triggers every stage; the Console is for inspecting tasks, results and proof.")

# ============================================================================= 7. Architecture (two independent paths)
s = T[6]
set_heading(shape_by_id(s, 101), "Architecture diagram of the proposed solution")
bw, bh, bg = 2.04, 0.72, 0.32
xs = [0.44 + i * (bw + bg) for i in range(4)]
lane_y = [1.5, 2.7, 3.9]
# lane 1: build (left to right)
label(s, 0.44, 1.24, 8, "PATH A · BUILD   (knows the answer because it planted the fault)", BLUE, 8.5)
for x_, (t_, sub) in zip(xs, [("Scenario spec", "dashguard/scenario"), ("Fault injector", "dashguard/faults · FaultRecord"),
                              ("Task builder + truth", "dashguard/tasks · reference answer"), ("Renderer", "dashguard/render · PNG + RenderMeta")]):
    node(s, x_, lane_y[0], bw, bh, t_, sub, tsize=10, ssize=8)
for i in range(3):
    arrow(s, xs[i] + bw + bg / 2, lane_y[0] + bh / 2, 0.24, 0.19)
# lane 2: check (right to left)
label(s, 0.44, 2.44, 8.6, "PATH B · CHECK   (re-measures the PNG; its five measuring modules never import the generator, enforced by an AST test)", "9A5412", 8.5)
lane2 = [("PNG + printed text", "inputs of the re-measurement"), ("Re-measure", "bars, colours, swatches, text"),
         ("Re-derived answer", "from the PNG and printed text"), ("Compare", "must equal the reference, else the task is rejected")]
for x_, (t_, sub) in zip(reversed(xs), lane2):
    last = t_ == "Compare"
    node(s, x_, lane_y[1], bw, bh, t_, sub, fill=TINT if last else WHITE, line=ORANGE, tsize=10, ssize=8)
for i in range(3):
    arrow(s, xs[3 - i] - bg / 2, lane_y[1] + bh / 2, 0.24, 0.19, rot=180)
arrow(s, xs[3] + bw / 2, lane_y[0] + bh + (lane_y[1] - lane_y[0] - bh) / 2 + 0.02, 0.26, 0.19, rot=90)
# lane 3: evaluate (left to right)
label(s, 0.44, 3.68, 8.6, "EVALUATE   (blind: image and question only, never the spec, fault record or answer)", BLUE, 8.5)
for x_, (t_, sub) in zip(xs, [("Blind pack", "opaque ids, shuffled"), ("Models", "Claude Code · Gemini · OpenRouter"),
                              ("Deterministic scorer", "no LLM judge"), ("Metrics + report", "HTML report · Console")]):
    node(s, x_, lane_y[2], bw, bh, t_, sub, tsize=10, ssize=8)
for i in range(3):
    arrow(s, xs[i] + bw + bg / 2, lane_y[2] + bh / 2, 0.24, 0.19)
arrow(s, xs[0] + bw / 2, lane_y[1] + bh + 0.12, 0.2, 0.18, rot=90)
tbox(s, xs[0] + bw / 2 + 0.2, lane_y[1] + bh + 0.03, 3, 0.2, [P("validated tasks only", size=7.5, color=MUTE, line=1.0)])
box = rect(s, 0.44, 4.7, XW, 0.42, TINT, LINE)
shape_text(box, [P(("No model ever writes, checks or judges an image, question or answer. ", "m", BLUE_D),
                   "Bar, colour and swatch answers are re-measured from the PNG; printed-text answers are compared with the renderer’s own text record (not OCR).",
                   size=8.5, line=1.0)], anchor="m", margins=(0.15, 0.02, 0.1, 0.02))
page_no(s, 7)
notes(s, "This answers the statement's requirement that reference answers be validated independently of the evaluated model. Path A knows the answer because it built the fault. "
         "Path B re-measures bar heights, light colours and swatches from the PNG, and compares printed text with the text record the renderer wrote (there is no OCR step, so a text-versus-pixel swap that also repairs the hashes would not be caught; "
         "an internal red-team test showed exactly that). A disagreement rejects the task. An automated test fails if the five measuring modules ever import the truth or fault code. The evaluated models only ever receive the blind pack.")

# ============================================================================= 8. Technologies
s = T[7]
set_heading(shape_by_id(s, 108), "Technologies to be used in the solution:")
cw, ch_ = 2.95, 1.62
techs = [
    ("Task factory (no generative model)", "Python, Pydantic, NumPy, Matplotlib (Agg) with a bundled DejaVu font, JSONL files. Fixed question templates; all randomness from one seed."),
    ("Validation", f"pytest ({N_TESTS} offline tests), independent re-measurement of the PNG and its printed text, a mutation suite (about 25 mutation types, 1,547 mutants), an AST import test, human-review sheets (" + REVIEW_SHORT + ")."),
    ("Models evaluated", "Claude Haiku, Sonnet and Opus 5.5 through headless Claude Code 2.1.336; Gemini 2.5 Flash and 3.1 Flash-Lite (Gemini API); Llama-4-Scout (OpenRouter)."),
    ("Provider adapters", "Anthropic, OpenAI, Gemini, Groq, OpenRouter, Claude Code and import-your-own-answers. The Anthropic and OpenAI adapters are tested only against fake servers."),
    ("Interfaces and packaging", "CLI (python -m dashguard), DashGuard Console (FastAPI and plain JavaScript, read-only), Streamlit browser, Docker image (Python 3.11, pinned dependencies) run with --user."),
    ("How it was built", "Claude Code subagents under human direction (declared). No external datasets or images. No model writes or checks any task, image or answer. The video voice is ElevenLabs text-to-speech (AI)."),
]
for i, (t_, b_) in enumerate(techs):
    r, c = divmod(i, 3)
    card(s, 0.44 + c * (cw + 0.135), 1.15 + r * (ch_ + 0.12), cw, ch_, t_, b_, bsize=10.5, tsize=12, accent=BLUE if (i % 2 == 0) else ORANGE)
strip = rect(s, 0.44, 4.57, XW, 0.5, TINT, LINE)
rect(s, 0.44, 4.57, 0.06, 0.5, ORANGE)
shape_text(strip, [P(("Reused components: ", "m", BLUE_D),
                     "open-source Python libraries only (see pyproject.toml); the DejaVu font ships with Matplotlib. "
                     "No third-party dataset, image or pretrained model is used to build any task.", size=9.5, line=1.05)],
           anchor="m", margins=(0.2, 0.03, 0.12, 0.03))
footnote(s, "Full declaration of every tool and model: docs/DECLARATIONS.md.")
page_no(s, 8)
notes(s, "Everything used is declared. The factory itself uses no generative model: images come from Matplotlib, questions from fixed templates, answers from deterministic Python. "
         "No Anthropic or OpenAI API key was available, so the Claude models ran through headless Claude Code with per-call isolation; the Gemini and OpenRouter models ran through their provider APIs.")

# ============================================================================= 9. Cost
s = T[8]
set_heading(shape_by_id(s, 115), "Estimated implementation cost (optional):")
for i, (big, small) in enumerate([("$0", "paid credit bought for model runs"), ("~1 min", "to build 296 validated tasks (8 cores; ~2 min on one)"),
                                  ("~3–6 min", f"to run all {N_TESTS} tests (14 cores)"), ("0", "GPUs, servers or hosted services")]):
    kpi(s, 0.44 + i * 2.31, 1.28, 2.17, 0.98, big, small)
card(s, 0.44, 2.5, 4.5, 2.2, "What the build used", [
    "Claude models: the Claude Code subscription already in use, one attempt per task.",
    "Gemini, Groq and OpenRouter: existing keys on free or small-budget tiers. OpenRouter usage was about $0.20 in total, nothing purchased (account figures, not independently auditable).",
    "Generation, validation, mutation testing and reporting are free CPU work with no network.",
], bullets=True, bsize=10.5, tsize=12)
card(s, 5.06, 2.5, 4.5, 2.2, "What it costs to scale", [
    "A new seed rebuilds a fresh validated set at the same near-zero cost.",
    "The only variable cost is model calls: tasks × models × price per image call. Adding a model is one eval command.",
    "No hosting: the Console runs locally and the Docker image is the only runtime.",
], bullets=True, bsize=10.5, tsize=12, accent=ORANGE)
page_no(s, 9)
notes(s, "Cost is dominated by model calls, which we kept inside organiser-provided and free-tier access. Generation and validation take about a minute on 8 cores; the full test suite three to six minutes on a 14-core machine, depending on load. "
         "No paid API credit was purchased; OpenRouter's account usage was about $0.20 in total.")

# ============================================================================= 10. Hackathon requirements
s = T[9]
set_heading(shape_by_id(s, 122), "Add as per the requirements of the hackathon:")
rows = [
    ["Required deliverable", "Where it is"],
    ["1  Runnable source code", "This repository" + (f" ({REPO_URL})" if REPO_URL else "") + ": setup and run steps in README.md. docker build + docker run --user runs a 51-task demo and exits 0; make test runs the full suite (864 pass; 861 inside the image, see slide 18)."],
    ["2  Sample outputs", "runs/full (296 tasks, 193 images) and runs/hard (151 tasks, 118 images): blind packs, model responses, scored results, HTML reports."],
    ["3  Validation evidence", "Per-run reports: 8 checks per task, mutation test (1,547 of 1,547 sampled mutants caught), rebuild check, failure cases, documented fixes. " + REVIEW_ROW],
    ["4  Technical explanation", "docs/TECHNICAL_EXPLANATION.md (design, assumptions, variation, validation argument, limits) and docs/DECLARATIONS.md (every tool and model)."],
    ["5  Walkthrough demo", VIDEO_ROW],
]
table(s, 0.44, 1.18, [2.2, 6.92], rows, 0.4, size=9, head_size=9.5, row_hs=[0.3, 0.52, 0.42, 0.52, 0.42, 0.42])
for i, (t_, b_) in enumerate([("(a) Needs the picture", "48 pixel-only audits score 0 to 15% from text, 96 to 100% with the image; text-solvable tasks are labelled reading controls (slide 16)."),
                              ("(b) Enough evidence", "The validator checks that the evidence exists, is visible and the fault is large enough to measure (slides 11, 13)."),
                              ("(c) Reliable checking", "Deterministic scoring; geometry and colour re-measured from the PNG, printed text checked against the renderer’s record (slides 7, 13).")]):
    card(s, 0.44 + i * 3.06, 3.98, 2.94, 1.08, t_, b_, tsize=10, bsize=8.5, accent=ORANGE)
page_no(s, 10)
notes(s, "The five required deliverables and where each lives, plus the statement's three obligations for every task: the image must be needed, must contain enough evidence, "
         "and must have a reliable answer-checking method. Requirement (a) is met for the pixel-only audits and reported honestly for the rest. The walkthrough video has not been recorded yet; the link has to be added before submission.")

# ============================================================================= continuation slides (cloned template design)
# ----------------------------------------------------------------------------- 11. Task design
s = clone_content_slide(prs, proto)
new_heading(s, "Task design: five visual faults plus a clean control")
rows = [
    ["Fault", "What is wrong in the image", "Evidence that makes it answerable", "Needs the picture?"],
    ["Value mismatch", "One of three printings of a metric differs", "The other two agree", "No (text)"],
    ["Label vs bar height", "A bar’s label disagrees with its height", "Axis ticks and gridlines", "Yes"],
    ["Blank panel", "A chart or table panel is empty", "Its content appears in other panels", "No (text cue)"],
    ["Status vs threshold", "Light colour contradicts value and rule", "Value and rule printed on the panel", "Mostly"],
    ["Legend swap", "Two legend colours are exchanged", "Series names at line ends, in colour", "Yes"],
    ["Clean control", "Nothing is wrong", "Measures false alarms", "n/a"],
]
table(s, 0.44, 1.3, [1.75, 2.95, 2.95, 1.47], rows, 0.4, size=9.5, head_size=9.5)
box = rect(s, 0.44, 4.28, XW, 0.74, TINT, LINE)
rect(s, 0.44, 4.28, 0.06, 0.74, ORANGE)
shape_text(box, [P(("Every fault leaves, in the same image, the evidence needed to identify it. ", "m", BLUE_D),
                   "Probe questions never mention faults. The last column is tested with text-only conditions (slide 16): only label-vs-bar and legend-swap are strictly pixel-only.",
                   size=9.5, line=1.08)], anchor="m", margins=(0.2, 0.05, 0.12, 0.05))
page_no(s, 11)
notes(s, "Faults map to the failure modes in the AWS case: incorrect, blank and inconsistent content. Each fault keeps the evidence needed to identify it, so every task is answerable "
         "from the image. The picture-needed labels are assigned at generation time and then tested with text-only conditions: blank panels and value mismatches turned out to be solvable from the text layer, status lights mostly not.")

# ----------------------------------------------------------------------------- 12. Variation
s = clone_content_slide(prs, proto)
new_heading(s, "Meaningful variation, not renamed objects")
thumbs = [("t_logistics_light.png", "Logistics · light"), ("t_retail_contrast.png", "Retail · high contrast"),
          ("t_mfg_dark.png", "Manufacturing · dark"), ("t_mfg_warm.png", "Manufacturing · warm")]
for i, (f, cap) in enumerate(thumbs):
    x = 0.44 + i * 2.31
    pic(s, f, x, 1.25, 2.1, f"Generated dashboard: {cap}")
    tbox(s, x, 2.6, 2.1, 0.22, [P(cap, size=8.5, color=MUTE, align="c", line=1.0)])
pw = 2.95
card(s, 0.44, 2.98, pw, 2.05, "Audit tasks (152 standard)", [
    "Is it consistent? Which fault, which panel?", "Clean twin: same scenario, no fault", "Restyled twin: new theme, same content",
    "Measures sensitivity and invariance"], bullets=True, bsize=10)
card(s, 0.44 + pw + 0.135, 2.98, pw, 2.05, "Probe tasks (144 standard)", [
    "12 perception templates", "Bar value, line peak, table maximum, status colour", "Never mention faults",
    "Pinpoints which capability fails"], bullets=True, bsize=10, accent=ORANGE)
card(s, 0.44 + 2 * (pw + 0.135), 2.98, pw, 2.05, "Variation axes", [
    "3 domains; 4 themes across the two tiers (standard base set: light and contrast)", "5 faults plus clean: 80 faulty, 72 clean audits",
    "Standard and hard tiers (296 + 151 tasks), difficulty 1 to 5", "447 tasks from 120 independent scenarios"], bullets=True, bsize=9.5)
page_no(s, 12)
notes(s, "Variation comes from different visual relationships (reconciliation across panels, label versus geometry, colour-to-series mapping, status light versus rule, empty content) "
         "and from paired twins that let us measure sensitivity (faulty versus clean twin) and invariance (same answer after a pure restyle).")

# ----------------------------------------------------------------------------- 13. Validation evidence
s = clone_content_slide(prs, proto)
new_heading(s, "Validation evidence: checked three ways")
for i, (big, small) in enumerate([("447", "tasks pass all eight checks"), ("1,547", "sampled corrupted tasks all caught"),
                                  ("311 images", "rebuilt byte for byte on the build machine"), (N_TESTS, "offline tests; 861 pass in the Docker image")]):
    kpi(s, 0.44 + i * 2.31, 1.25, 2.1, 0.95, big, small, bigsize=21)
card(s, 0.44, 2.36, 5.05, 2.4, "Defects the validation found, and we fixed", [
    "3.4% of one fault family was solvable from text alone, so the generator now makes only the pixels reveal it.",
    "A probe’s answer marker was hidden under another series, so the generator now requires separation.",
    "One mutation “survivor” was a no-op in our own test, not a validator gap, so the test was fixed.",
    "An internal audit on 6 Dec found two more, now fixed: legend-swap scoring accepted only one of the swapped pair, and the Console hinted at the fault type before the reveal.",
], bullets=True, bsize=9.5, tsize=12, accent=ORANGE)
card(s, 5.61, 2.36, 3.95, 2.4, "Eight checks per task", [
    "Spec and declared fault agree", "Image integrity and hashes", "Legibility: no clipping or overlap", "Printed text vs renderer record (not OCR)",
    "Bars, colours, swatches re-measured from the PNG", "Evidence is sufficient and visible", "Answer format sane", "Blind pack leaks nothing"], bullets=True, bsize=10.5, tsize=12)
footnote(s, "447 = 296 standard + 151 hard tasks; 1,547 = 779 + 768 sampled mutants (about 25 distinct mutation types). Pixels are identical only within one rendering stack; task files across Python versions. "
            "In the Docker image 861 of 864 tests pass: 3 text-geometry tests depend on the FreeType build (thresholds kept); the data built there validates.")
page_no(s, 13)
notes(s, "Three independent lines of evidence: independent re-derivation (all 447 shipped tasks pass), mutation testing (every corrupted task rejected) and reproducibility "
         "(rebuilding from the seed gives identical tasks and images: 193 standard plus 118 hard). We list defects the validation caught and what we changed. "
         "Human review sheets exist for %d tasks; status: %s." % (REVIEW_TOTAL, REVIEW_SHORT))

# ----------------------------------------------------------------------------- 14. Evaluation protocol
s = clone_content_slide(prs, proto)
new_heading(s, "Blind evaluation with deterministic scoring")
pw, gp = 2.2, 0.107
specs = [
    ("Blind pack", ["Opaque task ids and file names", "Shuffled order", "Question and image only: never the spec, fault record or answer"], "Models cannot look answers up"),
    ("Three conditions", ["Image and question", "Printed text layer only (a perfect-OCR upper bound)", "Question only"], "Shows what needs vision"),
    ("Scoring", ["No LLM judge", "Audit: detection 0.4, class 0.2, panel 0.3, element 0.1", "Numbers within tolerance"], "Same answer, same score"),
    ("Metrics", ["Accuracy with 95% Wilson intervals", "Detection F1, localisation, false alarms", "Sensitivity and invariance on twins"], "Honest about uncertainty"),
]
for i, (t_, items, ben) in enumerate(specs):
    x = 0.44 + i * (pw + gp)
    card(s, x, 1.28, pw, 2.2, t_, items, bullets=True, bsize=10, tsize=12, accent=BLUE if i % 2 == 0 else ORANGE)
    tbox(s, x + 0.17, 3.15, pw - 0.25, 0.28, [P((ben, "m", BLUE), size=8.5, line=1.0)], anchor="b")
card(s, 0.44, 3.68, XW, 1.2, "Models evaluated", [
    "Claude Haiku, Sonnet and Opus 5.5 through headless Claude Code (v2.1.336), each call in a fresh folder holding only the image (isolation by construction; its Read tool is not path-restricted); "
    "Gemini 2.5 Flash, Gemini 3.1 Flash-Lite and Llama-4-Scout through their provider APIs. One attempt per task; every run records "
    "model id, prompt hash and image hash. Routes differ in temperature and token limit, so rows are not a family ranking."], bsize=10, tsize=12, accent=ORANGE)
page_no(s, 14)
notes(s, "Evaluated models see only the blind pack. We ran each model under image, text-layer and question-only conditions to measure how much of the benchmark needs vision. "
         "No Anthropic API key was available, so the Claude models ran through headless Claude Code with per-call isolation. Gemini and OpenRouter keys were found late and used for three more "
         "models, image condition only. The OpenAI and Anthropic API providers are implemented and tested only against fake servers; incomplete runs are not reported.")

# ----------------------------------------------------------------------------- 15. Results table
s = clone_content_slide(prs, proto)
new_heading(s, "Results: three models near ceiling, three far below")


def _rd(provider, model, cond="image"):
    return f"{provider}__{model}__{cond}"


MODELS = [("Claude Haiku 5.5", "claude_cli", "claude-haiku-5-5"), ("Claude Sonnet 5.5", "claude_cli", "claude-sonnet-5-5"),
          ("Claude Opus 5.5", "claude_cli", "claude-opus-5-5"), ("Gemini 2.5 Flash", "gemini", "gemini-2.5-flash"),
          ("Gemini 3.1 Flash-Lite", "gemini", "gemini-3.1-flash-lite"), ("Llama-4-Scout", "openrouter", "meta-llama-llama-4-scout")]
rows = [["Model", "Standard · image (296)", "Hard · image (151)", "Text layer only", "Question only"]]
for name, prov, mid in MODELS:
    std, hard = metric("full", _rd(prov, mid)), metric("hard", _rd(prov, mid))
    rows.append([name, pct(std, True), pct(hard, True) if hard else "not completed",
                 pct(metric("full", _rd(prov, mid, "text_layer"))), pct(metric("full", _rd(prov, mid, "question_only")))])
HARD_TEXT = {n: pct(metric("hard", _rd("claude_cli", mid, "text_layer"))) for n, _, mid in MODELS[:2]}
table(s, 0.44, 1.25, [2.2, 2.4, 1.95, 1.3, 1.27], rows, 0.33, size=9.5, head_size=9.5)
cw = 2.95
card(s, 0.44, 3.78, cw, 1.28, "Ceiling effect, stated plainly",
     "Sonnet and Opus answer 447 of 447, so they cannot be ranked. A harder tier did not separate them, and going subtler would break the validator’s 3× error floor, so we stop there.",
     bsize=8.5, tsize=10, accent=ORANGE)
card(s, 0.44 + cw + 0.135, 3.78, cw, 1.28, "Not guessable",
     "No-model baselines score 29% (always “consistent”), 20% (random) and 13% (always “faulty”) on the standard tier.", bsize=8.5, tsize=10)
card(s, 0.44 + 2 * (cw + 0.135), 3.78, cw, 1.28, "What it does separate",
     "Claude 98 to 100%, the other three 43 to 61%, because of false alarms on clean dashboards (slide 17). Routes differ, so this is not a family ranking.", bsize=8.5, tsize=10)
footnote(s, f"95% Wilson intervals in brackets (tasks treated as independent; 120 scenarios behind 447 tasks); – = not run; prompt v1, one attempt per task, 0 API errors; "
            f"8 truncated Gemini replies count as wrong. Hard-tier text layer: Haiku {HARD_TEXT['Claude Haiku 5.5']}, Sonnet {HARD_TEXT['Claude Sonnet 5.5']}.")
page_no(s, 15)
notes(s, "Headline numbers. With the image, the stronger models are perfect on both tiers; Haiku makes five errors on the standard tier and four on the hard tier. "
         "We state the ceiling effect openly: the benchmark cannot separate Sonnet from Opus, but it cleanly shows that vision is what produces the score. "
         "The Gemini and Llama rows were run once with the default prompt; they describe this protocol, not a ranking of model families. Llama did not finish the hard tier because the OpenRouter credit ran out.")

# ----------------------------------------------------------------------------- 16. Vision necessity
s = clone_content_slide(prs, proto)
new_heading(s, "Without the picture, pixel-only faults vanish")
tbox(s, 0.44, 1.2, 4.4, 0.26, [P(("All 296 standard tasks", "m", BLUE_D), size=11, line=1.0)])
bar_chart(s, 0.44, 1.45, 4.4, 2.6, ["Haiku 5.5", "Sonnet 5.5"],
          [("Image", (98.3, 100.0)), ("Text layer only", (65.2, 62.2)), ("Question only", (19.3, 21.3))], [C_IMAGE, C_TEXT, C_QONLY])
tbox(s, 5.16, 1.2, 4.4, 0.26, [P(("Faults visible only in the pixels (48 audits)", "m", BLUE_D), size=11, line=1.0)])
bar_chart(s, 5.16, 1.45, 4.4, 2.6, ["Haiku 5.5", "Sonnet 5.5"],
          [("Image", (95.8, 100.0)), ("Text layer only", (0.0, 14.6)), ("Question only", (0.0, 0.0))], [C_IMAGE, C_TEXT, C_QONLY])
card(s, 0.44, 4.2, 4.5, 0.88, "In plain terms",
     "Label-versus-bar-height and legend-swap faults scored 0 of 16 without the image for both models: that information exists only in the pixels.",
     bsize=9, tsize=10.5, accent=ORANGE)
card(s, 5.06, 4.2, 4.5, 0.88, "The honest split",
     "Of 296 standard tasks, 123 are labelled visual, 106 mixed and 67 text. Printed-text tasks (table lookups, KPI reads, value mismatches, blank panels) are solvable from text and serve as reading controls.",
     bsize=8.5, tsize=10.5)
page_no(s, 16)
notes(s, "This is the evidence for requirement (a), visual understanding. We do not claim every task needs the picture: 123 of 296 standard tasks are labelled visual, 106 mixed and 67 text, and with the printed text layer alone Haiku scores 65.2% and Sonnet 62.2% "
         "(against 98.3% and 100% with the image; question-only 19.3% and 21.3%). The text layer is the renderer's own text record, an upper bound for what OCR could extract. "
         "The three pixel-only audit families are label versus bar height, legend swap and status light versus rule; the only non-zero text-layer result there is Sonnet on status lights (7 of 48).")

# ----------------------------------------------------------------------------- 17. Reading is not auditing
s = clone_content_slide(prs, proto)
new_heading(s, "Reading a dashboard is not auditing one")
order = [("Opus 5.5", "claude_cli", "claude-opus-5-5"), ("Sonnet 5.5", "claude_cli", "claude-sonnet-5-5"), ("Haiku 5.5", "claude_cli", "claude-haiku-5-5"),
         ("Gemini 2.5 Flash", "gemini", "gemini-2.5-flash"), ("Gemini 3.1 Flash-Lite", "gemini", "gemini-3.1-flash-lite"), ("Llama-4-Scout", "openrouter", "meta-llama-llama-4-scout")]
recs = {n: metric("full", _rd(p_, m_)) for n, p_, m_ in order}
probe = tuple(round(recs[n]["by_family"]["probe"]["accuracy"] * 100, 1) for n, _, _ in order)
audit = tuple(round(recs[n]["by_family"]["audit"]["accuracy"] * 100, 1) for n, _, _ in order)
tbox(s, 0.44, 1.2, 5.8, 0.26, [P(("Accuracy on reading probes versus audits (standard tier, image)", "m", BLUE_D), size=10.5, line=1.0)])
bar_chart(s, 0.44, 1.45, 5.8, 3.6, [n for n, _, _ in order], [("Probes: read one value", probe), ("Audits: detect, classify, localise", audit)],
          [C_IMAGE, C_TEXT], cat_size=8.5, label_fmt='0"%"', label_size=8)


def _fp(name):
    c = recs[name]["clean_false_positive_rate"]
    return f"{c['k']} of {c['n']}"


assert all(recs[n]["clean_false_positive_rate"]["k"] == 0 for n in ("Opus 5.5", "Sonnet 5.5", "Haiku 5.5"))
card(s, 6.4, 1.28, 3.16, 1.3, "The tell: clean dashboards",
     f"No Claude image run raises a false alarm on the 72 clean standard dashboards. Gemini 2.5 Flash raises {_fp('Gemini 2.5 Flash')}, Flash-Lite {_fp('Gemini 3.1 Flash-Lite')}, Llama-4-Scout {_fp('Llama-4-Scout')}.",
     bsize=8.5, tsize=10, accent=ORANGE)
card(s, 6.4, 2.68, 3.16, 1.42, "A good score can be a bias",
     "The weaker models name one fault type for almost every flag (Flash-Lite: status-versus-threshold on 64 of 69 false alarms), so a high score on that fault is not skill. The clean control exposes it.",
     bsize=8.5, tsize=10)
card(s, 6.4, 4.2, 3.16, 0.86, "Where Claude still errs",
     "Haiku made 9 errors in 447 tasks; 5 were faults it called consistent. Sonnet and Opus made none.", bsize=8.5, tsize=10)
footnote(s, "Flash-Lite’s 72 includes 3 and Flash’s 65 includes 1 truncated reply scored as a false alarm (parsed false alarms: 69 and 64). Haiku raised 1 false alarm in 48 clean hard-tier dashboards.")
page_no(s, 17)
notes(s, "Probe questions ask for one reading (a bar value, the line peak, a table maximum, a status colour). Audit questions ask whether anything is wrong, what, and where. "
         "The three non-Claude models read almost as well as Claude but flag a fault on nearly every clean dashboard, which is why their audit accuracy is 5 to 27%. "
         "Per-fault scores for these models partly reflect a bias to one fault label. They were run once with the default prompt, so this describes the protocol, not a ranking of model families.")

# ----------------------------------------------------------------------------- 18. Limits and fixes
s = clone_content_slide(prs, proto)
new_heading(s, "Honest limits and documented fixes")
pw = 2.95
card(s, 0.44, 1.28, pw, 3.0, "Limits", [
    "Synthetic, static images; transfer to real dashboards is not tested.",
    "Six models, one attempt, default prompt; Gemini and Llama rows are image-only; routes differ.",
    "Sonnet and Opus cannot be ranked (ceiling).",
    "Printed-text answers are checked against the renderer’s record, not OCR.",
    "Standard tier: 2 of 4 base themes; 120 scenarios behind 447 tasks.",
    "Claude isolation is by construction, not proven.",
    "Unfinished runs (Llama hard, Mistral, Groq) not reported; human review: " + REVIEW_SHORT + ".",
    "In Docker 861 of 864 tests pass; 3 text-geometry tests are FreeType-sensitive (data unaffected).",
], bullets=True, bsize=8.5, tsize=12)
card(s, 0.44 + pw + 0.135, 1.28, pw, 3.0, "Documented fixes", [
    "Two no-image Sonnet runs lost 270 tasks to a network failure that scoring counted as wrong (first-pass 37.2% and 9.5%). An error-rate check caught it; exactly those tasks were re-run (62.2% and 21.3%).",
    "Validation found three defects in our own generator and tests; all fixed in code.",
    "The 6 Dec audit found no blocking issue; it fixed legend-swap scoring (headline accuracy unchanged in all 23 re-scored runs) and Console hints.",
], bullets=True, bsize=8.5, tsize=12, accent=ORANGE)
card(s, 0.44 + 2 * (pw + 0.135), 1.28, pw, 3.0, "Integrity rules", [
    "No task, image or answer was edited by hand.",
    "Mock runs never appear in any reported table.",
    "No LLM judges any answer.",
    "Evaluated models see only the blind pack.",
    "Every run records model id, prompt hash and image hash; the report flags any run with failed calls.",
], bullets=True, bsize=9.5, tsize=12)
box = rect(s, 0.44, 4.4, XW, 0.66, BLUE)
shape_text(box, [P(("A measuring instrument with known limits: ", "m", WHITE),
                   ("it certifies the faults a pixel validator can verify, and it reports what it could not finish or could not separate.", "r", WHITE),
                   size=10.5, line=1.08)], anchor="m", margins=(0.18, 0.05, 0.15, 0.05))
footnote(s, "Logged in docs/DECLARATIONS.md and docs/TECHNICAL_EXPLANATION.md.")
page_no(s, 18)
notes(s, "Everything used is declared. No model generates, edits or checks any image, question or answer. The Sonnet data error is the kind of failure a benchmark must catch in itself: "
         "failed calls were being scored as wrong answers, so we added an error-rate and coverage check to the report and the Console, re-ran only the failed tasks with identical settings, "
         "and corrected every figure and document.")

# ----------------------------------------------------------------------------- 19. Criteria + team
s = clone_content_slide(prs, proto)
new_heading(s, "Evidence mapped to the judging criteria")
rows = [
    ["Criterion (weight)", "Evidence", "Slides"],
    ["Working implementation (25%)", f"Docker demo exits 0 with --user; one command per stage; {N_TESTS} tests pass (861 inside the image); same seed gives identical files in the pinned image", "5, 6, 10"],
    ["Accuracy and validation (25%)", "Answers by construction, re-measured from the PNG by separate code; 447 of 447 tasks pass; 1,547 of 1,547 sampled mutants caught; internal audit found no blocking issue", "7, 13"],
    ["Meaningful variation (20%)", "3 domains, 4 themes across two tiers, 5 faults plus clean, 12 probe types, paired twins, standard and hard tiers", "11, 12"],
    ["Originality and engineering (15%)", "Reading versus auditing separated; vision need and false alarms measured; we stopped at the validator’s limit instead of shipping unverifiable tasks", "3, 16, 17"],
    ["Practical impact and clarity (15%)", "Grounded in AWS’s published dashboard-failure data; six models compared on false alarms; limits stated on slide 18", "2, 15, 17, 18"],
]
table(s, 0.44, 1.25, [2.55, 5.57, 1.0], rows, 0.5, size=9, head_size=9.5, row_hs=[0.3, 0.5, 0.58, 0.5, 0.58, 0.5])
strip = rect(s, 0.44, 4.32, XW, 0.74, TINT, LINE)
rect(s, 0.44, 4.32, 0.06, 0.74, ORANGE)
shape_text(strip, [P(("Still to do before submission (team): ", "m", BLUE_D),
                     STRIP_TEXT,
                     size=10, line=1.08)], anchor="m", margins=(0.2, 0.05, 0.12, 0.05))
page_no(s, 19)
notes(s, "Evidence mapped to the five weighted criteria, with the slide numbers where each is shown, and the three items that only the team can complete: the walkthrough video, the human-review verdicts and the final team name.")

# ============================================================================= Thank-you slide stays last
lst = prs.slides._sldIdLst
ids = list(lst)
thanks_id = ids[10]            # the template's 11th slide
lst.remove(thanks_id)
lst.append(thanks_id)
assert prs.slides[len(prs.slides) - 1] is not None

# ----------------------------------------------------------------------------- guard: nothing off-slide
W_, H_ = prs.slide_width, prs.slide_height
bad = []
for n, sl in enumerate(prs.slides, 1):
    for sh in sl.shapes:
        if sh.shape_type == 13 and sh.width >= W_ - Inches(0.1):
            continue
        if sh.left < -Inches(0.02) or sh.top < -Inches(0.02) or sh.left + sh.width > W_ + Inches(0.02) or sh.top + sh.height > H_ + Inches(0.02):
            bad.append((n, sh.name))
assert not bad, f"shapes off-slide: {bad}"
prs.save(str(OUT))
print("saved", OUT, "slides:", len(prs.slides))
