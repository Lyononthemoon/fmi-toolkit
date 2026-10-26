# -*- coding: utf-8 -*-
"""Seeded Monte Carlo uncertainty propagation.

Design (all faithful to the reference implementation):

* multiplicative perturbation per axis: value * (1 + N(0, CV)),
  CV = SD/M from the input table;
* shared reference-denominator draws: within one replicate the same
  reference error draw serves every sample on a given axis, preserving
  the correlation induced by the common denominator;
* reference self-comparison band: two independent reference draws per
  axis are scored against each other through the same pipeline -- the
  distribution a true replica of the reference would attain under the
  whole procedure (an empirically reachable ceiling, not the naive 1.0).

The draw ORDER (axes in config order, samples in input order, band
after the samples within each replicate) is part of the contract:
identical inputs + seed reproduce the reference numbers exactly.
Changing sample order changes individual draws (the distribution is
unchanged) -- keep the documented order when replaying the golden test.
"""
import random
import statistics
from itertools import combinations
from typing import Dict, List, Optional, Tuple

from .core import similarity, aggregate


def monte_carlo(inp, cfg=None, n=10000, seed=42, pairs=None, return_draws=False):
    # type: (object, object, int, int, Optional[List[Tuple[str,str]]], bool) -> Dict
    cfg = cfg or inp.cfg
    rng = random.Random(seed)
    axes = cfg.axes
    ref = cfg.reference
    samples = inp.samples

    gel_draws = {s: [] for s in samples}  # type: Dict[str, List[float]]
    band_draws = []                       # type: List[float]

    for _ in range(n):
        # reference error per axis, shared by all samples in this replicate
        e_ref = {a: rng.gauss(0.0, inp.sd(a, ref) / inp.mean(a, ref)) for a in axes}
        for s in samples:
            sc = {}
            for a in axes:
                m, sd = inp.mean(a, s), inp.sd(a, s)
                sc[a] = similarity(max(1e-9,
                                       inp.ratio(a, s)
                                       * (1.0 + rng.gauss(0.0, sd / m))
                                       / (1.0 + e_ref[a])))
            _, fmi = aggregate(sc, cfg)
            gel_draws[s].append(fmi)
        # reference self-comparison band: two independent reference draws
        sp = {}
        for a in axes:
            mp, sdp = inp.mean(a, ref), inp.sd(a, ref)
            sp[a] = similarity(max(1e-9,
                                   (1.0 + rng.gauss(0.0, sdp / mp))
                                   / (1.0 + rng.gauss(0.0, sdp / mp))))
        _, fmi = aggregate(sp, cfg)
        band_draws.append(fmi)

    def _stats(draws):
        d = sorted(draws)
        return {"mean": statistics.mean(draws),
                "sd": statistics.stdev(draws),
                "ci_low": d[int(0.025 * n)],
                "ci_high": d[int(0.975 * n)]}

    # rank frequencies (ties broken by sample order, as in the reference)
    rf = {s: [0] * len(samples) for s in samples}
    for i in range(n):
        for pos, s in enumerate(sorted(samples, key=lambda x: -gel_draws[x][i])):
            rf[s][pos] += 1

    out = {"n": n, "seed": seed, "per_sample": {}, "band": _stats(band_draws),
           "pairwise": {}}
    for s in samples:
        st = _stats(gel_draws[s])
        st["p_rank1"] = rf[s][0] / n
        st["p_rank_le2"] = (rf[s][0] + rf[s][1]) / n
        out["per_sample"][s] = st

    pair_list = list(pairs) if pairs is not None else list(combinations(samples, 2))
    for a, b in pair_list:
        if a not in gel_draws or b not in gel_draws:
            raise KeyError("pair (%r, %r) names unknown samples" % (a, b))
        out["pairwise"][(a, b)] = sum(
            1 for i in range(n) if gel_draws[a][i] > gel_draws[b][i]) / n

    if return_draws:
        out["draws"] = gel_draws
        out["band_draws"] = band_draws
    return out
