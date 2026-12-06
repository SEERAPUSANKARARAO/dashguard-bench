import hashlib
import subprocess
import sys
from pathlib import Path

from PIL import Image

from dashguard.models import CANVAS_H, CANVAS_W
from dashguard.render import render_dashboard
from render_fixtures import dense8, standard

ROOT = Path(__file__).resolve().parents[2]


def test_byte_identical_for_identical_spec(tmp_path):
    spec = dense8("det", theme="dark", font_scale=1.1, style_seed=9)
    m1 = render_dashboard(spec, tmp_path / "a.png")
    m2 = render_dashboard(spec.model_copy(deep=True), tmp_path / "sub" / "b.png")
    assert (tmp_path / "a.png").read_bytes() == (tmp_path / "sub" / "b.png").read_bytes()
    assert m1 == m2


def test_byte_identical_across_processes(tmp_path):
    code = (
        "import sys; sys.path[:0] = [sys.argv[1], sys.argv[2]]\n"
        "from dashguard.render import render_dashboard\n"
        "from render_fixtures import standard\n"
        "render_dashboard(standard('p', theme='warm', style_seed=4), sys.argv[3])\n"
    )
    for name in ("p1.png", "p2.png"):
        subprocess.run([sys.executable, "-c", code, str(ROOT), str(ROOT / "tests" / "render"),
                        str(tmp_path / name)], check=True)
    assert (tmp_path / "p1.png").read_bytes() == (tmp_path / "p2.png").read_bytes()
    here = render_dashboard(standard("p", theme="warm", style_seed=4), tmp_path / "p3.png")
    assert here.image_sha256 == hashlib.sha256((tmp_path / "p1.png").read_bytes()).hexdigest()


def test_png_format_and_hashes(rendered):
    for r in rendered.values():
        data = r.path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == r.meta.image_sha256
        assert r.meta.spec_pixel_hash == r.spec.pixel_hash()
        assert r.meta.spec_id == r.spec.spec_id
        img = Image.open(r.path)
        assert img.size == (CANVAS_W, CANVAS_H) == (r.meta.width, r.meta.height)
        assert img.mode == "RGB"
        assert set(img.info) <= {"dpi"} and "dpi" not in img.info  # no metadata chunks at all
        assert data.count(b"tEXt") == 0 and data.count(b"iTXt") == 0 and data.count(b"tIME") == 0


def test_spec_content_changes_pixels_but_ext_does_not(tmp_path):
    a = standard("a")
    b = standard("b")  # different spec_id, same pixels
    b.widgets[0].ext["note"] = "x"
    ma = render_dashboard(a, tmp_path / "a.png")
    mb = render_dashboard(b, tmp_path / "b.png")
    assert ma.image_sha256 == mb.image_sha256 and ma.spec_pixel_hash == mb.spec_pixel_hash
    c = standard("c")
    c.widget("bar1").drawn_values[0] += 100  # change one bar
    mc = render_dashboard(c, tmp_path / "c.png")
    assert mc.image_sha256 != ma.image_sha256
