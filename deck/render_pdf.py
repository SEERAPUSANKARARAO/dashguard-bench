"""PPTX -> PDF without LibreOffice: render the deck to HTML (python-pptx + lxml), then print it with Chrome.

    python3 deck/render_pdf.py deck/DashGuard_Bench_Submission.pptx deck/DashGuard_Bench_Submission.pdf [--lossless]

Pictures are resampled to about 310 dpi for their on-slide size and opaque ones stored as JPEG (quality 90), which brings
the 19-slide deck from about 7.5 MB to about 3 MB; --lossless embeds the PPTX pictures unchanged. Text is not affected.

This is an approximation of PowerPoint, used because LibreOffice was not available. Geometry is exact (inches), and
text uses Liberation Sans/Mono, which are metric-compatible with Arial/Courier New, so line breaks match. Charts and
arrows are redrawn by this script. If PowerPoint or Google Slides is at hand, "Export as PDF" from there is the
authoritative version. Needs: playwright and Google Chrome (only for this step).
"""
import base64
import html
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.util import Emu

NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
EMU = 914400.0
SCHEME = {"dk1": "000000", "tx1": "000000", "lt1": "FFFFFF", "bg1": "FFFFFF", "dk2": "595959", "lt2": "EEEEEE", "accent1": "4285F4",
          "accent2": "212121", "accent3": "78909C", "accent4": "FFAB40", "accent5": "0097A7", "accent6": "EEFF41"}
FONT_FILE = None          # set by main(): path to League Spartan woff2 when the deck uses it
USE_SPARTAN = False


def inch(v):
    return (v or 0) / EMU


def CF():
    return "'League Spartan','Liberation Sans'" if USE_SPARTAN else "'Liberation Sans'"


def css_color(el):
    """el: a:solidFill element -> (css colour, alpha)"""
    if el is None:
        return None
    clr = el.find("a:srgbClr", NS)
    if clr is None:
        sc = el.find("a:schemeClr", NS)
        if sc is None:
            return "#888888"
        h = SCHEME.get(sc.get("val"), "888888")
        alpha = sc.find("a:alpha", NS)
        a = int(alpha.get("val")) / 100000.0 if alpha is not None else 1.0
        return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a:.3f})"
    alpha = clr.find("a:alpha", NS)
    a = int(alpha.get("val")) / 100000.0 if alpha is not None else 1.0
    h = clr.get("val")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{a:.3f})"


def fill_css(spPr):
    if spPr is None:
        return "transparent"
    if spPr.find("a:noFill", NS) is not None:
        return "transparent"
    sf = spPr.find("a:solidFill", NS)
    if sf is not None:
        return css_color(sf)
    gf = spPr.find("a:gradFill", NS)
    if gf is not None:
        stops = [(int(g.get("pos")) / 1000.0, css_color(g)) for g in gf.findall(".//a:gs", NS)]
        lin = gf.find("a:lin", NS)
        ang = (int(lin.get("ang")) / 60000.0 + 90) % 360 if lin is not None else 180
        return "linear-gradient(%.1fdeg,%s)" % (ang, ",".join(f"{c} {p:.0f}%" for p, c in stops))
    return "transparent"


def line_css(spPr, style_has_line):
    ln = spPr.find("a:ln", NS) if spPr is not None else None
    if ln is None:
        return "1px solid #4472c4" if style_has_line else "none"
    if ln.find("a:noFill", NS) is not None:
        return "none"
    sf = ln.find("a:solidFill", NS)
    w = int(ln.get("w", "9525")) / 12700.0
    dash = ln.find("a:prstDash", NS)
    style = "dashed" if dash is not None and dash.get("val") not in (None, "solid") else "solid"
    if sf is None:
        return "none"
    return f"{max(w,0.5):.2f}pt {style} {css_color(sf)}"


def para_inner(p):
    from pptx.text.text import _Run
    out = []
    for ch in p._p:
        tag = etree.QName(ch).localname
        if tag == "r":
            out.append(run_html(_Run(ch, p)))
        elif tag == "br":
            rp = ch.find("a:rPr", NS)
            sz = int(rp.get("sz", "1800")) / 100.0 if rp is not None else 18
            out.append(f'<br style="font-size:{sz}pt">')
    return "".join(out) or "&nbsp;"


def run_html(r):
    t = html.escape(r.text)
    rPr = r.font
    size = rPr.size.pt if rPr.size else 18
    name = rPr.name or "Arial"
    weight = 700 if rPr.bold else 400
    if "Spartan" in name:
        fam = "'League Spartan','Liberation Sans'"
        if "Medium" in name:
            weight = 700 if rPr.bold else 500
    else:
        fam = "'Liberation Mono'" if "Courier" in name else "'Liberation Sans'"
    rp = r._r.find("a:rPr", NS)
    color = "#000"
    if rp is not None and rp.find("a:solidFill", NS) is not None:
        color = css_color(rp.find("a:solidFill", NS))
    st = f"font-style:{'italic' if rPr.italic else 'normal'};font-weight:{weight};font-size:{size}pt;font-family:{fam};color:{color};"
    return f'<span style="{st}">{t}</span>'


