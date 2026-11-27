# -*- coding: utf-8 -*-
"""问题一（Q1）第3步：开发炉比较、参数敏感性与配置冻结。

流程（同一处理矩阵、同一遮挡集合下比较 S1/S2）：
  1) 按固定规则构造三类人工留出（整帧 / 局部波长段 / 孤立点）与人工尖峰注入索引，并保存索引；
  2) 留出点在检测、修复之前置为不可用，避免泄漏；
  3) 向量化检测（窗口邻域中位+MAD）→ 疑似 → 确认 → 时间线性修复 → 处理矩阵；
  4) 恢复预测：时间方向（S1/S2 共用）用线性修复值；波长方向 S1 用两侧线性、S2 用段内 PCHIP；
  5) 指标：归一 MAE/RMSE、覆盖、过冲、负值、耗时、峰位偏差与峰面积变化（波长留出子集）；
  6) 少量参数敏感性：κ∈{4,6,8}、窗宽∈{5,11}、修复跨度∈{1,2}（非笛卡尔全搜）；
  7) 依据硬约束 → 误差/覆盖/耗时 选择配置，写出冻结配置及其哈希。

用法：python code/q1_step3_dev.py --output results/q1/<run_id>
"""
import argparse
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEV = {1: "Attachment 1. Heat No. 6B03205.xlsb",
       2: "Attachment 2. Heat No. 6B03206.xlsb",
       5: "Attachment 5. Heat No. 6C02057.xlsb",
       6: "Attachment 6. Heat No. 6C02058.xlsb"}

# 留出与注入设计（预设，运行前固定；索引保存后不再改变）
HOLDOUT = {
    "frames": {"count": 40, "min_gap": 3},                 # 整帧留出
    "wavelength": {"frames": 60, "node_gap": 5, "edge_margin": 4},  # 每帧 1 个波长结点
    "isolated": {"count": 100, "min_time_gap": 3},         # 孤立点
    "gap2": {"pairs": 20, "min_gap_frames": 5, "wav_stride": 8},  # 连续 2 帧缺口（判别修复跨度）
    "inject": {"count": 200, "amplitude_rel": [0.5, 1.5], "sign": "both"},
}
CONFIGS = [
    {"name": "base_w11_k6_span2", "window": 11, "kappa": 6.0, "span": 2},
    {"name": "w11_k4", "window": 11, "kappa": 4.0, "span": 2},
    {"name": "w11_k8", "window": 11, "kappa": 8.0, "span": 2},
    {"name": "w5_k6", "window": 5, "kappa": 6.0, "span": 2},
    {"name": "w11_span1", "window": 11, "kappa": 6.0, "span": 1},
]


def rng_for(heat, seed):
    return np.random.default_rng((seed * 1000 + heat) % (2 ** 32))


