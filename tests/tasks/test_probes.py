"""Probe templates: hand-computed answers, ambiguity rejection, exclusion of affected widgets, leaks."""
from __future__ import annotations

import numpy as np
import pytest

from dashguard.models import CAPABILITIES, AnswerKind, TaskDraft, to_blind_item
from dashguard.tasks import _palette, builder, truth
from dashguard.tasks.probes import TEMPLATES, VISUAL_DEPENDENCE, leaks_via_text

from .fixtures import (
    make_bar, make_kpi, make_line, make_spec, make_spec_of, make_status, make_table, rederive,
)

COLORS = {t: {"s1": "crimson", "s2": "teal", "s3": "gold", "s4": "lime"} for t in ("light", "dark", "contrast", "warm")}
STATUS = {"ok": "green", "warn": "amber", "alert": "red"}


@pytest.fixture(autouse=True)
def fixed_palette(monkeypatch):
    monkeypatch.setattr(_palette, "_tables", lambda: (COLORS, STATUS))


def tpl(name):
    return next(t for t in TEMPLATES if t.name == name)


def run(name, spec, seed=0, excluded=(), complexity=2):
    return tpl(name).fn(spec, np.random.default_rng(seed), set(excluded), complexity)


def nolabels(*bars_kw):
    return builder.nolabels_variant(make_spec_of([make_bar(**kw) for kw in bars_kw]))


# --------------------------------------------------------------------------- #
# text templates
# --------------------------------------------------------------------------- #
def test_read_kpi():
    spec = make_spec_of([make_kpi("k1", "Units Produced", 1250, "1,250", "units")])
    d = run("read_kpi", spec)
    assert d.answer.kind is AnswerKind.NUMBER and d.answer.value == 1250.0
    assert d.answer.tolerance_abs == pytest.approx(0.1) and d.answer.unit_hint == "units"
    assert '"Units Produced"' in d.question and d.capabilities == ["text_reading"]
    assert d.visual_dependence == "text" and d.widget_id == "k1"
    # decimals: tolerance is a tenth of the last printed digit; value is the printed text, not .value
    spec = make_spec_of([make_kpi("k1", "Defect Rate", 3.2, "3.2%", "%")])
    d = run("read_kpi", spec)
    assert d.answer.value == 3.2 and d.answer.tolerance_abs == pytest.approx(0.01)


def test_read_kpi_follows_printed_text_and_skips_ambiguous():
    assert run("read_kpi", make_spec_of([make_kpi("k1", "A", 1250, "1,310")])).answer.value == 1310.0
    assert run("read_kpi", make_spec_of([make_kpi("k1", "A", 1.2, "1.2M")])) is None
    assert run("read_kpi", make_spec_of([make_kpi("k1", "A", 5, "5")]), excluded={"k1"}) is None
    k = make_kpi("k1", "A", 5, "5")
    k.blank = True
    assert run("read_kpi", make_spec_of([k])) is None


def test_duplicate_titles_are_skipped():
    spec = make_spec_of([make_kpi("k1", "Same", 5, "5"), make_kpi("k2", "Same", 6, "6", row=0, col=1)])
    assert run("read_kpi", spec) is None


def test_table_lookup_single_cell():
    t = make_table(columns=("Units",), rows=("Line A",), cells=[["1,077"]])
    d = run("table_lookup", make_spec_of([t]))
    assert d.answer.value == 1077.0 and d.answer.tolerance_abs == pytest.approx(0.1)
    assert '"Line A"' in d.question and '"Units"' in d.question and '"Output by Line"' in d.question
    assert d.capabilities == ["table_lookup", "text_reading"] and d.visual_dependence == "text"


def test_table_lookup_matches_named_cell_and_skips_duplicate_labels():
    t = make_table(columns=("U", "D"), rows=("a", "b", "c"), cells=[["10", "1.5"], ["20", "2.5"], ["30", "3.5"]])
    for seed in range(10):
        d = run("table_lookup", make_spec_of([t]), seed)
        r, c = t.row_labels.index(d.meta["row"]), t.columns.index(d.meta["column"])
        assert d.answer.value == float(t.cells[r][c])
    dup = make_table(rows=("a", "a", "c"))
    assert run("table_lookup", make_spec_of([dup])) is None


