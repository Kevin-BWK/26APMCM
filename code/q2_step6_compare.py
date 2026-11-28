# -*- coding: utf-8 -*-
"""Q2 复跑比对：两次交付的表、模型数组、图与反馈是否一致。"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

R = Path(r'E:\26亚太\B题正式工作\results\q2')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cmp_csv(a, b, skip=("elapsed",)):
    A = list(csv.DictReader(open(a, encoding="utf-8-sig")))
    B = list(csv.DictReader(open(b, encoding="utf-8-sig")))
    if len(A) != len(B):
        return {"same_rows": False, "a": len(A), "b": len(B), "pass": False}
    bad = 0
    for ra, rb in zip(A, B):
        for k in ra:
            if any(s in k for s in skip):
                continue
            va, vb = ra[k], rb[k]
            try:
                fa, fb = float(va), float(vb)
                ok = (np.isnan(fa) and np.isnan(fb)) or abs(fa - fb) <= 1e-8 + 1e-10 * max(abs(fa), abs(fb))
            except (TypeError, ValueError):
                ok = va == vb
            if not ok:
                bad += 1
    return {"same_rows": True, "rows": len(A), "mismatch": bad, "pass": bad == 0}


def main() -> int:
    a = R / sys.argv[1]
    b = R / sys.argv[2]
    checks = []
    for name in ("heat_summary.csv", "relations_ten.csv", "delay_ten.csv"):
        checks.append({"case": name, **cmp_csv(a / name, b / name)})
    models_ok = True
    for k in range(1, 11):
        za = np.load(a / ("heat%02d_q2.npz" % k), allow_pickle=True)
        zb = np.load(b / ("heat%02d_q2.npz" % k), allow_pickle=True)
        for key in za.files:
            if key.startswith("status_"):
                ok = np.array_equal(za[key].astype(str), zb[key].astype(str))
            else:
                va, vb = za[key], zb[key]
                ok = np.allclose(va, vb, rtol=0, atol=0, equal_nan=True)
            models_ok &= bool(ok)
    checks.append({"case": "models_allclose", "pass": bool(models_ok)})
    fig_ok = all(sha(a / "figures" / ("heat%02d_six.png" % k)) ==
                 sha(b / "figures" / ("heat%02d_six.png" % k)) for k in range(1, 11))
    checks.append({"case": "figures_byte_identical", "pass": bool(fig_ok)})
    import re as _re

    def _norm(text):
        text = text.replace(a.name, "RUN").replace(b.name, "RUN")
        text = _re.sub(r"\d{4}-\d{2}-\d{2}T[0-9:+\-.]+", "TIME", text)
        return text

    fb_ok = _norm((a / "Q2_FEEDBACK.md").read_text(encoding="utf-8")) == \
            _norm((b / "Q2_FEEDBACK.md").read_text(encoding="utf-8"))
    checks.append({"case": "feedback_text", "pass": bool(fb_ok)})
    out = {"a": a.name, "b": b.name, "checks": checks,
           "all_pass": all(c["pass"] for c in checks)}
    (R / "q2_repro_compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print("[%s] %-24s %s" % ("PASS" if c["pass"] else "FAIL", c["case"],
                                 {k: v for k, v in c.items() if k not in ("case", "pass")}))
    print("\n复跑比对:", "PASS" if out["all_pass"] else "FAIL")
    return 0 if out["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
