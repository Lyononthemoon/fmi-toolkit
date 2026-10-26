# -*- coding: utf-8 -*-
"""FMI toolkit -- multi-dimensional fat-mimetic index, portable implementation.

Framework: axis-resolved similarity scores S = min(r, 1/r) against a
reference material, two-level geometric-mean aggregation, seeded Monte
Carlo uncertainty with shared-denominator draws, reference
self-comparison band, leave-one-axis-out / domain-weight /
metric-substitution robustness, and paired factor contrasts.

Computation is pure standard library; openpyxl (optional) enables xlsx
input/report convenience.

The golden test in tests/ replays the reference data set and reproduces
its published numbers bit-for-bit (including the seeded Monte Carlo).
"""
from .axes import FmiConfig, DEFAULT_AXES, DEFAULT_DOMAINS, AXIS_LABELS, DEFAULT_CONFIG
from .inputs import FmiInputs, load_inputs, write_template
from .core import similarity, geomean, aggregate, deterministic_scores, ranks
from .mc import monte_carlo
from .robustness import leave_one_axis_out, weight_scan, variant_scores
from .contrasts import load_contrasts, paired_contrasts

__version__ = "1.0.0"

__all__ = [
    "FmiConfig", "DEFAULT_AXES", "DEFAULT_DOMAINS", "AXIS_LABELS", "DEFAULT_CONFIG",
    "FmiInputs", "load_inputs", "write_template",
    "similarity", "geomean", "aggregate", "deterministic_scores", "ranks",
    "monte_carlo",
    "leave_one_axis_out", "weight_scan", "variant_scores",
    "load_contrasts", "paired_contrasts",
]
