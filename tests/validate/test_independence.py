"""The re-derivation must not share code or data with the generator's answer logic (static check)."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

VALIDATE = Path(__file__).resolve().parents[2] / "dashguard" / "validate"
REDERIVATION = ["_img.py", "_text.py", "_measure.py", "_audit.py", "_probes.py"]


def _imports(path: Path) -> list[tuple[str, int]]:
    """All imported module names (with the names imported from them), at any nesting depth."""
    out = []
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            out += [(a.name, n.lineno) for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            base = ("." * n.level) + (n.module or "")
            out.append((base, n.lineno))
            out += [(f"{base}.{a.name}", n.lineno) for a in n.names]
    return out


@pytest.mark.parametrize("fname", sorted(p.name for p in VALIDATE.glob("*.py") if p.name != "mutate.py"))
def test_no_generator_answer_code_is_imported(fname):
    """Only the attacker (mutate.py) may use the renderer / fault injector; nobody may touch tasks.truth."""
    for mod, line in _imports(VALIDATE / fname):
        assert not mod.startswith(("dashguard.tasks", "dashguard.faults")), f"{fname}:{line} imports {mod}"
        assert "truth" not in mod.split(".")[-2:] or mod.startswith("dashguard.models"), f"{fname}:{line} imports {mod}"


def test_mutate_does_not_import_tasks_either():
    for mod, line in _imports(VALIDATE / "mutate.py"):
        assert not mod.startswith("dashguard.tasks"), f"mutate.py:{line} imports {mod}"


@pytest.mark.parametrize("fname", REDERIVATION)
def test_rederivation_modules_see_only_pixels_and_the_text_layer(fname):
    """Re-derivation code takes the PNG, RenderMeta and TextItem; never a spec, a task, a fault record or a scenario."""
    allowed_models = {"RenderMeta", "TextItem"}
    src = (VALIDATE / fname).read_text(encoding="utf-8")
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("dashguard"):
            assert n.module in ("dashguard.models", "dashguard.render.palette"), f"{fname} imports {n.module}"
            if n.module == "dashguard.models":
                assert {a.name for a in n.names} <= allowed_models, f"{fname}: {[a.name for a in n.names]}"
        if isinstance(n, ast.Import):
            assert not any(a.name.startswith(("dashguard.tasks", "dashguard.faults", "dashguard.scenario")) for a in n.names)
    for banned in ("FaultRecord", "DashboardSpec", "drawn_value", "true_value", "fault.details"):
        assert banned not in src.replace('"""', ""), f"{fname} mentions {banned}"


def test_checks_use_the_scenario_only_for_spec_side_invariants():
    imps = [(m, l) for m, l in _imports(VALIDATE / "checks.py") if m.startswith("dashguard.scenario")]
    assert {m for m, _ in imps} <= {"dashguard.scenario", "dashguard.scenario.check_clean_invariants"}
    src = (VALIDATE / "checks.py").read_text(encoding="utf-8")
    assert src.count("check_clean_invariants") <= 4  # one local import + its uses in spec_valid


def test_readme_states_the_independence_argument():
    text = (VALIDATE / "README.md").read_text(encoding="utf-8")
    for needle in ("independen", "tasks.truth", "pixels", "False rejections", "limit"):
        assert needle.lower() in text.lower(), needle