def test_table_argmax_excludes_total_row_and_rejects_ties():
    t = make_table(columns=("Units",), rows=("A", "B", "C", "D", "E", "Total"),
                   cells=[["30"], ["90"], ["10"], ["60"], ["40"], ["230"]], total_row=True)
    kinds = set()
    for seed in range(20):
        d = run("table_argmax", make_spec_of([t]), seed)
        assert d.answer.kind is AnswerKind.CHOICE and d.answer.options == ["A", "B", "C", "D", "E"]  # no "Total"
        assert "total row" in d.question
        word = "highest" if "highest" in d.question else "lowest"
        assert d.answer.value == {"highest": "B", "lowest": "C"}[word]  # Total (230) never wins
        kinds.add(word)
    assert kinds == {"highest", "lowest"}
    # tied maximum: only the (unique) minimum may be asked
    tie = make_table(columns=("Units",), rows=("A", "B", "C"), cells=[["40"], ["40"], ["25"]])
    for seed in range(10):
        d = run("table_argmax", make_spec_of([tie]), seed)
        assert "lowest" in d.question and d.answer.value == "C"
    both = make_table(columns=("Units",), rows=("A", "B", "C", "D"), cells=[["40"], ["40"], ["25"], ["25"]])
    assert run("table_argmax", make_spec_of([both])) is None  # both extremes tied
    small = make_table(columns=("Units",), rows=("A", "B"), cells=[["40"], ["25"]])
    assert run("table_argmax", make_spec_of([small])) is None  # fewer than 3 rows


def test_table_argmax_picks_only_unambiguous_column():
    t = make_table(columns=("Tied", "Clear"), rows=("A", "B", "C"), cells=[["5", "1"], ["5", "9"], ["5", "4"]])
    for seed in range(8):
        d = run("table_argmax", make_spec_of([t]), seed)
        assert d.meta["column"] == "Clear"
        assert d.answer.value == ("B" if "highest" in d.question else "A")


def test_table_count_above_hand_computed():
    t = make_table(columns=("Units",), rows=tuple("ABCDE"), cells=[["10"], ["20"], ["30"], ["40"], ["50"]])
    seen = set()
    for seed in range(30):
        d = run("table_count_above", make_spec_of([t]), seed)
        thr = d.meta["threshold"]
        assert thr not in (10, 20, 30, 40, 50)
        expected = sum(v > thr for v in (10, 20, 30, 40, 50))
        assert d.answer.kind is AnswerKind.COUNT and d.answer.value == expected and d.answer.tolerance_abs == 0
        assert f"greater than {thr:g}" in d.question.replace(",", "")
        seen.add(expected)
    assert seen == {1, 2, 3, 4}


def test_table_count_above_rejects_degenerate_columns():
    flat = make_table(columns=("U",), rows=tuple("ABCD"), cells=[["10"]] * 4)
    assert run("table_count_above", make_spec_of([flat])) is None
    short = make_table(columns=("U",), rows=tuple("ABC"), cells=[["1"], ["50"], ["99"]])
    assert run("table_count_above", make_spec_of([short])) is None
    tight = make_table(columns=("U",), rows=tuple("ABCD"), cells=[["100"], ["101"], ["102"], ["103"]][:3] + [["200"]])
    d = run("table_count_above", make_spec_of([tight]))
    assert d is not None and d.meta["threshold"] > 103  # only the 103/200 gap is wide enough


# --------------------------------------------------------------------------- #
# bar templates
# --------------------------------------------------------------------------- #
def test_bar_templates_require_hidden_labels():
    shown = make_spec_of([make_bar(labels=True)])
    for n in ("bar_read_value", "bar_argmax", "bar_compare"):
        assert run(n, shown) is None
        assert tpl(n).needs_nolabels


def test_bar_read_value_hand_computed():
    spec = nolabels(dict(categories=("A", "B", "C", "D"), values=(100, 200, 300, 250), y_max=400))
    for seed in range(8):
        d = run("bar_read_value", spec, seed)
        v = {"A": 100, "B": 200, "C": 300, "D": 250}[d.meta["category"]]
        assert d.answer.kind is AnswerKind.NUMBER and d.answer.value == v
        assert d.answer.tolerance_abs == pytest.approx(0.06 * 400)
        assert f'"{d.meta["category"]}"' in d.question and "no value labels" in d.question
        assert d.capabilities == ["bar_height_estimation"] and d.visual_dependence == "visual"


def test_bar_read_value_skips_tiny_bars():
    spec = nolabels(dict(categories=("A", "B"), values=(10, 300), y_max=400))  # A is 2.5% of the axis
    for seed in range(10):
        assert run("bar_read_value", spec, seed).meta["category"] == "B"


