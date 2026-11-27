# -*- coding: utf-8 -*-
"""第3步d：峰匹配容差系数的开发炉标定（只用开发炉 1/2/5/6，不碰确认炉）。

规则（已由团队确定，本步只标定系数）：
    tol = min(spacing_factor × 局部采样间隔, neighbor_frac × 到最近邻峰距离)

标定方法：
  1) 取开发炉固定峰（与 3c 相同口径：等距抽样帧的非饱和最大点，谷到谷区间完整）；
  2) 对每个峰隐藏峰顶一个结点，用 S1（两侧线性）恢复该结点，取恢复后 ±6 结点内的最大值位置作为"候选峰"；
  3) 记录：恢复峰位偏差（nm）、峰处局部采样间隔、到最近邻峰的距离；
  4) 在系数网格上计算：匹配率（偏差 ≤ tol）、歧义率（tol ≥ 0.5×邻峰距离）；
  5) 选择规则（先声明）：匹配率 ≥95% 且歧义率 = 0 时，取 tol 最小（系数最小）的一组；
     若无法同时满足，报告无可用系数并保留预设，交团队决定。
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_step3_dev import DEV  # noqa: E402
from q1_step3c_checks import pick_peaks  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SF_GRID = [1.0, 1.5, 2.0, 3.0]
NF_GRID = [0.3, 0.4, 0.5, 0.7]


def recover_row_s1(values_row, usable_row, j):
    """S1 波长方向：两侧最近可用结点线性。返回 (value, left, right) 或 None。"""
    n = len(values_row)
    left = j - 1
    while left >= 0 and not usable_row[left]:
        left -= 1
    right = j + 1
    while right < n and not usable_row[right]:
        right += 1
    if left < 0 or right >= n:
        return None
    x = np.array([0.0, 1.0])
    y = np.array([values_row[left], values_row[right]])
    frac = (j - left) / (right - left)
    return float(y[0] + (y[1] - y[0]) * frac), left, right


def other_peak_distance(wav, row, j, sat_row, search=40):
    """到最近其它局部极大（非饱和）的距离（nm）；无则 inf。"""
    n = len(row)
    lo, hi = max(1, j - search), min(n - 1, j + search + 1)
    best = np.inf
    for k in range(lo, hi):
        if k == j or sat_row[k] or sat_row[k - 1] or sat_row[k + 1]:
            continue
        if row[k] > row[k - 1] and row[k] > row[k + 1]:
            d = abs(wav[k] - wav[j])
            if d > 0:
                best = min(best, d)
    return float(best)


def main() -> int:
    ap_out = PROJECT_ROOT / "results" / "q1" / "run3c_dev_20261127_150152"
    cfg = R.load_config()
    samples = []

    for heat, fname in DEV.items():
        d = q1_io.read_heat(fname)
        values, wav = d["values"], d["wav"]
        sat = values == cfg["data"]["saturation_value"]
        peaks = pick_peaks(values, wav, sat, per_heat=10)
        for p in peaks:
            i, j = p["i"], p["j"]
            usable = ~sat[i]
            rec = recover_row_s1(values[i], usable, j)
            if rec is None:
                continue
            val, left, right = rec
            row_rec = values[i].copy()
            row_rec[j] = val
            row_rec[sat[i]] = np.nan
            lo = max(0, j - 6); hi = min(len(wav), j + 7)
            seg = row_rec[lo:hi]
            if not np.isfinite(seg).any():
                continue
            cand = lo + int(np.nanargmax(seg))
            bias = abs(float(wav[cand] - wav[j]))
            spacing = min(wav[j] - wav[j - 1], wav[j + 1] - wav[j])
            dn = other_peak_distance(wav, values[i], j, sat[i])
            samples.append({"heat": heat, "frame": i, "node": j, "bias_nm": bias,
                            "spacing_nm": float(spacing), "neighbor_nm": dn})

    bias = np.array([s["bias_nm"] for s in samples])
    spacing = np.array([s["spacing_nm"] for s in samples])
    nb = np.array([s["neighbor_nm"] for s in samples])
    finite_nb = np.isfinite(nb)

    rows = []
    for sf, nf in itertools.product(SF_GRID, NF_GRID):
        tol = sf * spacing
        tol = np.where(finite_nb, np.minimum(tol, nf * nb), tol)
        matched = float(np.mean(bias <= tol))
        ambiguous = float(np.mean(finite_nb & (tol >= 0.5 * nb))) if finite_nb.any() else 0.0
        rows.append({"spacing_factor": sf, "neighbor_frac": nf,
                     "match_rate": matched, "ambiguous_rate": ambiguous,
                     "tol_median_nm": float(np.median(tol)),
                     "tol_max_nm": float(np.max(tol))})

    ok = [r for r in rows if r["match_rate"] >= 0.95 and r["ambiguous_rate"] == 0.0]
    ok.sort(key=lambda r: (r["tol_median_nm"], r["spacing_factor"], r["neighbor_frac"]))
    chosen = ok[0] if ok else None

    print("峰样本 %d 个（开发炉 1/2/5/6）" % len(samples))
    print("峰位偏差 nm: 中位 %.3f  p90 %.3f  max %.3f" % (np.median(bias), np.percentile(bias, 90), bias.max()))
    print("局部采样间隔 nm: 中位 %.3f  min %.3f" % (np.median(spacing), spacing.min()))
    if finite_nb.any():
        print("到最近邻峰距离 nm: 中位 %.2f  min %.2f（有 %d 个无邻峰）"
              % (np.median(nb[finite_nb]), nb[finite_nb].min(), int((~finite_nb).sum())))
    print("\n系数网格（匹配率/歧义率/中位容差 nm）：")
    for r in rows:
        print("  sf=%.1f nf=%.1f → 匹配 %.3f 歧义 %.3f tol中位 %.2f 最大 %.2f"
              % (r["spacing_factor"], r["neighbor_frac"], r["match_rate"],
                 r["ambiguous_rate"], r["tol_median_nm"], r["tol_max_nm"]))
    # 补充统计：峰位保持率（±1 个采样间隔）与可分离峰比例（邻峰距离 > 3×间隔）
    keep1 = float(np.mean(bias <= spacing))
    keep2 = float(np.mean(bias <= 2 * spacing))
    sep = float(np.mean(finite_nb & (nb > 3 * spacing)))
    print("\\n峰位保持率：偏差≤1个采样间隔 %.3f；≤2个 %.3f；邻峰距离>3×间隔的比例 %.3f"
          % (keep1, keep2, sep))
    print("\\n选定：", chosen)

    out = {"samples": len(samples),
           "bias_nm": {"median": float(np.median(bias)), "p90": float(np.percentile(bias, 90)),
                       "max": float(bias.max())},
           "spacing_nm": {"median": float(np.median(spacing)), "min": float(spacing.min())},
           "neighbor_nm": ({"median": float(np.median(nb[finite_nb])), "min": float(nb[finite_nb].min())}
                           if finite_nb.any() else None),
           "grid": rows, "chosen": chosen, "keep_rate_1spacing": keep1,
           "keep_rate_2spacing": keep2, "separable_fraction": sep,
           "selection_rule": "匹配率≥95% 且 歧义率=0 时取 tol 中位最小者；不满足则保留预设交团队"}
    ap_out.mkdir(parents=True, exist_ok=True)
    (ap_out / "step3d_peak_match_calibration.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n写出:", ap_out / "step3d_peak_match_calibration.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
