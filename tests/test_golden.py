# -*- coding: utf-8 -*-
"""Golden test: replay the reference (Droplet_control) data set through the
toolkit and reproduce its published numbers bit-for-bit, including the
seeded Monte Carlo (n=10^4, seed=42), leave-one-axis-out, domain-weight
scan, paired contrasts and the Hrad metric-substitution variant.

Run:  py -3 -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fmi
from fmi import (FmiConfig, load_inputs, deterministic_scores, ranks,
                 monte_carlo, leave_one_axis_out, weight_scan, variant_scores)
from fmi.contrasts import load_contrasts, paired_contrasts

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "fmi", "data")

# ---- reference values (source: Droplet_control TableS1-S6_FMI.xlsx) ----
FMI_DET = {  # main-text Table 5
    "2S8A": 0.685038404624843, "2C8A": 0.6751464397430965,
    "2C8AC": 0.6590478443921475, "2S8AC": 0.634966832154268,
    "8C2A": 0.43129622367404624, "8S2A": 0.3899744591726101,
}
TEX_2S8A = 0.7389495930034741

MC = {  # Table S2 (mean, sd, ci_low, ci_high, p_rank1, p_rank_le2)
    "2S8A":  (0.666831212373043, 0.0285416872000778, 0.609847053952755, 0.7207658143836112, 0.373, 0.7416),
    "2C8A":  (0.661798318835897, 0.03784518357290687, 0.5856165205981485, 0.7323502733873206, 0.3059, 0.631),
    "2C8AC": (0.6474172672159481, 0.05926551856214905, 0.5338153180023334, 0.7469676105926759, 0.275, 0.453),
    "2S8AC": (0.633349783699096, 0.03591965210580449, 0.5619597541370882, 0.7026471066980603, 0.0461, 0.1744),
    "8C2A":  (0.4217179160258872, 0.02340253575843394, 0.3749301252877984, 0.4659636257909344, 0.0, 0.0),
    "8S2A":  (0.372370641446753, 0.05148549550995139, 0.2738591983144973, 0.4535285255453086, 0.0, 0.0),
}
MC_BAND = (0.8967995462531235, 0.03929440587765963, 0.8156693426721456, 0.9579687408332451)
MC_PAIRWISE = {
    ("2S8A", "2C8A"): 0.5615, ("2C8A", "2C8AC"): 0.5852,
    ("2C8AC", "2S8AC"): 0.6377, ("2S8A", "2C8AC"): 0.6372,
    ("2S8A", "2S8AC"): 0.8516, ("2C8A", "2S8AC"): 0.7924,
    ("8C2A", "8S2A"): 0.8649, ("2C8A", "8C2A"): 1.0,
    ("2S8A", "8S2A"): 1.0, ("2C8AC", "8C2A"): 0.9981,
}

LOO = {  # Table S3
    "H":  (0.6375287644704658, 0.7085310813164776, 0.7367388874791735, 0.6167480401315046, 0.702770563087974, 0.6783691116066605),
    "C":  (0.2917773172321079, 0.6433348192020635, 0.5895495250482683, 0.2465838055594677, 0.6677536602400421, 0.5943414448531145),
    "U":  (0.3895330728597693, 0.6462953055815835, 0.6703971929360778, 0.3547032229457273, 0.6380387290999163, 0.646692243812208),
    "BI": (0.5000902964169779, 0.76826544117539, 0.6761783188455787, 0.4654608640050044, 0.7863986400264555, 0.6952522612227323),
    "y0": (0.4448605309995592, 0.6467299925976406, 0.6317779366502551, 0.3625026493248545, 0.6550512910528017, 0.5888949392908205),
    "CL": (0.3992877458235092, 0.6470332904819703, 0.6587337150765447, 0.3864427526029931, 0.6700305061658112, 0.6139404902253897),
}
LOO_ORDER = ["8C2A", "2C8A", "2C8AC", "8S2A", "2S8A", "2S8AC"]

WSCAN = [  # Table S4 (w, values in LOO_ORDER)
    (0.25, (0.4571, 0.6615, 0.6912, 0.4509, 0.6596, 0.6141)),
    (0.3,  (0.4518, 0.6642, 0.6847, 0.438, 0.6646, 0.6182)),
    (0.4,  (0.4414, 0.6697, 0.6717, 0.4133, 0.6747, 0.6265)),
    (0.5,  (0.4313, 0.6751, 0.659, 0.39, 0.685, 0.635)),
    (0.6,  (0.4214, 0.6807, 0.6466, 0.368, 0.6955, 0.6435)),
    (0.7,  (0.4117, 0.6862, 0.6344, 0.3472, 0.7061, 0.6522)),
    (0.75, (0.407, 0.689, 0.6284, 0.3373, 0.7115, 0.6566)),
    ("equal", (0.4483, 0.666, 0.6803, 0.4296, 0.668, 0.621)),
]

CONTRAST_D_FMI = [  # Table S5, order of example_contrasts.csv
    0.04132176450143615, -0.009891964881746484, 0.024081012237879507,
    -0.24385021606905027, -0.2950639454522329, 0.01609859535094904,
    0.05007157247057503,
]

HRAD_FMI = {  # Table S6
    "8C2A": 0.4354473735097617, "2C8A": 0.6594427436102251,
    "2C8AC": 0.638231033553332, "8S2A": 0.3642297789076408,
    "2S8A": 0.6547268705787765, "2S8AC": 0.609274707020198,
}


def _load():
    cfg = FmiConfig()
    return cfg, load_inputs(os.path.join(DATA, "example_droplet_control.csv"), cfg)


class TestDeterministic(unittest.TestCase):
    def test_scores(self):
        cfg, inp = _load()
        self.assertEqual(inp.samples, LOO_ORDER)
        det = deterministic_scores(inp, cfg)
        for s, v in FMI_DET.items():
            self.assertAlmostEqual(det[s]["FMI"], v, delta=1e-9, msg=s)
        self.assertAlmostEqual(det["2S8A"]["domain_texture"], TEX_2S8A, delta=1e-9)
        rk = ranks(det)
        self.assertEqual([s for s, _ in sorted(rk.items(), key=lambda kv: kv[1])],
                         ["2S8A", "2C8A", "2C8AC", "2S8AC", "8C2A", "8S2A"])


class TestMonteCarlo(unittest.TestCase):
    def test_mc_bitwise(self):
        cfg, inp = _load()
        mc = monte_carlo(inp, cfg, n=10000, seed=42,
                         pairs=list(MC_PAIRWISE))
        for s, (m, sd, lo, hi, p1, p2) in MC.items():
            st = mc["per_sample"][s]
            self.assertAlmostEqual(st["mean"], m, delta=1e-9, msg=s)
            self.assertAlmostEqual(st["sd"], sd, delta=1e-9, msg=s)
            self.assertAlmostEqual(st["ci_low"], lo, delta=1e-9, msg=s)
            self.assertAlmostEqual(st["ci_high"], hi, delta=1e-9, msg=s)
            self.assertAlmostEqual(st["p_rank1"], p1, delta=1e-9, msg=s)
            self.assertAlmostEqual(st["p_rank_le2"], p2, delta=1e-9, msg=s)
        b = mc["band"]
        self.assertAlmostEqual(b["mean"], MC_BAND[0], delta=1e-9)
        self.assertAlmostEqual(b["sd"], MC_BAND[1], delta=1e-9)
        self.assertAlmostEqual(b["ci_low"], MC_BAND[2], delta=1e-9)
        self.assertAlmostEqual(b["ci_high"], MC_BAND[3], delta=1e-9)
        for (a, bb), p in MC_PAIRWISE.items():
            self.assertAlmostEqual(mc["pairwise"][(a, bb)], p, delta=1e-12,
                                   msg="%s>%s" % (a, bb))


class TestRobustness(unittest.TestCase):
    def test_loo(self):
        cfg, inp = _load()
        loo = leave_one_axis_out(inp, cfg)
        for drop, vals in LOO.items():
            for s, v in zip(LOO_ORDER, vals):
                self.assertAlmostEqual(loo[drop][s], v, delta=1e-9,
                                       msg="drop %s, %s" % (drop, s))

    def test_weight_scan(self):
        cfg, inp = _load()
        ws = weight_scan(inp, cfg)
        for w, vals in WSCAN:
            block = ws["equal_axis"] if w == "equal" else ws["weights"][w]
            for s, v in zip(LOO_ORDER, vals):
                self.assertAlmostEqual(block[s], v, delta=6e-5,
                                       msg="w=%s, %s" % (w, s))

    def test_hrad_variant(self):
        cfg, inp = _load()
        v = variant_scores(inp, "Hrad", cfg)
        self.assertEqual(v["replaced_axes"], ["U"])
        for s, val in HRAD_FMI.items():
            self.assertAlmostEqual(v["scores"][s]["FMI"], val, delta=1e-9, msg=s)
        top4 = set(sorted(v["scores"], key=lambda x: -v["scores"][x]["FMI"])[:4])
        self.assertEqual(top4, {"2C8A", "2C8AC", "2S8A", "2S8AC"})


class TestContrasts(unittest.TestCase):
    def test_panel_b(self):
        cfg, inp = _load()
        det = deterministic_scores(inp, cfg)
        pairs = load_contrasts(os.path.join(DATA, "example_contrasts.csv"))
        rows = paired_contrasts(det, cfg, pairs)
        for rec, d in zip(rows, CONTRAST_D_FMI):
            self.assertAlmostEqual(rec["dFMI"], d, delta=1e-12,
                                   msg="%s - %s" % (rec["a"], rec["b"]))


class TestReportAndCli(unittest.TestCase):
    def test_report_xlsx(self):
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            self.skipTest("openpyxl not installed")
        import tempfile
        cfg, inp = _load()
        det = deterministic_scores(inp, cfg)
        mc = monte_carlo(inp, cfg, n=10000, seed=42)
        loo = leave_one_axis_out(inp, cfg)
        ws = weight_scan(inp, cfg)
        v = variant_scores(inp, "Hrad", cfg)
        from fmi.report import write_report
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "out.xlsx")
            write_report(p, inp, cfg, det, mc, loo, ws, None, {"Hrad": v})
            wb = openpyxl.load_workbook(p)
            self.assertTrue(all(s in wb.sheetnames for s in
                                ("Inputs", "Scores", "MonteCarlo", "LOO",
                                 "weight_scan", "Variants", "README")))

    def test_cli_smoke(self):
        from fmi.__main__ import main
        with tempfile.TemporaryDirectory() as td:
            rc = main([os.path.join(DATA, "example_droplet_control.csv"),
                       "--contrasts", os.path.join(DATA, "example_contrasts.csv"),
                       "-o", os.path.join(td, "out.xlsx")])
            self.assertEqual(rc, 0)


class TestInputValidation(unittest.TestCase):
    def test_rejects_unknown_column(self):
        import tempfile
        bad = "sample,H_M,H_SD,C_M,C_SD,U_M,U_SD,BI_M,BI_SD,y0_M,y0_SD,CL_M,CL_SD,typo\nPBF,1,1,1,1,1,1,1,1,1,1,1,1,x\n"
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "bad.csv")
            with open(p, "w", encoding="utf-8") as f:
                f.write(bad)
            with self.assertRaises(ValueError):
                load_inputs(p, FmiConfig())

    def test_template_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            from fmi.inputs import write_template
            p1, p2 = write_template(td)
            self.assertTrue(os.path.exists(p1) and os.path.exists(p2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
