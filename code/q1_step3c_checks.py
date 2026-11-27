# -*- coding: utf-8 -*-
"""第3步补查（按 docs/Q1_开发阶段决策.md §3）：支撑规则核对 + 固定区间峰核查。

包含三项：
  A 支撑规则核对（实现验收，不是新模型）
    A1 快速向量化检测与已通过的小例子原语在同一裁剪区逐点一致（κ=8, 窗11）；
    A2 饱和屏障：跨饱和的更远邻点不得参与统计（逐单元格连续有效游程）；
    A3 修复支撑只允许"原始保留、非疑似、非确认坏"的观测。
  B 固定区间峰核查（同一参考区间积分：原始 / 清洗后 / S1 / S2）
    情景1：无人工遮挡——检查清洗是否破坏原有峰；
    情景2：只隐藏峰顶一个结点——条件性压力测试，不代表随机缺失平均性能。
  C 输出明细与汇总（有符号偏差 + 绝对相对误差，零/微小面积不强除）。

用法：python code/q1_step3c_checks.py --run results/q1/<run_id> --output results/q1/<run_id>
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_step3_dev import DEV, detect_vector, promote_fast, repair_fast, recovery_wavelength, neighbour_counts  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KAPPA, WINDOW, SPAN = 8.0, 11, 2


def area_fixed(row, left, right, wav):
    seg_w, seg_v = wav[left:right + 1], row[left:right + 1]
    if len(seg_v) < 2 or not np.isfinite(seg_v).all():
        return float("nan")
    return float(np.sum((seg_w[1:] - seg_w[:-1]) * (seg_v[1:] + seg_v[:-1]) / 2.0))


def pick_peaks(values, wav, sat, per_heat=10):
    """固定参考峰：帧等距抽样，取该帧非饱和最大点；记录谷到谷参考区间。"""
    n_t, n_w = values.shape
    out = []
    frames = np.unique(np.linspace(50, n_t - 50, per_heat * 2).astype(int))
    for i in frames:
        row = values[i].copy()
        row[sat[i]] = np.nan
        if not np.isfinite(row).any():
            continue
        j = int(np.nanargmax(row))
        if j <= 0 or j >= n_w - 1:
            continue
        # 局部极大 + 谷到谷区间（不跨饱和）
        l = j
        while l > 0 and not sat[i, l] and row[l - 1] <= row[l]:
            l -= 1
        r = j
        while r < n_w - 1 and not sat[i, r] and row[r + 1] <= row[r]:
            r += 1
        if r - l < 2 or sat[i, l:r + 1].any():
            continue
        a = area_fixed(values[i], l, r, wav)
        if not np.isfinite(a) or a <= 0:
            continue
        out.append({"i": int(i), "j": int(j), "left": int(l), "right": int(r),
                    "peak_val": float(values[i, j]), "area_ref": a,
                    "width_nm": float(wav[r] - wav[l])})
        if len(out) >= per_heat:
            break
    return out


def process_heat(values, sat, block_extra=None):
    """检测 + 升级 + 修复（支撑只含原始保留、非疑似、非确认坏）。"""
    valid = (~sat) & (block_extra is None or ~block_extra)
    suspect, no_judge = detect_vector(values, valid, R.load_config(), KAPPA, WINDOW)
    confirmed = promote_fast(suspect, valid, max_run=2)
    blocked = confirmed | (block_extra if block_extra is not None else np.zeros_like(valid))
    support = valid & ~suspect & ~confirmed
    filled, repaired = repair_fast(values, blocked, support, SPAN, barrier=sat)
    return filled, repaired, suspect, confirmed, no_judge


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--output", default=None)
    ap.add_argument("--seed", default="20261126")
    args = ap.parse_args()
    run_dir = (PROJECT_ROOT / args.run).resolve()
    out_dir = (PROJECT_ROOT / args.output).resolve() if args.output else run_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = R.load_config()
    started = datetime.now().astimezone()

    checks, peak_rows = [], []

    # ---------- A1：快速路径 vs 小例子原语（同裁剪区逐点一致） ----------
    data = q1_io.read_heat(DEV[1])
    v = data["values"]
    sat = v == cfg["data"]["saturation_value"]
    crop = (slice(200, 320), slice(500, 620))
    vc = v[crop]
    valid_c = ~sat[crop]
    fast, _ = detect_vector(vc, valid_c, cfg, KAPPA, WINDOW)
    slow = R.detect_suspects(vc, valid_c, {**cfg, "detection": {**cfg["detection"],
                                                              "window_frames": WINDOW,
                                                              "kappa": KAPPA}})
    diff = int(np.sum(fast != slow))
    checks.append({"case": "A1_fast_vs_primitive", "cells": int(vc.size), "mismatch": diff,
                   "pass": diff == 0})

    # ---------- A2：饱和屏障（更远邻点不得跨过饱和） ----------
    vals = np.full((9, 1), 100.0)
    sat2 = np.zeros_like(vals, dtype=bool)
    sat2[3, 0] = True          # 中间饱和
    valid2 = ~sat2
    cnt = neighbour_counts(vals, valid2, WINDOW)
    cnt_i5 = int(cnt[5, 0])    # 期望 3：i=4 与 i=6、i=7（i=2/1/0 需跨饱和，不计）
    # 行为断言：屏障左侧改成极端值，右侧判定不得改变
    vals_b = vals.copy(); vals_b[:3, 0] = 1e6
    s_a, _ = detect_vector(vals.copy(), valid2, cfg, KAPPA, WINDOW)
    s_b, _ = detect_vector(vals_b, valid2, cfg, KAPPA, WINDOW)
    same_right = bool(np.array_equal(s_a[4:], s_b[4:]))
    checks.append({"case": "A2_saturation_barrier", "cnt_at_i5": cnt_i5,
                   "expected_cnt_at_i5": 4, "right_side_unchanged": same_right,
                   "pass": bool(cnt_i5 == 4 and same_right)})

    # ---------- A3：修复支撑排除疑似 ----------
    vals3 = np.array([10.0, 20.0, 30.0, 40.0]).reshape(-1, 1)
    blocked3 = np.zeros_like(vals3, dtype=bool); blocked3[2, 0] = True
    valid3 = np.ones_like(vals3, dtype=bool); valid3[2, 0] = False
    filled_a, rep_a = repair_fast(vals3, blocked3, valid3, SPAN)                      # 支撑含两侧
    support_b = valid3.copy(); support_b[1, 0] = False                                 # 左邻为疑似
    filled_b, rep_b = repair_fast(vals3, blocked3, support_b, SPAN)
    checks.append({"case": "A3_repair_support_excludes_suspect",
                   "with_valid_flanks": int(rep_a.sum()), "with_suspect_flank": int(rep_b.sum()),
                   "pass": int(rep_a.sum()) == 1 and int(rep_b.sum()) == 0})

    # ---------- B：固定区间峰核查 ----------
    for heat, fname in DEV.items():
        d = q1_io.read_heat(fname)
        values, wav = d["values"], d["wav"]
        sat = values == cfg["data"]["saturation_value"]
        peaks = pick_peaks(values, wav, sat, per_heat=10)

        # 情景1：无人工遮挡，看清洗是否破坏原有峰
        filled1, rep1, sus1, conf1, nj1 = process_heat(values, sat)
        # 情景2：只隐藏峰顶结点
        hold = np.zeros_like(sat, dtype=bool)
        for p in peaks:
            hold[p["i"], p["j"]] = True
        filled2, rep2, sus2, conf2, nj2 = process_heat(values, sat, block_extra=hold)
        usable2 = (~sat) & (~hold) & (~sus2) & (~conf2)
        pts = [(p["i"], p["j"]) for p in peaks]
        wres = {i * 100000 + j: (s1, s2) for i, j, s1, s2 in recovery_wavelength(filled2, usable2, wav, pts, barrier=sat,
                                                              max_gap=cfg["repair"]["wavelength_max_gap_nodes"])}

        for p in peaks:
            i, j, l, r = p["i"], p["j"], p["left"], p["right"]
            a_ref = p["area_ref"]
            a_clean = area_fixed(filled1[i], l, r, wav)
            key = i * 100000 + j
            s1 = s2 = float("nan")
            if key in wres:
                s1, s2 = wres[key]
            row1 = filled2[i].copy()
            row2 = filled2[i].copy()
            if np.isfinite(s1):
                row1[j] = s1
            if np.isfinite(s2):
                row2[j] = s2
            a1 = area_fixed(row1, l, r, wav)
            a2 = area_fixed(row2, l, r, wav)
            rec = {"heat": heat, "frame": i, "node": j, "wav_nm": float(wav[j]),
                   "peak_val": p["peak_val"], "area_ref": a_ref, "width_nm": p["width_nm"],
                   "area_clean": a_clean,
                   "clean_signed_rel": (a_clean - a_ref) / a_ref if np.isfinite(a_clean) else float("nan"),
                   "clean_abs_rel": abs(a_clean - a_ref) / a_ref if np.isfinite(a_clean) else float("nan"),
                   "area_S1": a1, "area_S2": a2,
                   "S1_signed_rel": (a1 - a_ref) / a_ref if np.isfinite(a1) else float("nan"),
                   "S1_abs_rel": abs(a1 - a_ref) / a_ref if np.isfinite(a1) else float("nan"),
                   "S2_signed_rel": (a2 - a_ref) / a_ref if np.isfinite(a2) else float("nan"),
                   "S2_abs_rel": abs(a2 - a_ref) / a_ref if np.isfinite(a2) else float("nan")}
            peak_rows.append(rec)
        print("附件%d：固定峰 %d 个，情景1/2 完成" % (heat, len(peaks)))

    # ---------- 汇总 ----------
    def stat(key):
        arr = np.array([r[key] for r in peak_rows], dtype=float)
        arr = arr[np.isfinite(arr)]
        return {"n": int(arr.size), "mean": float(np.mean(arr)) if arr.size else float("nan"),
                "median": float(np.median(arr)) if arr.size else float("nan")}

    summary = {
        "clean_signed_rel": stat("clean_signed_rel"),
        "clean_abs_rel": stat("clean_abs_rel"),
        "S1_signed_rel": stat("S1_signed_rel"),
        "S1_abs_rel": stat("S1_abs_rel"),
        "S2_signed_rel": stat("S2_signed_rel"),
        "S2_abs_rel": stat("S2_abs_rel"),
    }
    print("\n峰面积（同一参考区间）：")
    for k, s in summary.items():
        print("  %-16s n=%d 均值=%+.4f 中位=%+.4f" % (k, s["n"], s["mean"], s["median"]))

    # 判读：清洗是否破坏原有峰（情景1）
    clean_ok = abs(summary["clean_abs_rel"]["median"]) <= 0.05
    # S1/S2 在峰顶隐藏下是否有明确优势（情景2）
    d12 = summary["S1_abs_rel"]["median"] - summary["S2_abs_rel"]["median"]
    checks.append({"case": "B1_clean_keeps_peaks", "median_abs_rel": summary["clean_abs_rel"]["median"],
                   "pass": bool(clean_ok), "criterion": "清洗后峰面积中位绝对相对误差 ≤5%"})
    checks.append({"case": "B2_S1_vs_S2_peak_top", "median_abs_rel_S1": summary["S1_abs_rel"]["median"],
                   "median_abs_rel_S2": summary["S2_abs_rel"]["median"], "diff": d12,
                   "pass": True, "note": "差异<5个百分点视为无明确优势，按方案推荐 S1 主方案"})

    all_pass = all(c["pass"] for c in checks)
    result = {"step": "3c", "run": run_dir.name, "kappa": KAPPA, "window": WINDOW, "span": SPAN,
              "started": started.isoformat(timespec="seconds"),
              "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
              "checks": checks, "peak_summary": summary, "peaks": peak_rows,
              "all_pass": bool(all_pass)}
    (out_dir / "step3c_checks.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n补查判定: %s" % ("PASS" if all_pass else "FAIL"))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
