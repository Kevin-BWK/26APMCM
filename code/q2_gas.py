# -*- coding: utf-8 -*-
"""Q2 烟气：零段分类、检测/修复、分段线性连续化与解析积分、PCHIP 对照。"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import q2_rules as R


def process_gas(g, cfg):
    """零段分类 + 两遍检测 + 短段修复；返回处理结果与状态。"""
    g = np.asarray(g, dtype=float)
    invalid = ~np.isfinite(g) | (g < 0)
    valid = ~invalid
    zero_info = R.classify_all_zero_segments(g, cfg)
    suspect, no_judge = R.detect_suspects(g, valid, cfg)
    confirmed = R.promote_suspects(suspect, valid, cfg)
    support = valid & ~suspect & ~confirmed
    filled, repaired, sup = R.repair_series(g, confirmed, support, cfg)
    status = R.assemble_status(g, filled, suspect, confirmed, repaired, invalid, zero_info)
    usable = (valid & ~suspect & ~confirmed) | repaired
    return {"filled": filled, "status": status, "usable": usable, "suspect": suspect,
            "confirmed": confirmed, "repaired": repaired, "support": sup,
            "no_judge": no_judge, "invalid": invalid, "zero_info": zero_info, "g": g}


def segments(usable):
    u = np.asarray(usable, dtype=bool)
    d = np.diff(np.concatenate([[0], u.astype(np.int8), [0]]))
    return [(int(s), int(e)) for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1)]


def linear_integral(filled, usable, i0, i1, dt):
    """[i0,i1] 内两两可用的区间求和；线性函数逐段梯形即精确积分。"""
    total = 0.0
    for k in range(int(i0), int(i1)):
        if usable[k] and usable[k + 1]:
            total += 0.5 * (filled[k] + filled[k + 1]) * dt
    return total


def linear_coverage(usable, i0, i1, dt):
    n = 0
    for k in range(int(i0), int(i1)):
        if usable[k] and usable[k + 1]:
            n += 1
    return n * dt / ((i1 - i0) * dt) if i1 > i0 else float("nan")


def pchip_segment_integral(filled, usable, s, e, dt):
    """连续可用段 [s,e] 上 PCHIP 的解析积分（≥3 点，按秒计）；不足 3 点用梯形。"""
    if e <= s:
        return 0.0
    idx = np.arange(s, e + 1)
    keep = idx[usable[idx]]
    if keep.size >= 3:
        x = keep.astype(float) * dt
        p = PchipInterpolator(x, filled[keep], extrapolate=False)
        return float(p.integrate(s * dt, e * dt))
    if keep.size == 2:
        return float(0.5 * (filled[keep[0]] + filled[keep[1]]) * (keep[1] - keep[0]) * dt)
    return 0.0


def pchip_predict(filled, usable, i, j, target):
    """在含 i..j 的连续可用段（排除 target）上用 PCHIP 预测。"""
    s, e = i, j
    while s - 1 >= 0 and usable[s - 1]:
        s -= 1
    while e + 1 < len(filled) and usable[e + 1]:
        e += 1
    keep = np.array([k for k in range(s, e + 1) if usable[k] and k != target], dtype=int)
    if keep.size >= 3:
        p = PchipInterpolator(keep.astype(float), filled[keep], extrapolate=False)
        return float(p(float(target)))
    if keep.size == 2:
        x = keep.astype(float); y = filled[keep]
        return float(y[0] + (y[1] - y[0]) * (target - x[0]) / (x[1] - x[0]))
    return float("nan")
