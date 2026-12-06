"""Mutation testing of the validator: deliberately broken tasks must be rejected."""
from __future__ import annotations

import os

import pytest

from dashguard.validate import run_mutation_suite


# The test budget (< 90 s for the whole directory) allows a reduced suite; the full-size run (30 / 12 per kind,
# ~800 mutants, `workers=12`) is what the README reports.
@pytest.fixture(scope="module")
def mutation(sample):
    return run_mutation_suite(sample.items, seed=0, max_per_kind=10, max_per_kind_render=4, workers=min(8, os.cpu_count() or 1))


def test_catch_rate_at_least_95_percent(mutation):
    m = mutation
    assert set(m) >= {"n_mutants", "n_caught", "catch_rate", "by_mutation", "survivors"}
    assert m["n_mutants"] >= 150
    assert m["catch_rate"] == pytest.approx(m["n_caught"] / m["n_mutants"])
    assert m["catch_rate"] >= 0.95, (m["catch_rate"], m["survivors"][:5])
    assert len(m["survivors"]) <= 20


def test_many_kinds_all_individually_effective(mutation):
    kinds = mutation["by_mutation"]
    assert len(kinds) >= 12
    assert sum(v["n"] for v in kinds.values()) == mutation["n_mutants"]
    assert sum(v["caught"] for v in kinds.values()) == mutation["n_caught"]
    # no mutation kind may be (nearly) invisible to the validator
    weak = {k: v for k, v in kinds.items() if v["caught"] / v["n"] < 0.8}
    assert not weak, weak
    for needed in ("hashfixed",):
        assert any(needed in k for k in kinds), f"no {needed} mutants"


def test_survivors_are_described(mutation):
    for s in mutation["survivors"]:
        assert isinstance(s, str) and s.count(" | ") >= 2  # "<mutation> | <task id> | <description>"
    assert mutation["n_mutants"] - mutation["n_caught"] >= len(mutation["survivors"]) or len(mutation["survivors"]) == 20


def test_suite_is_deterministic_in_seed(sample, mutation):
    kw = dict(seed=0, max_per_kind=1, max_per_kind_render=1)
    items = sample.items[::9][:28]
    a = run_mutation_suite(items, workers=2, **kw)
    b = run_mutation_suite(items, workers=5, **kw)  # same result for any number of workers
    assert a == b and a["n_mutants"] > 15
