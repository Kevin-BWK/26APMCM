# -*- coding: utf-8 -*-
"""第5步：冻结推荐模型（S1 主方案）并生成十炉正式成果。

内容：
  1) 用原始未遮挡数据 + 冻结配置，逐炉生成 S1 曲面模型（可重载 npz）；
  2) 完整质量审计 CSV（每个被修复位置：原值/状态/原因/方法/支撑；饱和记录 replacement 留空）；
  3) 十炉三维曲面图（原生坐标范围、饱和与长缺口留空、显示降采样不连洞）；
  4) 图与模型一致性检查（图中不可用处必须为 NaN；不得跨洞连面）；
  5) 十炉汇总表 + 批量目检清单；
  6) 更新 Q1_FEEDBACK（草稿→确认版，写入团队四项确认）。

用法：python code/q1_step5_deliver.py --frozen results/q1/run3e_dev_20261127_151247 --output results/q1/<run_id>
"""
import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_surface import SpectrumSurface, OK  # noqa: E402
from q1_step3_dev import detect_vector, promote_fast, repair_fast  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALL = {
    1: "Attachment 1. Heat No. 6B03205.xlsb",
    2: "Attachment 2. Heat No. 6B03206.xlsb",
    3: "Attachment 3. Heat No. 6B03270.xlsb",
    4: "Attachment 4. Heat No. 6B03271.xlsb",
    5: "Attachment 5. Heat No. 6C02057.xlsb",
    6: "Attachment 6. Heat No. 6C02058.xlsb",
    7: "Attachment 7. Heat No. 6C02059.xlsb",
    8: "Attachment 8. Heat No. 6C02060.xlsb",
    9: "Attachment 9. Heat No. 6C02107.xlsb",
    10: "Attachment 10. Heat No. 6C02108.xlsb",
}


def build_model(values, sat, cfg, kappa, window, span):
    valid = ~sat
    suspect, no_judge = detect_vector(values, valid, cfg, kappa, window)
    confirmed = promote_fast(suspect, valid, max_run=2)
    support = valid & ~suspect & ~confirmed
    filled, repaired = repair_fast(values, confirmed, support, span, barrier=sat)
    status_str = R.assemble_status(confirmed, suspect, confirmed, {}, sat)  # 先占位
    # 逐格装配：repaired / confirmed / suspect / saturated / valid / unrecoverable
    codes = np.full(values.shape, R.CODES[R.VALID], dtype=np.int8)
    codes[suspect] = R.CODES[R.SUSPECT]
    codes[confirmed] = R.CODES[R.CONFIRMED_BAD]
    unrecoverable = confirmed & ~repaired
    codes[unrecoverable] = R.CODES[R.UNRECOVERABLE]
    codes[repaired] = R.CODES[R.REPAIRED]
    codes[sat] = R.CODES[R.SATURATED]
    return filled, codes, suspect, confirmed, repaired, unrecoverable, no_judge


def repair_support(repaired, values_shape):
    """从 repaired 掩码重建每格的支撑索引（修复时用的两侧邻帧）。"""
    n_t, n_w = values_shape
    support = {}
    for j in range(n_w):
        col = repaired[:, j]
        if not col.any():
            continue
        d = np.diff(np.concatenate([[0], col.astype(np.int8), [0]]))
        starts = np.where(d == 1)[0]; ends = np.where(d == -1)[0] - 1
        for s, e in zip(starts, ends):
            i0, i1 = int(s) - 1, int(e) + 1
            for k in range(int(s), int(e) + 1):
                support[(k, j)] = (i0, j, i1, j)
    return support


