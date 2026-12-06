"""Hand-built fixture specs (no dependency on dashguard.scenario).

``make_spec`` follows the clean-spec invariants of docs/ARCHITECTURE.md and covers all widget kinds,
two redundancy groups (3 reps in 3 widgets each, incl. a table total cell and a chart annotation)
and ``content_also_in`` on the table and both bar charts. ``fake_generate_spec`` / ``fake_restyle``
stand in for the scenario module in build_group tests.
"""
from __future__ import annotations

import numpy as np

from dashguard.models import (
    BarChart,
    DashboardSpec,
    GridPos,
    KpiCard,
    LegendEntry,
    LineChart,
    LineSeries,
    Metric,
    Representation,
    RedundancyGroup,
    StatusItem,
    StatusPanel,
    TableWidget,
    Theme,
    derive_state,
    fmt_number,
    rep_text,
)


# --------------------------------------------------------------------------- #
# widget constructors with explicit values (used by hand-computed truth tests)
# --------------------------------------------------------------------------- #
def make_kpi(wid="k1", title="Units Produced", value=1250.0, text=None, unit="units", row=0, col=0) -> KpiCard:
    return KpiCard(id=wid, title=title, grid=GridPos(row=row, col=col), metric_id="m_" + wid, value=value,
                   unit=unit, printed_text=text if text is not None else fmt_number(value, 0))


def make_bar(wid="b1", title="Units by Line", categories=("A", "B", "C", "D"), values=(100, 200, 300, 250),
             y_max=400.0, labels=True, horizontal=False, unit="units", decimals=0, row=1, col=0,
             annotation=None, ext=None) -> BarChart:
    ticks = [round(y_max * k / 4, 6) for k in range(5)]
    return BarChart(id=wid, title=title, grid=GridPos(row=row, col=col, col_span=2), categories=list(categories),
                    drawn_values=[float(v) for v in values],
                    printed_labels=[fmt_number(v, decimals) for v in values], show_value_labels=labels,
                    label_decimals=decimals, y_label="", unit=unit, y_max=float(y_max), y_ticks=ticks,
                    horizontal=horizontal, annotation_text=annotation, ext=ext or {})


def make_line(wid="l1", title="Weekly Trend", x=("W1", "W2", "W3", "W4"), series=None, y_min=0.0, y_max=100.0,
              unit="units", row=1, col=2, ext=None) -> LineChart:
    series = series or {"Alpha": [10, 30, 50, 40], "Beta": [60, 55, 80, 70], "Gamma": [20, 25, 15, 35]}
    ss = [LineSeries(name=n, color_key=f"s{i + 1}", drawn_values=[float(v) for v in vs])
          for i, (n, vs) in enumerate(series.items())]
    ticks = [round(y_min + (y_max - y_min) * k / 4, 6) for k in range(5)]
    return LineChart(id=wid, title=title, grid=GridPos(row=row, col=col, col_span=2), x_labels=list(x),
                     series=ss, legend=[LegendEntry(name=s.name, color_key=s.color_key) for s in ss],
                     unit=unit, y_min=y_min, y_max=y_max, y_ticks=ticks, ext=ext or {})


def make_table(wid="t1", title="Output by Line", columns=("Units", "Defects"), rows=("A", "B", "C"),
               cells=None, total_row=False, row=2, col=0, ext=None) -> TableWidget:
    cells = cells if cells is not None else [["10", "1"], ["20", "2"], ["30", "3"]]
    def num(c: str):
        try:
            return float(c.replace(",", ""))
        except ValueError:
            return None

    vals = [[num(c) for c in r] for r in cells]
    return TableWidget(id=wid, title=title, grid=GridPos(row=row, col=col, col_span=2), columns=list(columns),
                       row_labels=list(rows), cells=[list(r) for r in cells], cell_values=vals,
                       total_row=total_row, ext=ext or {})


