# -*- coding: utf-8 -*-
"""Command line interface.

    py -3 -m fmi INPUTS.csv [-o OUT.xlsx] [--contrasts PAIRS.csv]
        [--reference NAME] [--n 10000] [--seed 42] [--no-mc]
    py -3 -m fmi --template [DIR]        # write blank input templates
"""
import argparse
import os
import sys

from .axes import FmiConfig
from .inputs import load_inputs, write_template
from .core import deterministic_scores, ranks
from .mc import monte_carlo
from .robustness import leave_one_axis_out, weight_scan, variant_scores
from .contrasts import load_contrasts, paired_contrasts
from . import __version__


def _print_scores(det, cfg, rk):
    dom_names = list(cfg.domains)
    hdr = ["sample"] + cfg.axes + [" | " + d for d in dom_names] + ["FMI", "rank"]
    print("%-10s" % hdr[0] + "".join("%8s" % h for h in hdr[1:]))
    for s in sorted(det, key=lambda x: -det[x]["FMI"]):
        rec = det[s]
        print("%-10s" % s + "".join("%8.3f" % rec[a] for a in cfg.axes)
              + "".join("%8.3f" % rec["domain_" + d] for d in dom_names)
              + "%8.4f%6d" % (rec["FMI"], rk[s]))


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="fmi", description="Multi-dimensional fat-mimetic index toolkit v%s" % __version__)
    ap.add_argument("inputs", nargs="?", help="inputs table (.csv or .xlsx)")
    ap.add_argument("-o", "--out", default=None,
                    help="report path (.xlsx, or .csv to force CSV output)")
    ap.add_argument("--contrasts", default=None,
                    help="contrast pairs table (a, b, label)")
    ap.add_argument("--reference", default=None,
                    help="reference sample name (default PBF)")
    ap.add_argument("--n", type=int, default=10000, help="Monte Carlo draws")
    ap.add_argument("--seed", type=int, default=42, help="Monte Carlo seed")
    ap.add_argument("--no-mc", action="store_true", help="skip Monte Carlo")
    ap.add_argument("--template", nargs="?", const=".", default=None, metavar="DIR",
                    help="write blank templates into DIR and exit")
    args = ap.parse_args(argv)

    if args.template is not None:
        p1, p2 = write_template(args.template)
        print("templates written:\n  %s\n  %s" % (p1, p2))
        return 0
    if not args.inputs:
        ap.error("INPUTS.csv is required (or use --template)")

    cfg = FmiConfig(reference=args.reference or "PBF")
    inp = load_inputs(args.inputs, cfg)
    det = deterministic_scores(inp, cfg)
    rk = ranks(det)

    print("== deterministic scores (reference = %s) ==" % cfg.reference)
    _print_scores(det, cfg, rk)

    mc = None
    if not args.no_mc:
        mc = monte_carlo(inp, cfg, n=args.n, seed=args.seed)
        print("\n== Monte Carlo (n=%d, seed=%d) ==" % (args.n, args.seed))
        print("%-8s %10s %8s %22s %9s %9s" % ("sample", "FMI mean", "SD",
                                              "95% CI", "P(rank1)", "P(<=2)"))
        for s in sorted(inp.samples, key=lambda x: -mc["per_sample"][x]["mean"]):
            st = mc["per_sample"][s]
            print("%-8s %10.4f %8.4f [%6.4f, %6.4f] %9.1f%% %9.1f%%"
                  % (s, st["mean"], st["sd"], st["ci_low"], st["ci_high"],
                     100 * st["p_rank1"], 100 * st["p_rank_le2"]))
        bd = mc["band"]
        print("%-8s %10.4f %8.4f [%6.4f, %6.4f]  <- %s self-comparison band"
              % ("REF", bd["mean"], bd["sd"], bd["ci_low"], bd["ci_high"], cfg.reference))

    loo = leave_one_axis_out(inp, cfg)
    wscan = weight_scan(inp, cfg)
    contrasts = None
    if args.contrasts:
        contrasts = paired_contrasts(det, cfg, load_contrasts(args.contrasts))
        print("\n== paired contrasts (a - b) ==")
        for rec in contrasts:
            print("  %-14s %-18s dFMI %+.4f" % ("%s - %s" % (rec["a"], rec["b"]),
                                                rec["label"], rec["dFMI"]))

    variants = {name: variant_scores(inp, name, cfg) for name in inp.variants}
    for name, v in variants.items():
        print("\n== variant %r (replaced: %s) ==" % (name, ", ".join(v["replaced_axes"])))
        _print_scores(v["scores"], cfg, ranks(v["scores"]))

    if args.out:
        from .report import write_report
        p = write_report(args.out, inp, cfg, det, mc, loo, wscan, contrasts, variants)
        print("\nreport -> %s" % os.path.abspath(p))
    else:
        print("\n(no -o given: nothing written; re-run with -o out.xlsx to save)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
