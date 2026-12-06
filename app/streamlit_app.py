"""DashGuard Bench demo UI.

    streamlit run app/streamlit_app.py -- --run runs/demo          (or: DASHGUARD_RUN=runs/demo)

Browse the generated tasks, reveal hidden reference answers, compare models and read the validation
evidence. All numbers come from ``dashguard.report`` (the same code as the static report). Mock runs
are synthetic: hidden by default and clearly flagged when shown.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from dashguard.report import tables as T  # noqa: E402
from dashguard.report.build import Builder  # noqa: E402
from dashguard.report.data import (  # noqa: E402
    RunData, dataset_counts, load_run, review_summary, validation_check_stats,
)
from dashguard.report.describe import fault_label, probe_label  # noqa: E402
from dashguard.models import AUDIT_QUESTION  # noqa: E402

def stretch(fn) -> dict:
    """Full-width kwarg that works on old (use_container_width) and new (width='stretch') Streamlit."""
    import inspect

    return {"width": "stretch"} if "width" in inspect.signature(fn).parameters else {"use_container_width": True}


MOCK_NOTE = "MOCK RUNS: pipeline plumbing check only, not model results."


def default_run() -> str:
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--run", default=None)
    ns, _ = ap.parse_known_args(sys.argv[1:])
    return ns.run or os.environ.get("DASHGUARD_RUN") or str(ROOT / "runs" / "demo")


def candidate_runs() -> list[str]:
    base = ROOT / "runs"
    return sorted(str(p) for p in base.glob("*") if (p / "dataset" / "tasks.jsonl").is_file()) if base.is_dir() else []


def _signature(path: str) -> float:
    p = Path(path)
    ts = [x.stat().st_mtime for x in (list(p.glob("dataset/tasks.jsonl")) + list(p.glob("results/*/metrics.json"))
                                      + list(p.glob("validation_mutation.json")) + list(p.glob("repro.json")))]
    return max(ts, default=0.0)


@st.cache_resource(show_spinner=False)
def get_run(path: str, sig: float) -> RunData:
    return load_run(path)


def fmt_pct(v) -> str:
    return "n/a" if v is None or pd.isna(v) else f"{100 * v:.0f}%"


def show_matrix(df: pd.DataFrame, caption: str) -> None:
    st.caption(caption)
    if df.empty:
        st.info("No data for this view yet.")
        return
    st.dataframe(df.style.background_gradient(cmap="Blues", vmin=0, vmax=1).format(fmt_pct, na_rep="n/a"),
                 **stretch(st.dataframe))


# --------------------------------------------------------------------------- #
def tab_overview(rd: RunData) -> None:
    if not rd.tasks:
        st.warning("No dataset/tasks.jsonl in this run. Build one: `python -m dashguard build --out <run>`.")
        return
    c = dataset_counts(rd.tasks)
    a, b, d, e = st.columns(4)
    a.metric("Tasks", len(rd.tasks))
    b.metric("Images", c["n_images"]["images"])
    d.metric("Scenarios", c["n_groups"]["groups"])
    e.metric("Real model runs", len(rd.real_models()))
    st.subheader("Evidence in this run")
    for it in Builder(rd).checklist().items:
        icon = {"ok": "✅", "partial": "\U0001F7E1", "missing": "⬜"}[it.state]
        st.markdown(f"{icon} **{it.name}**: {it.detail}")
    st.subheader("Balance")
    cols = st.columns(3)
    panels = [("Audit tasks by fault family", {fault_label(k): v for k, v in c["audit_fault"].items()}),
              ("Tasks by variant", c["variant"]), ("Tasks by domain", c["domain"]),
              ("Tasks by theme", c["theme"]), ("Tasks by difficulty", {str(k): v for k, v in c["difficulty"].items()}),
              ("Tasks by family", c["family"])]
    for i, (title, data) in enumerate(panels):
        with cols[i % 3]:
            st.caption(title)
            st.bar_chart(pd.Series(data, name="tasks"), horizontal=True, height=40 + 32 * len(data))
    if rd.manifest:
        with st.expander("Manifest"):
            st.json(rd.manifest)


def tab_browser(rd: RunData, show_mock: bool) -> None:
    if not rd.tasks:
        st.info("No tasks to browse yet.")
        return
    fam = st.multiselect("Family", ["audit", "probe"])
    f1, f2, f3 = st.columns(3)
    faults = f1.multiselect("Fault type", [k for k in T.FAULT_ROWS], format_func=fault_label)
    diffs = f2.multiselect("Difficulty", sorted({t.difficulty for t in rd.tasks}))
    doms = f3.multiselect("Domain", sorted({str(t.meta.get("domain", "?")) for t in rd.tasks}))
    g1, g2 = st.columns(2)
    variants = g1.multiselect("Variant", ["base", "clean_twin", "restyled"])
    ptypes = g2.multiselect("Probe type", sorted({t.probe_type for t in rd.probes if t.probe_type}), format_func=probe_label)
    tasks = T.filter_tasks(rd.tasks, fam, faults, diffs, doms, variants, ptypes)
    st.caption(f"{len(tasks)} of {len(rd.tasks)} tasks match")
    if not tasks:
        return
    st.dataframe(T.task_table(rd, tasks), **stretch(st.dataframe), height=220, hide_index=True)
    tid = st.selectbox("Open a task", [t.task_id for t in tasks])
    task = rd.by_id[tid]
    left, right = st.columns([3, 2])
    with left:
        img = rd.image_path(task)
        if img:
            st.image(str(img), caption=f"{task.spec_id} ({task.meta.get('theme', '?')} theme)", **stretch(st.image))
        else:
            st.warning("Image file not found.")
    with right:
        st.markdown(f"**{task.family}** · difficulty {task.difficulty} · {task.meta.get('domain', '?')} · "
                    f"evidence: {task.visual_dependence} · variant: {task.variant}")
        st.markdown("**Question sent to the model**")
        st.code(AUDIT_QUESTION if task.family == "audit" else task.question, language=None)
        if st.toggle("Reveal the hidden reference answer", key=f"rev-{tid}"):
            r = T.reveal(rd, task)
            st.success(r["answer"])
            st.caption("Evidence in the image: " + r["evidence"])
        v = T.validation_rows(rd, task)
        st.markdown("**Validation checks**")
        if v:
            st.dataframe(pd.DataFrame(v), hide_index=True, **stretch(st.dataframe))
        else:
            st.caption("No validation report for this task.")
    st.markdown("**Model responses**")
    runs = T.runs_for(rd, include_mock=show_mock)
    if not runs:
        st.info("No scored runs yet.")
    for res in T.model_results_for(rd, task, runs):
        tag = " :orange[MOCK, synthetic]" if res["is_mock"] else ""
        verdict = {True: ":green[correct]", False: ":red[wrong]", None: "no score"}[res["correct"]]
        with st.expander(f"{res['run']}{tag}: {verdict}"):
            st.write(f"score {res['score']}, error category: {res['error_category']}")
            if res["error"]:
                st.error(res["error"])
            st.markdown("Raw response")
            st.code(res["raw_text"] or "(none)", language="json")
            st.markdown("Parsed / scored components")
            st.json(res["parsed"] or {})


def tab_models(rd: RunData, show_mock: bool) -> None:
    runs = T.runs_for(rd, include_mock=show_mock)
    if not runs:
        st.info("No scored runs yet. Run `python -m dashguard baselines --out <run>` or evaluate a model.")
        return
    if show_mock and rd.mock_runs:
        st.warning(MOCK_NOTE)
    only_img = st.checkbox("Leaderboard: image condition only", value=True)
    lb = [r for r in runs if (r.condition == "image" or not only_img)]
    df = T.leaderboard_df(lb)
    st.dataframe(df.style.format({c: fmt_pct for c in df.columns if df[c].dtype == float and c != "tasks"}, na_rep="n/a"),
                 **stretch(st.dataframe), hide_index=True)
    st.markdown("#### Accuracy by fault family (audit tasks)")
    show_matrix(T.by_fault_matrix(lb), "Last row = clean control. Darker = more accurate.")
    st.markdown("#### Accuracy by probe type")
    show_matrix(T.by_probe_matrix(lb), "Single-capability questions.")
    st.markdown("#### Strengths and weaknesses by capability")
    show_matrix(T.by_capability_matrix(lb), "Each task can carry several capability tags.")
    st.markdown("#### Does the task need vision? Image vs text layer vs question only")
    cm = T.condition_matrix([r for r in runs if not r.is_mock])
    show_matrix(cm, "Per model and condition, by fault family. Needs the same model in several conditions.")


def tab_validation(rd: RunData) -> None:
    if rd.validation:
        stats = pd.DataFrame(validation_check_stats(rd.validation.values()))
        n_pass = sum(r.passed for r in rd.validation.values())
        st.metric("Generated tasks passing every error-level check", f"{n_pass} / {len(rd.validation)}")
        st.bar_chart(stats.set_index("name")["rate"], horizontal=True)
        st.dataframe(stats, hide_index=True, **stretch(st.dataframe))
    else:
        st.info("No validation reports yet.")
    rej = (rd.rejected or {}).get("rejected") or []
    st.markdown(f"**Rejected tasks:** {len(rej)}")
    if rej:
        st.dataframe(pd.DataFrame(rej), hide_index=True, **stretch(st.dataframe))
    st.markdown("#### Mutation testing")
    m = rd.mutation
    if m:
        st.metric("Corrupted tasks caught", f"{m.get('n_caught')} / {m.get('n_mutants')}")
        by = pd.DataFrame([{"mutation": k, **v} for k, v in (m.get("by_mutation") or {}).items()])
        if not by.empty:
            st.dataframe(by, hide_index=True, **stretch(st.dataframe))
        st.markdown(f"**Survivors:** {len(m.get('survivors') or [])}")
        if m.get("survivors"):
            st.json(m["survivors"])
    else:
        st.info("validation_mutation.json not found. Run `python -m dashguard mutation --out <run>`.")
    st.markdown("#### Reproducibility")
    if rd.repro:
        st.json(rd.repro)
    else:
        st.info("repro.json not found.")
    st.markdown("#### Human review")
    rs = review_summary(rd.review)
    if rs:
        st.write(f"{rs['n_reviewed']} of {rs['n_rows']} sampled tasks have a verdict {rs['verdicts']}")
    else:
        st.info("No human_review/review.csv yet.")


# --------------------------------------------------------------------------- #
def main() -> None:
    st.set_page_config(page_title="DashGuard Bench", page_icon=None, layout="wide")
    st.title("DashGuard Bench")
    st.caption("Can multimodal models tell when a dashboard is wrong? Task browser, model comparison and validation evidence.")
    with st.sidebar:
        st.header("Run")
        options = candidate_runs()
        cur = default_run()
        if cur not in options:
            options = [cur] + options
        choice = st.selectbox("Run directory", options, index=options.index(cur))
        custom = st.text_input("or type a path", value="")
        run_path = custom.strip() or choice
        show_mock = st.checkbox("Show mock runs (synthetic, not model results)", value=False)
        if show_mock:
            st.warning(MOCK_NOTE)
    if not Path(run_path).is_dir():
        st.error(f"Run directory not found: {run_path}. Build one with `python -m dashguard build --out {run_path} --smoke`.")
        st.stop()
    rd = get_run(run_path, _signature(run_path))
    for note in rd.notes:
        st.warning(note)
    t1, t2, t3, t4 = st.tabs(["Overview", "Task browser", "Model comparison", "Validation"])
    with t1:
        tab_overview(rd)
    with t2:
        tab_browser(rd, show_mock)
    with t3:
        tab_models(rd, show_mock)
    with t4:
        tab_validation(rd)


main()
