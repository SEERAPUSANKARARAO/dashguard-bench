"""Shared helpers for the scenario tests (cached sweep over seeds x domains x complexities)."""
from __future__ import annotations

import functools

from dashguard.models import DOMAINS, DashboardSpec
from dashguard.scenario import generate_spec

SEEDS = range(200)
COMPLEXITIES = (1, 2, 3)


@functools.lru_cache(maxsize=None)
def cached_spec(seed: int, domain: str, complexity: int) -> DashboardSpec:
    """Treat as read-only; deep-copy before mutating."""
    return generate_spec(seed, domain, complexity)


def sweep(complexities=COMPLEXITIES, seeds=SEEDS, domains=DOMAINS):
    for c in complexities:
        for d in domains:
            for s in seeds:
                yield s, d, c, cached_spec(s, d, c)


def widgets_of(spec: DashboardSpec, kind: str):
    return [w for w in spec.widgets if w.kind == kind]
