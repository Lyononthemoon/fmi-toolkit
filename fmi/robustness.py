# -*- coding: utf-8 -*-
"""Robustness battery: leave-one-axis-out, domain-weight scan and
metric-substitution variants -- all deterministic re-computations.

* leave-one-axis-out: drop each axis once; if a domain empties, FMI
  falls back to the surviving domain score alone;
* weight_scan: FMI(w) = D1^w * D2^(1-w) for w in a grid plus an
  equal-axis variant (geometric mean of all axis scores, no domains);
* variant_scores: re-score with an alternative-metric column block
  (e.g. Hrad replacing Hpix on the U axis).
"""
from typing import Dict, List, Tuple

from .core import similarity, deterministic_scores, geomean, log_geomean


def leave_one_axis_out(inp, cfg=None):
    # type: (object, object) -> Dict[str, Dict[str, float]]
    """{dropped axis: {sample: FMI}} -- exp(mean(log)) domain form,
    as in the reference implementation."""
    cfg = cfg or inp.cfg
    res = {}
    for drop in cfg.axes:
        dom_axes = {d: [a for a in axs if a != drop]
                    for d, axs in cfg.domains.items()}
        row = {}
        for s in inp.samples:
            dom_scores = {}
            for d, axs in dom_axes.items():
                if axs:
                    dom_scores[d] = log_geomean(
                        [similarity(inp.ratio(a, s)) for a in axs])
            row[s] = geomean(list(dom_scores.values()))
        res[drop] = row
    return res


def weight_scan(inp, cfg=None,
                weights=(0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75)):
    # type: (object, object, Tuple[float, ...]) -> Dict
    """Domain-weight sensitivity for a two-domain config.

    Returns {"weights": {w: {sample: FMI}}, "equal_axis": {sample: FMI}}.
    w is the weight of the FIRST domain in cfg.domains (texture by
    default); 0.5 reproduces the main deterministic FMI.
    """
    cfg = cfg or inp.cfg
    doms = list(cfg.domains.items())
    if len(doms) != 2:
        raise ValueError("weight_scan needs exactly two domains (got %d)" % len(doms))
    (d1, _), (d2, _) = doms
    det = deterministic_scores(inp, cfg)
    res = {"weights": {}, "equal_axis": {}}
    for w in weights:
        res["weights"][w] = {
            s: det[s]["domain_" + d1] ** w * det[s]["domain_" + d2] ** (1.0 - w)
            for s in inp.samples}
    res["equal_axis"] = {s: geomean([det[s][a] for a in cfg.axes])
                         for s in inp.samples}
    return res


def variant_scores(inp, variant, cfg=None):
    # type: (object, str, object) -> Dict
    """Re-run deterministic scoring with an alternative-metric block
    (its columns must cover the reference row too).

    Returns {"replaced_axes": [...], "scores": {sample: {...}}} in the
    same record shape as deterministic_scores.
    """
    cfg = cfg or inp.cfg
    if variant not in inp.variants:
        raise KeyError("variant %r not present in inputs (expected columns "
                       "<axis>__%s_M/_SD)" % (variant, variant))
    vals = inp.variants[variant]
    replaced = sorted({a for (a, _s) in vals})
    mod = inp
    for a in replaced:
        mod = mod.with_axis_values(a, {s: vals[(a, s)]
                                       for s in mod.samples + [mod.reference]})
    return {"replaced_axes": replaced, "scores": deterministic_scores(mod, cfg)}