def text_html(tf, box_w, box_h):
    bp = tf._txBody.find("a:bodyPr", NS)
    g = lambda k, d: inch(int(bp.get(k))) if bp is not None and bp.get(k) is not None else d
    l, t, r_, b = g("lIns", 0.1), g("tIns", 0.05), g("rIns", 0.1), g("bIns", 0.05)
    anchor = bp.get("anchor", "t") if bp is not None else "t"
    wrap = (bp.get("wrap", "square") if bp is not None else "square") != "none"
    jc = {"t": "flex-start", "ctr": "center", "b": "flex-end"}[anchor]
    paras = []
    for p in tf.paragraphs:
        al = {None: "left", 1: "left", 2: "center", 3: "right", 4: "justify"}.get(int(p.alignment) if p.alignment else None, "left")
        sb = p.space_before.pt if p.space_before is not None else 0
        sa = p.space_after.pt if p.space_after is not None else 0
        ls = p.line_spacing
        first = p.runs[0].font.name if p.runs else ""
        natural = 0.92 if first and "Spartan" in first else 1.15   # League Spartan is tight; Arial single spacing is about 1.15
        lh = f"line-height:{ls * natural:.3f};" if isinstance(ls, float) else f"line-height:{natural};"
        runs = para_inner(p)
        pPr = p._p.find("a:pPr", NS)
        indent_css, bullet = "", ""
        if pPr is not None and pPr.find("a:buChar", NS) is not None:
            marL = int(pPr.get("marL", "0")) / EMU
            hang = -int(pPr.get("indent", "0")) / EMU
            ch = pPr.find("a:buChar", NS).get("char")
            indent_css = f"padding-left:{marL}in;text-indent:-{hang}in;"
            bullet = f'<span style="display:inline-block;width:{hang}in;text-indent:0;font:{p.runs[0].font.size.pt if p.runs and p.runs[0].font.size else 12}pt {CF()}">{ch}</span>'
        paras.append(f'<div style="text-align:{al};margin-top:{sb}pt;margin-bottom:{sa}pt;{lh}{indent_css}">{bullet}{runs}</div>')
    ws = "normal" if wrap else "nowrap"
    return (f'<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:{jc};'
            f'padding:{t}in {r_}in {b}in {l}in;box-sizing:border-box;white-space:{ws};overflow:visible;">{"".join(paras)}</div>')


def geom_css(sh, w, h):
    el = sh._element
    prst = el.find(".//a:prstGeom", NS)
    name = prst.get("prst") if prst is not None else "rect"
    av = {}
    if prst is not None:
        for gd in prst.findall(".//a:gd", NS):
            av[gd.get("name")] = int(gd.get("fmla").split()[1])
    extra = ""
    if name == "roundRect":
        adj = av.get("adj", 16667) / 100000.0
        extra = f"border-radius:{adj*min(w,h):.4f}in;"
    elif name == "ellipse":
        extra = "border-radius:50%;"
    elif name == "rightArrow":
        a1 = av.get("adj1", 50000) / 100000.0
        a2 = av.get("adj2", 50000) / 100000.0
        hl = min(w, h) * a2
        t, b = h * (0.5 - a1 / 2), h * (0.5 + a1 / 2)
        pts = [(0, t), (w - hl, t), (w - hl, 0), (w, h / 2), (w - hl, h), (w - hl, b), (0, b)]
        extra = "clip-path:polygon(" + ",".join(f"{x:.4f}in {y:.4f}in" for x, y in pts) + ");"
    elif name not in ("rect", "line", "straightConnector1"):
        extra = f"/* unsupported geometry {name} */"
    return name, extra


COMPACT_IMAGES = True   # --lossless on the command line turns this off
TARGET_DPI = 310        # resolution kept for the size a picture is shown at (never upscaled; screenshots stay native)
JPEG_QUALITY = 90


