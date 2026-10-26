# -*- coding: utf-8 -*-
"""Paired contrasts: factor attribution on axis/domain/FMI differences.

A contrast file lists design-variable pairs (a, b, label); each row is
score(a) - score(b) on every axis, both domains and FMI -- "which
design variable moves which axis".
"""
from typing import Dict, List, Sequence, Tuple


def load_contrasts(path):
    # type: (str) -> List[Tuple[str, str, str]]
    import csv
    pairs = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            a = (row.get("a") or "").strip()
            b = (row.get("b") or "").strip()
            label = (row.get("label") or "").strip()
            if not a or not b:
                raise ValueError("contrast row %d: need non-empty 'a' and 'b'" % i)
            pairs.append((a, b, label))
    if not pairs:
        raise ValueError("no contrasts found in %s" % path)
    return pairs


def paired_contrasts(det, cfg, pairs):
    # type: (Dict, object, Sequence[Tuple[str, str, str]]) -> List[Dict]
    rows = []
    for a, b, label in pairs:
        if a not in det or b not in det:
            raise KeyError("contrast (%r, %r): sample not in inputs" % (a, b))
        da, db = det[a], det[b]
        rec = {"a": a, "b": b, "label": label}
        for ax in cfg.axes:
            rec["dS_" + ax] = da[ax] - db[ax]
        for d in cfg.domains:
            rec["d_" + d] = da["domain_" + d] - db["domain_" + d]
        rec["dFMI"] = da["FMI"] - db["FMI"]
        rows.append(rec)
    return rows
