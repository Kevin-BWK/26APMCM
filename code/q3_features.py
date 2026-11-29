# -*- coding: utf-8 -*-
"""Q3 因果特征：单侧筛查、24 公共带精确积分、当前/5 秒历史与氧耗状态。"""
import numpy as np


def band_matrices(wav, lam_l, lam_r, n_bands):
    """返回 M1 (n_wav, B)、E (n_seg, B)、band 宽度。"""
    edges = np.linspace(lam_l, lam_r, n_bands + 1)
    n_wav = len(wav)
    seg = n_wav - 1
    M1 = np.zeros((n_wav, n_bands))
    E = np.zeros((seg, n_bands))
    dw = np.diff(wav)
    for b in range(n_bands):
        lo, hi = edges[b], edges[b + 1]
        a = np.maximum(wav[:-1], lo)
        d = np.minimum(wav[1:], hi)
        length = np.maximum(d - a, 0.0)
        ok = length > 0
        fa = (a - wav[:-1]) / dw
        fd = (d - wav[:-1]) / dw
        wR = np.where(ok, length / 2.0 * (fa + fd), 0.0)
        wL = length - wR
        M1[:-1, b] += wL
        M1[1:, b] += wR
        E[:, b] = ok.astype(float)
    return M1, E, np.diff(edges)


def causal_mask(I, cfg):
    """此前最多 10 帧、至少 4 邻点的对数稳健筛查；返回 Vc 与疑似计数。"""
    d = cfg["data"]
    hist = int(d["detect_history_frames"])
    kappa = float(d["kappa"])
    min_nb = int(d["min_neighbors"])
    factor = float(d["mad_factor"])
    s_min = float(d["s_min"])
    I = np.asarray(I, dtype=float)
    n, m = I.shape
    V0 = np.isfinite(I) & (I >= 0) & (I != d["saturation_value"])
    run = np.zeros((n, m), dtype=np.int32)
    for i in range(1, n):
        run[i] = np.where(V0[i], run[i - 1] + 1, 0)
    Vc = V0.copy()
    n_suspect = 0
    for i in range(1, n):
        r = run[i]
        if not V0[i].any():
            continue
        W = np.full((hist, m), np.nan)
        for lag in range(1, hist + 1):
            ok = r >= lag + 1
            if ok.any():
                W[lag - 1, ok] = I[i - lag, ok]
        with np.errstate(all="ignore"):
            med = np.nanmedian(W, axis=0)
            mad = np.nanmedian(np.abs(W - med), axis=0)
        cnt = np.sum(np.isfinite(W), axis=0)
        s = np.maximum(factor * mad, s_min)
        Q = V0[i] & (cnt >= min_nb) & (np.abs(I[i] - med) > kappa * s)
        Vc[i] = V0[i] & ~Q
        n_suspect += int(Q.sum())
    return Vc, n_suspect


def band_values(I, Vc, M1, E, widths):
    """逐帧 24 带平均强度；任一相交段端点不可用则该带缺失。"""
    n = I.shape[0]
    out = np.full((n, len(widths)), np.nan)
    for i in range(n):
        seg_ok = Vc[i, :-1] & Vc[i, 1:]
        bad = (~seg_ok).astype(float) @ E
        vals = I[i] @ M1 / widths
        vals[bad > 0] = np.nan
        out[i] = vals
    return out


def features(bands, t, Y, cfg):
    """返回 X (n,150) 与质量数组。"""
    d = cfg["data"]
    n = bands.shape[0]
    B = bands.shape[1]
    full = ~np.isnan(bands).any(axis=1)
    L = np.where(full, np.mean(bands, axis=1), np.nan)
    c = np.full((n, 2 * B + 1), np.nan)
    c[:, :B] = np.log1p(bands)
    Ls = np.maximum(L, 1e-12)
    c[:, B:2 * B] = bands / Ls[:, None]
    c[:, 2 * B] = np.log1p(L)
    mean = np.full_like(c, np.nan)
    slope = np.full_like(c, np.nan)
    for i in range(n):
        lo = max(0, i - (int(d["history_frames"]) - 1))
        win = c[lo:i + 1]
        with np.errstate(all="ignore"):
            mean[i] = np.nanmean(win, axis=0) if np.isfinite(win).any() else np.nan
        if i >= 10 and np.isfinite(c[i]).all() and np.isfinite(c[i - 10]).all():
            slope[i] = (c[i] - c[i - 10]) / 5.0
    u = np.full((n, 3), np.nan)
    u[:, 0] = t / 100.0
    u[:, 1] = (Y - Y[0]) / 1000.0
    if n > 10:
        u[10:, 2] = (Y[10:] - Y[:-10]) / 5.0
    X = np.concatenate([c, mean, slope, u], axis=1)
    quality = {
        "band_valid_frac": float(np.mean(~np.isnan(bands))),
        "full_band_frac": float(np.mean(full)),
        "feature_finite_frac_current": float(np.mean(np.isfinite(c[:, :B]))),
    }
    return X, quality
