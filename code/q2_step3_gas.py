# -*- coding: utf-8 -*-
"""Q2 第3步：烟气零段审计、检测修复、连续化与 PCHIP 对照（dev）。

验收：
  A 零段分类计数与段数一致；审计表逐段可查
  B 修复只发生在"确认且两侧原始支撑"处；支撑索引齐全
  C 可用结点无 NaN；可用率、段数、最长缺口可复算
  D 分段线性积分可加性 ≤1e-12；与 PCHIP 段积分差异逐炉记录
  E dev 四炉遮挡对照：线性 vs PCHIP 的恢复 MAE（不预设优劣）
用法：python code/q2_step3_gas.py --output results/q2/<run_id>
"""
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q2_gas as G  # noqa: E402
import q2_io  # noqa: E402
import q2_rules as R  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    cfg = R.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()
    dt = cfg["data"]["dt"]

    summary_rows, zero_rows, repair_rows, dev_rows = [], [], [], []
    checks = []

    for heat in q2_io.FILES:
        d = q2_io.read_tail(heat)
        for tag in ("co2", "co"):
            g = d[tag]
            res = G.process_gas(g, cfg)
            usable = res["usable"]
            segs = G.segments(usable)
            n = len(g)
            # A/B 审计
            for z in res["zero_info"]:
                zero_rows.append([heat, tag, z["start"] * dt, z["end"] * dt, z["length"],
                                  z["class"], round(z["r_k"], 4), round(z["median_left"], 4),
                                  round(z["median_right"], 4), "kept_nominal"])
            for k, (a, b) in res["support"].items():
                repair_rows.append([heat, tag, k * dt, round(float(g[k]), 6),
                                    round(float(res["filled"][k]), 6), a, b])
            # C 状态一致性
            usable_nan = int(np.sum(~np.isfinite(res["filled"][usable])))
            rep_bad = int(np.sum(res["repaired"] & ~res["confirmed"]))
            # D 积分可加性 + PCHIP 对照积分
            int_lin, int_pch = 0.0, 0.0
            for s, e in segs:
                int_lin += G.linear_integral(res["filled"], usable, s, e, dt)
                int_pch += G.pchip_segment_integral(res["filled"], usable, s, e, dt)
            mid = n // 2
            add_err = abs(G.linear_integral(res["filled"], usable, 0, n - 1, dt)
                          - (G.linear_integral(res["filled"], usable, 0, mid, dt)
                             + G.linear_integral(res["filled"], usable, mid, n - 1, dt)))
            checks.append({"heat": heat, "gas": tag, "usable_nan": usable_nan,
                           "repair_without_confirm": rep_bad,
                           "additivity_err": float(add_err),
                           "integral_linear": float(int_lin),
                           "integral_pchip": float(int_pch),
                           "rel_diff": float(abs(int_lin - int_pch) / int_lin) if int_lin else float("nan")})
            summary_rows.append({
                "heat": heat, "gas": tag, "n": n, "invalid": int(res["invalid"].sum()),
                "zero_total": int((g == 0).sum()), "zero_frac": float((g == 0).mean()),
                "zero_segments": len(res["zero_info"]),
                "zero_low": sum(1 for z in res["zero_info"] if z["class"] == R.ZERO_CLASS["LOW"]),
                "zero_drop": sum(1 for z in res["zero_info"] if z["class"] == R.ZERO_CLASS["DROP"]),
                "zero_unknown": sum(1 for z in res["zero_info"] if z["class"] == R.ZERO_CLASS["UNKNOWN"]),
                "suspect": int(res["suspect"].sum()), "confirmed": int(res["confirmed"].sum()),
                "repaired": int(res["repaired"].sum()), "no_judge": int(res["no_judge"].sum()),
                "usable_frac": float(usable.mean()), "n_segments": len(segs),
                "longest_gap": int(max((segs[i + 1][0] - segs[i][1] - 1) for i in range(len(segs) - 1))) if len(segs) > 1 else 0,
            })

    # E dev 对照：隐藏 20 个内点，线性 vs PCHIP
    rng = np.random.default_rng(20261126)
    for heat in cfg["split"]["development"]:
        d = q2_io.read_tail(heat)
        for tag in ("co2", "co"):
            g = d[tag]
            res = G.process_gas(g, cfg)
            usable = res["usable"].copy()
            filled = res["filled"]
            truth = np.where(res["repaired"], res["filled"], g)
            cand = [i for i in range(5, len(g) - 5) if g[i] > 0 and usable[i]]
            hide = rng.choice(cand, size=min(20, len(cand)), replace=False) if cand else np.array([], int)
            usable_h = usable.copy(); usable_h[hide] = False
            e_lin, e_pch = [], []
            for k in hide:
                left = k - 1
                while left >= 0 and not usable_h[left]:
                    left -= 1
                right = k + 1
                while right < len(g) and not usable_h[right]:
                    right += 1
                if left < 0 or right >= len(g):
                    continue
                lin = filled[left] + (filled[right] - filled[left]) * (k - left) / (right - left)
                pch = G.pchip_predict(filled, usable_h, left, right, k)
                e_lin.append(abs(lin - truth[k]))
                if np.isfinite(pch):
                    e_pch.append(abs(pch - truth[k]))
            dev_rows.append({"heat": heat, "gas": tag, "n_hidden": int(len(hide)),
                             "n_eval": len(e_lin), "MAE_linear": float(np.mean(e_lin)) if e_lin else float("nan"),
                             "MAE_pchip": float(np.mean(e_pch)) if e_pch else float("nan"),
                             "n_pchip": len(e_pch)})

    with open(out_dir / "gas_summary.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys())); w.writeheader(); w.writerows(summary_rows)
    with open(out_dir / "zero_audit.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["heat", "gas", "start_s", "end_s", "length", "class", "r_k", "median_left", "median_right", "action"])
        w.writerows(zero_rows)
    with open(out_dir / "repair_audit.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["heat", "gas", "t_s", "original", "replacement", "support_a", "support_b"])
        w.writerows(repair_rows)
    with open(out_dir / "dev_compare.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dev_rows[0].keys())); w.writeheader(); w.writerows(dev_rows)

    # 验收
    max_add = max(c["additivity_err"] / max(1.0, abs(c["integral_linear"])) for c in checks)
    total_nan = sum(c["usable_nan"] for c in checks)
    total_bad_rep = sum(c["repair_without_confirm"] for c in checks)
    ok = (max_add <= 1e-12 and total_nan == 0 and total_bad_rep == 0)
    print("零段/修复统计：")
    for r in summary_rows[:6]:
        print("  附件%-2s %-3s 零 %4d(%.1f%%) 段 %2d | 疑似 %3d 确认 %2d 修复 %2d | 可用 %.4f 段数 %3d 最长缺口 %3d" % (
            r["heat"], r["gas"].upper(), r["zero_total"], 100 * r["zero_frac"], r["zero_segments"],
            r["suspect"], r["confirmed"], r["repaired"], r["usable_frac"], r["n_segments"], r["longest_gap"]))
    print("\ndev 对照（线性 vs PCHIP，恢复 MAE）：")
    for r in dev_rows:
        print("  附件%-2s %-3s 隐藏 %2d 评价 %2d | 线性 %.3f | PCHIP %.3f" % (
            r["heat"], r["gas"].upper(), r["n_hidden"], r["n_eval"], r["MAE_linear"], r["MAE_pchip"]))
    print("\n积分可加性最大偏差 %.2e | 可用点 NaN %d | 未确认即修复 %d" % (max_add, total_nan, total_bad_rep))

    summary = {"step": 3, "config_version": cfg["config_version"],
               "started": started.isoformat(timespec="seconds"),
               "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
               "checks": checks, "gas_summary": summary_rows, "dev_compare": dev_rows,
               "max_additivity_err": float(max_add), "usable_nan": int(total_nan),
               "repair_without_confirm": int(total_bad_rep), "all_pass": bool(ok)}
    (out_dir / "step3_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n第3步:", "PASS" if ok else "FAIL", "->", out_dir)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