def test_bar_argmax_and_ambiguity():
    spec = nolabels(dict(categories=("A", "B", "C", "D", "E"), values=(200, 380, 120, 40, 300), y_max=400))
    kinds = set()
    for seed in range(20):
        d = run("bar_argmax", spec, seed)
        assert d.answer.options == ["A", "B", "C", "D", "E"]
        word = "shortest" if "shortest" in d.question else "tallest"
        assert d.answer.value == {"tallest": "B", "shortest": "D"}[word] and d.meta["extreme"] in ("max", "min")
        kinds.add(word)
    assert kinds == {"tallest", "shortest"}
    # tied tallest bars: only the unique shortest may be asked
    tie = nolabels(dict(categories=("A", "B", "C"), values=(300, 300, 100)))
    for seed in range(10):
        d = run("bar_argmax", tie, seed)
        assert "shortest" in d.question and d.answer.value == "C"
    assert run("bar_argmax", nolabels(dict(categories=("A", "B", "C", "D"), values=(300, 300, 100, 100)))) is None
    assert run("bar_argmax", nolabels(dict(categories=("A", "B", "C", "D"), values=(300, 290, 100, 95)))) is None
    assert run("bar_argmax", nolabels(dict(categories=("A", "B"), values=(300, 100)))) is None  # < 3 bars
    h = nolabels(dict(categories=("A", "B", "C", "D", "E"), values=(200, 380, 120, 40, 300), horizontal=True))
    words = {("longest" if "longest" in run("bar_argmax", h, s).question else "shortest") for s in range(20)}
    assert words == {"longest", "shortest"}


def test_argmax_prefers_interior_answers():
    # chart 1 is sorted (max first, min last); chart 2 has interior extremes: only chart 2 is used
    sorted_bar = make_bar("b1", "Sorted", categories=("A", "B", "C", "D"), values=(300, 200, 100, 50), labels=False)
    interior = make_bar("b2", "Interior", categories=("W", "X", "Y", "Z", "V"), values=(150, 380, 120, 40, 200),
                        labels=False, row=3)
    spec = make_spec_of([sorted_bar, interior])
    for seed in range(15):
        d = run("bar_argmax", spec, seed)
        assert d.widget_id == "b2" and d.answer.value in ("X", "Z")  # X tallest, Z shortest: both interior


def test_bar_compare_hand_computed_and_guard():
    spec = nolabels(dict(categories=("A", "B"), values=(100, 300), y_max=400))
    answers = set()
    for seed in range(20):
        d = run("bar_compare", spec, seed)
        a, b = d.meta["a"], d.meta["b"]
        vals = {"A": 100, "B": 300}
        assert d.answer.kind is AnswerKind.BOOL and d.answer.value is (vals[a] > vals[b])
        assert d.meta["gap_frac"] == pytest.approx(0.5)
        answers.add(d.answer.value)
    assert answers == {True, False}  # question order is randomised
    close = nolabels(dict(categories=("A", "B", "C"), values=(100, 110, 105), y_max=400))
    assert run("bar_compare", close) is None


def test_bar_compare_gap_is_controlled():
    spec = nolabels(dict(categories=tuple("ABCDEF"), values=(40, 90, 170, 215, 290, 350), y_max=400))
    gaps = [run("bar_compare", spec, s).meta["gap_frac"] for s in range(40)]
    assert min(gaps) >= 0.08 * 1.05 - 1e-9 and max(gaps) <= 0.4 and len({round(g, 3) for g in gaps}) >= 3


# --------------------------------------------------------------------------- #
# line templates
# --------------------------------------------------------------------------- #
def test_line_peak_hand_computed_and_ties():
    ln = make_line(x=("W1", "W2", "W3", "W4", "W5"),
                   series={"S": [30, 90, 50, 10, 60], "T": [50, 50, 50, 50, 50]})
    seen = set()
    for seed in range(20):
        d = run("line_peak", make_spec_of([ln]), seed)
        assert d.meta["series"] == "S"  # T is flat: highest and lowest are ties, so T is ineligible
        word = "lowest" if "lowest" in d.question else "highest"
        assert d.answer.value == {"highest": "W2", "lowest": "W4"}[word]
        assert d.answer.options == ["W1", "W2", "W3", "W4", "W5"] and '"S"' in d.question
        seen.add(word)
    assert seen == {"highest", "lowest"}
    assert d.capabilities == ["line_trend_reading"] and d.visual_dependence == "visual"
    flat = make_line(series={"S": [50, 50, 50, 50], "T": [20, 20, 70, 70]})
    assert run("line_peak", make_spec_of([flat])) is None  # S flat; T tied at both extremes
    near = make_line(x=("W1", "W2", "W3", "W4"), series={"S": [10, 70, 66, 40], "T": [20, 20, 20, 20]})
    for seed in range(10):  # highest is a near tie (4 < 8); lowest (W1, 10 vs 40) is fine
        d = run("line_peak", make_spec_of([near]), seed)
        assert "lowest" in d.question and d.answer.value == "W1"


