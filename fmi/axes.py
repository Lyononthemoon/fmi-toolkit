# -*- coding: utf-8 -*-
"""Axis and domain configuration.

Default layout = the six-axis / two-domain scheme of the reference
implementation (FMI v3):

  texture domain : H  (TPA hardness)
                   C  (TPA cohesiveness)
  cooking domain : U  (color-transition uniformity, Hpix @ 20 min)
                   BI (browning index @ 20 min)
                   y0 (rapid-phase loss amplitude, first-order fit)
                   CL (total cooking loss)

The reference sample (default "PBF") defines similarity; it never
enters the ranking.
"""
from typing import Dict, List, Optional

DEFAULT_AXES: List[str] = ["H", "C", "U", "BI", "y0", "CL"]

DEFAULT_DOMAINS: Dict[str, List[str]] = {
    "texture": ["H", "C"],
    "cooking": ["U", "BI", "y0", "CL"],
}

AXIS_LABELS: Dict[str, str] = {
    "H": "hardness (TPA)",
    "C": "cohesiveness (TPA)",
    "U": "color-transition uniformity (Hpix, 20 min)",
    "BI": "browning index (20 min)",
    "y0": "rapid-phase loss amplitude y0 (first-order fit)",
    "CL": "total cooking loss",
}


class FmiConfig(object):
    """Axis set + domain partition + reference sample name.

    Every axis must belong to exactly one domain; domain insertion
    order is preserved and defines aggregation order (irrelevant
    mathematically, but keeps outputs stable).
    """

    def __init__(self, axes: Optional[List[str]] = None,
                 domains: Optional[Dict[str, List[str]]] = None,
                 reference: str = "PBF") -> None:
        self.axes = list(axes) if axes is not None else list(DEFAULT_AXES)
        self.domains = {d: list(a) for d, a in (domains or DEFAULT_DOMAINS).items()}
        self.reference = reference
        covered = [a for axs in self.domains.values() for a in axs]
        if sorted(covered) != sorted(self.axes):
            raise ValueError(
                "domain partition mismatch: axes %r vs domains covering %r"
                % (self.axes, covered))
        if len(set(self.axes)) != len(self.axes):
            raise ValueError("duplicate axis names: %r" % self.axes)


DEFAULT_CONFIG = FmiConfig()
