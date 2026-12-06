"""Reusable python-pptx toolkit for professional, brand-styled decks.

Brand-agnostic via `Theme`. Import these helpers from a per-deck build script
(copy this file into your project's deck/ folder, or add this skill dir to sys.path).

    from pptx_builder import Theme, open_template, new_deck, header, footer, kpi, \
        callout, pillar, bullets, table, dbox, arrow, image, txt, export_pdf
    from pptx.util import Inches
    th = Theme()                       # or Theme(primary="1F4E79", accent="C00000", ...)
    prs, slides = open_template("Template.pptx", 14)   # or new_deck(14)
    ...
    prs.save("out.pptx"); export_pdf("out.pptx")

All positional coordinates are in INCHES; slide canvas is 10 x 5.625 (16:9).
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from dataclasses import dataclass

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h.lstrip("#"))


@dataclass
class Theme:
    """Brand palette + font. Defaults = IDBI Bank (green + orange). Override per brand."""
    primary: str = "00836C"
    primary_dark: str = "005C4C"
    accent: str = "F58220"
    ink: str = "212121"
    mute: str = "5A5A5A"
    grey: str = "BBBBBB"
    light: str = "EAF4F1"      # tint of primary (callout / card backgrounds)
    light2: str = "D6EAE4"
    white: str = "FFFFFF"
    font: str = "Arial"
    tag: str = ""              # small footer tag, e.g. "Event · Track"

    def c(self, name: str) -> RGBColor:
        return rgb(getattr(self, name))


# ------------------------------------------------------------------ primitives
def _fill(sh, color: RGBColor, line: RGBColor | None = None, line_w: float = 1.0):
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line; sh.line.width = Pt(line_w)
    sh.shadow.inherit = False


def _p(p, text, size, color, bold=False, align=PP_ALIGN.LEFT, italic=False, font="Arial"):
    p.text = text; p.alignment = align
    for r in p.runs:
        r.font.size = Pt(size); r.font.color.rgb = color
        r.font.bold = bold; r.font.italic = italic; r.font.name = font


def _bullet(p, char="•", left=0.18, hang=0.18):
    """A real bullet (not typed characters) with a hanging indent, so wrapped lines align under the text."""
    from lxml import etree
    from pptx.oxml.ns import qn
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(Inches(left))))
    pPr.set("indent", str(-int(Inches(hang))))
    for tag in ("a:buNone", "a:buChar", "a:buFont", "a:buAutoNum"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
    etree.SubElement(pPr, qn("a:buChar")).set("char", char)


def clear(slide):
    """Remove every shape (start a template slide from a clean canvas)."""
    for sh in list(slide.shapes):
        sh._element.getparent().remove(sh._element)


def txt(slide, th, l, t, w, h, text, size, color=None, bold=False,
        align=PP_ALIGN.LEFT, anchor=None, italic=False):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame; tf.word_wrap = True
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, Pt(2))
    if anchor:
        tf.vertical_anchor = anchor
    _p(tf.paragraphs[0], text, size, color or th.c("ink"), bold, align, italic, th.font)
    return box, tf


def bullets(slide, th, l, t, w, h, items, size=13, gap=7):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        text, lvl = it if isinstance(it, tuple) else (it, 0)
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        _p(p, text, size - (1 if lvl else 0), th.c("ink") if lvl == 0 else th.c("mute"), font=th.font)
        _bullet(p, "•" if lvl == 0 else "–", 0.18 if lvl == 0 else 0.42, 0.18)
        p.space_after = Pt(gap)
    return box


def dbox(slide, th, l, t, w, h, text, fill=None, txtc=None, size=10, bold=False,
         line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    sh = slide.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    _fill(sh, fill or th.c("light"), line or th.c("primary"), 1.0)
    tf = sh.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, Pt(3))
    _p(tf.paragraphs[0], text, size, txtc or th.c("ink"), bold, PP_ALIGN.CENTER, font=th.font)
    return sh


def arrow(slide, th, l, t, w=0.32, h=0.22, vert=False):
    sh = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW if vert else MSO_SHAPE.RIGHT_ARROW,
                                Inches(l), Inches(t), Inches(w), Inches(h))
    _fill(sh, th.c("accent")); return sh


def kpi(slide, th, l, t, w, h, number, label):
    """A bordered metric card: big number + small label."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(l), Inches(t), Inches(w), Inches(h))
    _fill(card, th.c("white"), th.c("primary"), 1.25)
    tf = card.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_top = Pt(max(3.0, (h - 0.55) / 2 * 72))   # number sits at one height on every card, even if a label wraps
    _p(tf.paragraphs[0], number, 25, th.c("primary"), True, PP_ALIGN.CENTER, font=th.font)
    _p(tf.add_paragraph(), label, 9, th.c("mute"), align=PP_ALIGN.CENTER, font=th.font)
    return card