def test_line_value_at_and_crossing_guard():
    ln = make_line(x=("W1", "W2"), series={"S": [10, 90], "T": [60, 20]}, y_max=100)
    for seed in range(10):
        d = run("line_value_at", make_spec_of([ln]), seed)
        s = {"S": [10, 90], "T": [60, 20]}[d.meta["series"]]
        assert d.answer.value == s[["W1", "W2"].index(d.meta["x_label"])]
        assert d.answer.tolerance_abs == pytest.approx(6.0)
    crossing = make_line(x=("W1", "W2"), series={"S": [50, 90], "T": [52, 20]})
    for seed in range(10):
        d = run("line_value_at", make_spec_of([crossing]), seed)
        assert d.meta["x_label"] == "W2"  # W1: the two lines are 2 points apart, ambiguous


def test_line_series_colour_uses_series_colour_not_legend():
    ln = make_line(series={"Alpha": [1, 2, 3, 4], "Beta": [4, 3, 2, 1]})  # Alpha s1, Beta s2
    ln.legend[0].color_key, ln.legend[1].color_key = "s2", "s1"  # a swapped legend must not matter
    spec = make_spec_of([ln])
    for seed in range(10):
        d = run("line_series_colour", spec, seed)
        assert d.answer.value == {"Alpha": "crimson", "Beta": "teal"}[d.meta["series"]]
        assert d.answer.options == ["crimson", "teal", "gold", "lime"]
        assert "legend" not in d.question.lower() and "right end" in d.question
        assert d.capabilities == ["legend_colour_mapping"]


def test_line_series_colour_skips_without_end_labels_or_duplicate_colours():
    ln = make_line()
    ln.end_labels = False
    assert run("line_series_colour", make_spec_of([ln])) is None
    ln = make_line()
    ln.series[1].color_key = ln.series[0].color_key
    assert run("line_series_colour", make_spec_of([ln])) is None


# --------------------------------------------------------------------------- #
# status templates
# --------------------------------------------------------------------------- #
def test_status_count_uses_drawn_state():
    p = make_status(states=("ok", "warn", "alert", "alert", "ok"))
    p.items[0].drawn_state = "alert"
    spec = make_spec_of([p])
    seen = {}
    for seed in range(40):
        d = run("status_count", spec, seed)
        seen[d.meta["colour"]] = d.answer.value
        assert d.answer.kind is AnswerKind.COUNT and d.answer.tolerance_abs == 0
    assert seen == {"red": 3, "green": 1, "amber": 1}  # drawn: alert x3, ok x1, warn x1
    assert d.capabilities == ["status_colour_reading", "counting"]


def test_status_colour_of_balanced_and_correct():
    p = make_status(states=("ok", "warn", "alert", "alert", "ok"))
    p.items[1].drawn_state = "ok"
    spec = make_spec_of([p])
    answers = []
    for seed in range(60):
        d = run("status_colour_of", spec, seed)
        item = next(i for i in p.items if i.name == d.meta["item"])
        assert d.answer.value == STATUS[item.drawn_state]
        assert d.answer.options == ["green", "amber", "red"] and f'"{item.name}"' in d.question
        answers.append(d.answer.value)
    assert set(answers) == {"green", "red"}  # warn is not drawn anywhere any more


def test_status_probes_are_marked_mixed_and_text_derivable():
    d = run("status_count", make_spec_of([make_status()]))
    assert d.visual_dependence == "mixed" and d.meta["text_derivable"] is True
    assert VISUAL_DEPENDENCE["status_colour_of"] == "mixed"


def test_status_duplicate_names_skipped():
    p = make_status(states=("ok", "warn", "alert"), names=["X", "X", "Y"])
    assert run("status_colour_of", make_spec_of([p])) is None and run("status_count", make_spec_of([p])) is None


# --------------------------------------------------------------------------- #
# exclusion of affected widgets, text leaks
# --------------------------------------------------------------------------- #
def test_excluded_widgets_are_never_probed():
    spec = make_spec(3, 3)
    wb = builder.nolabels_variant(spec)
    for t in TEMPLATES:
        view = wb if t.needs_nolabels else spec
        base = tpl(t.name).fn(view, np.random.default_rng(0), set(), 3)
        if base is None:
            continue
        again = tpl(t.name).fn(view, np.random.default_rng(0), {base.widget_id}, 3)
        assert again is None or again.widget_id != base.widget_id
        for s in range(10):
            d = tpl(t.name).fn(view, np.random.default_rng(s), {base.widget_id}, 3)
            assert d is None or d.widget_id != base.widget_id


