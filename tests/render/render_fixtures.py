"""Hand-made DashboardSpec fixtures for the renderer tests and the gallery (no scenario module)."""
from __future__ import annotations

from dashguard.models import (BarChart, DashboardSpec, GridPos, KpiCard, LegendEntry, LineChart,
                              LineSeries, Metric, StatusItem, StatusPanel, TableWidget, Theme,
                              derive_state, fmt_number)


def _bar(wid="bar1", title="Output by Line", grid=(1, 2, 1, 2), horizontal=False, labels=True,
         cats=("Line A", "Line B", "Line C", "Line D", "Line E"), vals=(1180, 1340, 960, 1475, 1220),
         y_max=1600, ticks=(0, 400, 800, 1200, 1600), annotation="Total: 6,175 units", **kw) -> BarChart:
    return BarChart(
        id=wid, title=title, grid=GridPos(row=grid[0], col=grid[1], row_span=grid[2], col_span=grid[3]),
        categories=list(cats), drawn_values=[float(v) for v in vals],
        printed_labels=[fmt_number(v) for v in vals], show_value_labels=labels,
        y_label="Units produced", unit="units", y_max=float(y_max), y_ticks=[float(t) for t in ticks],
        horizontal=horizontal, annotation_text=annotation, **kw)


def _line(wid="line1", title="Weekly Throughput Trend", grid=(1, 0, 2, 2), n=8, nseries=3,
          swap=False) -> LineChart:
    xs = [f"W{i + 1}" for i in range(n)]
    names = ["Plant North", "Plant South", "Plant East", "Plant West"][:nseries]
    base = [920, 780, 600, 450]
    series = []
    for k, nm in enumerate(names):
        vals = [base[k] + 40 * ((i * (k + 2)) % 5) - 12 * i * (k % 2) + 25 * i for i in range(n)]
        series.append(LineSeries(name=nm, color_key=f"s{k + 1}", drawn_values=[float(v) for v in vals]))
    legend = [LegendEntry(name=s.name, color_key=s.color_key) for s in series]
    if swap:
        legend[0], legend[1] = (LegendEntry(name=legend[0].name, color_key=legend[1].color_key),
                                LegendEntry(name=legend[1].name, color_key=legend[0].color_key))
    return LineChart(id=wid, title=title, grid=GridPos(row=grid[0], col=grid[1], row_span=grid[2],
                                                        col_span=grid[3]),
                     x_labels=xs, series=series, legend=legend, y_label="Units / week", unit="units",
                     y_min=0.0, y_max=1400.0, y_ticks=[0, 350, 700, 1050, 1400],
                     annotation_text="Peak: 1,236 units")


def _table(wid="tbl1", title="Regional Summary", grid=(2, 2, 1, 1), rows=4, total=True) -> TableWidget:
    cols = ["Units", "Defects", "Rate"]
    labels = ["North", "South", "East", "West", "Central", "Export", "Online", "Other"][: rows - (1 if total else 0)]
    data = [[1180 + 90 * i, 31 + 4 * i, 2.6 + 0.2 * i] for i in range(len(labels))]
    cells = [[fmt_number(u), fmt_number(d), f"{r:.1f}%"] for u, d, r in data]
    vals = [[float(u), float(d), float(r)] for u, d, r in data]
    if total:
        tu, td = sum(d[0] for d in data), sum(d[1] for d in data)
        labels.append("Total")
        cells.append([fmt_number(tu), fmt_number(td), f"{td / tu * 100:.1f}%"])
        vals.append([float(tu), float(td), td / tu * 100])
    return TableWidget(id=wid, title=title, grid=GridPos(row=grid[0], col=grid[1], row_span=grid[2],
                                                          col_span=grid[3]),
                       columns=cols, row_labels=labels, cells=cells, cell_values=vals, total_row=total)


def _status(wid="st1", title="Line Health", grid=(2, 3, 1, 1), wrong=None, n=4) -> StatusPanel:
    spec_items = [("Scrap rate", 2.1, "%", 3.0, 5.0), ("Downtime", 4.2, "%", 3.0, 5.0),
                  ("Defect rate", 6.4, "%", 3.0, 5.0), ("Yield", 97.8, "%", 95.0, 90.0, False),
                  ("OEE", 78.0, "%", 85.0, 70.0, False), ("Rework", 1.4, "%", 3.0, 5.0),
                  ("Late orders", 4.0, "", 3.0, 6.0), ("Energy", 8.8, "kWh", 9.0, 12.0)]
    items = []
    for k, t in enumerate(spec_items[:n]):
        it = StatusItem(name=t[0], value=t[1], unit=t[2], threshold_warn=t[3], threshold_alert=t[4],
                        higher_is_worse=(t[5] if len(t) > 5 else True), true_state="ok", drawn_state="ok")
        it.true_state = derive_state(it)
        it.drawn_state = it.true_state
        if wrong is not None and k == wrong:
            it.drawn_state = "ok" if it.true_state != "ok" else "alert"
        items.append(it)
    return StatusPanel(id=wid, title=title, grid=GridPos(row=grid[0], col=grid[1], row_span=grid[2],
                                                          col_span=grid[3]),
                       items=items, rule_text="green OK < 3% | amber WARN 3-5% | red ALERT > 5%")