def make_status(wid="s1", title="Line Status", states=("ok", "warn", "alert", "ok", "warn"), names=None,
                row=0, col=3) -> StatusPanel:
    """Items whose values sit inside the band of the requested state (warn 3, alert 5, higher is worse)."""
    band = {"ok": 1.4, "warn": 3.9, "alert": 6.2}
    names = names or [f"Press {i + 1}" for i in range(len(states))]
    items = []
    for i, st in enumerate(states):
        it = StatusItem(name=names[i], value=round(band[st] + 0.1 * i, 2), unit="%", threshold_warn=3.0,
                        threshold_alert=5.0, true_state=st, drawn_state=st)
        assert derive_state(it) == st
        items.append(it)
    return StatusPanel(id=wid, title=title, grid=GridPos(row=row, col=col), items=items,
                       rule_text="green OK < 3% | amber WARN 3-5% | red ALERT > 5%")


def make_spec_of(widgets, groups=(), metrics=(), spec_id="fx", theme="light") -> DashboardSpec:
    return DashboardSpec(spec_id=spec_id, seed=0, domain="manufacturing", title="Test", theme=Theme(name=theme),
                         grid_rows=4, grid_cols=4, metrics=list(metrics), widgets=list(widgets),
                         redundancy_groups=list(groups))


# --------------------------------------------------------------------------- #
# a complete clean dashboard
# --------------------------------------------------------------------------- #
def _nice_max(v: float) -> float:
    step = 100.0 if v > 200 else 10.0
    return float(np.ceil(v * 1.1 / step) * step)


def make_spec(seed: int = 0, complexity: int = 3, domain: str = "manufacturing", theme: str = "light",
              spec_id: str | None = None) -> DashboardSpec:
    """complexity 1: kpi + table + bar (1 redundancy group); 2: + defect KPI, line, status; 3: + downtime
    KPI and a second (text-leak-free) bar chart with the second group."""
    rng = np.random.default_rng(seed)
    lines = ["Line A", "Line B", "Line C", "Line D"]
    units = [int(x) for x in rng.integers(220, 480, 4)]
    defects = [int(x) for x in rng.integers(5, 25, 4)]
    down = [int(x) for x in rng.integers(4, 21, 4)]
    tot_u, tot_d, tot_h = sum(units), sum(defects), sum(down)
    ids = {"kpi_u": "w_kpi_units", "kpi_d": "w_kpi_defect", "kpi_h": "w_kpi_down", "tab": "w_table",
           "bar_u": "w_bar_units", "bar_c": "w_bar_cause", "line": "w_line", "stat": "w_status"}

    rows = [[fmt_number(u), fmt_number(d), fmt_number(h)] for u, d, h in zip(units, defects, down)]
    rows.append([fmt_number(tot_u), fmt_number(tot_d), fmt_number(tot_h)])
    table = make_table(ids["tab"], "Output by Line", ["Units", "Defects", "Downtime h"], lines + ["Total"], rows,
                       total_row=True, row=2, col=0)
    bar_u = make_bar(ids["bar_u"], "Units by Line", lines, units, _nice_max(max(units)), row=1, col=0,
                     annotation=f"Total: {fmt_number(tot_u)} units")
    kpi_u = make_kpi(ids["kpi_u"], "Units Produced", float(tot_u), fmt_number(tot_u), "units", 0, 0)
    widgets = [kpi_u, table, bar_u]
    reps_u = [Representation(widget_id=kpi_u.id, slot="kpi.value", value=float(tot_u)),
              Representation(widget_id=table.id, slot="table.cell:4:0", value=float(tot_u)),
              Representation(widget_id=bar_u.id, slot="chart.annotation", value=float(tot_u),
                             text_template="Total: {v} units")]
    groups = [RedundancyGroup(metric_id="m_units", reps=reps_u)]
    metrics = [Metric(id="m_units", name="Units produced", unit="units", value=float(tot_u))]
    table.ext["content_also_in"] = [kpi_u.id, bar_u.id]
    bar_u.ext["content_also_in"] = [table.id, kpi_u.id]

    if complexity >= 2:
        rate = round(100.0 * tot_d / tot_u, 1)
        kpi_d = make_kpi(ids["kpi_d"], "Defect Rate", rate, f"{rate:.1f}%", "%", 0, 1)
        line = make_line(ids["line"], "Weekly Output Trend", [f"W{i}" for i in range(1, 9)],
                         {n: [float(v) for v in np.round(rng.uniform(30, 90, 8), 1)] for n in
                          ("Alpha", "Beta", "Gamma")}, 0.0, 100.0, row=1, col=2)
        line.ext["content_also_in"] = [kpi_u.id]
        states = [str(s) for s in rng.permutation(["ok", "warn", "alert", "ok", "warn"])]
        status = make_status(ids["stat"], "Line Status", states, row=0, col=3)
        widgets += [kpi_d, line, status]
    if complexity >= 3:
        kpi_h = make_kpi(ids["kpi_h"], "Downtime (h)", float(tot_h), fmt_number(tot_h), "h", 0, 2)
        cuts = np.sort(rng.choice(np.arange(1, tot_h), 4, replace=False))
        causes = [int(x) for x in np.diff(np.concatenate([[0], cuts, [tot_h]]))]
        bar_c = make_bar(ids["bar_c"], "Downtime by Cause", ["Setup", "Jam", "Repair", "Wait", "Other"], causes,
                         _nice_max(max(causes)), horizontal=True, unit="h", row=2, col=2,
                         annotation=f"Total: {fmt_number(tot_h)} h")
        bar_c.ext["content_also_in"] = [kpi_h.id, table.id]
        widgets += [kpi_h, bar_c]
        groups.append(RedundancyGroup(metric_id="m_down", reps=[
            Representation(widget_id=kpi_h.id, slot="kpi.value", value=float(tot_h)),
            Representation(widget_id=table.id, slot="table.cell:4:2", value=float(tot_h)),
            Representation(widget_id=bar_c.id, slot="chart.annotation", value=float(tot_h),
                           text_template="Total: {v} h")]))
        metrics.append(Metric(id="m_down", name="Downtime", unit="h", value=float(tot_h)))
        table.ext["content_also_in"] += [kpi_h.id, bar_c.id]
    return DashboardSpec(spec_id=spec_id or f"fx{seed}-c{complexity}", seed=seed, domain=domain,
                         title=f"{domain.title()} Operations", theme=Theme(name=theme), grid_rows=3, grid_cols=4,
                         metrics=metrics, widgets=widgets, redundancy_groups=groups)


