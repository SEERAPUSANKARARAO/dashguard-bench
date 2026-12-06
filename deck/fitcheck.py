"""Estimate text overflow in a PPTX using Liberation Sans metrics (Arial-compatible). Not a renderer: a guard."""
import sys
from PIL import ImageFont
from pptx import Presentation
from pptx.util import Emu

R="/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"; B="/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
M="/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"
_cache={}
def font(bold,size,mono=False):
    k=(bold,round(size*4),mono)
    if k not in _cache: _cache[k]=ImageFont.truetype(M if mono else (B if bold else R), int(round(size*4)))  # 4x for precision
    return _cache[k]
def para_height(p, width_pt, default=12):
    runs=[r for r in p.runs if r.text]
    if not runs: return default*1.2
    size=max((r.font.size.pt if r.font.size else default) for r in runs)
    bold=any(r.font.bold for r in runs); mono=any((r.font.name or "").startswith("Courier") for r in runs)
    f=font(bold,size,mono); text="".join(r.text for r in runs)
    lines=0
    for hard in text.split("\n"):
        words=hard.split(" "); cur=""; n=1
        for w in words:
            t=(cur+" "+w) if cur else w
            if f.getlength(t)/4.0<=width_pt: cur=t
            else:
                n+=1; cur=w
        lines+=n
    sa=p.space_after.pt if p.space_after is not None else 0; sb=p.space_before.pt if p.space_before is not None else 0
    return lines*size*1.2+sa+sb
def frame_height(tf,width_pt):
    return sum(para_height(p,width_pt) for p in tf.paragraphs)
def inner(tf,w_emu,h_emu):
    ml=(tf.margin_left if tf.margin_left is not None else 91440); mr=(tf.margin_right if tf.margin_right is not None else 91440)
    mt=(tf.margin_top if tf.margin_top is not None else 45720); mb=(tf.margin_bottom if tf.margin_bottom is not None else 45720)
    return (w_emu-ml-mr)/12700.0, (h_emu-mt-mb)/12700.0
prs=Presentation(sys.argv[1]); issues=0
for n,sl in enumerate(prs.slides,1):
    for sh in sl.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            w,h=inner(sh.text_frame,sh.width,sh.height); need=frame_height(sh.text_frame,w)
            if need>h*1.02+1:
                issues+=1; print(f"slide {n}: TEXT OVERFLOW need {need/72:.2f}in > box {h/72:.2f}in  | {sh.text_frame.text[:60]!r}")
        if sh.has_table:
            t=sh.table; total=0
            for ri,row in enumerate(t.rows):
                need=0
                for ci,cell in enumerate(row.cells):
                    w=(t.columns[ci].width-cell.margin_left-cell.margin_right)/12700.0
                    need=max(need,frame_height(cell.text_frame,w)+(cell.margin_top+cell.margin_bottom)/12700.0)
                total+=max(need/72, row.height/914400)
            top=sh.top/914400
            print(f"slide {n}: table top {top:.2f}in est. bottom {top+total:.2f}in (planned {top+sh.height/914400:.2f}in)")
print("overflow issues:",issues)
