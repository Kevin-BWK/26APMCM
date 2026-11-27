# -*- coding: utf-8 -*-
"""第6步：两次运行逐项比对（同一机器/环境，干净复跑）。

比对项（对应验收清单第6步）：
  输入哈希（前/后）、代码哈希、冻结配置哈希；
  留出/注入索引 JSON 完全一致；
  开发比较表、确认炉指标、十炉汇总的数值一致（工程容限）；
  审计 CSV 逐字节一致；模型 npz 的 values/status 完全一致；
  图：plot 输入（显示网格的 NaN 位置）一致；PNG 字节不要求一致。
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[1]
R = BASE / "results" / "q1"
ORIG = {"dev": R / "run13_dev_20261127_170631",
        "conf": R / "run13_conf_20261127_170631",
        "del": R / "run13_deliver_20261127_170631"}
NEW = {"dev": R / "run14_dev_20261127_171404",
       "conf": R / "run14_conf_20261127_171404",
       "del": R / "run14_deliver_20261127_171404"}
TOL = {"abs": 1e-08, "rel": 1e-10}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def close(a, b):
    return abs(a - b) <= TOL["abs"] + TOL["rel"] * max(abs(a), abs(b))


def cmp_csv(pa, pb, key_cols=None):
    import csv
    A = list(csv.DictReader(open(pa, encoding="utf-8-sig")))
    B = list(csv.DictReader(open(pb, encoding="utf-8-sig")))
    if len(A) != len(B):
        return {"same_rows": False, "rows_a": len(A), "rows_b": len(B)}
    bad = []
    for ra, rb in zip(A, B):
        for k in ra:
            if 'elapsed' in k:      # 耗时允许变化（验收清单第6步明示）
                continue
            va, vb = ra[k], rb[k]
            try:
                fa, fb = float(va), float(vb)
                if np.isnan(fa) and np.isnan(fb):
                    ok = True
                else:
                    ok = close(fa, fb)
            except (TypeError, ValueError):
                ok = (va == vb)
            if not ok:
                bad.append((k, va, vb))
    return {"same_rows": True, "rows": len(A), "mismatch_cells": len(bad), "examples": bad[:5]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare Q1 original/repeat output folders")
    parser.add_argument("--original", type=Path)
    parser.add_argument("--repeat", type=Path)
    parser.add_argument("--hash-before", type=Path, default=R / "_step6_hashes_before.json")
    parser.add_argument("--hash-after", type=Path, default=R / "_step6_hashes_after.json")
    parser.add_argument("--output", type=Path, default=R / "step6_comparison.json")
    args = parser.parse_args()
    if (args.original is None) != (args.repeat is None):
        parser.error("--original and --repeat must be supplied together")
    original = ({k: args.original.resolve() / v for k, v in {"dev":"dev", "conf":"conf", "del":"deliver"}.items()}
                if args.original else ORIG)
    repeated = ({k: args.repeat.resolve() / v for k, v in {"dev":"dev", "conf":"conf", "del":"deliver"}.items()}
                if args.repeat else NEW)
    out = {"checks": []}

    # 1) 输入/代码/配置哈希
    hb = json.loads(args.hash_before.read_text(encoding="utf-8"))
    try:
        ha = json.loads(args.hash_after.read_text(encoding="utf-8"))
    except FileNotFoundError:
        ha = None
    out["checks"].append({"case": "inputs_unchanged",
                          "pass": bool(ha and hb["inputs"] == ha["inputs"]),
                          "detail": "before/after 输入 SHA-256 全等" if ha else "after 未生成"})
    out["checks"].append({"case": "code_unchanged",
                          "pass": bool(ha and hb["code"] == ha["code"]),
                          "detail": "运行前后代码哈希一致" if ha else "after 未生成"})

    # 2) 冻结配置哈希
    fa = original["dev"] / "q1_config_frozen.sha256"
    fb = repeated["dev"] / "q1_config_frozen.sha256"
    out["checks"].append({"case": "frozen_config_hash",
                          "pass": fa.read_text().strip() == fb.read_text().strip(),
                          "value": fa.read_text().strip()[:16]})

    # 3) 留出/注入索引
    for name in ("holdout_index.json", "injection_index.json"):
        a = json.loads((original["dev"] / name).read_text(encoding="utf-8"))
        b = json.loads((repeated["dev"] / name).read_text(encoding="utf-8"))
        out["checks"].append({"case": "index_" + name, "pass": a == b})

    # 4) 开发比较表 / 确认指标 / 十炉汇总
    out["checks"].append({"case": "dev_comparison", **cmp_csv(original["dev"] / "dev_comparison.csv",
                                                              repeated["dev"] / "dev_comparison.csv")})
    out["checks"].append({"case": "confirm_metrics", **cmp_csv(original["conf"] / "step4_metrics.csv",
                                                               repeated["conf"] / "step4_metrics.csv")})
    out["checks"].append({"case": "heat_summary", **cmp_csv(original["del"] / "heat_summary.csv",
                                                            repeated["del"] / "heat_summary.csv")})

    # 5) 审计 CSV 逐字节
    out["checks"].append({"case": "quality_audit_bytes",
                          "pass": sha(original["del"] / "quality_audit.csv") == sha(repeated["del"] / "quality_audit.csv"),
                          "rows": 82064})

    # 6) 模型 npz values/status
    model_ok = True
    for k in range(1, 11):
        a = np.load(original["del"] / ("heat%02d_S1_model.npz" % k))
        b = np.load(repeated["del"] / ("heat%02d_S1_model.npz" % k))
        same = (np.array_equal(a["status"], b["status"]) and
                np.allclose(a["values"], b["values"], rtol=0, atol=0, equal_nan=True) and
                np.array_equal(a["wav"], b["wav"]) and np.array_equal(a["times"], b["times"]))
        model_ok &= bool(same)
    out["checks"].append({"case": "models_bitwise", "pass": bool(model_ok)})

    # 7) 图：plot 输入（NaN 位置与网格）一致
    ia = json.loads((original["del"] / "figure_inspection.json").read_text(encoding="utf-8"))
    ib = json.loads((repeated["del"] / "figure_inspection.json").read_text(encoding="utf-8"))
    grids_ok = all(x["grid"] == y["grid"] and close(x["nan_frac"], y["nan_frac"])
                   and x.get("quads_drawn") == y.get("quads_drawn")
                   for x, y in zip(ia["checks"], ib["checks"]))
    out["checks"].append({"case": "figure_plot_inputs", "pass": bool(grids_ok),
                          "note": "显示网格、NaN 占比、已绘面片数一致；PNG 字节不要求一致"})
    ta = json.loads((original["del"] / "figure_model_consistency.json").read_text(encoding="utf-8"))
    tb = json.loads((repeated["del"] / "figure_model_consistency.json").read_text(encoding="utf-8"))
    topo_ok = (ta["all_pass"] and tb["all_pass"] and
               all(x["quads_drawn"] == y["quads_drawn"] and x["nan_nodes"] == y["nan_nodes"]
                   for x, y in zip(ta["rows"], tb["rows"])))
    out["checks"].append({"case": "figure_topology", "pass": bool(topo_ok),
                          "note": "跨洞面片=0、饱和被连面=0、逐炉已绘面片/NaN 一致"})

    # 8) 汇总数值
    for tag, f in (("dev", "step3_summary.json"), ("conf", "step4_summary.json"), ("del", "step5_summary.json")):
        a = json.loads((original[tag] / f).read_text(encoding="utf-8"))
        b = json.loads((repeated[tag] / f).read_text(encoding="utf-8"))
        if tag == "dev":
            ok = (a["chosen"] == b["chosen"])
        elif tag == "conf":
            ok = a["per_type"].keys() == b["per_type"].keys()
            for k, va in a["per_type"].items():
                for fld in ("nMAE_pct", "cover"):
                    x, y = va[fld], b["per_type"][k][fld]
                    ok = ok and ((np.isnan(x) and np.isnan(y)) or close(x, y))
                for fld in ("n_total", "n_sat", "n_eval", "n_fail"):
                    ok = ok and va[fld] == b["per_type"][k][fld]
        else:
            ok = (a["audit_rows"] == b["audit_rows"])
        out["checks"].append({"case": "summary_" + f, "pass": bool(ok)})

    out["all_pass"] = all(c.get("pass", c.get("mismatch_cells", 1) == 0) for c in out["checks"])
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    for c in out["checks"]:
        flag = "PASS" if c.get("pass", c.get("mismatch_cells", 1) == 0) else "FAIL"
        print("[%s] %-26s %s" % (flag, c["case"], {k: v for k, v in c.items() if k != "case"}))
    print("\n复跑比对:", "PASS" if out["all_pass"] else "FAIL")
    return 0 if out["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