def test_leak_detection():
    table = make_table(columns=("Units",), rows=("A", "B", "C", "D"), cells=[["100"], ["200"], ["300"], ["250"]])
    leaky = make_bar("b1", categories=("A", "B", "C", "D"), values=(100, 200, 300, 250))
    free = make_bar("b2", "Other", categories=("W", "X", "Y", "Z"), values=(7, 61, 33, 95), row=3)
    spec = make_spec_of([table, leaky, free])
    assert leaks_via_text(spec, "b1", [100, 200, 300, 250])
    assert not leaks_via_text(spec, "b2", [7, 61, 33, 95])
    assert leaks_via_text(spec, "b1", [100.4, 199.6, 300.2, 249.9])  # drawn values match rounded print


def test_leaky_bar_is_avoided_when_a_clean_one_exists_and_flagged_otherwise():
    table = make_table(columns=("Units",), rows=("A", "B", "C", "D"), cells=[["100"], ["200"], ["300"], ["250"]])
    leaky = make_bar("b1", "Leaky", categories=("A", "B", "C", "D"), values=(100, 200, 300, 250), labels=False)
    free = make_bar("b2", "Free", categories=("W", "X", "Y", "Z"), values=(70, 160, 330, 95), row=3, labels=False)
    both = make_spec_of([table, leaky, free])
    for seed in range(15):
        d = run("bar_argmax", both, seed)
        assert d.widget_id == "b2" and d.visual_dependence == "visual" and d.meta["leak"] is False
    only_leaky = make_spec_of([table, leaky])
    d = run("bar_argmax", only_leaky)
    assert d.widget_id == "b1" and d.meta["leak"] is True and d.visual_dependence == "mixed"


# --------------------------------------------------------------------------- #
# generic checks over fixture dashboards with an independent re-derivation of every answer
# --------------------------------------------------------------------------- #
def test_every_template_on_fixtures_is_self_consistent():
    seen = set()
    for seed in range(25):
        for cx in (1, 2, 3):
            spec = make_spec(seed, cx)
            nl = builder.nolabels_variant(spec)
            for t in TEMPLATES:
                view = nl if t.needs_nolabels else spec
                d = tpl(t.name).fn(view, np.random.default_rng(seed), set(), cx)
                if d is None:
                    continue
                seen.add(t.name)
                assert d.probe_type == t.name
                assert set(d.capabilities) <= set(CAPABILITIES) and d.capabilities
                assert 1 <= d.difficulty <= 5
                assert d.visual_dependence in ("text", "visual", "mixed")
                assert d.visual_dependence == VISUAL_DEPENDENCE[t.name] or d.visual_dependence == "mixed"
                assert view.widget(d.widget_id).title in d.question  # names the exact printed title
                exp = rederive(view, d.probe_type, d.widget_id, d.meta, COLORS, STATUS)
                if d.answer.kind in (AnswerKind.NUMBER,):
                    assert d.answer.value == pytest.approx(float(exp)) and d.answer.tolerance_abs > 0
                else:
                    assert d.answer.value == exp
                if d.answer.options is not None:
                    assert d.answer.value in d.answer.options and len(set(d.answer.options)) == len(d.answer.options)
                if d.answer.kind is AnswerKind.BOOL:
                    assert isinstance(d.answer.value, bool)
                for banned in ("fault", "mismatch", "inconsisten", "blank panel", "swap", "wrong"):
                    stripped = d.question.replace(view.widget(d.widget_id).title, "")
                    assert banned not in stripped.lower()
    assert seen == {t.name for t in TEMPLATES}, f"unreachable templates: {set(t.name for t in TEMPLATES) - seen}"


def test_at_least_ten_templates_with_all_required_names():
    names = {t.name for t in TEMPLATES}
    assert len(names) >= 10
    assert {"read_kpi", "table_lookup", "table_argmax", "bar_read_value", "bar_argmax", "bar_compare",
            "line_peak", "line_series_colour", "status_count", "status_colour_of"} <= names
    assert set(VISUAL_DEPENDENCE) == names


def test_blind_view_of_probe_has_no_truth_fields():
    spec = make_spec(1, 3)
    d = run("bar_argmax", builder.nolabels_variant(spec))
    from dashguard.models import Task
    task = Task(task_id="t", family="probe", probe_type=d.probe_type, question=d.question, answer=d.answer,
                spec_id=spec.spec_id, image_path="images/x.png", group_id="g")
    blind = to_blind_item(task).model_dump()
    assert set(blind) == {"task_id", "image", "question", "answer_kind", "options"}
