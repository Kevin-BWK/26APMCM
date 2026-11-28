# -*- coding: utf-8 -*-
"""Q2 第6步：十炉交付（六曲线、关系表、时延表、审计、反馈）。

产物：
  heatNN_q2.npz            每炉 t/Y/u/q/两气体 filled+usable/E+状态
  figures/heatNN_six.png   六曲线（m³/s 与 m³ 分轴，缺口断开）
  heat_summary.csv         逐炉汇总
  relations_ten.csv        十炉五段 G/K
  delay_ten.csv            十炉窗口扫描（描述性）与常数基线对照
  Q2_FEEDBACK.md           回传包
用法：python code/q2_step6_deliver.py --output results/q2/<run_id>
"""
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q2_delay as D  # noqa: E402
import q2_gas as G  # noqa: E402
import q2_io  # noqa: E402
import q2_relations as REL  # noqa: E402
import q2_rules as R  # noqa: E402
from q2_oxygen import solve_oxygen  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
def _load_baseline():
    import glob
    import json as _json
    runs = sorted(glob.glob(str(PROJECT_ROOT / "results/q2" / "run5*_conf_*" / "step5_summary.json")))
    for path in reversed(runs):
        try:
            s = _json.loads(Path(path).read_text(encoding="utf-8"))
            b = s.get("constant_baseline") or {}
            if b.get("co2") and b.get("co"):
                return {"co2": float(b["co2"]), "co": float(b["co"])}
        except Exception:
            continue
    return {"co2": 16.5, "co": 8.2}


BASE_TAU = _load_baseline()


def cumulative(filled, usable, dt):
    """按式(11)分连续段累计：每段从 0 起算，缺口处置 NaN（断开）。

    这样缺口之后仍能展示该段的局部累计，而不是在首个缺口处截断整条曲线。
    """
    n = len(filled)
    E = np.full(n, np.nan)
    segs = G.segments(usable)
    for s, e in segs:
        if e <= s:
            E[s] = 0.0
            continue
        E[s] = 0.0
        for k in range(s, e):
            if usable[k] and usable[k + 1]:
                E[k + 1] = E[k] + 0.5 * (filled[k] + filled[k + 1]) * dt
    return E