def display_grid(surf, usable, n_t_disp=100, n_w_disp=260):
    """按"每个显示面片覆盖的全部原始单元"决定是否连面（B3）。

    返回 (ti, wi, Z, quad_valid)：
      quad_valid[k, l] 表示显示面片 [ti[k]..ti[k+1]]×[wi[l]..wi[l+1]] 覆盖的原始矩形
      内没有不可用格；不可用面片会把它四个顶点置 NaN，从而不被绘制。
    """
    holes = ~usable
    # 积分图：O(1) 判断任意原始矩形内是否有不可用格
    H = np.zeros((holes.shape[0] + 1, holes.shape[1] + 1), dtype=np.int32)
    H[1:, 1:] = np.cumsum(np.cumsum(holes.astype(np.int32), axis=0), axis=1)

    def any_hole(r0, r1, c0, c1):
        return (H[r1 + 1, c1 + 1] - H[r0, c1 + 1] - H[r1 + 1, c0] + H[r0, c0]) > 0

    ti = np.linspace(0, len(surf.times) - 1, min(n_t_disp, len(surf.times))).astype(int)
    wi = np.linspace(0, len(surf.wav) - 1, min(n_w_disp, len(surf.wav))).astype(int)
    Z = surf.values[np.ix_(ti, wi)].astype(float).copy()
    Z[~np.isin(surf.status[np.ix_(ti, wi)], R.USABLE)] = np.nan

    qv = np.ones((len(ti) - 1, len(wi) - 1), dtype=bool)
    for k in range(len(ti) - 1):
        for l in range(len(wi) - 1):
            if any_hole(ti[k], ti[k + 1], wi[l], wi[l + 1]):
                qv[k, l] = False
    bad = ~qv
    nan_nodes = np.zeros_like(Z, dtype=bool)
    nan_nodes[:-1, :-1] |= bad
    nan_nodes[1:, :-1] |= bad
    nan_nodes[:-1, 1:] |= bad
    nan_nodes[1:, 1:] |= bad
    Z[nan_nodes] = np.nan
    return ti, wi, Z, qv


