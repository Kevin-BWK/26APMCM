# -*- coding: utf-8 -*-
"""Q2 时延：固定源端共同支撑的窗口相关扫描（方案 §7.3）。"""
import numpy as np


def buffer_mask(usable, zero_segments, buffer_frames):
    """零段及两侧各 buffer 帧标不可用。"""
    mask = np.asarray(usable, dtype=bool).copy()
    n = len(mask)
    for s, e in zero_segments:
        mask[max(0, s - buffer_frames):min(n, e + 1 + buffer_frames)] = False
    return mask


def detrend(times, y):
    x = times - times.mean()
    A = np.vstack([np.ones_like(x), x]).T
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    return y - A @ beta


def scan_windows(q, g, q_ok, g_ok, dt, cfg):
    """返回逐窗口结果与诊断。"""
    d = cfg["delay"]
    win = int(round(d["window_s"] / dt))
    step = int(round(d["step_s"] / dt))
    msh = int(round(d["max_shift_s"] / dt))
    n = len(q)
    t = np.arange(n) * dt
    out = []
    for start in range(msh, n - win - msh, step):
        idx = np.arange(start, start + win)
        # 固定共同支撑：所有候选时移都需气体可用，源端氧流量可用
        common = np.ones(win, dtype=bool)
        for m in range(-msh, msh + 1):
            common &= g_ok[idx + m]
        common &= q_ok[idx]
        n_common = int(common.sum())
        if n_common < max(int(d["min_support_abs"]), int(np.ceil(d["min_support_frac"] * win))):
            out.append({"start_s": t[start], "n_common": n_common, "status": "support_insufficient"})
            continue
        sub = idx[common]
        e_q = detrend(t[sub], q[sub])
        if np.linalg.norm(e_q) == 0:
            out.append({"start_s": t[start], "n_common": n_common, "status": "degenerate_source"})
            continue
        q_mean = float(q[sub].mean())
        q_cv = float(q[sub].std() / q_mean) if q_mean > 0 else float("nan")
        rs = []
        for m in range(-msh, msh + 1):
            e_g = detrend(t[sub], g[sub + m])
            den = np.linalg.norm(e_q) * np.linalg.norm(e_g)
            rs.append(float(e_q @ e_g / den) if den > 0 else 0.0)
        rs = np.asarray(rs)
        k = int(np.argmax(np.abs(rs)))
        far = [abs(rs[i]) for i in range(len(rs)) if abs(i - k) >= 10]
        margin = float(abs(rs[k]) - (max(far) if far else 0.0))
        tau = (k - msh) * dt
        out.append({"start_s": t[start], "n_common": n_common, "status": "scanned",
                    "tau_s": float(tau), "abs_r": float(abs(rs[k])), "r": float(rs[k]),
                    "margin": margin, "q_mean": q_mean, "q_cv": q_cv,
                    "peak_at_edge": bool(k == 0 or k == len(rs) - 1),
                    "corr_curve": rs.tolist()})
    return out
