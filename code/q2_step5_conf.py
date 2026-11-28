# -*- coding: utf-8 -*-
"""Q2 第5步（修正）：确认炉评价；关系与时延按炉计算一次（不随种子重复）。

用法：python code/q2_step5_conf.py --output results/q2/<run_id> [--dev-run ...]
"""
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q2_delay as D  # noqa: E402
import q2_gas as G  # noqa: E402
import q2_io  # noqa: E402
import q2_relations as REL  # noqa: E402
import q2_rules as R  # noqa: E402
from q2_oxygen import solve_oxygen  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def constant_baseline(dev_run: Path, cfg) -> dict:
    rows = list(csv.DictReader(open(dev_run / "delay_windows.csv", encoding="utf-8-sig")))
    d = cfg["delay"]
    out = {}
    for tag in ("co2", "co"):
        taus = [float(r["tau_s"]) for r in rows
                if r["gas"] == tag and r.get("status") == "scanned"
                and float(r["abs_r"]) >= d["min_abs_r"] and float(r["margin"]) >= d["min_margin"]
                and float(r["q_cv"]) >= d["min_cv"] and float(r["tau_s"]) > 0
                and r["peak_at_edge"] == "False"]
        out[tag] = float(np.median(taus)) if taus else float("nan")
        out[tag + "_n"] = len(taus)
    return out