def make_holdouts(values, cfg, heat, seeds):
    """构造三类留出与注入索引（返回 dict of index arrays 与掩码）。"""
    n_t, n_w = values.shape
    sat = values == cfg["data"]["saturation_value"]
    out = {"frames": {}, "wavelength": {}, "isolated": {}, "gap2": {}}
    for seed in seeds:
        rng = rng_for(heat, seed)
        # 整帧：非相邻帧
        cand = np.arange(HOLDOUT["frames"]["min_gap"], n_t - HOLDOUT["frames"]["min_gap"])
        picked = []
        for f in rng.permutation(cand):
            if all(abs(int(f) - p) >= HOLDOUT["frames"]["min_gap"] for p in picked):
                picked.append(int(f))
            if len(picked) >= HOLDOUT["frames"]["count"]:
                break
        out["frames"][seed] = np.array(sorted(picked), dtype=int)

        # 波长结点：每帧 1 个，结点间隔 ≥ node_gap，避开边界与饱和
        wl = []
        frames = rng.permutation(np.arange(0, n_t))[:HOLDOUT["wavelength"]["frames"]]
        for i in sorted(int(x) for x in frames):
            margin = HOLDOUT["wavelength"]["edge_margin"]
            ok = np.where(~sat[i])[0]
            ok = ok[(ok >= margin) & (ok < n_w - margin)]
            if ok.size == 0:
                continue
            cand2 = np.array([j for j in ok
                              if all(abs(int(j) - q) >= HOLDOUT["wavelength"]["node_gap"] for q in wl if q[0] == i)])
            if cand2.size:
                wl.append((i, int(rng.choice(cand2))))
        out["wavelength"][seed] = np.array(wl, dtype=int) if wl else np.empty((0, 2), dtype=int)

        # 孤立点：时间方向两侧需有效
        pts = []
        while len(pts) < HOLDOUT["isolated"]["count"]:
            i = int(rng.integers(1, n_t - 1))
            j = int(rng.integers(0, n_w))
            if sat[i, j] or sat[i - 1, j] or sat[i + 1, j]:
                continue
            if any(abs(i - p[0]) < HOLDOUT["isolated"]["min_time_gap"] and j == p[1] for p in pts):
                continue
            pts.append((i, j))
        out["isolated"][seed] = np.array(pts, dtype=int)

        # 连续 2 帧缺口：用于判别修复跨度 1 与 2（跨度 1 下不可恢复）
        used = set(int(f) for f in out["frames"][seed])
        pairs = []
        starts = rng.permutation(np.arange(1, n_t - 2))
        for s in starts:
            s = int(s)
            if s in used or (s + 1) in used or (s - 1) in used or (s + 2) in used:
                continue
            if any(abs(s - p) < HOLDOUT["gap2"]["min_gap_frames"] for p, _ in pairs):
                continue
            pairs.append((s, s + 1))
            if len(pairs) >= HOLDOUT["gap2"]["pairs"]:
                break
        out["gap2"][seed] = np.array(pairs, dtype=int) if pairs else np.empty((0, 2), dtype=int)

        # 注入尖峰：位置固定，幅度相对该点邻域中位
        inj = []
        tries = 0
        while len(inj) < HOLDOUT["inject"]["count"] and tries < 200000:
            tries += 1
            i = int(rng.integers(1, n_t - 1))
            j = int(rng.integers(1, n_w - 1))
            if sat[i, j]:
                continue
            med = float(np.median([values[i - 1, j], values[i + 1, j]]))
            if med <= 0:
                continue
            rel = float(rng.uniform(*HOLDOUT["inject"]["amplitude_rel"]))
            sign = 1.0 if rng.random() < 0.5 else -1.0
            inj.append((i, j, sign * rel))
        out.setdefault("inject", {})[seed] = np.array(inj, dtype=float)
    return out


def neighbour_counts(values, valid, window):
    """返回每个单元格在窗口内可用邻点数（跨饱和/不可用点的不计）。"""
    half = window // 2
    n_t, n_w = values.shape
    run_before = np.zeros((n_t, n_w), dtype=np.int32)
    run_after = np.zeros((n_t, n_w), dtype=np.int32)
    for i in range(1, n_t):
        run_before[i] = (run_before[i - 1] + 1) * valid[i - 1]
    for i in range(n_t - 2, -1, -1):
        run_after[i] = (run_after[i + 1] + 1) * valid[i + 1]
    cnt = np.zeros((n_t, n_w), dtype=np.int32)
    for d in range(1, half + 1):
        cnt[d:, :] += (run_before[d:, :] >= d)
        cnt[:-d, :] += (run_after[:-d, :] >= d)
    return cnt


def detect_vector(values, valid, cfg, kappa, window):
    """向量化检测：log1p 残差 + 邻域中位/MAD；返回疑似掩码与不可判掩码。"""
    s_min = cfg["detection"]["s_min"]
    half = window // 2
    logv = np.log1p(np.clip(values, 0, None)).astype(np.float32)
    n_t = logv.shape[0]
    # 连续有效游程（逐单元格）：禁止“跳过饱和/不可用点再取更远邻点”
    run_before = np.zeros((n_t, logv.shape[1]), dtype=np.int32)   # i 之前连续有效个数
    run_after = np.zeros((n_t, logv.shape[1]), dtype=np.int32)    # i 之后连续有效个数
    for i in range(1, n_t):
        run_before[i] = (run_before[i - 1] + 1) * valid[i - 1]
    for i in range(n_t - 2, -1, -1):
        run_after[i] = (run_after[i + 1] + 1) * valid[i + 1]
    neigh = []
    for d in range(1, half + 1):
        for sgn in (-1, 1):
            sh = np.full_like(logv, np.nan)
            if sgn < 0:
                sh[d:, :] = np.where(run_before[d:, :] >= d, logv[:-d, :], np.nan)
            else:
                sh[:-d, :] = np.where(run_after[:-d, :] >= d, logv[d:, :], np.nan)
            neigh.append(sh)
    stack = np.stack(neigh)
    cnt = np.sum(np.isfinite(stack), axis=0)
    with np.errstate(all="ignore"):
        med = np.nanmedian(stack, axis=0)
        mad = np.nanmedian(np.abs(stack - med[None]), axis=0)
    scale = np.maximum(cfg["detection"]["mad_scale_factor"] * mad, s_min)
    resid = logv - med
    suspect = (cnt >= cfg["detection"]["min_valid_neighbors"]) & valid & np.isfinite(med) \
        & (np.abs(resid) > kappa * scale)
    no_judge = valid & (cnt < cfg["detection"]["min_valid_neighbors"])
    return suspect, no_judge


