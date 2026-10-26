# -*- coding: utf-8 -*-
"""Input table loading and validation.

Accepted layout (CSV, or first sheet of an .xlsx): one row per sample
plus one row for the reference sample.  Columns:

    sample, <axis>_M, <axis>_SD, ...          (required, per axis)

    <axis>_R0                                 (optional) anchored ratio
        override for that axis: the score uses this sample/reference
        ratio directly instead of M/M(reference).  The reference
        implementation anchored the two texture axes this way.

    <axis>__<variant>_M, <axis>__<variant>_SD (optional) alternative-
        metric columns for substitution robustness (e.g. U__Hrad_* re-
        scores the U axis with the gloss-robust radial-profile metric).

Row order matters for exact Monte Carlo replay: non-reference rows are
iterated in file order.
"""
import csv
import os
from typing import Dict, List, Optional, Tuple

from .axes import FmiConfig


class FmiInputs(object):
    """Validated inputs: means/SDs per (axis, sample), optional anchors
    and variant metric blocks."""

    def __init__(self, samples, reference, cfg, mean_sd,
                 anchors=None, variants=None):
        # type: (List[str], str, FmiConfig, Dict[Tuple[str,str], Tuple[float,float]], Dict, Dict) -> None
        self.samples = list(samples)
        self.reference = reference
        self.cfg = cfg
        self.mean_sd = mean_sd
        self.anchors = anchors or {}
        self.variants = variants or {}
        self._validate()

    # ---------- validation ----------
    def _validate(self):
        all_samples = self.samples + [self.reference]
        if len(set(all_samples)) != len(all_samples):
            raise ValueError("duplicate sample names (the reference counts as a sample)")
        if not self.samples:
            raise ValueError("no non-reference samples found")
        for a in self.cfg.axes:
            for s in all_samples:
                key = (a, s)
                if key not in self.mean_sd:
                    raise ValueError("missing M/SD for axis %r, sample %r" % (a, s))
                m, sd = self.mean_sd[key]
                if sd < 0:
                    raise ValueError("negative SD for axis %r, sample %r" % (a, s))
                if m <= 0:
                    raise ValueError("non-positive mean for axis %r, sample %r "
                                     "(ratios and multiplicative noise require M > 0)"
                                     % (a, s))
        for (a, s), r in self.anchors.items():
            if r <= 0:
                raise ValueError("non-positive anchor ratio for axis %r, sample %r" % (a, s))
        for name, block in self.variants.items():
            for (a, s) in block:
                if s not in all_samples or a not in self.cfg.axes:
                    raise ValueError("variant %r references unknown axis/sample %r" % (name, (a, s)))

    # ---------- accessors ----------
    def mean(self, axis, sample):
        return self.mean_sd[(axis, sample)][0]

    def sd(self, axis, sample):
        return self.mean_sd[(axis, sample)][1]

    def ratio(self, axis, sample):
        """Anchored ratio if provided, else M(sample)/M(reference)."""
        r0 = self.anchors.get((axis, sample))
        if r0 is not None:
            return r0
        return self.mean(axis, sample) / self.mean(axis, self.reference)

    def with_axis_values(self, axis, values):
        """Copy with `values` = {sample: (M, SD)} replacing one axis
        (any anchor on that axis is cleared -- variant metrics score on
        their own M/M(reference) ratio)."""
        ms = dict(self.mean_sd)
        an = {k: v for k, v in self.anchors.items() if k[0] != axis}
        for s in self.samples + [self.reference]:
            ms[(axis, s)] = values[s]
        return FmiInputs(self.samples, self.reference, self.cfg, ms, an, self.variants)


# ---------------------------------------------------------------- reading

