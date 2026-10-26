# -*- coding: utf-8 -*-
"""Core deterministic scoring.

Two steps, both faithful to the reference implementation:

1. axis similarity  S = min(r, 1/r) with r = value(reference-row ratio;
   an anchored ratio column overrides the M/M(reference) division) --
   direction-invariant and bounded in (0, 1];
2. two-level geometric-mean aggregation: domain score = geometric mean
   of its axis scores, FMI = geometric mean of the domain scores, so
   domains stay balanced (50/50 for two domains) regardless of how
   many axes each holds, and a collapsing axis drags the product down
   (no compensation of a fatal flaw by strong axes).
"""
import math
from typing import Dict, List, Tuple


def similarity(r: float) -> float:
    """Direction-invariant similarity to the reference: S in (0, 1]."""
    return min(r, 1.0 / r)


def geomean(vals: List[float]) -> float:
    """Geometric mean, product form (matches the reference implementation)."""
    p = 1.0
    for v in vals:
        p *= v
    return p ** (1.0 / len(vals))


def aggregate(axis_scores: Dict[str, float], cfg) -> Tuple[Dict[str, float], float]:
    """Axis scores -> (domain scores, FMI)."""
    dom = {d: geomean([axis_scores[a] for a in axs])
           for d, axs in cfg.domains.items()}
    return dom, geomean(list(dom.values()))


def deterministic_scores(inp, cfg=None):
    """Per-sample axis scores, domain scores and FMI (deterministic).

    Returns {sample: {"H": S, ..., "domain_<d>": score, ..., "FMI": f}}
    for the non-reference samples, in input order.
    """
    cfg = cfg or inp.cfg
    out = {}
    for s in inp.samples:
        sc = {a: similarity(inp.ratio(a, s)) for a in cfg.axes}
        dom, fmi = aggregate(sc, cfg)
        rec = dict(sc)
        for d, v in dom.items():
            rec["domain_" + d] = v
        rec["FMI"] = fmi
        out[s] = rec
    return out


def ranks(det) -> Dict[str, int]:
    """1-based rank by FMI, descending (ties broken by input order)."""
    order = sorted(det, key=lambda s: -det[s]["FMI"])
    return {s: i + 1 for i, s in enumerate(order)}


def log_geomean(vals: List[float]) -> float:
    """exp(mean(log)) form -- used by leave-one-axis-out (reference impl)."""
    return math.exp(sum(math.log(v) for v in vals) / len(vals))