def promote_fast(suspect, valid, max_run=2):
    """沿时间方向的游程升级（逐列，2047 列循环，可接受）。"""
    n_t, n_w = suspect.shape
    confirmed = np.zeros_like(suspect)
    for j in range(n_w):
        col = suspect[:, j]
        if not col.any():
            continue
        d = np.diff(np.concatenate([[0], col.astype(np.int8), [0]]))
        starts = np.where(d == 1)[0]
        ends = np.where(d == -1)[0] - 1
        for s, e in zip(starts, ends):
            if e - s + 1 > max_run:
                continue
            left_ok = s - 1 >= 0 and valid[s - 1, j] and not col[s - 1]
            right_ok = e + 1 < n_t and valid[e + 1, j] and not col[e + 1]
            if left_ok and right_ok:
                confirmed[s:e + 1, j] = True
    return confirmed


def repair_fast(values, blocked, valid, span, barrier=None):
    """时间方向线性修复（逐列）。

    barrier=True 的格（真实饱和/硬屏障）不可被修复，且修复段不得跨越它：
    段内遇到 barrier 时拆分，只修复不含 barrier 的子段。
    """
    n_t, n_w = values.shape
    filled = values.copy()
    repaired = np.zeros_like(blocked)
    for j in range(n_w):
        col = blocked[:, j]
        if not col.any():
            continue
        d = np.diff(np.concatenate([[0], col.astype(np.int8), [0]]))
        starts = np.where(d == 1)[0]
        ends = np.where(d == -1)[0] - 1
        for s, e in zip(starts, ends):
            # 按 barrier 拆分子段
            segs, cur = [], s
            for k in range(s, e + 1):
                if barrier is not None and barrier[k, j]:
                    if cur <= k - 1:
                        segs.append((cur, k - 1))
                    cur = k + 1
            if cur <= e:
                segs.append((cur, e))
            for s2, e2 in segs:
                if e2 - s2 + 1 > span:
                    continue
                i0, i1 = s2 - 1, e2 + 1
                if i0 < 0 or i1 >= n_t or not (valid[i0, j] and valid[i1, j]):
                    continue
                if barrier is not None and (barrier[i0, j] or barrier[i1, j]):
                    continue
                y0, y1 = values[i0, j], values[i1, j]
                for k in range(s2, e2 + 1):
                    a = (k - i0) / (i1 - i0)
                    filled[k, j] = (1 - a) * y0 + a * y1
                    repaired[k, j] = True
    return filled, repaired


def recovery_wavelength(filled, usable, wav, pts, barrier=None, want_support=False, max_gap=None):
    """波长方向恢复：S1=两侧线性；S2=段内 PCHIP（≥3 结点），两点段线性。

    barrier=True 的格（真实饱和）不可被跨越：支撑区间含 barrier 时不给预测；
    S2 要求 left..right 处于同一连通可用段内（不能跨任何缺口）。
    """
    res = []
    for i, j in pts:
        left = j - 1
        while left >= 0 and not usable[i, left]:
            left -= 1
        right = j + 1
        while right < len(wav) and not usable[i, right]:
            right += 1
        if left < 0 or right >= len(wav):
            continue
        gap = right - left - 1                      # 两侧支撑之间缺失的结点数
        if max_gap is not None and gap > max_gap:
            continue                                # 波长缺口超过冻结上限：不预测
        if max_gap is None and gap > 1:
            continue                                # 默认上限 1
        if barrier is not None and barrier[i, left:right + 1].any():
            continue                                     # 支撑区间含真实饱和：不给预测
        xs = np.array([wav[left], wav[right]])
        ys = np.array([filled[i, left], filled[i, right]])
        s1 = float(ys[0] + (ys[1] - ys[0]) * (wav[j] - xs[0]) / (xs[1] - xs[0]))
        # S2：以两侧保留支撑确定同一非饱和段（可跨人工缺口），PCHIP 只用段内可用结点
        seg_l, seg_r = left, right
        while seg_l - 1 >= 0 and usable[i, seg_l - 1]:
            seg_l -= 1
        while seg_r + 1 < len(wav) and usable[i, seg_r + 1]:
            seg_r += 1
        keep = [k for k in range(seg_l, seg_r + 1) if usable[i, k] and k != j]
        s2 = float("nan")
        if len(keep) >= 3:
            p = PchipInterpolator(wav[keep], filled[i, keep], extrapolate=False)
            s2 = float(p(wav[j]))
        elif len(keep) == 2:
            x = wav[keep]; y = filled[i, keep]
            s2 = float(y[0] + (y[1] - y[0]) * (wav[j] - x[0]) / (x[1] - x[0]))
        if want_support:
            res.append((i, j, s1, s2, left, right, seg_l, seg_r))
        else:
            res.append((i, j, s1, s2))
    return res