def shrink_image(blob, mime, w_in, h_in):
    """Smaller embedded picture: resample to TARGET_DPI for its on-slide size, JPEG for opaque pictures.

    Pictures with transparency stay PNG (resized only). Returns the original bytes when the result is not smaller.
    Text and fonts are untouched, so the PDF text stays selectable; only the screenshots and cover photo change.
    """
    import io

    from PIL import Image

    try:
        im = Image.open(io.BytesIO(blob))
        im.load()
    except Exception:
        return blob, mime
    nw, nh = int(round(w_in * TARGET_DPI)), int(round(h_in * TARGET_DPI))
    if nw < im.width and nh < im.height:
        im = im.resize((max(nw, 1), max(nh, 1)), Image.LANCZOS)
    has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    if has_alpha and im.convert("RGBA").getchannel("A").getextrema()[0] == 255:
        has_alpha = False  # an alpha channel that is fully opaque carries no information
    buf = io.BytesIO()
    if has_alpha:
        im.convert("RGBA").save(buf, "PNG", optimize=True)
        out, out_mime = buf.getvalue(), "image/png"
    else:
        im.convert("RGB").save(buf, "JPEG", quality=JPEG_QUALITY, optimize=True, subsampling=0)
        out, out_mime = buf.getvalue(), "image/jpeg"
    return (out, out_mime) if len(out) < len(blob) else (blob, mime)


def shape_html(sh):
    x, y, w, h = inch(sh.left), inch(sh.top), inch(sh.width), inch(sh.height)
    base = f"position:absolute;left:{x:.4f}in;top:{y:.4f}in;width:{w:.4f}in;height:{h:.4f}in;box-sizing:border-box;"
    rot = sh.rotation if hasattr(sh, "rotation") else 0
    if rot:
        base += f"transform:rotate({rot}deg);"
    st = sh._element.find("p:style", NS)
    st_line = st is not None and st.find("a:lnRef", NS) is not None and st.find("a:lnRef", NS).get("idx") not in (None, "0")
    spPr = sh._element.find("p:spPr", NS)
    kind = sh.shape_type
    out = ""
    if kind == 13:  # picture
        blob, mime = sh.image.blob, sh.image.content_type
        if COMPACT_IMAGES:
            blob, mime = shrink_image(blob, mime, w, h)
        uri = f"data:{mime};base64,{base64.b64encode(blob).decode()}"
        crop = ""
        out = f'<img src="{uri}" style="{base}object-fit:fill;">'
    elif kind == 19:  # table
        out = table_html(sh, base)
    elif kind == 3:  # chart
        out = chart_html(sh, base, w, h)
    elif kind == 9 or sh._element.tag.endswith("cxnSp"):
        out = f'<div style="{base}border-top:{line_css(spPr, True)};height:0;"></div>'
    else:
        name, extra = geom_css(sh, w, h)
        inner = ""
        if sh.has_text_frame and sh.text_frame.text != "":
            inner = text_html(sh.text_frame, w, h)
        # arrows clip their own text too, which is how PowerPoint behaves for text inside the geometry bounding box
        out = (f'<div style="{base}background:{fill_css(spPr)};border:{line_css(spPr, st_line)};{extra}" '
               f'data-name="{html.escape(sh.name)}">{inner}</div>')
    return out


def table_html(sh, base):
    tbl = sh.table
    cols = [inch(c.width) for c in tbl.columns]
    rows = [inch(r.height) for r in tbl.rows]
    trs = []
    for ri, row in enumerate(tbl.rows):
        tds = []
        for ci, cell in enumerate(row.cells):
            tcPr = cell._tc.find("a:tcPr", NS)
            bg = fill_css(tcPr) if tcPr is not None else "transparent"
            ml = inch(cell.margin_left) if cell.margin_left is not None else 0.1
            mt = inch(cell.margin_top) if cell.margin_top is not None else 0.05
            va = {None: "top", 1: "top", 3: "middle", 4: "bottom"}.get(int(cell.vertical_anchor) if cell.vertical_anchor else None, "top")
            paras = []
            for p in cell.text_frame.paragraphs:
                al = {None: "left", 1: "left", 2: "center", 3: "right"}.get(int(p.alignment) if p.alignment else None, "left")
                paras.append(f'<div style="text-align:{al};line-height:normal">{para_inner(p)}</div>')
            bd = "border:0.75pt solid #d8dee9;"
            tds.append(f'<td style="background:{bg};padding:{mt}in {ml}in;vertical-align:{va};{bd}width:{cols[ci]:.4f}in;box-sizing:border-box;overflow:hidden">{"".join(paras)}</td>')
        trs.append(f'<tr style="height:{rows[ri]:.4f}in">{"".join(tds)}</tr>')
    return f'<table style="{base}border-collapse:collapse;table-layout:fixed;height:auto;">{"".join(trs)}</table>'


