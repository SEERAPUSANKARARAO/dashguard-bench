"""Hand-made dataset for the eval tests: tasks of every AnswerKind and fault type, clean twins,
restyled pairs, a clean control, render_meta JSON with a realistic text layer, images and a blind
pack. Nothing here depends on any other dashguard module than ``dashguard.models`` and ``io``."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from PIL import Image

from dashguard.io import dump_json, write_jsonl
from dashguard.models import (
    AUDIT_QUESTION,
    AnswerKind,
    AnswerSpec,
    AuditTruth,
    BarBox,
    AxisCalibration,
    FaultRecord,
    FaultType,
    LinePointMeta,
    ModelResponse,
    RenderMeta,
    Task,
    TextItem,
    WidgetBox,
    to_blind_item,
)

FT = FaultType
OPTS_LINES = ["Line A", "Line B", "Line C"]

# (group, fault type, widget title, element, aliases, domain, theme)
GROUPS = [
    ("g1", FT.VALUE_MISMATCH, "Line Summary", None, ["Line Summary table"], "manufacturing", "light"),
    ("g2", FT.LABEL_GEOMETRY_MISMATCH, "Output by Line", "Line B", [], "manufacturing", "dark"),
    ("g3", FT.BLANK_PANEL, "Output by Line", None, [], "retail", "contrast"),
    ("g4", FT.STATUS_THRESHOLD_MISMATCH, "Machine Status", "Press 2", [], "logistics", "warm"),
    ("g5", FT.LEGEND_SWAP, "Defect Trend", "North", [], "retail", "light"),
]


def _audit_truth(ft: FaultType, widget, element, aliases) -> AuditTruth:
    if ft == FT.NONE:
        return AuditTruth(consistent=True, fault_type=FT.NONE)
    return AuditTruth(consistent=False, fault_type=ft, faulty_widget=widget, faulty_element=element,
                      widget_aliases=aliases)


def _audit(group, variant, spec_id, ft, widget, element, aliases, domain, theme, vd="mixed") -> Task:
    truth = _audit_truth(ft, widget, element, aliases)
    fault = None if ft == FT.NONE else FaultRecord(
        fault_type=ft, widget_id="w-hidden-id", widget_title=widget, element=element,
        details={"true_value": 1250, "shown_value": 1350, "secret_marker": "FAULT-DETAIL-XYZ"},
        magnitude=0.7)
    return Task(
        task_id=f"{group}-{variant}-audit", family="audit", capabilities=["cross_widget_reconciliation"],
        difficulty=2, question=AUDIT_QUESTION,
        answer=AnswerSpec(kind=AnswerKind.AUDIT, value=truth.model_dump(mode="json")),
        spec_id=spec_id, image_path=f"images/{spec_id}.png", fault=fault, group_id=group,
        variant=variant, visual_dependence=vd, meta={"domain": domain, "theme": theme})


def _probe(group, k, ptype, kind, value, spec_id, question, domain, theme, caps, **ans) -> Task:
    return Task(
        task_id=f"{group}-probe{k}-{ptype}", family="probe", probe_type=ptype, capabilities=caps,
        difficulty=1 + k, question=question, answer=AnswerSpec(kind=kind, value=value, **ans),
        spec_id=spec_id, image_path=f"images/{spec_id}.png", group_id=group, variant="base",
        visual_dependence="visual" if ptype.startswith(("bar_read", "line", "status")) else "text",
        meta={"domain": domain, "theme": theme})


def fixture_tasks() -> list[Task]:
    tasks: list[Task] = []
    for gid, ft, widget, element, aliases, domain, theme in GROUPS:
        base_spec = f"{gid}-{ft.value}"
        tasks.append(_audit(gid, "base", base_spec, ft, widget, element, aliases, domain, theme,
                            vd=_vd(ft)))
        tasks.append(_audit(gid, "clean_twin", gid, FT.NONE, None, None, [], domain, theme))
        if gid in ("g1", "g2"):
            tasks.append(_audit(gid, "restyled", f"{base_spec}-restyled", ft, widget, element, aliases,
                                domain, "dark" if theme == "light" else "light", vd=_vd(ft)))
    tasks.append(_audit("g6", "base", "g6", FT.NONE, None, None, [], "logistics", "light"))

    q = "On the dashboard, "
    P = AnswerKind
    tasks += [
        _probe("g1", 0, "read_kpi", P.NUMBER, 1250, "g1-value_mismatch",
               q + "what number is printed on the card 'Units Produced Today'?", "manufacturing",
               "light", ["text_reading"]),
        _probe("g1", 1, "table_lookup", P.TEXT, "1,250", "g1-value_mismatch",
               q + "what is the Units total in the table 'Line Summary'?", "manufacturing", "light",
               ["table_lookup"], accepted=["1250"]),
        _probe("g2", 0, "bar_read_value", P.NUMBER, 420.0, "g2-label_geometry_mismatch-nolabels",
               q + "estimate the bar height of Line A in 'Output by Line'.", "manufacturing", "dark",
               ["bar_height_estimation"], tolerance_abs=25.0, tolerance_rel=0.05),
        _probe("g2", 1, "bar_argmax", P.CHOICE, "Line B", "g2-label_geometry_mismatch-nolabels",
               q + "which line has the tallest bar in 'Output by Line'?", "manufacturing", "dark",
               ["comparison"], options=OPTS_LINES, accepted=["Line B (middle)"]),
        _probe("g3", 0, "status_count", P.COUNT, 2, "g3-blank_panel",
               q + "how many red lights are in 'Machine Status'?", "retail", "contrast",
               ["status_colour_reading", "counting"]),
        _probe("g4", 0, "status_colour_of", P.CHOICE, "amber", "g4-status_threshold_mismatch",
               q + "what colour is the light of Press 1?", "logistics", "warm",
               ["status_colour_reading"], options=["green", "amber", "red"]),
        _probe("g5", 0, "bar_compare", P.BOOL, True, "g5-legend_swap",
               q + "is Line A taller than Line C?", "retail", "light", ["comparison"]),
    ]
    return tasks


def _vd(ft: FaultType) -> str:
    return {"value_mismatch": "text", "blank_panel": "mixed"}.get(ft.value, "visual")


# --------------------------------------------------------------------------- #
# Render meta (text layer) fixtures
# --------------------------------------------------------------------------- #
def _t(text, role, bbox, wid: Optional[str] = None) -> TextItem:
    return TextItem(text=text, widget_id=wid, role=role, bbox=bbox)


def make_meta(spec_id: str, *, table_total: str = "1,250", blank_bar: bool = False,
              labels: bool = True) -> RenderMeta:
    """A 5-panel dashboard text layer. Bar value labels sit at data-dependent heights and line-end
    labels are vertically reversed w.r.t. series order, so naive position sorting would leak."""
    texts = [
        _t("Plant Operations Overview", "header", (20, 10, 500, 40)),
        _t("Week 12", "header", (20, 45, 120, 65)),
        # KPI
        _t("Units Produced Today", "title", (30, 110, 300, 130), "kpi1"),
        _t("1,250", "kpi_value", (60, 160, 200, 220), "kpi1"),
        _t("units today", "kpi_caption", (60, 230, 200, 250), "kpi1"),
        # bar chart
        _t("Output by Line", "title", (430, 110, 700, 130), "bar1"),
    ]
    widgets = [
        WidgetBox(widget_id="kpi1", bbox=(20, 100, 400, 300)),
        WidgetBox(widget_id="bar1", bbox=(420, 100, 1000, 500)),
        WidgetBox(widget_id="line1", bbox=(1020, 100, 1580, 500)),
        WidgetBox(widget_id="tbl1", bbox=(20, 520, 700, 900)),
        WidgetBox(widget_id="st1", bbox=(720, 520, 1580, 900)),
    ]
    bars, line_points = [], []
    if not blank_bar:
        xs = [(480, 560), (640, 720), (800, 880)]
        heights = [420.0, 480.0, 300.0]  # data-dependent label y: bar B tallest -> highest label
        for i, (cat, (x0, x1), h) in enumerate(zip(OPTS_LINES, xs, heights)):
            top = 450 - h * 0.6
            bars.append(BarBox(widget_id="bar1", index=i, category=cat, bbox=(x0, top, x1, 450),
                               drawn_value=h, color_rgb=(10, 20, 30)))
            texts.append(_t(cat, "tick", (x0, 460, x1, 476), "bar1"))
            if labels:
                texts.append(_t(f"{int(h):,}", "bar_label", (x0 + 10, top - 20, x1 - 10, top - 4), "bar1"))
        for j, v in enumerate(["0", "250", "500"]):
            texts.append(_t(v, "tick", (445, 440 - j * 120, 470, 456 - j * 120), "bar1"))
        texts.append(_t("Units", "axis_title", (425, 300, 440, 330), "bar1"))
        texts.append(_t("Total: 1,250 units", "annotation", (700, 110, 990, 130), "bar1"))
    # line chart
    texts += [
        _t("Defect Trend", "title", (1030, 110, 1300, 130), "line1"),
        _t("North", "legend", (1060, 150, 1120, 166), "line1"),
        _t("South", "legend", (1140, 150, 1200, 166), "line1"),
        _t("South", "end_label", (1500, 200, 1570, 216), "line1"),  # higher on the page ...
        _t("North", "end_label", (1500, 300, 1570, 316), "line1"),  # ... than North
    ]
    for i, v in enumerate([1.0, 2.0, 3.0]):
        line_points.append(LinePointMeta(widget_id="line1", series="North", index=i, xy=(1100 + i * 100, 300),
                                         drawn_value=v, color_rgb=(1, 2, 3)))
    for i, v in enumerate([2.0, 3.0, 4.0]):
        line_points.append(LinePointMeta(widget_id="line1", series="South", index=i, xy=(1100 + i * 100, 200),
                                         drawn_value=v, color_rgb=(4, 5, 6)))
    for j, v in enumerate(["Mon", "Tue", "Wed", "Thu"]):
        texts.append(_t(v, "tick", (1100 + j * 100, 470, 1140 + j * 100, 486), "line1"))
    # table
    texts += [
        _t("Line Summary", "title", (30, 530, 300, 550), "tbl1"),
        _t("Units", "table_header", (200, 570, 260, 586), "tbl1"),
        _t("Defects", "table_header", (320, 570, 400, 586), "tbl1"),
    ]
    rows = [("Line A", "420", "12"), ("Line B", "480", "9"), ("Line C", "350", "20"),
            ("Total", table_total, "41")]
    for r, (lab, a, b) in enumerate(rows):
        y = 600 + r * 40
        texts += [_t(lab, "table_row_label", (40, y, 120, y + 16), "tbl1"),
                  _t(a, "table_cell", (200, y, 260, y + 16), "tbl1"),
                  _t(b, "table_cell", (320, y, 380, y + 16), "tbl1")]
    # status
    texts += [
        _t("Machine Status", "title", (730, 530, 1000, 550), "st1"),
        _t("Press 1", "status_name", (780, 600, 860, 616), "st1"),
        _t("4.1%", "status_value", (900, 600, 960, 616), "st1"),
        _t("Press 2", "status_name", (780, 660, 860, 676), "st1"),
        _t("1.2%", "status_value", (900, 660, 960, 676), "st1"),
        _t("green OK < 3% | amber WARN 3-5% | red ALERT > 5%", "rule", (730, 840, 1400, 860), "st1"),
    ]
    return RenderMeta(
        spec_id=spec_id, spec_pixel_hash="0" * 64, image_sha256="0" * 64, width=1600, height=1000,
        texts=texts, widgets=widgets, bars=bars, line_points=line_points,
        axes=[AxisCalibration(widget_id="bar1", px_at_min=450, px_at_max=100, v_min=0, v_max=500)],
    )


def meta_for(spec_id: str) -> RenderMeta:
    return make_meta(
        spec_id,
        table_total="1,350" if spec_id.startswith("g1-value_mismatch") else "1,250",
        blank_bar=spec_id.startswith("g3-blank_panel"),
        labels="nolabels" not in spec_id,
    )


# --------------------------------------------------------------------------- #
# On-disk dataset + blind pack
# --------------------------------------------------------------------------- #
def write_dataset(root: Path) -> Path:
    """Write tasks.jsonl, render_meta/, images/ under ``root`` and a blind pack in ``root/blind``."""
    root = Path(root)
    tasks = fixture_tasks()
    write_jsonl(root / "tasks.jsonl", tasks)
    for i, spec_id in enumerate(dict.fromkeys(t.spec_id for t in tasks)):
        dump_json(root / "render_meta" / f"{spec_id}.json", meta_for(spec_id))
        (root / "images").mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (32, 20), (10 + i * 7 % 200, 40, 90)).save(root / "images" / f"{spec_id}.png")
    write_blind_pack(root, root / "blind")
    return root


def write_blind_pack(dataset_dir: Path, blind_dir: Path) -> Path:
    from dashguard.io import read_jsonl

    tasks = list(read_jsonl(dataset_dir / "tasks.jsonl", Task))
    write_jsonl(blind_dir / "questions.jsonl", [to_blind_item(t) for t in tasks])
    (blind_dir / "images").mkdir(parents=True, exist_ok=True)
    for t in tasks:
        shutil.copy(dataset_dir / t.image_path, blind_dir / t.image_path)
    return blind_dir


def response(task_id: str, raw: str, *, provider="prov", model="m1", condition="image",
             is_mock=False, error=None) -> ModelResponse:
    return ModelResponse(task_id=task_id, provider=provider, model_id=model, condition=condition,
                         is_mock=is_mock, raw_text=raw, error=error)


def task_by_id() -> dict[str, Task]:
    return {t.task_id: t for t in fixture_tasks()}