def callout(slide, th, l, t, w, h, label, text, size=10.5):
    """A tinted box with an accent left-bar: a bold label line + plain-language text."""
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(l), Inches(t), Inches(0.08), Inches(h))
    _fill(bar, th.c("accent"))
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(l + 0.08), Inches(t), Inches(w - 0.08), Inches(h))
    _fill(box, th.c("light"))
    tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    for m in ("margin_left", "margin_right", "margin_bottom"):
        setattr(tf, m, Pt(6))
    tf.margin_left = Pt(9); tf.margin_top = Pt(8)
    _p(tf.paragraphs[0], label, size + 0.5, th.c("primary_dark"), True, font=th.font)
    _p(tf.add_paragraph(), text, size, th.c("ink"), font=th.font)
    return box


def pillar(slide, th, l, t, w, h, title, items, benefit):
    """A titled column card with bullets + a bold benefit line (feature groupings)."""
    head = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(l), Inches(t), Inches(w), Inches(0.42))
    _fill(head, th.c("primary"))
    _p(head.text_frame.paragraphs[0], title, 12, th.c("white"), True, PP_ALIGN.CENTER, font=th.font)
    head.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    body = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(l), Inches(t + 0.5), Inches(w), Inches(h))
    _fill(body, th.c("light"), th.c("primary"), 0.75)
    body.adjustments[0] = 0.07
    tf = body.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    for m in ("margin_left", "margin_right", "margin_bottom"):
        setattr(tf, m, Pt(8))
    tf.margin_top = Pt(10)
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        _p(p, it, 10, th.c("ink"), font=th.font); _bullet(p, "•", 0.15, 0.15); p.space_after = Pt(4)
    p = tf.add_paragraph(); _p(p, "→ " + benefit, 9.5, th.c("primary_dark"), True, font=th.font)
    p.space_before = Pt(5)


def header(slide, th, title, size=21):
    slide_top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(10), Inches(0.14))
    _fill(slide_top, th.c("primary"))
    txt(slide, th, 0.5, 0.32, 9.0, 0.6, title, size, th.c("primary_dark"), bold=True)
    rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.52), Inches(0.9), Inches(2.0), Inches(0.045))
    _fill(rule, th.c("accent"))


def footer(slide, th, left_text, n):
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(5.28), Inches(9.0), Inches(0.012))
    _fill(ln, th.c("grey"))
    tag = ("    ·    " + th.tag) if th.tag else ""
    txt(slide, th, 0.5, 5.31, 8.4, 0.28, left_text + tag, 8, th.c("mute"))
    txt(slide, th, 8.9, 5.31, 0.6, 0.28, str(n), 8, th.c("mute"), align=PP_ALIGN.RIGHT)


def footnote(slide, th, text):
    txt(slide, th, 0.5, 5.02, 9.0, 0.24, text, 7.5, th.c("mute"), italic=True)


def image(slide, th, path, top, max_w, max_h, left=None):
    pic = slide.shapes.add_picture(str(path), Inches(0), Inches(top), width=Inches(max_w))
    if pic.height > Inches(max_h):
        pic._element.getparent().remove(pic._element)
        pic = slide.shapes.add_picture(str(path), Inches(0), Inches(top), height=Inches(max_h))
    pic.left = Inches((10 - Emu(pic.width).inches) / 2) if left is None else Inches(left)
    pic.line.color.rgb = th.c("grey"); pic.line.width = Pt(0.75)
    return pic