def eval_hidden_linear(filled, usable, target):
    left = target - 1
    while left >= 0 and not usable[left]:
        left -= 1
    right = target + 1
    while right < len(filled) and not usable[right]:
        right += 1
    if left < 0 or right >= len(filled):
        return None
    return float(filled[left] + (filled[right] - filled[left]) * (target - left) / (right - left))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--dev-run", default=None)
    args = ap.parse_args()
    cfg = R.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    dev_run = (PROJECT_ROOT / args.dev_run).resolve() if args.dev_run else sorted(
        (PROJECT_ROOT / "results/q2").glob("run4_dev_*"))[-1]
    base = constant_baseline(dev_run, cfg)
    dt = cfg["data"]["dt"]
    buffer_frames = int(round(cfg["delay"]["zero_buffer_s"] / dt))
    started = datetime.now().astimezone()

    ox_rows, gas_rows, rel_rows, delay_rows = [], [], [], []
    iso = []
    for heat in cfg["split"]["confirmation"]:
        d = q2_io.read_tail(heat)
        Y = d["Y"]; n = len(Y)
        Yvalid = np.isfinite(Y) & (Y >= 0)
        # -------- 全数据：关系与时延（每炉一次）--------
        oxf = solve_oxygen(Y, Yvalid, cfg)
        for tag in ("co2", "co"):
            g = d[tag]
            res_f = G.process_gas(g, cfg)
            for r in REL.segment_relations(oxf["u"], oxf["q"], res_f["filled"], res_f["usable"],
                                           dt, cfg["relations"]["segments"]):
                rel_rows.append({"heat": heat, "gas": tag, **r})
            zero_segs = [(z["start"], z["end"]) for z in res_f["zero_info"]]
            g_ok = D.buffer_mask(res_f["usable"], zero_segs, buffer_frames)
            wins = D.scan_windows(oxf["q"], res_f["filled"], np.ones_like(g_ok), g_ok, dt, cfg)
            scanned = [w for w in wins if w["status"] == "scanned"]
            dcfg = cfg["delay"]
            acc = [w for w in scanned if w["abs_r"] >= dcfg["min_abs_r"]
                   and w["margin"] >= dcfg["min_margin"] and w["q_cv"] >= dcfg["min_cv"]
                   and w["tau_s"] > 0 and not w["peak_at_edge"]]
            taus = np.array([w["tau_s"] for w in acc]) if acc else np.array([])
            delay_rows.append({"heat": heat, "gas": tag, "n_windows": len(wins),
                               "n_scanned": len(scanned), "n_accepted": len(acc),
                               "tau_median": float(np.median(taus)) if len(taus) else float("nan"),
                               "tau_min": float(taus.min()) if len(taus) else float("nan"),
                               "tau_max": float(taus.max()) if len(taus) else float("nan"),
                               "constant_tau": base[tag],
                               "mae_vs_constant": float(np.mean(np.abs(taus - base[tag]))) if len(taus) else float("nan")})
        # -------- 三种子：遮挡评价 --------
        for seed in cfg["split"]["seeds"]:
            rng = np.random.default_rng((seed * 100 + heat) % (2 ** 32))
            cand = [i for i in range(10, n - 9)]
            hide = rng.choice(cand, size=min(25, len(cand)), replace=False)
            vis = np.ones(n, dtype=bool); vis[hide] = False
            ox = solve_oxygen(Y, vis & Yvalid, cfg)
            errs = [abs(ox["u"][i] - Y[i]) for i in hide]
            ox_rows.append({"heat": heat, "seed": seed, "n_target": int(len(hide)),
                            "n_recovered": int(len(errs)),
                            "MAE": float(np.mean(errs)) if errs else float("nan"),
                            "RMSE": float(np.sqrt(np.mean(np.square(errs)))) if errs else float("nan"),
                            "closure": float(ox["closure"]), "min_q": float(ox["min_q"]),
                            "status": ox["status"]})
            if heat == cfg["split"]["confirmation"][0] and seed == cfg["split"]["seeds"][0]:
                Yp = Y.copy(); Yp[hide] = Yp[hide] * 1.5 + 3.0
                ox2 = solve_oxygen(Yp, vis & np.isfinite(Yp) & (Yp >= 0), cfg)
                same = bool(np.allclose(ox["u"], ox2["u"], rtol=0, atol=1e-9)
                            and np.allclose(ox["q"], ox2["q"], rtol=0, atol=1e-9))
                iso.append({"check": "oxygen_pipeline_unchanged", "pass": same,
                            "note": "仅改隐藏真值，u/q 不变；评分可变"})
            for tag in ("co2", "co"):
                g = d[tag]
                gvalid = np.isfinite(g) & (g >= 0)
                pos = [i for i in range(5, n - 4) if gvalid[i] and g[i] > 0]
                hide_g = rng.choice(pos, size=min(40, len(pos)), replace=False) if pos else np.array([], int)
                g_h = g.copy(); g_h[hide_g] = np.nan
                res_h = G.process_gas(g_h, cfg)
                errs_g = []
                for k in hide_g:
                    pred = eval_hidden_linear(res_h["filled"], res_h["usable"], int(k))
                    if pred is not None:
                        errs_g.append(abs(pred - g[k]))
                gas_rows.append({"heat": heat, "seed": seed, "gas": tag,
                                 "n_target": int(len(hide_g)), "n_recovered": len(errs_g),
                                 "MAE": float(np.mean(errs_g)) if errs_g else float("nan"),
                                 "RMSE": float(np.sqrt(np.mean(np.square(errs_g)))) if errs_g else float("nan")})
        print("附件%d 完成（3 种子），关系 5 段、时延窗口 %d" % (heat, len(delay_rows[-2:])))

    with open(out_dir / "conf_oxygen.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ox_rows[0].keys())); w.writeheader(); w.writerows(ox_rows)
    with open(out_dir / "conf_gas.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(gas_rows[0].keys())); w.writeheader(); w.writerows(gas_rows)
    with open(out_dir / "conf_relations.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rel_rows[0].keys())); w.writeheader(); w.writerows(rel_rows)
    with open(out_dir / "conf_delay.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(delay_rows[0].keys())); w.writeheader(); w.writerows(delay_rows)

    def mean_of(rows, key):
        vals = [r[key] for r in rows if np.isfinite(r[key])]
        return float(np.mean(vals)) if vals else float("nan")

    summary = {"step": 5, "config_version": cfg["config_version"], "dev_run": str(dev_run),
               "started": started.isoformat(timespec="seconds"),
               "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
               "constant_baseline": {k: base[k] for k in ("co2", "co")},
               "constant_baseline_counts": {k: base[k + "_n"] for k in ("co2", "co")},
               "oxygen": {"MAE_mean": mean_of(ox_rows, "MAE"),
                          "coverage": sum(r["n_recovered"] for r in ox_rows) / sum(r["n_target"] for r in ox_rows),
                          "max_closure": max(r["closure"] for r in ox_rows)},
               "gas": {tag: {"MAE_mean": mean_of([r for r in gas_rows if r["gas"] == tag], "MAE"),
                             "coverage": sum(r["n_recovered"] for r in gas_rows if r["gas"] == tag)
                             / sum(r["n_target"] for r in gas_rows if r["gas"] == tag)}
                       for tag in ("co2", "co")},
               "delay": {tag: {"n_accepted_total": int(sum(r["n_accepted"] for r in delay_rows if r["gas"] == tag)),
                               "n_windows_total": int(sum(r["n_windows"] for r in delay_rows if r["gas"] == tag)),
                               "tau_median_pooled": mean_of([r for r in delay_rows if r["gas"] == tag], "tau_median")}
                         for tag in ("co2", "co")},
               "isolation": iso, "all_pass": bool(all(x["pass"] for x in iso))}
    (out_dir / "step5_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    print("\n氧耗遮挡 MAE %.3f m3 覆盖 %.3f 最大闭合 %.1e" % (
        summary["oxygen"]["MAE_mean"], summary["oxygen"]["coverage"], summary["oxygen"]["max_closure"]))
    print("烟气遮挡 MAE：CO2 %.3f / CO %.3f m3/s；覆盖 CO2 %.3f / CO %.3f" % (
        summary["gas"]["co2"]["MAE_mean"], summary["gas"]["co"]["MAE_mean"],
        summary["gas"]["co2"]["coverage"], summary["gas"]["co"]["coverage"]))
    print("常数基线：CO2 %.1f s（dev 合格 %d 窗）| CO %.1f s（%d 窗）" % (
        base["co2"], base["co2_n"], base["co"], base["co_n"]))
    print("确认炉时延（描述性）：CO2 合格 %d/%d 窗，CO 合格 %d/%d 窗" % (
        summary["delay"]["co2"]["n_accepted_total"], summary["delay"]["co2"]["n_windows_total"],
        summary["delay"]["co"]["n_accepted_total"], summary["delay"]["co"]["n_windows_total"]))
    print("隔离检查:", summary["isolation"])
    print("第5步:", "PASS" if summary["all_pass"] else "FAIL", "->", out_dir)
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