def fake_generate_spec(seed, domain=None, complexity=2, theme=None) -> DashboardSpec:
    """Stand-in for ``dashguard.scenario.generate_spec``."""
    domain = domain or "manufacturing"
    theme = theme or "light"
    return make_spec(int(seed), int(complexity), domain, theme, spec_id=f"fx{seed}-{domain[:3]}-c{complexity}-{theme}")


def fake_restyle(spec, theme, font_scale=None, style_seed=None, new_spec_id=None) -> DashboardSpec:
    """Stand-in for ``dashguard.scenario.restyle`` (content untouched)."""
    out = spec.model_copy(deep=True)
    out.theme = Theme(name=theme, font_scale=font_scale or out.theme.font_scale,
                      style_seed=style_seed if style_seed is not None else out.theme.style_seed)
    out.spec_id = new_spec_id or f"{spec.spec_id}-rs-{theme}"
    return out


# --------------------------------------------------------------------------- #
# invariants + diff helpers
# --------------------------------------------------------------------------- #
def clean_problems(spec: DashboardSpec) -> list[str]:
    """Subset of ``scenario.check_clean_invariants`` sufficient to validate fixtures and faults."""
    bad: list[str] = []
    ids = [w.id for w in spec.widgets]
    titles = [w.title for w in spec.widgets]
    if len(set(ids)) != len(ids) or len(set(titles)) != len(titles):
        bad.append("ids/titles not unique")
    for g in spec.redundancy_groups:
        if len(g.reps) != 3 or len({r.widget_id for r in g.reps}) != 3:
            bad.append(f"group {g.metric_id}: need 3 reps in 3 widgets")
        m = spec.metric(g.metric_id)
        for r in g.reps:
            if r.value != m.value:
                bad.append(f"rep {r.widget_id} value != metric")
            w = spec.widget(r.widget_id)
            printed = (w.printed_text if r.slot == "kpi.value" else
                       w.annotation_text if r.slot == "chart.annotation" else
                       w.cells[int(r.slot.split(":")[1])][int(r.slot.split(":")[2])])
            if printed != rep_text(r):
                bad.append(f"rep text {r.widget_id}: {printed!r} != {rep_text(r)!r}")
    for w in spec.widgets:
        if w.blank:
            bad.append(f"{w.id} blank")
        if isinstance(w, BarChart):
            if not (len(w.categories) == len(w.drawn_values) == len(w.printed_labels)):
                bad.append(f"{w.id} lengths")
            if w.show_value_labels and any(
                    p != fmt_number(v, w.label_decimals) for p, v in zip(w.printed_labels, w.drawn_values)):
                bad.append(f"{w.id} labels")
            if w.y_max < max(w.drawn_values) or len(w.y_ticks) < 3:
                bad.append(f"{w.id} axis")
        if isinstance(w, LineChart):
            if [(e.name, e.color_key) for e in w.legend] != [(s.name, s.color_key) for s in w.series]:
                bad.append(f"{w.id} legend")
            if not w.end_labels or w.y_max < max(max(s.drawn_values) for s in w.series):
                bad.append(f"{w.id} line")
        if isinstance(w, StatusPanel):
            for it in w.items:
                if not (it.true_state == derive_state(it) == it.drawn_state):
                    bad.append(f"{w.id}:{it.name} state")
    return bad


