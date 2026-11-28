# -*- coding: utf-8 -*-
"""Q2 第4步：五段 G/K 关系（dev）+ 时延预研（dev 1/2/5/6）+ 预登记规则。

验收：
  R 每炉每气体 5 段、c_t/c_U∈[0,1]、T_A>0 时 G 有限、D_A>0 时 K 有限
  D 时延窗口扫描完成，逐窗原因可查
  P 写出 delay_prereg.json（按合格窗数选择后续路线）
用法：python code/q2_step4_dev.py --output results/q2/<run_id>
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
DEV = (1, 2, 5, 6)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    cfg = R.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()
    dt = cfg["data"]["dt"]
    buffer_frames = int(round(cfg["delay"]["zero_buffer_s"] / dt))

    rel_rows, win_rows, pilot = [], [], {}
    for heat in DEV:
        d = q2_io.read_tail(heat)
        Y = d["Y"]
        ox = solve_oxygen(Y, np.isfinite(Y) & (Y >= 0), cfg)
        u, q = ox["u"], ox["q"]
        for tag in ("co2", "co"):
            g = d[tag]
            res = G.process_gas(g, cfg)
            # ---- 关系 ----
            rows = REL.segment_relations(u, q, res["filled"], res["usable"], dt, cfg["relations"]["segments"])
            for r in rows:
                rel_rows.append({"heat": heat, "gas": tag, **r})
            # ---- 时延预研 ----
            zero_segs = [(z["start"], z["end"]) for z in res["zero_info"]]
            g_ok = D.buffer_mask(res["usable"], zero_segs, buffer_frames)
            q_ok = np.ones_like(g_ok)
            wins = D.scan_windows(q, res["filled"], q_ok, g_ok, dt, cfg)
            scanned = [w for w in wins if w["status"] == "scanned"]
            dconf = cfg["delay"]
            accepted = [w for w in scanned
                        if w["abs_r"] >= dconf["min_abs_r"] and w["margin"] >= dconf["min_margin"]
                        and w["q_cv"] >= dconf["min_cv"] and w["tau_s"] > 0 and not w["peak_at_edge"]]
            for w in wins:
                win_rows.append({"heat": heat, "gas": tag, **{k: v for k, v in w.items() if k != "corr_curve"}})
            taus = np.array([w["tau_s"] for w in accepted]) if accepted else np.array([])
            qm = np.array([w["q_mean"] for w in accepted]) if accepted else np.array([])
            corr = float(np.corrcoef(qm, taus)[0, 1]) if len(taus) >= 5 else float("nan")
            pilot[f"{heat}_{tag}"] = {
                "n_windows": len(wins), "n_scanned": len(scanned), "n_accepted": len(accepted),
                "accepted_frac": len(accepted) / len(scanned) if scanned else 0.0,
                "tau_median": float(np.median(taus)) if len(taus) else float("nan"),
                "tau_min": float(taus.min()) if len(taus) else float("nan"),
                "tau_max": float(taus.max()) if len(taus) else float("nan"),
                "abs_r_median": float(np.median([w["abs_r"] for w in accepted])) if accepted else float("nan"),
                "corr_q_tau": corr,
                "q_mean_range": [float(qm.min()), float(qm.max())] if len(qm) else [float("nan")] * 2,
            }
            print("附件%2d %-3s 窗 %2d 可扫 %2d 合格 %2d | τ中位 %6.1f | corr(q,τ) %s" % (
                heat, tag.upper(), len(wins), len(scanned), len(accepted),
                pilot[f"{heat}_{tag}"]["tau_median"],
                ("%.3f" % corr) if np.isfinite(corr) else "NA"))

    with open(out_dir / "relations_dev.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rel_rows[0].keys())); w.writeheader(); w.writerows(rel_rows)
    with open(out_dir / "delay_windows.csv", "w", newline="", encoding="utf-8-sig") as fh:
        keys = sorted({k for r in win_rows for k in r})
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore"); w.writeheader(); w.writerows(win_rows)

    # 预登记：按每气体合格窗数决定路线
    total = {}
    for tag in ("co2", "co"):
        total[tag] = sum(v["n_accepted"] for k, v in pilot.items() if k.endswith(tag))
    prereg = {"config_version": cfg["config_version"],
              "rule": {"ge_40": "fit_tau_q", "20_40": "fit_plus_constant_baseline", "lt_20": "constant_baseline_only"},
              "accepted_by_gas": total,
              "decision": {tag: ("fit_tau_q" if total[tag] >= 40 else
                                 "fit_plus_constant_baseline" if total[tag] >= 20 else
                                 "constant_baseline_only") for tag in total},
              "thresholds": {k: cfg["delay"][k] for k in
                             ("min_abs_r", "min_margin", "min_cv", "min_support_frac", "min_support_abs")},
              "note": "阈值不因结果下调；若选 constant_baseline_only，则只报弱可辨识与候选峰分布"}
    (out_dir / "delay_prereg.json").write_text(json.dumps(prereg, ensure_ascii=False, indent=2), encoding="utf-8")

    # 验收
    rel_ok = all(0.0 <= r["c_t"] <= 1.0 + 1e-9 and 0.0 <= r["c_U"] <= 1.0 + 1e-9
                 for r in rel_rows if r["applicable"])
    rel_ok &= all(np.isfinite(r["G"]) for r in rel_rows if r["applicable"] and r["T_A"] > 0)
    rel_ok &= all(np.isfinite(r["K"]) for r in rel_rows if r["applicable"] and r["D_A"] > 1e-12)
    delay_ok = len(win_rows) > 0
    ok = bool(rel_ok and delay_ok)
    print("\n关系检查:", "PASS" if rel_ok else "FAIL", "| 时延窗口:", len(win_rows))
    print("合格窗合计:", total, "→ 路线:", prereg["decision"])

    summary = {"step": 4, "config_version": cfg["config_version"],
               "started": started.isoformat(timespec="seconds"),
               "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
               "relations_ok": bool(rel_ok), "delay_windows": len(win_rows),
               "pilot": pilot, "prereg": prereg, "all_pass": ok}
    (out_dir / "step4_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n第4步:", "PASS" if ok else "FAIL", "->", out_dir)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
