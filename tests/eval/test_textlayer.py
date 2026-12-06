from __future__ import annotations

import json
import re

import pytest

from dashguard.eval.runner import export_text_layer_pack, load_text_layer_pack, run_eval
from dashguard.eval.textlayer import STRUCTURAL_WORDS, TextLayerItem, build_text_layer
from dashguard.io import read_jsonl
from dashguard.models import BlindItem, FaultType, RenderMeta, Task

from .fixtures import fixture_tasks, meta_for, write_dataset


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    return write_dataset(tmp_path_factory.mktemp("ds"))


@pytest.fixture(scope="module")
def pack(dataset, tmp_path_factory):
    return export_text_layer_pack(dataset, tmp_path_factory.mktemp("tl"))


def words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def test_pack_has_one_blind_item_per_task_with_only_the_text_layer_added(dataset, pack):
    tasks = list(read_jsonl(dataset / "tasks.jsonl", Task))
    lines = [json.loads(l) for l in (pack / "questions.jsonl").read_text().splitlines() if l.strip()]
    assert [r["task_id"] for r in lines] == [t.task_id for t in tasks]
    assert set(lines[0]) == set(BlindItem.model_fields) | {"text_layer"}
    assert all(r["image"] == "" for r in lines)  # no images in a text-only pack
    items = list(read_jsonl(pack / "questions.jsonl", TextLayerItem))
    assert [i.question for i in items] == [t.question for t in tasks]
    assert [i.options for i in items] == [t.answer.options for t in tasks]
    assert not (pack / "images").exists()


def test_text_layer_contains_no_hidden_information(dataset, pack):
    tasks = {t.task_id: t for t in read_jsonl(dataset / "tasks.jsonl", Task)}
    forbidden = [f.value for f in FaultType if f is not FaultType.NONE] + [
        "FAULT-DETAIL-XYZ", "w-hidden-id", "kpi1", "bar1", "line1", "tbl1", "st1", "drawn", "true_state",
        "color", "colour", "rgb", "bbox", "magnitude", "clean_twin", "restyled", "variant", "spec"]
    for item in read_jsonl(pack / "questions.jsonl", TextLayerItem):
        low = item.text_layer.lower()
        for bad in forbidden:
            assert bad.lower() not in low, (item.task_id, bad)
        assert item.task_id not in item.text_layer
        t = tasks[item.task_id]
        if t.family == "probe":  # the reference answer is not in the layer unless it is printed anyway
            assert "answer" not in low


def test_every_word_of_the_text_layer_is_printed_text_or_fixed_structure():
    for spec_id in ("g1-value_mismatch", "g3-blank_panel", "g5-legend_swap", "g2-label_geometry_mismatch-nolabels"):
        meta = meta_for(spec_id)
        printed = set().union(*(words(t.text) for t in meta.texts))
        extra = words(build_text_layer(meta)) - printed - STRUCTURAL_WORDS
        assert extra == set(), (spec_id, extra)


def test_no_coordinates_or_colour_values_in_the_text_layer():
    text = build_text_layer(meta_for("g2-label_geometry_mismatch"))
    printed_numbers = set().union(*(set(re.findall(r"\d[\d,.]*", t.text)) for t in meta_for("g2").texts))
    layer_numbers = set(re.findall(r"\d[\d,.]*", text))
    assert layer_numbers <= printed_numbers  # every number in the layer is a printed one (no pixels)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", text)


def test_visual_only_fault_is_invisible_in_the_text_layer():
    # legend_swap lives purely in swatch colours: the faulty text layer equals the clean twin's
    assert build_text_layer(meta_for("g5-legend_swap")) == build_text_layer(meta_for("g5"))


def test_text_fault_is_visible_and_blank_panel_is_empty_marker():
    vm, clean = build_text_layer(meta_for("g1-value_mismatch")), build_text_layer(meta_for("g1"))
    assert vm != clean and "1,350" in vm and "1,350" not in clean
    assert vm.count("1,250") == clean.count("1,250") - 1  # KPI + annotation still show 1,250
    blank = build_text_layer(meta_for("g3-blank_panel"))
    assert "PANEL: Output by Line\n  (no other text printed in this panel)" in blank
    assert "Total: 1,250 units" not in blank


