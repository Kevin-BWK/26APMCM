# -*- coding: utf-8 -*-
"""Q2 氧耗/氧流量联合反演（凸模型）。

模型（方案 §6.1）：Huber 数据项 + 平方差平滑 + 逐段积分等式 + 非负 + 端点约束。
求解器：CLARABEL（cvxpy）。
"""
import time

import cvxpy as cp
import numpy as np


def visible_scales(Y, visible, dt, cfg):
    """s_U（可见相邻正增量中位数）、s_q（可见首末差/时长）。"""
    o = cfg["oxygen"]
    idx = np.where(visible)[0]
    y = Y[idx]
    d = np.diff(y)
    pos = d[d > 0]
    s_U = max(float(np.median(pos)) if pos.size else 0.0, float(o["s_U_floor"]))
    T = (idx[-1] - idx[0]) * dt if idx.size >= 2 else 0.0
    s_q = max((y[-1] - y[0]) / T if T > 0 else 0.0, float(o["s_q_floor"]))
    return s_U, s_q


def solve_oxygen(Y, visible, cfg, soft_end=False, eta=None):
    """求解 u,q；返回结果字典。"""
    Y = np.asarray(Y, dtype=float)
    visible = np.asarray(visible, dtype=bool)
    N = len(Y)
    dt = float(cfg["data"]["dt"])
    o = cfg["oxygen"]
    et = float(o["eta"] if eta is None else eta)
    delta = float(o["delta"])
    s_U, s_q = visible_scales(Y, visible, dt, cfg)

    u = cp.Variable(N)
    q = cp.Variable(N, nonneg=True)
    idx = np.where(visible)[0]
    cons = [u[0] == Y[idx[0]],
            u[1:] - u[:-1] == dt / 2 * (q[:-1] + q[1:])]
    if not soft_end:
        cons.append(u[-1] == Y[idx[-1]])
    obj = cp.sum(cp.huber((u[idx] - Y[idx]) / s_U, delta)) / idx.size \
        + et / (N - 1) * cp.sum_squares((q[1:] - q[:-1]) / s_q)
    prob = cp.Problem(cp.Minimize(obj), cons)
    t0 = time.time()
    try:
        prob.solve(solver=cp.CLARABEL)
        status = prob.status
    except Exception as exc:      # noqa: BLE001
        return {"status": "error: " + repr(exc), "solve_s": time.time() - t0}
    elapsed = time.time() - t0
    if u.value is None or q.value is None:
        return {"status": status, "solve_s": elapsed}
    u_v = np.asarray(u.value).ravel()
    q_v = np.asarray(q.value).ravel()
    integral = float(np.sum(dt / 2 * (q_v[:-1] + q_v[1:])))
    target = float((u_v[-1] if soft_end else Y[idx[-1]]) - u_v[0])
    closure = abs(integral - target)
    resid = u_v - Y
    return {
        "status": status, "solve_s": elapsed, "N": N,
        "s_U": s_U, "s_q": s_q, "eta": et, "soft_end": bool(soft_end),
        "u": u_v, "q": q_v, "integral": integral, "target": target,
        "closure": closure, "min_q": float(q_v.min()), "median_q": float(np.median(q_v)),
        "max_q": float(q_v.max()), "max_abs_resid": float(np.max(np.abs(resid))),
        "rmse_resid": float(np.sqrt(np.mean(resid ** 2))),
        "end_gap": float(u_v[-1] - Y[idx[-1]]),
        "objective": float(prob.value),
        "huber_linear_frac": float(np.mean(np.abs(resid[idx] / s_U) > delta)),
    }