def table(slide, th, rows, l, t, w, col_w, hl_last=False, row_h=0.4):
    nr, nc = len(rows), len(rows[0]); tot = sum(col_w)
    gt = slide.shapes.add_table(nr, nc, Inches(l), Inches(t), Inches(w), Inches(row_h * nr)).table
    for j, cw in enumerate(col_w):
        gt.columns[j].width = Inches(w * cw / tot)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = gt.cell(i, j)
            cell.margin_left = Pt(6); cell.margin_right = Pt(4)
            cell.margin_top = Pt(2); cell.margin_bottom = Pt(2)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            if i == 0:
                cell.fill.solid(); cell.fill.fore_color.rgb = th.c("primary"); col, bold = th.c("white"), True
            elif hl_last and i == nr - 1:
                cell.fill.solid(); cell.fill.fore_color.rgb = th.c("light2"); col, bold = th.c("primary_dark"), True
            else:
                cell.fill.solid(); cell.fill.fore_color.rgb = th.c("white") if i % 2 else th.c("light")
                col, bold = th.c("ink"), False
            _p(cell.text_frame.paragraphs[0], str(val), 10.5 if i else 11, col, bold,
               PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER, font=th.font)
    return gt


# ------------------------------------------------------------------ deck open/save/export
def open_template(path, n_slides=None):
    """Open a .pptx template; optionally trim trailing slides to n_slides. Returns (prs, slides)."""
    prs = Presentation(str(path))
    if n_slides is not None:
        while len(prs.slides._sldIdLst) > n_slides:
            prs.slides._sldIdLst.remove(list(prs.slides._sldIdLst)[-1])
    return prs, [prs.slides[i] for i in range(len(prs.slides._sldIdLst))]


def new_deck(n_slides, widescreen=True):
    """Blank 16:9 deck with n_slides using the blank layout. Returns (prs, slides)."""
    prs = Presentation()
    if widescreen:
        prs.slide_width, prs.slide_height = Inches(10), Inches(5.625)
    blank = prs.slide_layouts[6]
    slides = [prs.slides.add_slide(blank) for _ in range(n_slides)]
    return prs, slides


def find_soffice():
    """Locate a LibreOffice binary: PATH soffice/libreoffice, or a local AppImage."""
    for c in ("soffice", "libreoffice"):
        p = shutil.which(c)
        if p:
            return [p]
    cands = ["/tmp/lo.AppImage", os.path.expanduser("~/lo.AppImage")] + \
        glob.glob(os.path.expanduser("~/*.AppImage")) + glob.glob("/tmp/*.AppImage")
    for g in cands:
        if os.path.exists(g):
            return [g, "--appimage-extract-and-run"]
    return None


def export_pdf(pptx_path, out_dir=None, timeout=300):
    """Convert a .pptx to PDF via LibreOffice (headless).

    Encodes two hard-won gotchas: force the headless VCL plugin
    (SAL_USE_VCLPLUGIN=svp) so soffice doesn't crash, and use ABSOLUTE paths
    (the AppImage resets cwd). Returns the output PDF path.
    """
    pptx_path = os.path.abspath(pptx_path)
    out_dir = os.path.abspath(out_dir or os.path.dirname(pptx_path))
    soff = find_soffice()
    if not soff:
        raise RuntimeError(
            "LibreOffice not found. Install it, or download an AppImage to /tmp/lo.AppImage:\n"
            "  curl -sL https://appimages.libreitalia.org/LibreOffice-<ver>.standard-x86_64.AppImage "
            "-o /tmp/lo.AppImage && chmod +x /tmp/lo.AppImage\n"
            "See references/pdf_export.md.")
    env = dict(os.environ, SAL_USE_VCLPLUGIN="svp")
    subprocess.run(soff + ["--headless", "--convert-to", "pdf", "--outdir", out_dir, pptx_path],
                   check=True, env=env, timeout=timeout,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    pdf = os.path.join(out_dir, os.path.splitext(os.path.basename(pptx_path))[0] + ".pdf")
    if not os.path.exists(pdf):
        raise RuntimeError("Conversion ran but no PDF was produced (check LibreOffice).")
    return pdf


def check_bounds(prs, w=10.0, h=5.625, tol=0.06):
    """Return a list of shapes that spill off-slide — call before shipping."""
    oob = []
    for i, s in enumerate(prs.slides, 1):
        for sh in s.shapes:
            try:
                l, t = Emu(sh.left).inches, Emu(sh.top).inches
                r, b = l + Emu(sh.width).inches, t + Emu(sh.height).inches
            except Exception:
                continue
            if l < -tol or t < -tol or r > w + tol or b > h + tol + 0.04:
                oob.append((i, round(r, 2), round(b, 2)))
    return oob