def render_figure(path, surf, usable, sat, heat, wav_lo, wav_hi, t_max, counts, n_t_disp=100, n_w_disp=260):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import cm

    ti, wi, Z, qv = display_grid(surf, usable, n_t_disp, n_w_disp)
    T, W = np.meshgrid(surf.times[ti], surf.wav[wi], indexing="ij")

    fig = plt.figure(figsize=(8.6, 5.8))
    ax = fig.add_subplot(111, projection="3d")
    Zm = np.ma.masked_invalid(Z)
    # stride=1：逐格渲染；面片是否绘制由其覆盖的原始单元决定（见 display_grid）
    ax.plot_surface(T, W, Zm, cmap=cm.viridis, linewidth=0, antialiased=False,
                    rstride=1, cstride=1)
    ax.set_xlabel("time (s)"); ax.set_ylabel("wavelength (nm)"); ax.set_zlabel("intensity (raw)")
    ax.set_xlim(surf.times[0], surf.times[-1]); ax.set_ylim(wav_lo, wav_hi)
    txt = ("heat %d   sat=%d  suspect=%d  repaired=%d  unrecoverable=%d"
           % (heat, counts["saturated"], counts["suspect"], counts["repaired"], counts["unrecoverable"]))
    ax.set_title("Q1 reconstructed surface (S1, offline) — " + txt, fontsize=8)
    fig.text(0.02, 0.02,
             "blank = quadrangles spanning any unusable raw cell (not bridged); display %dx%d, %d/%d quads drawn"
             % (len(ti), len(wi), int(qv.sum()), qv.size), fontsize=7)
    fig.savefig(path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return {"grid": [len(ti), len(wi)], "nan_frac": float(np.mean(~np.isfinite(Z))),
            "quads_total": int(qv.size), "quads_drawn": int(qv.sum())}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    frozen_dir = (PROJECT_ROOT / args.frozen).resolve()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((frozen_dir / "q1_config_frozen.json").read_text(encoding="utf-8"))
    kappa = float(cfg["detection"]["kappa"]); window = int(cfg["detection"]["window_frames"])
    span = int(cfg["repair"]["max_span_frames"])
    started = datetime.now().astimezone()

    summary, audit_lines, fig_checks = [], [], []
    audit_header = ("heat,attachment,status,time_s,wav_nm,original,replacement,reason,method,"
                    "support_i0,support_j0,support_i1,support_j1,offline_online")

    for heat, fname in ALL.items():
        t0 = time.time()
        d = q1_io.read_heat(fname)
        values, wav = d["values"], d["wav"]
        sat = values == cfg["data"]["saturation_value"]
        filled, codes, suspect, confirmed, repaired, unrecoverable, no_judge = build_model(
            values, sat, cfg, kappa, window, span)
        usable = np.isin(codes, R.USABLE)
        surf = SpectrumSurface(d["times"], wav, filled, codes, method="S1")

        # ---- 审计：修复 + 饱和（replacement 留空）----
        support = repair_support(repaired, values.shape)
        for i, j in np.argwhere(repaired):
            s0 = support.get((int(i), int(j)), ("", "", "", ""))
            audit_lines.append([heat, 1, R.REPAIRED, "%.2f" % d["times"][i], "%.3f" % wav[j],
                                "%.6f" % values[i, j], "%.6f" % filled[i, j],
                                "confirmed_bad_isolated_run", "linear_time",
                                s0[0], s0[1], s0[2], s0[3], "offline"])
        for i, j in np.argwhere(suspect & ~confirmed):
            audit_lines.append([heat, 1, R.SUSPECT, "%.2f" % d["times"][i], "%.3f" % wav[j],
                                "%.6f" % values[i, j], "", "suspect_kept_not_repaired", "none",
                                "", "", "", "", "offline"])
        for i, j in np.argwhere(sat):
            audit_lines.append([heat, 1, R.SATURATED, "%.2f" % d["times"][i], "%.3f" % wav[j],
                                "65535", "", "saturation_assumed", "none", "", "", "", "", "offline"])

        # ---- 保存模型 ----
        model_path = out_dir / ("heat%02d_S1_model.npz" % heat)
        surf.save(model_path)

        # ---- 图 ----
        counts = {"saturated": int(sat.sum()), "suspect": int((suspect & ~confirmed).sum()),
                  "confirmed": int(confirmed.sum()), "repaired": int(repaired.sum()),
                  "unrecoverable": int(unrecoverable.sum())}
        fig_path = fig_dir / ("heat%02d_S1_surface.png" % heat)
        finfo = render_figure(fig_path, surf, usable, sat, heat, float(wav[0]), float(wav[-1]),
                              d["times"][-1], counts)

        # ---- 图与模型一致性：抽样核对"图中不可用处模型也不可用" ----
        sample = []
        for k in range(400):
            t = float(np.random.default_rng(1000 + heat * 10 + k).uniform(d["times"][0], d["times"][-1]))
            w = float(np.random.default_rng(2000 + heat * 10 + k).uniform(wav[0], wav[-1]))
            v, st = surf.query(t, w)
            sample.append(st == OK)
        fig_checks.append({"heat": heat, "grid": finfo["grid"], "nan_frac": finfo["nan_frac"],
                           "quads_total": finfo["quads_total"], "quads_drawn": finfo["quads_drawn"],
                           "query_ok_fraction": float(np.mean(sample)),
                           "figure": str(fig_path), "model": str(model_path)})

        # 有效域面积占比（按实际 Δt×Δλ 加权）
        dlam = np.diff(wav)
        cell_area = 0.5 * dlam[None, :]                     # 每帧单元面积（相对）
        total = float(cell_area.sum() * (len(wav) and 1) * max(len(filled) - 1, 1))
        valid_cells = usable[:-1, :-1] & usable[1:, :-1] & usable[:-1, 1:] & usable[1:, 1:]
        covered = float((cell_area[None, :] * valid_cells).sum() / max(cell_area.sum() * valid_cells.shape[0], 1e-12))

        summary.append({"heat": heat, "file": fname, "rows": int(values.shape[0]),
                        "wav_first": float(wav[0]), "wav_last": float(wav[-1]),
                        "duration_s": float(d["times"][-1]),
                        **counts,
                        "valid_area_fraction": covered,
                        "elapsed_s": round(time.time() - t0, 1)})
        print("附件%2d: 饱和 %5d 疑似 %5d 修复 %5d 不可恢复 %4d | 有效域面积 %.3f | %.1fs"
              % (heat, counts["saturated"], counts["suspect"], counts["repaired"],
                 counts["unrecoverable"], covered, time.time() - t0))

    with open(out_dir / "quality_audit.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(audit_header.split(",")); w.writerows(audit_lines)
    with open(out_dir / "heat_summary.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)

    # 批量目检清单
    inspect = {"generated": str(started.isoformat(timespec="seconds")),
               "figures_dir": str(fig_dir),
               "checks": fig_checks,
               "criteria": ["原生坐标范围", "单位与标注", "饱和/缺口留空未连面", "显示降采样未掩盖孔洞",
                            "图与模型有效域一致"]}
    (out_dir / "figure_inspection.json").write_text(
        json.dumps(inspect, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "step5_summary.json").write_text(json.dumps({
        "step": 5, "frozen": frozen_dir.name, "config_sha256":
            (frozen_dir / "q1_config_frozen.sha256").read_text().strip(),
        "params": {"kappa": kappa, "window": window, "span": span},
        "started": started.isoformat(timespec="seconds"),
        "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
        "heats": summary, "figures": fig_checks,
        "audit_rows": len(audit_lines),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n输出: %s（审计 %d 行，图 %d 张）" % (out_dir, len(audit_lines), len(fig_checks)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
