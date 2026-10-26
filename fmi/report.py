# -*- coding: utf-8 -*-
"""Report writer: one xlsx workbook (openpyxl) or a set of CSVs.

Sheets: Inputs / Scores / MonteCarlo / LOO / weight_scan / Contrasts /
Variants / README.  All values are static (the Monte Carlo cannot be
replayed inside Excel; change inputs and re-run the tool instead).
"""
from .core import ranks

SHEETS = ["Inputs", "Scores", "MonteCarlo", "LOO", "weight_scan",
          "Contrasts", "Variants", "README"]


def _fmt(v, nd=4):
    return round(v, nd) if isinstance(v, float) else v


def write_report(path, inp, cfg, det, mc=None, loo=None, wscan=None,
                 contrasts=None, variants=None):
    """Write the full report.  `path` ending in .csv (or openpyxl
    missing) falls back to one CSV per sheet next to `path`."""
    try:
        import openpyxl
    except ImportError:
        openpyxl = None
    base = str(path)
    use_xlsx = openpyxl is not None and not base.lower().endswith(".csv")
    if use_xlsx:
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        sheets = {}
        for name in SHEETS:
            sheets[name] = wb.create_sheet(name)
        _fill(sheets, inp, cfg, det, mc, loo, wscan, contrasts, variants)
        wb.save(base)
        return base
    import csv
    import os
    outdir = os.path.splitext(base)[0] + "_sheets"
    os.makedirs(outdir, exist_ok=True)
    buf = {}
    for name in SHEETS:
        buf[name] = []
    _fill(buf, inp, cfg, det, mc, loo, wscan, contrasts, variants)
    written = []
    for name, rows in buf.items():
        if not rows:
            continue
        p = os.path.join(outdir, name + ".csv")
        with open(p, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(rows)
        written.append(p)
    return outdir


def _fill(target, inp, cfg, det, mc, loo, wscan, contrasts, variants):
    # target maps sheet name -> openpyxl worksheet or list (both .append)
    def put(name, row):
        target[name].append([_fmt(v) for v in row])

    # ---- Inputs ----
    put("Inputs", ["Inputs (M, SD per axis; anchors and variants listed below)"])
    put("Inputs", ["sample"]
        + sum([[a + "_M", a + "_SD"] for a in cfg.axes], []))
    for s in [inp.reference] + inp.samples:
        row = [s]
        for a in cfg.axes:
            m, sd = inp.mean_sd[(a, s)]
            row += [m, sd]
        put("Inputs", row)
    anchored = [(a, s) for (a, s) in sorted(inp.anchors) if s != inp.reference]
    if anchored:
        put("Inputs", [])
        put("Inputs", ["anchored ratios (axis, sample -> r0)"])
        for (a, s) in anchored:
            put("Inputs", [a, s, inp.anchors[(a, s)]])

    # ---- Scores ----
    dom_names = list(cfg.domains)
    put("Scores", ["PBF-similarity scores S = min(r, 1/r); domains and FMI are "
                   "geometric means; reference is self-similar (S = 1) and is "
                   "listed for reference only -- it does not enter the ranking."])
    put("Scores", ["sample"] + ["S_" + a for a in cfg.axes]
        + ["domain_" + d for d in dom_names] + ["FMI", "rank"])
    rk = ranks(det)
    for s in inp.samples:
        rec = det[s]
        put("Scores", [s] + [rec[a] for a in cfg.axes]
            + [rec["domain_" + d] for d in dom_names] + [rec["FMI"], rk[s]])
    put("Scores", [inp.reference + " (self = 1 by construction)"]
        + [1] * (len(cfg.axes) + len(dom_names) + 1) + [""])

    # ---- MonteCarlo ----
    if mc is not None:
        put("MonteCarlo", ["Monte Carlo %g draws, seed %d; multiplicative "
                           "perturbation CV = SD/M; shared reference-denominator "
                           "draws per axis; percentile 95%% CI."
                           % (mc["n"], mc["seed"])])
        put("MonteCarlo", ["sample", "FMI mean", "SD", "CI low", "CI high",
                           "P(rank 1)", "P(rank<=2)"])
        for s in sorted(inp.samples, key=lambda x: -mc["per_sample"][x]["mean"]):
            st = mc["per_sample"][s]
            put("MonteCarlo", [s, st["mean"], st["sd"], st["ci_low"],
                               st["ci_high"], st["p_rank1"], st["p_rank_le2"]])
        bd = mc["band"]
        put("MonteCarlo", [inp.reference + " self-comparison (reference band)",
                           bd["mean"], bd["sd"], bd["ci_low"], bd["ci_high"]])
        put("MonteCarlo", [])
        put("MonteCarlo", ["Pairwise P(FMI_a > FMI_b):"])
        for (a, b), p in mc["pairwise"].items():
            put("MonteCarlo", ["P(%s > %s)" % (a, b), p])

    # ---- LOO ----
    if loo is not None:
        put("LOO", ["Leave-one-axis-out (deterministic; a domain emptied "
                    "falls back to the surviving domain alone)"])
        put("LOO", ["dropped axis"] + inp.samples)
        for drop, row in loo.items():
            put("LOO", [drop] + [row[s] for s in inp.samples])

    # ---- weight_scan ----
    if wscan is not None:
        d1 = list(cfg.domains)[0]
        put("weight_scan", ["Domain-weight sensitivity: FMI(w) = %s_dom^w * "
                           "other_dom^(1-w); equal-axis = geometric mean of all "
                           "axis scores" % d1])
        put("weight_scan", ["scheme", "w_" + d1] + inp.samples)
        for w, row in wscan["weights"].items():
            put("weight_scan", ["w=%g" % w, w] + [row[s] for s in inp.samples])
        put("weight_scan", ["equal-axis", "(1/%d each)" % len(cfg.axes)]
            + [wscan["equal_axis"][s] for s in inp.samples])

    # ---- Contrasts ----
    if contrasts:
        put("Contrasts", ["Paired contrasts (a - b) on axis scores, domains, FMI"])
        cols = (["contrast", "label"] + ["dS_" + a for a in cfg.axes]
                + ["d_" + d for d in dom_names] + ["dFMI"])
        put("Contrasts", cols)
        for rec in contrasts:
            put("Contrasts", ["%s - %s" % (rec["a"], rec["b"]), rec["label"]]
                + [rec["dS_" + a] for a in cfg.axes]
                + [rec["d_" + d] for d in dom_names] + [rec["dFMI"]])

    # ---- Variants ----
    if variants:
        put("Variants", ["Metric-substitution robustness: axes re-scored from "
                         "alternative-metric columns; deterministic."])
        for name, v in variants.items():
            put("Variants", [])
            put("Variants", ["variant %r (replaced axes: %s)"
                             % (name, ", ".join(v["replaced_axes"]))])
            put("Variants", ["sample"] + ["S_" + a for a in cfg.axes]
                + ["domain_" + d for d in dom_names] + ["FMI (variant)",
                                                        "FMI (main)", "rank"])
            rk_v = ranks(v["scores"])
            for s in inp.samples:
                rec = v["scores"][s]
                put("Variants", [s] + [rec[a] for a in cfg.axes]
                    + [rec["domain_" + d] for d in dom_names]
                    + [rec["FMI"], det[s]["FMI"], rk_v[s]])

    # ---- README ----
    from . import __version__
    put("README", ["FMI toolkit v%s report" % __version__])
    put("README", ["axes: " + ", ".join("%s (%s)" % (a, d)
                                        for d, axs in cfg.domains.items()
                                        for a in axs)])
    put("README", ["reference: %s (self-similar, excluded from ranking)" % cfg.reference])
    if mc is not None:
        put("README", ["Monte Carlo: n=%d, seed=%d; shared denominator draws; "
                       "band = two independent reference draws per axis scored "
                       "against each other" % (mc["n"], mc["seed"])])
    put("README", ["scores are static values -- edit inputs and re-run; do not "
                   "expect Excel to replay the Monte Carlo"])