def _read_rows(path):
    """Return (header, rows) from a CSV or the first sheet of an xlsx."""
    ext = os.path.splitext(str(path))[1].lower()
    if ext == ".xlsx":
        try:
            import openpyxl
        except ImportError:
            raise ImportError("reading .xlsx needs openpyxl (pip install openpyxl); "
                              "or export the sheet to CSV")
        wb = openpyxl.load_workbook(path, read_only=True, values_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
        rows = [r for r in rows if any(v is not None and str(v).strip() != "" for v in r)]
        if not rows:
            raise ValueError("empty table: %s" % path)
        header = [str(v).strip() if v is not None else "" for v in rows[0]]
        return header, rows[1:]
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rdr = csv.reader(f)
        rows = [r for r in rdr if any(c.strip() for c in r)]
    if not rows:
        raise ValueError("empty table: %s" % path)
    header = [c.strip() for c in rows[0]]
    return header, rows[1:]


def _variant_col(name, cfg):
    """Return (axis, variant, kind) for '<axis>__<variant>_M|_SD' or None."""
    for suffix, kind in (("_M", "M"), ("_SD", "SD")):
        if name.endswith(suffix):
            stem = name[: -len(suffix)]
            if "__" in stem:
                axis, variant = stem.split("__", 1)
                if axis in cfg.axes:
                    return axis, variant, kind
    return None


def load_inputs(path, cfg=None, reference=None):
    # type: (str, Optional[FmiConfig], Optional[str]) -> FmiInputs
    cfg = cfg or FmiConfig()
    reference = reference or cfg.reference
    header, rows = _read_rows(path)
    col = {}
    for i, name in enumerate(header):
        if name == "":
            continue
        if name in col:
            raise ValueError("duplicate column %r" % name)
        col[name] = i

    if "sample" not in col:
        raise ValueError("missing required column 'sample'")
    for a in cfg.axes:
        for suffix in ("_M", "_SD"):
            if a + suffix not in col:
                raise ValueError("missing required column %r (axis %r)" % (a + suffix, a))
    axis_cols = {a + s for a in cfg.axes for s in ("_M", "_SD")}
    for name in col:
        if name == "sample" or name in axis_cols:
            continue
        if name.endswith("_R0") and name[:-3] in cfg.axes:
            continue
        if _variant_col(name, cfg) is not None:
            continue
        raise ValueError("unknown column %r -- expected sample, <axis>_M/_SD, "
                         "<axis>_R0 (anchored ratio) or <axis>__<variant>_M/_SD" % name)

    samples, mean_sd, anchors, variants = [], {}, {}, {}
    ref_row = None
    for ri, row in enumerate(rows, start=2):
        def cell(name):
            i = col[name]
            v = row[i] if i < len(row) else None
            if v is None or str(v).strip() == "":
                return None
            try:
                return float(v)
            except ValueError:
                raise ValueError("row %d, column %r: %r is not a number" % (ri, name, v))
        name = str(row[col["sample"]]).strip()
        if not name:
            continue
        if name == reference:
            ref_row = name
        else:
            samples.append(name)
        for a in cfg.axes:
            m = cell(a + "_M")
            sd = cell(a + "_SD")
            if m is None or sd is None:
                raise ValueError("row %d (%s): empty M/SD for axis %r" % (ri, name, a))
            mean_sd[(a, name)] = (m, sd)
            r0 = cell(a + "_R0") if (a + "_R0") in col else None
            if r0 is not None:
                anchors[(a, name)] = r0
        for cname, i in col.items():
            vc = _variant_col(cname, cfg)
            if vc is None:
                continue
            axis, variant, kind = vc
            v = cell(cname)
            if v is None:
                continue
            variants.setdefault(variant, {}).setdefault((axis, name), [None, None])
            variants[variant][(axis, name)][0 if kind == "M" else 1] = v

    if ref_row is None:
        raise ValueError("reference row %r not found in %s" % (reference, path))
    for variant, block in variants.items():
        for key, pair in list(block.items()):
            if pair[0] is None or pair[1] is None:
                raise ValueError("variant %r: need both _M and _SD for axis %r, sample %r"
                                 % (variant, key[0], key[1]))
            block[key] = tuple(pair)

    return FmiInputs(samples, reference, cfg, mean_sd, anchors, variants)


# ---------------------------------------------------------------- template

def write_template(directory, cfg=None, reference=None):
    """Write inputs_template.csv + contrasts_template.csv into `directory`."""
    cfg = cfg or FmiConfig()
    reference = reference or cfg.reference
    os.makedirs(directory, exist_ok=True)
    cols = ["sample"] + sum([[a + "_M", a + "_SD"] for a in cfg.axes], [])
    p1 = os.path.join(directory, "inputs_template.csv")
    with open(p1, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(cols)
        csv.writer(f).writerow([reference] + [""] * (len(cols) - 1))
    p2 = os.path.join(directory, "contrasts_template.csv")
    with open(p2, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(["a", "b", "label"])
    return p1, p2