def test_reading_order_panels_header_first_then_grid_order():
    layer = build_text_layer(meta_for("g1"))
    order = [layer.index(s) for s in ("HEADER:", "Plant Operations Overview", "PANEL: Units Produced Today",
                                       "PANEL: Output by Line", "PANEL: Defect Trend",
                                       "PANEL: Line Summary", "PANEL: Machine Status")]
    assert order == sorted(order)


def test_bar_labels_are_paired_by_category_not_ordered_by_pixel_height():
    layer = build_text_layer(meta_for("g1"))
    assert "    Line A: 420\n    Line B: 480\n    Line C: 300" in layer
    # labels hidden -> only categories are listed
    nolabels = build_text_layer(meta_for("g2-probe-nolabels"))
    bar_panel = nolabels.split("PANEL: Output by Line")[1].split("PANEL: Defect Trend")[0]
    assert "bar categories: Line A | Line B | Line C" in bar_panel and "420" not in bar_panel


def test_ordering_does_not_depend_on_data_dependent_geometry():
    base = meta_for("g1")
    moved = RenderMeta.model_validate(base.model_dump())
    for t in moved.texts:  # move value labels and line-end labels vertically (different data)
        if t.role == "bar_label":
            x0, y0, x1, y1 = t.bbox
            t.bbox = (x0, y0 + (x0 % 50) * 3, x1, y1 + (x0 % 50) * 3)
        if t.role == "end_label":
            x0, y0, x1, y1 = t.bbox
            t.bbox = (x0, 700 - y0, x1, 716 - y0)
    for b in moved.bars:
        x0, y0, x1, y1 = b.bbox
        b.bbox = (x0, y1 - 50 - 100 * b.index, x1, y1)
    assert build_text_layer(moved) == build_text_layer(base)
    assert "series names printed at line ends: North | South" in build_text_layer(base)  # series order


def test_export_is_deterministic_and_loader_roundtrips(dataset, pack, tmp_path):
    again = export_text_layer_pack(dataset, tmp_path / "again")
    assert (again / "questions.jsonl").read_bytes() == (pack / "questions.jsonl").read_bytes()
    layers = load_text_layer_pack(pack)
    assert set(layers) == {t.task_id for t in fixture_tasks()}
    assert layers["g1-base-audit"] == build_text_layer(meta_for("g1-value_mismatch"))
    assert layers["g1-probe0-read_kpi"] == layers["g1-base-audit"]  # same spec, same layer


def test_missing_render_meta_is_a_hard_error(dataset, tmp_path):
    import shutil

    broken = tmp_path / "broken"
    shutil.copytree(dataset, broken)
    (broken / "render_meta" / "g1.json").unlink()
    with pytest.raises(FileNotFoundError, match="g1"):
        export_text_layer_pack(broken, tmp_path / "out")


def test_run_eval_text_layer_condition_uses_the_pack(pack, dataset, tmp_path):
    out = run_eval(pack, "mock", "mock-text", tmp_path / "r", condition="text_layer", concurrency=1,
                   show_progress=False, provider_kwargs={"truth": dataset / "tasks.jsonl", "seed": 1})
    rows = [json.loads(l) for l in out.read_text().splitlines()]
    assert len(rows) == len(fixture_tasks())
    assert all(r["condition"] == "text_layer" and r["image_sha256"] == "" and r["is_mock"] for r in rows)
    assert all(len(r["prompt_sha256"]) == 64 for r in rows)


def test_text_layer_condition_with_plain_blind_pack_needs_a_pack(dataset, pack, tmp_path):
    with pytest.raises(ValueError, match="export_text_layer_pack"):
        run_eval(dataset / "blind", "baseline:always_consistent", "b", tmp_path / "r1", condition="text_layer",
                 show_progress=False)
    # ... or the layers can be joined from a pack by task id
    out = run_eval(dataset / "blind", "baseline:always_consistent", "b", tmp_path / "r2", condition="text_layer",
                   text_layer_pack=pack, concurrency=1, show_progress=False)
    assert len(out.read_text().splitlines()) == len(fixture_tasks())