def _kpis(titles=("Units Produced", "Defect Rate", "Downtime", "On-Time Delivery")) -> list[KpiCard]:
    data = [("1,250", 1250.0, "units", "Total output this week", "+3.2% vs last week"),
            ("2.8%", 2.8, "%", "Share of units rejected", "-0.4 pts vs last week"),
            ("46", 46.0, "min", "Unplanned stoppage per shift", "+6 min vs last week"),
            ("94.5%", 94.5, "%", "Orders shipped on time", None)]
    return [KpiCard(id=f"kpi{i}", title=titles[i], grid=GridPos(row=0, col=i), metric_id=f"m{i}",
                    value=d[1], unit=d[2], printed_text=d[0], caption=d[3], delta_text=d[4])
            for i, d in enumerate(data)]


def _spec(sid, widgets, theme="light", font_scale=1.0, style_seed=0, rows=3, cols=4,
          title="Plant Operations Overview", subtitle="Manufacturing | Week 14 | All shifts") -> DashboardSpec:
    return DashboardSpec(spec_id=sid, seed=1, domain="manufacturing", title=title, subtitle=subtitle,
                         theme=Theme(name=theme, font_scale=font_scale, style_seed=style_seed),
                         grid_rows=rows, grid_cols=cols, metrics=[Metric(id="m0", name="Units", value=1250.0)],
                         widgets=widgets)


def standard(sid="std", **kw) -> DashboardSpec:
    return _spec(sid, [*_kpis(), _line(), _bar(), _table(), _status()], **kw)


def dense8(sid="dense8", **kw) -> DashboardSpec:
    """8 widgets, incl. horizontal bars, 8-category bars and a 4-series line chart."""
    cats = ["North", "South", "East", "West", "Central", "Export", "Online", "Retail"]
    vals = [820, 1010, 640, 1270, 905, 450, 1180, 760]
    k = _kpis()[:2]
    for i, kk in enumerate(k):
        kk.grid = GridPos(row=0, col=i)
    ws = [*k,
          _status("st1", "Line Health", (0, 2, 1, 1), n=6),
          _table("tbl1", "Regional Summary", (0, 3, 1, 1), rows=8),
          _line("line1", "Weekly Throughput Trend", (1, 0, 1, 2), n=10, nseries=4),
          _bar("bar1", "Output by Region", (1, 2, 1, 2), cats=cats, vals=vals, y_max=1400,
               ticks=(0, 350, 700, 1050, 1400), annotation="Total: 7,035 units"),
          _bar("hbar1", "Output by Line (units)", (2, 0, 1, 2), horizontal=True),
          _line("line2", "Shift Comparison", (2, 2, 1, 2), n=6, nseries=2)]
    return _spec(sid, ws, **kw)