def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k in sorted(obj):
            yield from _flatten(obj[k], f"{prefix}.{k}" if prefix else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _flatten(v, f"{prefix}[{i}]")
        yield f"{prefix}.__len__", len(obj)
    else:
        yield prefix, obj


def spec_diff(a: DashboardSpec, b: DashboardSpec) -> set[str]:
    """Set of JSON paths whose values differ between two specs (``spec_id`` excluded)."""
    fa = dict(_flatten(a.model_dump(mode="json")))
    fb = dict(_flatten(b.model_dump(mode="json")))
    fa.pop("spec_id", None)
    fb.pop("spec_id", None)
    return {k for k in fa.keys() | fb.keys() if fa.get(k, "<absent>") != fb.get(k, "<absent>")}


def rederive(spec, probe_type, widget_id, meta, colors, status):
    """Independent recomputation of a probe's reference answer from the spec and the task meta
    (deliberately written without ``dashguard.tasks.truth``; used to cross-check the templates)."""
    import numpy as np

    from dashguard.tasks.truth import parse_number  # only the text parser is shared

    w, m, t = spec.widget(widget_id), meta, probe_type
    if t == "read_kpi":
        return parse_number(w.printed_text)
    if t == "table_lookup":
        return parse_number(w.cells[w.row_labels.index(m["row"])][w.columns.index(m["column"])])
    rows = range(len(getattr(w, "row_labels", [])) - (1 if getattr(w, "total_row", False) else 0))
    if t == "table_argmax":
        c = w.columns.index(m["column"])
        pick = min if m.get("extreme") == "min" else max
        return w.row_labels[pick(rows, key=lambda r: parse_number(w.cells[r][c]))]
    if t == "table_count_above":
        c = w.columns.index(m["column"])
        return sum(parse_number(w.cells[r][c]) > m["threshold"] for r in rows)
    if t == "bar_read_value":
        return w.drawn_values[w.categories.index(m["category"])]
    if t == "bar_argmax":
        f = np.argmin if m.get("extreme") == "min" else np.argmax
        return w.categories[int(f(w.drawn_values))]
    if t == "bar_compare":
        return w.drawn_values[w.categories.index(m["a"])] > w.drawn_values[w.categories.index(m["b"])]
    s = next((s for s in getattr(w, "series", []) if s.name == m.get("series")), None)
    if t == "line_peak":
        f = np.argmin if m.get("extreme") == "min" else np.argmax
        return w.x_labels[int(f(s.drawn_values))]
    if t == "line_value_at":
        return s.drawn_values[w.x_labels.index(m["x_label"])]
    if t == "line_series_colour":
        return colors[spec.theme.name][s.color_key]
    if t == "status_count":
        return sum(i.drawn_state == m["state"] for i in w.items)
    if t == "status_colour_of":
        return status[next(i for i in w.items if i.name == m["item"]).drawn_state]
    raise AssertionError(t)