def _area(row, k, wav):
    """谷到谷局部峰面积（梯形，非等距波长）。"""
    n = len(row)
    if not (0 <= k < n):
        return float("nan")
    l = k
    while l > 0 and row[l - 1] <= row[l]:
        l -= 1
    r = k
    while r < n - 1 and row[r + 1] <= row[r]:
        r += 1
    seg_w, seg_v = wav[l:r + 1], row[l:r + 1]
    if len(seg_v) < 2:
        return 0.0
    return float(np.sum((seg_w[1:] - seg_w[:-1]) * (seg_v[1:] + seg_v[:-1]) / 2.0))


def main() -> int:
    ap = argparse.ArgumentParser(description="Q1 第3步：开发炉比较与配置冻结")
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", default=None)
    ap.add_argument("--seeds", default="20261126,20261127,20261128")
    args = ap.parse_args()
    cfg = R.load_config(args.config)
    seeds = [int(s) for s in args.seeds.split(",")]
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()

    rows, sens_rows, holdout_index = [], [], {}
    injection_index = {}
    local_fig_data = {}

    for heat, fname in DEV.items():
        t0 = time.time()
        data = q1_io.read_heat(fname)
        values = data["values"]
        wav = data["wav"]
        sat = values == cfg["data"]["saturation_value"]
        ho = make_holdouts(values, cfg, heat, seeds)
        holdout_index[str(heat)] = {k: {str(s): v.tolist() for s, v in d.items()}
                                    for k, d in ho.items() if k != "inject"}
        injection_index[str(heat)] = {str(s): v.tolist() for s, v in ho["inject"].items()}
        base_valid = ~sat

        for conf in CONFIGS:
            # ---- 构造不可用掩码（三类留出 + 注入不遮挡，只用于检测评估）----
            h_frames = ho["frames"][seeds[0]]
            h_wl = ho["wavelength"][seeds[0]]
            h_iso = ho["isolated"][seeds[0]]
            hold = np.zeros_like(base_valid)
            hold[h_frames, :] = True
            for i, j in h_wl:
                hold[i, j] = True
            for i, j in h_iso:
                hold[i, j] = True
            h_gap2 = ho["gap2"][seeds[0]]
            for i, i2 in h_gap2:
                hold[i, :] = True
                hold[i2, :] = True
            blocked0 = hold.copy()
            valid = base_valid & ~hold

            suspect, no_judge = detect_vector(values, valid, cfg, conf["kappa"], conf["window"])
            confirmed = promote_fast(suspect, valid, max_run=2)
            blocked = blocked0 | confirmed
            support = valid & ~suspect & ~confirmed
            filled, repaired = repair_fast(values, blocked, support, conf["span"], barrier=sat)
            usable = valid & ~confirmed & ~suspect

            # ---- 恢复误差（时间方向，S1/S2 共用）----
            terr, cover_t, total_t = [], 0, 0
            for i in h_frames:
                for j in range(0, values.shape[1], 8):     # 每帧抽 1/8 波长评估，控制耗时
                    total_t += 1
                    if repaired[i, j]:
                        terr.append(abs(filled[i, j] - values[i, j]))
                        cover_t += 1
            iso_err, cover_i, total_i = [], 0, 0
            for i, j in h_iso:
                total_i += 1
                if repaired[i, j]:
                    iso_err.append(abs(filled[i, j] - values[i, j]))
                    cover_i += 1

            # ---- 连续 2 帧缺口：覆盖与误差（判别修复跨度）----
            stride = HOLDOUT["gap2"]["wav_stride"]
            g_err, g_cov, g_tot = [], 0, 0
            for i, i2 in h_gap2:
                for j in range(0, values.shape[1], stride):
                    for ii in (i, i2):
                        g_tot += 1
                        if repaired[ii, j]:
                            g_err.append(abs(filled[ii, j] - values[ii, j]))
                            g_cov += 1

            # ---- 恢复误差（波长方向：S1/S2 对比）----
            wres = recovery_wavelength(filled, usable, wav, h_wl, barrier=sat,
                                       max_gap=cfg["repair"]["wavelength_max_gap_nodes"])
            s1_err = [abs(s1 - values[i, j]) for i, j, s1, s2 in wres]
            s2_err = [abs(s2 - values[i, j]) for i, j, s1, s2 in wres]

            # ---- 附加指标：过冲、负值、峰位偏差、峰面积变化 ----
            tol = cfg["overshoot"]["tol_abs"] + cfg["overshoot"]["tol_rel"] * np.max(np.abs(filled))
            ov_s1 = ov_s2 = neg = 0
            peak_bias, area_rel_s1, area_rel_s2, peak_n = [], [], [], 0
            for i, j, s1, s2 in wres:
                left = j - 1
                while left >= 0 and not usable[i, left]:
                    left -= 1
                right = j + 1
                while right < values.shape[1] and not usable[i, right]:
                    right += 1
                lo = min(filled[i, left], filled[i, right])
                hi = max(filled[i, left], filled[i, right])
                if s1 < lo - tol or s1 > hi + tol:
                    ov_s1 += 1
                if s2 < lo - tol or s2 > hi + tol:
                    ov_s2 += 1
                if s1 < 0 or s2 < 0:
                    neg += 1
                # 峰：留出点是否为局部极大（±2 结点内）
                lo2, hi2 = max(0, j - 2), min(values.shape[1], j + 3)
                seg = values[i, lo2:hi2]
                if np.isfinite(seg).all() and values[i, j] == np.max(seg):
                    peak_n += 1
                    rec1 = filled[i].copy(); rec1[j] = s1
                    rec2 = filled[i].copy(); rec2[j] = s2
                    jt = lo2 + int(np.argmax(values[i, lo2:hi2]))
                    j1 = lo2 + int(np.argmax(rec1[lo2:hi2]))
                    j2 = lo2 + int(np.argmax(rec2[lo2:hi2]))
                    peak_bias.append(abs(wav[j1] - wav[jt]))
                    peak_bias.append(abs(wav[j2] - wav[jt]))
                    a_t = _area(values[i], jt, wav)
                    a1 = _area(rec1, j1, wav)
                    a2 = _area(rec2, j2, wav)
                    if a_t > 0:
                        area_rel_s1.append(abs(a1 - a_t) / a_t)
                        area_rel_s2.append(abs(a2 - a_t) / a_t)

            # 固定分母：全部计划目标（含未成功恢复）的非饱和真值均值
            truths = [values[i, j] for i in h_frames for j in range(0, values.shape[1], 8)] + \
                     [values[i, j] for i, j in h_wl]
            truths = [float(x) for x in truths if x != 65535.0]
            norm = float(np.mean(truths)) if truths else 1.0

            rows.append({
                "heat": heat, "config": conf["name"], "window": conf["window"],
                "kappa": conf["kappa"], "span": conf["span"],
                "suspect": int(suspect.sum()), "confirmed": int(confirmed.sum()),
                "repaired_total": int(repaired.sum()),
                "no_judge": int(no_judge.sum()),
                "frame_MAE": float(np.mean(terr)) if terr else float("nan"),
                "frame_cover": cover_t / max(total_t, 1),
                "iso_MAE": float(np.mean(iso_err)) if iso_err else float("nan"),
                "iso_cover": cover_i / max(total_i, 1),
                "wav_S1_MAE": float(np.mean(s1_err)) if s1_err else float("nan"),
                "wav_S2_MAE": float(np.mean(s2_err)) if s2_err else float("nan"),
                "wav_cover": len(wres) / max(len(h_wl), 1),
                "gap2_MAE": float(np.mean(g_err)) if g_err else float("nan"),
                "gap2_cover": g_cov / max(g_tot, 1),
                "gap2_nMAE_pct": 100 * float(np.mean(g_err)) / norm if g_err and norm else float("nan"),
                "frame_RMSE": float(np.sqrt(np.mean(np.square(terr)))) if terr else float("nan"),
                "wav_S1_RMSE": float(np.sqrt(np.mean(np.square(s1_err)))) if s1_err else float("nan"),
                "wav_S2_RMSE": float(np.sqrt(np.mean(np.square(s2_err)))) if s2_err else float("nan"),
                "ov_s1": ov_s1, "ov_s2": ov_s2, "neg": neg,
                "peak_n": peak_n,
                "peak_bias_nm": float(np.mean(peak_bias)) if peak_bias else float("nan"),
                "area_rel_S1": float(np.mean(area_rel_s1)) if area_rel_s1 else float("nan"),
                "area_rel_S2": float(np.mean(area_rel_s2)) if area_rel_s2 else float("nan"),
                "norm": norm,
                "frame_nMAE_pct": 100 * float(np.mean(terr)) / norm if terr and norm else float("nan"),
                "iso_nMAE_pct": 100 * float(np.mean(iso_err)) / norm if iso_err and norm else float("nan"),
                "wav_S1_nMAE_pct": 100 * float(np.mean(s1_err)) / norm if s1_err and norm else float("nan"),
                "wav_S2_nMAE_pct": 100 * float(np.mean(s2_err)) / norm if s2_err and norm else float("nan"),
                "elapsed_s": round(time.time() - t0, 1),
            })

            if conf["name"] == "base_w5_k6_span2" and heat in (1, 5):
                local_fig_data[heat] = {
                    "wav": wav, "values": values, "filled": filled, "usable": usable,
                    "h_wl": h_wl, "h_frames": h_frames, "h_iso": h_iso,
                }
        print("附件%d 完成 %d 个配置，用时 %.1fs" % (heat, len(CONFIGS), time.time() - t0))

    with open(out_dir / "holdout_index.json", "w", encoding="utf-8") as fh:
        json.dump(holdout_index, fh, ensure_ascii=False)
    with open(out_dir / "injection_index.json", "w", encoding="utf-8") as fh:
        json.dump(injection_index, fh, ensure_ascii=False)

    # ---- 比较表 ----
    import csv
    keys = list(rows[0].keys())
    with open(out_dir / "dev_comparison.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)

    # ---- 选择：硬约束（无空白参数、覆盖>0）→ 恢复误差 → 简单优先 ----
    def score(name):
        sub = [r for r in rows if r["config"] == name]
        e1 = np.array([r["wav_S1_nMAE_pct"] for r in sub], dtype=float)
        e2 = np.array([r["wav_S2_nMAE_pct"] for r in sub], dtype=float)
        cov = np.array([r["wav_cover"] for r in sub], dtype=float)
        return float(min(np.nanmean(e1), np.nanmean(e2))), float(np.nanmin(cov))

    table = []
    for conf in CONFIGS:
        mae, cov = score(conf["name"])
        sub = [r for r in rows if r["config"] == conf["name"]]
        e1 = float(np.nanmean([r["wav_S1_nMAE_pct"] for r in sub]))
        e2 = float(np.nanmean([r["wav_S2_nMAE_pct"] for r in sub]))
        table.append({"config": conf["name"], "wav_best_nMAE_pct_mean": mae,
                      "wav_S1_nMAE_pct_mean": e1, "wav_S2_nMAE_pct_mean": e2,
                      "wav_cover_min": cov,
                      "suspect_mean": float(np.mean([r["suspect"] for r in sub])),
                      "repaired_mean": float(np.mean([r["repaired_total"] for r in sub])),
                      "gap2_cover_mean": float(np.mean([r["gap2_cover"] for r in sub]))})
    table.sort(key=lambda x: (x["wav_best_nMAE_pct_mean"] if np.isfinite(x["wav_best_nMAE_pct_mean"]) else 1e9))
    best_err = table[0]["wav_best_nMAE_pct_mean"]
    tied = [x for x in table
            if np.isfinite(x["wav_best_nMAE_pct_mean"]) and x["wav_best_nMAE_pct_mean"] <= best_err * 1.05]
    tied.sort(key=lambda x: (x["suspect_mean"], -x.get("gap2_cover_mean", 0.0), x["wav_best_nMAE_pct_mean"]))
    best = tied[0]["config"]
    print("\n候选排序（按波长留出、S1/S2 中较小者归一 MAE）：")
    for t in table:
        print("  %-18s S1=%8.3f%% S2=%8.3f%% 波长覆盖min=%.3f 2帧覆盖=%.2f 疑似均值=%.0f 修复均值=%.0f"
              % (t["config"], t["wav_S1_nMAE_pct_mean"], t["wav_S2_nMAE_pct_mean"],
                 t["wav_cover_min"], t["gap2_cover_mean"], t["suspect_mean"], t["repaired_mean"]))

    # ---- 冻结配置 ----
    chosen = next(c for c in CONFIGS if c["name"] == best)
    frozen = json.loads(json.dumps(cfg))
    frozen["frozen"] = {"date": datetime.now().astimezone().date().isoformat(),
                        "state": "step3_frozen_dev",
                        "chosen_config": chosen,
                        "selection_basis": "硬约束→波长留出归一MAE在最优5%%相对范围内视为并列→取疑似标记数最少者；不以替换更多或误差微小差异判优",
                        "holdout": HOLDOUT, "configs_compared": CONFIGS,
                        "seeds": seeds}
    frozen["detection"]["window_frames"] = chosen["window"]
    frozen["detection"]["kappa"] = chosen["kappa"]
    frozen["repair"]["max_span_frames"] = chosen["span"]
    text = json.dumps(frozen, ensure_ascii=False, indent=2)
    (out_dir / "q1_config_frozen.json").write_bytes(text.encode("utf-8"))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    (out_dir / "q1_config_frozen.sha256").write_bytes((digest + "\n").encode("utf-8"))

    # ---- 典型局部图 ----
    if local_fig_data:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        heat = 1 if 1 in local_fig_data else list(local_fig_data)[0]
        D = local_fig_data[heat]
        fig, axes = plt.subplots(2, 1, figsize=(9.0, 6.4))
        # 上：一个波长留出点的恢复
        i, j = D["h_wl"][0]
        lo = max(0, j - 6); hi = min(len(D["wav"]), j + 7)
        axes[0].plot(D["wav"][lo:hi], D["values"][i, lo:hi], "o-", ms=3, label="observed/true")
        axes[0].plot(D["wav"][j], D["values"][i, j], "r*", ms=12, label="held-out truth")
        axes[0].plot(D["wav"][j], D["filled"][i, j], "g^", ms=9, label="recovered (time)")
        axes[0].set_title("heat %d frame %d: held wavelength node (index %d)" % (heat, i, j))
        axes[0].set_xlabel("wavelength (nm)"); axes[0].set_ylabel("intensity"); axes[0].legend(fontsize=7)
        # 下：整帧留出在若干波长上的时间曲线
        f = int(D["h_frames"][0])
        jj = [j for j in range(0, len(D["wav"]), max(1, len(D["wav"]) // 3))][:3]
        tt = np.arange(max(0, f - 4), min(len(D["values"]), f + 5))
        for jw in jj:
            axes[1].plot(tt, D["values"][tt, jw], "o-", ms=3, label="true %0.0f nm" % D["wav"][jw])
            axes[1].plot(f, D["filled"][f, jw], "r*", ms=10)
        axes[1].set_title("heat %d frame %d held entirely (red star = recovered)" % (heat, f))
        axes[1].set_xlabel("frame index"); axes[1].set_ylabel("intensity"); axes[1].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(out_dir / "step3_local_examples.png", dpi=130, bbox_inches="tight")
        plt.close(fig)

    import hashlib as _h
    code_hashes = {name: _h.sha256((PROJECT_ROOT / "code" / name).read_bytes()).hexdigest()
                   for name in ("q1_config.json", "q1_rules.py", "q1_io.py", "q1_surface.py", "q1_step3_dev.py")}
    summary = {
        "step": 3, "config_version": cfg["config_version"],
        "code_hashes": code_hashes,
        "started": started.isoformat(timespec="seconds"),
        "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
        "dev_heats": list(DEV), "seeds": seeds, "holdout": HOLDOUT,
        "comparison": table, "chosen": chosen, "frozen_config_sha256": digest,
        "artifacts": ["dev_comparison.csv", "holdout_index.json", "injection_index.json",
                      "q1_config_frozen.json", "q1_config_frozen.sha256",
                      "step3_local_examples.png"],
    }
    (out_dir / "step3_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n冻结配置: %s（sha256 %s…）" % (best, digest[:16]))
    print("第3步完成，输出: %s" % out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