def variants() -> dict[str, DashboardSpec]:
    out: dict[str, DashboardSpec] = {}
    for th in ("light", "dark", "contrast", "warm"):
        out[f"std_{th}"] = standard(f"std_{th}", theme=th)
    out["std_dark_fs12_seed7"] = standard("std_dark_fs12_seed7", theme="dark", font_scale=1.2, style_seed=7)
    out["std_light_fs09_seed3"] = standard("std_light_fs09_seed3", theme="light", font_scale=0.9, style_seed=3)
    out["std_warm_seed11"] = standard("std_warm_seed11", theme="warm", style_seed=11)
    out["dense8_light"] = dense8("dense8_light")
    out["dense8_dark_fs12"] = dense8("dense8_dark_fs12", theme="dark", font_scale=1.2, style_seed=5)
    out["dense8_contrast_fs09"] = dense8("dense8_contrast_fs09", theme="contrast", font_scale=0.9)
    # faulty variants -----------------------------------------------------------------
    s = standard("fault_blank", theme="light")
    for w in s.widgets:
        if w.id == "bar1":
            w.blank = True
    out["fault_blank_bar"] = s
    s = standard("fault_blank_line", theme="dark")
    s.widget("line1").blank = True
    out["fault_blank_line"] = s
    s = standard("fault_blank_table", theme="warm")
    s.widget("tbl1").blank = True
    out["fault_blank_table"] = s
    s = standard("fault_label", theme="light")
    b = s.widget("bar1")
    b.drawn_values[2] = 600.0  # printed "960" but drawn at 600
    out["fault_label_geometry"] = s
    s = standard("fault_label_h", theme="dark")
    b = s.widget("bar1")
    b.horizontal = True
    b.printed_labels[3] = "675"  # drawn 1475
    out["fault_label_geometry_h"] = s
    out["fault_legend_swap"] = _spec("fault_legend", [*_kpis(), _line(swap=True), _bar(), _table(), _status()])
    out["fault_wrong_light"] = _spec("fault_light", [*_kpis(), _line(), _bar(), _table(), _status(wrong=2)],
                                     theme="contrast")
    # text stress ---------------------------------------------------------------------
    long_titles = ("Units Produced Across All Plants", "Defect Rate After Final Inspection",
                   "Unplanned Downtime Per Shift", "On-Time Delivery Against Contract")
    ws = [*_kpis(long_titles), _line(title="Weekly Throughput Trend for Every Production Plant"),
          _bar(title="Output by Production Line and Shift Pattern", annotation="Total: 6,175 units across all lines"),
          _table(title="Regional Summary of Units, Defects and Rates"),
          _status(title="Line Health and Threshold Monitoring Overview")]
    out["long_titles"] = _spec("long_titles", ws, theme="light", font_scale=1.1,
                               title="Plant Operations Overview: Global Manufacturing Network, All Sites, All Shifts",
                               subtitle="Manufacturing operations | Week 14 | All shifts and all production lines, including export and online channels")
    narrow = [_kpis()[0], _kpis()[1], _bar("b1", "Output by Production Line", (0, 2, 1, 2), horizontal=True,
                                         cats=("Assembly Line North", "Assembly Line South", "Packaging", "Paint Shop"),
                                         vals=(1180, 1340, 960, 1475)),
              _bar("b2", "Defects per Category", (1, 0, 1, 3), cats=("Scratches and dents", "Misaligned parts",
                                                                      "Paint defects", "Missing fasteners",
                                                                      "Electrical faults", "Packaging damage",
                                                                      "Label errors", "Other"),
                   vals=(31, 22, 18, 14, 12, 9, 7, 4), y_max=40, ticks=(0, 10, 20, 30, 40), annotation=None),
              _status("s1", "Line Health", (1, 3, 1, 2), n=8)]
    narrow[0].grid, narrow[1].grid = GridPos(row=0, col=0), GridPos(row=0, col=1)
    out["narrow_labels"] = _spec("narrow", narrow, theme="warm", rows=2, cols=5)
    out["stress_one_cell"] = stress_one_cell()
    out["single_kpi_widgets"] = _spec("kpi_only", _kpis(), rows=1, cols=4)
    return out


def edge_cases() -> DashboardSpec:
    """Degenerate content: zero bar, bar above the axis top, 12 long categories, 1 point, no series."""
    b = _bar(grid=(0, 0, 1, 1), vals=(0, 50, 2000, 1600, 10), y_max=1600)
    c = _bar("b2", "Twelve Categories", (0, 1, 1, 2), cats=[f"Category number {i}" for i in range(12)],
             vals=list(range(100, 1300, 100)), y_max=1600)
    ln = _line("l1", "One point", (1, 0, 1, 1), n=1, nseries=2)
    empty = _line("l2", "No series", (1, 1, 1, 1), n=3, nseries=1)
    empty.series, empty.legend = [], []
    return _spec("edge", [b, c, ln, empty, _table(grid=(2, 0, 1, 1), rows=9), _status(grid=(2, 1, 1, 1), n=1)],
                 rows=3, cols=3)


def stress_one_cell(theme="warm", font_scale=1.2) -> DashboardSpec:
    """Scenario-sized worst cases in single grid cells: 4x7+total table, 4 long status items, 36-char titles."""
    tbl = _table("tbl1", "Weekly Output by Distribution Hub", (0, 0, 1, 1), rows=8)
    tbl.columns = ["Shipped", "Delayed", "Returns", "On-time %"]
    tbl.cells = [[c, c, c, "98.4%"] for c in (r[0] for r in tbl.cells)]
    tbl.cell_values = [[v[0], v[0], v[0], 98.4] for v in tbl.cell_values]
    st = _status("st1", "Equipment Threshold Monitoring Panel", (0, 1, 1, 1), n=4)
    for it, nm in zip(st.items, ("Conveyor motor temperature", "Packing line downtime", "Defect rate per batch", "Late orders")):
        it.name = nm
    k = KpiCard(id="kpi9", title="Average Delivery Lead Time Today", grid=GridPos(row=0, col=2), metric_id="m9",
                value=1234567.0, unit="units/hour", printed_text="1,234,567", caption="Rolling 7-day average across sites",
                delta_text="+12.5% vs same week last quarter")
    bar = _bar("bar1", "Scrap by Production Line and Shift", (1, 0, 1, 1),
               cats=("Press 1", "Press 2", "Mill 3", "Weld 4", "Paint", "Pack", "QA", "Ship"),
               vals=(120, 90, 150, 70, 60, 110, 40, 80), y_max=160, ticks=(0, 40, 80, 120, 160),
               annotation="Total: 720 units this week")
    ln = _line("line1", "Throughput per Plant, Last 12 Weeks", (1, 1, 1, 2), n=12, nseries=4)
    return _spec("stress_cell", [tbl, st, k, bar, ln], theme=theme, font_scale=font_scale, rows=3, cols=4)
