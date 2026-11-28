# -*- coding: utf-8 -*-
"""Q2 关系描述：按新增氧耗进度五等分，计算同支撑的 G、K、T_A、D_A、V_A 与覆盖。"""
import numpy as np


def u_at(u, q, dt, t):
    """分段二次累计量在任意时刻的值（式 8）。"""
    n = len(u)
    if t <= 0:
        return float(u[0])
    if t >= (n - 1) * dt:
        return float(u[-1])
    k = int(np.floor(t / dt))
    k = min(max(k, 0), n - 2)
    d = t - k * dt
    return float(u[k] + q[k] * d + (q[k + 1] - q[k]) / (2 * dt) * d * d)


def progress(u, q, dt):
    """x(t)=(U(t)-U(0))/(U(T)-U(0))，严格增（q>0 时）。"""
    D = float(u[-1] - u[0])
    return None if D <= 0 else D


def crossing_time(u, q, dt, target):
    """解 u(t)=target，返回时刻；u 单调非减。"""
    n = len(u)
    if target <= u[0]:
        return 0.0
    if target >= u[-1]:
        return (n - 1) * dt
    k = int(np.searchsorted(u, target) - 1)
    k = min(max(k, 0), n - 2)
    lo, hi = k * dt, (k + 1) * dt
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if u_at(u, q, dt, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def integrate_piecewise(y, mask, t0, t1, dt):
    """对分段线性函数在 [t0,t1]∩mask 上积分（mask 按结点，两端均可用才计）。"""
    n = len(y)
    i0 = max(0, int(np.floor(t0 / dt)))
    i1 = min(n - 1, int(np.ceil(t1 / dt)))
    total = 0.0
    for k in range(i0, i1):
        if not (mask[k] and mask[k + 1]):
            continue
        a = max(t0, k * dt); b = min(t1, (k + 1) * dt)
        if b <= a:
            continue
        fa = (a - k * dt) / dt; fb = (b - k * dt) / dt
        ya = y[k] + (y[k + 1] - y[k]) * fa
        yb = y[k] + (y[k + 1] - y[k]) * fb
        total += 0.5 * (ya + yb) * (b - a)
    return total


def length_piecewise(mask, t0, t1, dt):
    """[t0,t1]∩mask 的长度（秒）。"""
    n = len(mask)
    i0 = max(0, int(np.floor(t0 / dt)))
    i1 = min(n - 1, int(np.ceil(t1 / dt)))
    total = 0.0
    for k in range(i0, i1):
        if not (mask[k] and mask[k + 1]):
            continue
        a = max(t0, k * dt); b = min(t1, (k + 1) * dt)
        if b > a:
            total += b - a
    return total


def segment_relations(u, q, g_filled, g_usable, dt, n_seg=5):
    """五段 G/K 表；返回行列表。"""
    n = len(u)
    T = (n - 1) * dt
    D_U = float(u[-1] - u[0])
    rows = []
    if D_U <= 0:
        return [{"seg": m, "applicable": False} for m in range(1, n_seg + 1)]
    bounds = [crossing_time(u, q, dt, u[0] + p * D_U) for p in np.linspace(0, 1, n_seg + 1)]
    for m in range(n_seg):
        t0, t1 = bounds[m], bounds[m + 1]
        T_A = length_piecewise(g_usable, t0, t1, dt)
        D_A = integrate_piecewise(q, np.ones_like(g_usable), t0, t1, dt)
        V_A = integrate_piecewise(g_filled, g_usable, t0, t1, dt)
        seg_len = t1 - t0
        rows.append({
            "seg": m + 1, "applicable": True, "t0_s": t0, "t1_s": t1, "len_s": seg_len,
            "T_A": T_A, "D_A": D_A, "V_A": V_A,
            "G": V_A / T_A if T_A > 0 else float("nan"),
            "K": V_A / D_A if D_A > 1e-12 else float("nan"),
            "c_t": T_A / seg_len if seg_len > 0 else float("nan"),
            "c_U": D_A / ((1.0 / n_seg) * D_U) if D_U > 0 else float("nan"),
        })
    return rows