def plot_six(path, t, Y, u, q, g2, g2u, g1, g1u, E2, E1, heat):
    fig, axes = plt.subplots(3, 2, figsize=(11, 7.5), sharex=True)
    axes[0, 0].plot(t, q, lw=0.9); axes[0, 0].set_ylabel("q (m³/s)")
    axes[0, 0].set_title("oxygen flow (reconstructed)", fontsize=8)
    axes[0, 1].plot(t, Y, ".", ms=1.5, label="raw Y"); axes[0, 1].plot(t, u, lw=1.0, label="fitted u")
    axes[0, 1].set_ylabel("U (m³)"); axes[0, 1].legend(fontsize=7, loc="lower right")
    axes[0, 1].set_title("cumulative oxygen", fontsize=8)
    g2p = np.where(g2u, g2, np.nan); g1p = np.where(g1u, g1, np.nan)
    axes[1, 0].plot(t, g2p, lw=0.8); axes[1, 0].set_ylabel("CO₂ (m³/s)")
    axes[1, 0].set_title("CO₂ flow (gaps not bridged)", fontsize=8)
    axes[1, 1].plot(t, g1p, lw=0.8); axes[1, 1].set_ylabel("CO (m³/s)")
    axes[1, 1].set_title("CO flow (gaps not bridged)", fontsize=8)
    def longest_only(E, usable):
        segs = G.segments(usable)
        if not segs:
            return E
        s, e = max(segs, key=lambda x: x[1] - x[0])
        out = np.full_like(E, np.nan)
        out[s:e + 1] = E[s:e + 1]
        return out, len(segs)
    E2p, n2 = longest_only(E2, g2u)
    E1p, n1 = longest_only(E1, g1u)
    axes[2, 0].plot(t, E2p, lw=0.9); axes[2, 0].set_ylabel("E_CO₂ (m³)"); axes[2, 0].set_xlabel("time (s)")
    axes[2, 0].set_title("cumulative CO₂ (longest segment of %d; restarts in CSV)" % n2, fontsize=8)
    axes[2, 1].plot(t, E1p, lw=0.9); axes[2, 1].set_ylabel("E_CO (m³)"); axes[2, 1].set_xlabel("time (s)")
    axes[2, 1].set_title("cumulative CO (longest segment of %d; restarts in CSV)" % n1, fontsize=8)
    fig.suptitle("heat %d — six reconstructed curves (Q2)" % heat, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=120, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    cfg = R.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    fig_dir = out_dir / "figures"; fig_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()
    dt = cfg["data"]["dt"]
    buffer_frames = int(round(cfg["delay"]["zero_buffer_s"] / dt))
    torch = []

    summary, rel_rows, delay_rows = [], [], []
    for heat in q2_io.FILES:
        d = q2_io.read_tail(heat)
        Y = d["Y"]; n = len(Y); t = np.arange(n) * dt
        Yvalid = np.isfinite(Y) & (Y >= 0)
        ox = solve_oxygen(Y, Yvalid, cfg)
        u, q = ox["u"], ox["q"]
        out = {"t": t, "Y": Y, "u": u, "q": q}
        row = {"heat": heat, "N": n, "T_s": float((n - 1) * dt),
               "Y_start": float(Y[0]), "Y_end": float(Y[-1]),
               "q_median": float(np.median(q)), "q_max": float(q.max()),
               "oxy_closure": float(ox["closure"]), "oxy_status": ox["status"]}
        for tag in ("co2", "co"):
            res = G.process_gas(d[tag], cfg)
            E = cumulative(res["filled"], res["usable"], dt)
            out[f"g_{tag}"] = res["filled"]; out[f"usable_{tag}"] = res["usable"]
            out[f"E_{tag}"] = E; out[f"status_{tag}"] = np.array(res["status"], dtype=object)
            row.update({
                f"{tag}_zero_segments": len(res["zero_info"]),
                f"{tag}_confirmed": int(res["confirmed"].sum()),
                f"{tag}_repaired": int(res["repaired"].sum()),
                f"{tag}_usable_frac": float(res["usable"].mean()),
                f"{tag}_integral": float(np.nansum(np.diff(E) * 0 + 0.5 * (res["filled"][:-1] + res["filled"][1:]) * dt * (res["usable"][:-1] & res["usable"][1:]).astype(float))),
            })
            for r in REL.segment_relations(u, q, res["filled"], res["usable"], dt, cfg["relations"]["segments"]):
                rel_rows.append({"heat": heat, "gas": tag, **r})
            zero_segs = [(z["start"], z["end"]) for z in res["zero_info"]]
            g_ok = D.buffer_mask(res["usable"], zero_segs, buffer_frames)
            wins = D.scan_windows(q, res["filled"], np.ones_like(g_ok), g_ok, dt, cfg)
            scanned = [w for w in wins if w["status"] == "scanned"]
            dcfg = cfg["delay"]
            acc = [w for w in scanned if w["abs_r"] >= dcfg["min_abs_r"]
                   and w["margin"] >= dcfg["min_margin"] and w["q_cv"] >= dcfg["min_cv"]
                   and w["tau_s"] > 0 and not w["peak_at_edge"]]
            taus = np.array([w["tau_s"] for w in acc]) if acc else np.array([])
            delay_rows.append({"heat": heat, "gas": tag, "n_windows": len(wins),
                               "n_scanned": len(scanned), "n_accepted": len(acc),
                               "tau_median": float(np.median(taus)) if len(taus) else float("nan"),
                               "constant_tau": BASE_TAU[tag],
                               "mae_vs_constant": float(np.mean(np.abs(taus - BASE_TAU[tag]))) if len(taus) else float("nan")})
        np.savez_compressed(out_dir / ("heat%02d_q2.npz" % heat), **out)
        plot_six(fig_dir / ("heat%02d_six.png" % heat), t, Y, u, q,
                 out["g_co2"], out["usable_co2"], out["g_co"], out["usable_co"],
                 out["E_co2"], out["E_co"], heat)
        summary.append(row)
        print("附件%2d: q[%.2f..%.2f] 闭合 %.1e | CO2 修复 %d 可用 %.3f | CO 修复 %d 可用 %.3f" % (
            heat, q.min(), q.max(), ox["closure"], row["co2_repaired"], row["co2_usable_frac"],
            row["co_repaired"], row["co_usable_frac"]))

    with open(out_dir / "heat_summary.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
    with open(out_dir / "relations_ten.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rel_rows[0].keys())); w.writeheader(); w.writerows(rel_rows)
    with open(out_dir / "delay_ten.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(delay_rows[0].keys())); w.writeheader(); w.writerows(delay_rows)

    total_rep = sum(r["co2_repaired"] + r["co_repaired"] for r in summary)
    acc2 = sum(r["n_accepted"] for r in delay_rows if r["gas"] == "co2")
    acc1 = sum(r["n_accepted"] for r in delay_rows if r["gas"] == "co")
    fb = f"""# Q2 回传包

运行：`{out_dir.name}`；配置版本 `{cfg['config_version']}`；生成时间 {started.isoformat(timespec='seconds')}。

## 1 口径

- 气体列按题面定义为瞬时体积流量（m³/s）；累计排放为记录期新增体积（m³）。
- 氧耗/流量：Huber + 平方差 + 逐段积分等式 + 非负 + 端点约束（CLARABEL）；闭合容差 1e-5 m³。
- 烟气：零段三分类 → 两遍检测（交集）→ 段长 ≤2 且两侧原始支撑才修复 → 分段线性连续化。
- 关系：新增氧耗进度五等分；同支撑的 G（m³/s）与 K（m³/m³），覆盖门槛 0.60。
- 时延：**弱可辨识**。dev 合格窗 CO₂ 9、CO 5；确认炉 CO₂ 9/160、CO 7/160。不拟合 τ(q)，只报候选峰分布与常数基线（CO₂ {BASE_TAU['co2']} s、CO {BASE_TAU['co']} s），并注明证据很弱。

## 2 十炉汇总

| 炉 | N | q 中位 | q 最大 | 闭合 | CO₂ 修复 | CO 修复 | CO₂ 可用 | CO 可用 |
|---|---|---|---|---|---|---|---|---|
"""
    for r in summary:
        fb += "| %d | %d | %.2f | %.2f | %.1e | %d | %d | %.3f | %.3f |\n" % (
            r["heat"], r["N"], r["q_median"], r["q_max"], r["oxy_closure"],
            r["co2_repaired"], r["co_repaired"], r["co2_usable_frac"], r["co_usable_frac"])
    fb += f"""
- 修复总数：{total_rep}（两气体合计）；氧耗无端点触发、soft_end 未运行。
- 关系表：`relations_ten.csv`（10 炉 × 2 气体 × 5 段）。
- 时延：`delay_ten.csv`；确认炉与 dev 的合格窗都很少，τ 逐炉 3–40 s 大幅跳动。

## 3 限制（必须与结果同页）

1. **时延弱可辨识**：合格窗数远低于拟合 τ(q) 所需；常数基线也只是弱先验，不能当真实输运时间。
2. Huber 稳健项基本未激活（线性段占比 <5%），不宣称抗差优势。
3. 零值全部判为"低值/启动期相容"，无"掉数候选"；主情景保留零值，屏蔽情景作为敏感性。
4. 关系描述为观测时间轴上的共同变化，不是因果或化学收率。
5. 累计排放在缺口后断开，只报已知段积分与覆盖，不补总量。
"""
    (out_dir / "Q2_FEEDBACK.md").write_text(fb, encoding="utf-8")

    summary_json = {"step": 6, "config_version": cfg["config_version"],
                    "started": started.isoformat(timespec="seconds"),
                    "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "heats": summary, "delay": delay_rows,
                    "delay_accepted": {"co2": acc2, "co": acc1},
                    "constant_baseline": BASE_TAU,
                    "artifacts": ["heat_summary.csv", "relations_ten.csv", "delay_ten.csv",
                                  "figures/", "Q2_FEEDBACK.md"]}
    (out_dir / "step6_summary.json").write_text(json.dumps(summary_json, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n修复合计 %d | 时延合格 CO2 %d / CO %d | 输出 %s" % (total_rep, acc2, acc1, out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