def chart_html(sh, base, w, h):
    ch = sh.chart
    plot = ch.plots[0]
    cats = list(plot.categories)
    series = []
    for s in plot.series:
        sf = s._element.find(".//c:spPr/a:solidFill", NS)
        col = css_color(sf) if sf is not None else "#4472c4"
        series.append((s.name, list(s.values), col))
    vmax = 112.0
    nf = plot._element.find(".//c:dLbls/c:numFmt", NS)
    code = nf.get("formatCode") if nf is not None else '0.0"%"'
    dec = 0 if code.startswith('0"') else 1
    dr = plot._element.find(".//c:dLbls/c:txPr//a:defRPr", NS)
    lab_pt = int(dr.get("sz")) / 100.0 if dr is not None and dr.get("sz") else 8.5
    pad_b, pad_t = 0.62, 0.15  # legend below, labels above
    ph = h - pad_b - pad_t
    gw = w / len(cats)
    ns = len(series)
    bw = gw / (ns + 0.6)  # gap_width 60%
    parts = [f'<div style="{base}">']
    for ci, c in enumerate(cats):
        gx = ci * gw + (gw - bw * ns) / 2
        for si, (nm, vals, col) in enumerate(series):
            v = vals[ci]
            bh = ph * v / vmax
            bx = gx + si * bw
            parts.append(f'<div style="position:absolute;left:{bx:.3f}in;top:{pad_t+ph-bh:.3f}in;width:{bw:.3f}in;height:{max(bh,0.01):.3f}in;background:{col}"></div>')
            parts.append(f'<div style="position:absolute;left:{bx-0.15:.3f}in;width:{bw+0.3:.3f}in;top:{pad_t+ph-bh-0.19:.3f}in;text-align:center;font:bold {lab_pt}pt {CF()}">{v:.{dec}f}%</div>')
        parts.append(f'<div style="position:absolute;left:{ci*gw:.3f}in;width:{gw:.3f}in;top:{pad_t+ph+0.05:.3f}in;text-align:center;font:10pt {CF()}">{html.escape(str(c))}</div>')
    parts.append(f'<div style="position:absolute;left:0;right:0;top:{pad_t+ph:.3f}in;border-top:1px solid #9AA5B8"></div>')
    lg = "".join(f'<span style="margin:0 8px"><span style="display:inline-block;width:9px;height:9px;background:{col};margin-right:4px"></span>{html.escape(nm)}</span>' for nm, _, col in series)
    parts.append(f'<div style="position:absolute;left:0;right:0;bottom:0.05in;text-align:center;font:9pt {CF()}">{lg}</div></div>')
    return "".join(parts)


def slide_html(i, s):
    bg = "#ffffff"
    bgel = s._element.find(".//p:bg/p:bgPr/a:solidFill", NS)
    if bgel is not None:
        bg = css_color(bgel)
    body = "".join(shape_html(sh) for sh in s.shapes)
    return f'<div class="slide" id="s{i}" style="background:{bg}">{body}</div>'


def main(src, dst):
    prs = Presentation(src)
    global USE_SPARTAN
    USE_SPARTAN = any("League Spartan" in etree.tostring(sl._element).decode() for sl in prs.slides)
    face = ""
    ff = Path(__file__).resolve().parent / "template" / "fonts" / "LeagueSpartan-latin.woff2"
    if USE_SPARTAN and ff.exists():
        face = f"@font-face{{font-family:'League Spartan';src:url('{ff.as_uri()}') format('woff2');font-weight:100 900}}"
    slides = "\n".join(slide_html(i, s) for i, s in enumerate(prs.slides, 1))
    w, h = prs.slide_width / EMU, prs.slide_height / EMU
    doc = f"""<!doctype html><meta charset="utf-8"><style>
{face}
body{{margin:0;background:#555}} .slide{{position:relative;width:{w}in;height:{h}in;overflow:hidden;margin:0 0 12px 0}}
.slide *{{margin:0;padding:0}} table td div{{margin:0}}
</style><body>{slides}</body>"""
    open(dst, "w", encoding="utf-8").write(doc)
    print("wrote", dst, len(prs.slides), "slides")


PRINT_CSS = "@page{size:10in 5.625in;margin:0} @media print{body{background:none!important} .slide{margin:0!important;page-break-after:always;break-after:page}}</style>"


def to_pdf(pptx, pdf):
    import tempfile
    from pathlib import Path

    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as td:
        page_html = Path(td) / "deck.html"
        main(str(pptx), str(page_html))
        page_html.write_text(page_html.read_text(encoding="utf-8").replace("</style>", PRINT_CSS, 1), encoding="utf-8")
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            pg = browser.new_page()
            pg.goto(page_html.as_uri())
            pg.wait_for_timeout(600)
            pg.pdf(path=str(pdf), prefer_css_page_size=True, print_background=True)
            browser.close()
    print("pdf written:", pdf)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--lossless"]
    if len(args) != len(sys.argv) - 1:
        COMPACT_IMAGES = False
    to_pdf(args[0], args[1])
