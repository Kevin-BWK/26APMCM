# -*- coding: utf-8 -*-
"""Q2 第2步：氧耗凸反演的合成验证、十炉实跑与 η 敏感性。

验收：
  S1 恒定流量：恢复 q≈q0，闭合 ≤1e-9
  S2 斜坡流量：q MAE ≤0.3，闭合 ≤1e-9
  S3 阶跃流量：恢复值在两端之间、闭合 ≤1e-9
  S4 阶梯累计（零增量平台）：q≥0、全部有限、闭合 ≤1e-9
  S5 末端大跳变：触发 big_jump；soft_end 的末端差≠0 且闭合（相对 u_N）≤1e-5
  S6 隐藏点：仅用可见点求解，闭合（相对 Y_N）≤1e-9
  S7 全平累计：s_U 取下限、q≈0、闭合 ≤1e-9

十炉：hard_end 全部求解；触发炉另解 soft_end；η∈{0.1,1,10,100} 只在开发炉 1/2/5/6 上比较。
用法：python code/q2_step2_oxygen.py --output results/q2/<run_id>
"""
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q2_io  # noqa: E402
import q2_rules as R  # noqa: E402
from q2_oxygen import solve_oxygen, visible_scales  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def synth_checks(cfg):
    dt = cfg["data"]["dt"]
    out = []
    n = 120
    # S1 恒定
    t = np.arange(n) * dt
    Y = 2.0 + 5.0 * t
    r = solve_oxygen(Y, np.ones(n, bool), cfg)
    out.append({"case": "S1_constant", "q_median": r["median_q"], "closure": r["closure"],
                "pass": bool(abs(r["median_q"] - 5.0) < 0.05 and r["closure"] <= 1e-9)})
    # S2 斜坡
    q_true = np.linspace(2.0, 8.0, n)
    Y = 2.0 + np.concatenate([[0.0], np.cumsum(dt / 2 * (q_true[:-1] + q_true[1:]))])
    r = solve_oxygen(Y, np.ones(n, bool), cfg)
    mae = float(np.mean(np.abs(r["q"] - q_true)))
    out.append({"case": "S2_ramp", "q_mae": mae, "closure": r["closure"],
                "pass": bool(mae <= 0.3 and r["closure"] <= 1e-9)})
    # S3 阶跃
    q_true = np.where(np.arange(n) < n // 2, 2.0, 6.0)
    Y = 2.0 + np.concatenate([[0.0], np.cumsum(dt / 2 * (q_true[:-1] + q_true[1:]))])
    r = solve_oxygen(Y, np.ones(n, bool), cfg)
    out.append({"case": "S3_step", "q_min": r["min_q"], "q_max": r["max_q"], "closure": r["closure"],
                "pass": bool(r["min_q"] >= -1e-9 and r["max_q"] <= 8.0 and r["closure"] <= 1e-9)})
    # S4 阶梯累计（每 10 帧跳 10 m3，其余平台）
    steps = np.zeros(n)
    steps[9::10] = 10.0
    Y = 2.0 + np.concatenate([[0.0], np.cumsum(steps[1:])])
    r = solve_oxygen(Y, np.ones(n, bool), cfg)
    out.append({"case": "S4_plateau", "min_q": r["min_q"], "closure": r["closure"],
                "finite": bool(np.all(np.isfinite(r["q"]))),
                "pass": bool(r["min_q"] >= -1e-9 and np.all(np.isfinite(r["q"])) and r["closure"] <= 1e-9)})
    # S5 末端大跳变
    Y = np.concatenate([np.arange(0, 80, 10.0), [1000.0]])
    trig = R.endpoint_trigger(Y, dt, cfg)
    r_soft = solve_oxygen(Y, np.ones(len(Y), bool), cfg, soft_end=True)
    out.append({"case": "S5_soft_end", "triggered": trig["triggered"], "end_gap": r_soft["end_gap"],
                "closure": r_soft["closure"],
                "pass": bool(trig["triggered"] and abs(r_soft["end_gap"]) > 1e-6
                             and r_soft["closure"] <= 1e-5)})
    # S6 隐藏点（每 5 点隐藏 1 点）
    vis = np.ones(n, bool); vis[::5] = False
    q_true = np.full(n, 4.0)
    Y = 2.0 + 4.0 * t
    r = solve_oxygen(Y, vis, cfg)
    out.append({"case": "S6_hidden", "closure": r["closure"], "status": r["status"],
                "pass": bool(r["closure"] <= 1e-9)})
    # S7 全平
    Y = np.full(n, 3.0)
    r = solve_oxygen(Y, np.ones(n, bool), cfg)
    out.append({"case": "S7_flat", "s_U": r["s_U"], "q_max": r["max_q"], "closure": r["closure"],
                "pass": bool(abs(r["s_U"] - cfg["oxygen"]["s_U_floor"]) < 1e-12
                             and r["max_q"] < 1e-6 and r["closure"] <= 1e-9)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    cfg = R.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()
    dt = cfg["data"]["dt"]

    checks = synth_checks(cfg)
    for c in checks:
        print("[%s] %-12s %s" % ("PASS" if c["pass"] else "FAIL", c["case"],
                                 {k: v for k, v in c.items() if k not in ("case", "pass")}))

    rows = []
    for heat in q2_io.FILES:
        d = q2_io.read_tail(heat)
        Y = d["Y"]
        vis = np.isfinite(Y) & (Y >= 0)
        trig = R.endpoint_trigger(Y, dt, cfg)
        r = solve_oxygen(Y, vis, cfg, soft_end=False)
        rec = {"heat": heat, "scenario": "hard_end", "status": r["status"], "N": r["N"],
               "s_U": r["s_U"], "s_q": r["s_q"], "eta": r["eta"], "solve_s": r["solve_s"],
               "min_q": r["min_q"], "median_q": r["median_q"], "max_q": r["max_q"],
               "closure": r["closure"], "max_abs_resid": r["max_abs_resid"],
               "rmse_resid": r["rmse_resid"], "end_gap": r["end_gap"],
               "huber_linear_frac": r["huber_linear_frac"],
               "trigger": trig["triggered"], "trigger_reason": trig["reason"]}
        rows.append(rec)
        np.savez_compressed(out_dir / ("heat%02d_hard.npz" % heat),
                            Y=Y, u=r["u"], q=r["q"], t=np.arange(len(Y)) * dt)
        if trig["triggered"]:
            rs = solve_oxygen(Y, vis, cfg, soft_end=True)
            rows.append({**rec, "scenario": "soft_end", "status": rs["status"],
                         "closure": rs["closure"], "end_gap": rs["end_gap"],
                         "min_q": rs["min_q"], "median_q": rs["median_q"],
                         "max_q": rs["max_q"], "solve_s": rs["solve_s"]})
            np.savez_compressed(out_dir / ("heat%02d_soft.npz" % heat),
                                Y=Y, u=rs["u"], q=rs["q"], t=np.arange(len(Y)) * dt)
        print("附件%2d hard: %s 闭合 %.1e q[%.2f..%.2f] 残差RMS %.2f 触发 %s" % (
            heat, r["status"], r["closure"], r["min_q"], r["max_q"], r["rmse_resid"], trig["triggered"]))

    eta_rows = []
    for heat in cfg["split"]["development"]:
        d = q2_io.read_tail(heat)
        Y = d["Y"]; vis = np.isfinite(Y) & (Y >= 0)
        for eta in cfg["oxygen"]["eta_sensitivity"]:
            r = solve_oxygen(Y, vis, cfg, eta=eta)
            eta_rows.append({"heat": heat, "eta": eta, "status": r["status"],
                             "closure": r["closure"], "min_q": r["min_q"],
                             "median_q": r["median_q"], "tv_q": float(np.sum(np.abs(np.diff(r["q"])))),
                             "rmse_resid": r["rmse_resid"], "solve_s": r["solve_s"]})

    with open(out_dir / "solve_summary.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open(out_dir / "eta_sensitivity.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(eta_rows[0].keys())); w.writeheader(); w.writerows(eta_rows)

    all_pass = all(c["pass"] for c in checks)
    summary = {"step": 2, "config_version": cfg["config_version"],
               "started": started.isoformat(timespec="seconds"),
               "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
               "synthetic": checks, "synthetic_all_pass": bool(all_pass),
               "solve": rows, "eta_sensitivity": eta_rows}
    (out_dir / "step2_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n合成检查:", "PASS" if all_pass else "FAIL")
    print("十炉闭合最大 %.2e | 求解总时间 %.1f s" % (
        max(r["closure"] for r in rows), sum(r["solve_s"] for r in rows)))
    print("第2步:", "PASS" if all_pass and max(r["closure"] for r in rows) <= cfg["oxygen"]["closure_tol"] else "FAIL",
          "->", out_dir)
    return 0 if (all_pass and max(r["closure"] for r in rows) <= cfg["oxygen"]["closure_tol"]) else 1


if __name__ == "__main__":
    sys.exit(main())
