# -*- coding: utf-8 -*-
"""问题一（Q1）规则与原语：状态、检测、升级、修复、峰匹配、过冲。

设计原则：
  * 所有阈值/窗口来自 `q1_config.json`，代码里不出现散落参数；
  * 状态与掩码分离：原值、来源、状态各自保留；
  * 饱和是不可跨越屏障；疑似点不自动删除；确认坏点才可修复；
  * 无法判断返回 NO_JUDGEMENT，无合法支撑返回 UNRECOVERABLE，禁止静默补零/外推。

本模块只提供原语，不负责 S1/S2 曲面构造（第2步）。
"""
import json
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "code" / "q1_config.json"

# 状态（字符串与配置一致）
VALID = "valid"
SATURATED = "saturated"
SUSPECT = "suspect"
CONFIRMED_BAD = "confirmed_bad"
REPAIRED = "repaired"
UNRECOVERABLE = "unrecoverable"
ARTIFICIAL = "artificial_holdout"
NO_JUDGEMENT = "no_judgement"   # 支撑不足，无法判断（方案要求单列）

# 状态编码（落盘用；与字符串状态一一对应）
CODES = {VALID: 1, REPAIRED: 2, SUSPECT: 4, CONFIRMED_BAD: 8,
         SATURATED: 16, UNRECOVERABLE: 32, ARTIFICIAL: 64}
USABLE = (CODES[VALID], CODES[REPAIRED])


def load_config(path=None):
    p = Path(path) if path else CONFIG_PATH
    return json.loads(Path(p).read_text(encoding="utf-8"))


def close(a, b, cfg):
    """工程数值容限：|a-b| <= abs + rel*max(|a|,|b|)。"""
    tol = cfg["engineering_tolerance"]
    return abs(a - b) <= tol["abs"] + tol["rel"] * max(abs(a), abs(b))


# ---------------------------------------------------------------- 基础掩码
def saturation_mask(values, sat_value=65535):
    return values == sat_value


def neighbour_stats(column, i, valid_mask, cfg):
    """同波长时间方向、排除中心的邻域中位数与稳健尺度；不足则返回 None。

    窗口按“总窗宽”计（含中心），统计排除中心、饱和、已确认坏点与不可用点。
    不跨饱和区扩窗：邻域遇到饱和即截断该侧。
    """
    det = cfg["detection"]
    w = det["window_frames"]
    half = w // 2
    left, right = [], []
    for k in range(i - 1, max(-1, i - half - 1), -1):
        if k < 0 or not valid_mask[k]:
            break
        left.append(column[k])
    for k in range(i + 1, min(len(column), i + half + 1)):
        if k >= len(column) or not valid_mask[k]:
            break
        right.append(column[k])
    neigh = left + right
    if len(neigh) < det["min_valid_neighbors"]:
        return None
    neigh = np.asarray(neigh, dtype=float)
    med = float(np.median(neigh))
    mad = float(np.median(np.abs(neigh - med)))
    scale = max(det["mad_scale_factor"] * mad, det["s_min"])
    return med, scale, len(neigh)


def detect_suspects(stack, valid_mask, cfg):
    """对 [时间 × 波长] 栈做 log1p 残差检测，返回 bool 掩码（True=疑似）。

    只标记，不删除；尺度为 0 时用 s_min 兜底，禁止阈值退化为 0。
    """
    det = cfg["detection"]
    kappa = det["kappa"]
    n_t, n_w = stack.shape
    logv = np.log1p(np.clip(stack, 0, None))
    out = np.zeros((n_t, n_w), dtype=bool)
    for j in range(n_w):
        col = logv[:, j]
        for i in range(n_t):
            if not valid_mask[i, j]:
                continue
            st = neighbour_stats(col, i, valid_mask[:, j], cfg)
            if st is None:
                continue
            med, scale, _ = st
            if abs(col[i] - med) > kappa * scale:
                out[i, j] = True
    return out


# ---------------------------------------------------------------- 升级
def time_runs(mask_col):
    """把一列布尔掩码切成 [(start, end_inclusive)] 的连续段。"""
    runs, start = [], None
    for i, v in enumerate(mask_col):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(mask_col) - 1))
    return runs


def promote_suspects(suspect, valid_mask, cfg):
    """疑似 → 确认坏：段长 ≤ max_run 且两侧邻帧有效（非饱和/非疑似/非确认坏）。"""
    prom = cfg["promotion"]
    max_run = prom["max_run_frames"]
    confirmed = np.zeros_like(suspect)
    for j in range(suspect.shape[1]):
        for s, e in time_runs(suspect[:, j]):
            run_len = e - s + 1
            left_ok = s - 1 >= 0 and valid_mask[s - 1, j] and not suspect[s - 1, j]
            right_ok = e + 1 < suspect.shape[0] and valid_mask[e + 1, j] and not suspect[e + 1, j]
            if run_len <= max_run and left_ok and right_ok:
                confirmed[s:e + 1, j] = True
    return confirmed


# ---------------------------------------------------------------- 修复
def repair_plan(stack, blocked, valid_mask, cfg):
    """为被阻断（缺失/确认坏）的位置制定线性修复计划。

    返回 dict[(i,j)] = {"value": v, "support": [(i0,j),(i1,j)]}（仅可修复者）；
    其余阻断位置不出现在结果中，即不可恢复。
    规则：同波长、时间方向、只用两侧原始有效观测、跨度 ≤ max_span、不跨饱和、不修端点、不级联。
    """
    rep = cfg["repair"]
    span = rep["max_span_frames"]
    n_t, n_w = stack.shape
    plan = {}
    for j in range(n_w):
        blocked_col = blocked[:, j]
        for s, e in time_runs(blocked_col):
            run_len = e - s + 1
            i0, i1 = s - 1, e + 1
            if i0 < 0 or i1 >= n_t:          # 缺失端点：不外推
                continue
            if run_len > span:               # 超长缺段：不修复
                continue
            if not (valid_mask[i0, j] and valid_mask[i1, j]):  # 支撑不可用（含饱和屏障）
                continue
            y0, y1 = float(stack[i0, j]), float(stack[i1, j])
            for k in range(s, e + 1):
                a = (k - i0) / (i1 - i0)
                plan[(k, j)] = {"value": (1 - a) * y0 + a * y1,
                                "support": [(i0, j), (i1, j)]}
    return plan


# ---------------------------------------------------------------- 峰匹配 / 积分
def local_spacing(wav, k):
    """结点 k 处的局部采样间隔（取左右间隔的较小者）。"""
    left = wav[k] - wav[k - 1] if k > 0 else np.inf
    right = wav[k + 1] - wav[k] if k < len(wav) - 1 else np.inf
    return float(min(left, right))


def match_tolerance(wav, k, neighbor_peak_k, cfg):
    """峰匹配容差 = min(spacing_factor×局部间隔, neighbor_frac×到最近邻峰距离)。"""
    pm = cfg["peak_match"]
    s = local_spacing(wav, k)
    if neighbor_peak_k is None:
        return pm["spacing_factor"] * s
    d = abs(wav[k] - wav[neighbor_peak_k])
    return float(min(pm["spacing_factor"] * s, pm["neighbor_frac"] * d))


def within_range(value, corners, cfg):
    """过冲检查：math range + 预设数值容限。corners 为局部支撑范围。"""
    lo, hi = float(np.min(corners)), float(np.max(corners))
    o = cfg["overshoot"]
    tol = o["tol_abs"] + o["tol_rel"] * max(abs(lo), abs(hi))
    return (value >= lo - tol) and (value <= hi + tol)


def wavelength_segments(valid_row):
    """把一帧的有效波长点切成连续段，返回 [(start, end_inclusive)]。"""
    runs, start = [], None
    for j, v in enumerate(valid_row):
        if v and start is None:
            start = j
        elif not v and start is not None:
            runs.append((start, j - 1))
            start = None
    if start is not None:
        runs.append((start, len(valid_row) - 1))
    return runs


def segment_lengths(valid_row):
    """段长列表，并标注是否只能用线性（长度 2）。"""
    out = []
    for s, e in wavelength_segments(valid_row):
        n = e - s + 1
        out.append({"len": n, "linear_only": n == 2, "can_area": n >= 3})
    return out


def integrate_peak(wav, values, k):
    """谷到谷梯形积分：峰 k 两侧最近的局部极小为端点。"""
    n = len(values)
    left = k
    while left > 0 and values[left - 1] <= values[left]:
        left -= 1
    right = k
    while right < n - 1 and values[right + 1] <= values[right]:
        right += 1
    seg_w = wav[left:right + 1]
    seg_v = values[left:right + 1]
    area = float(np.sum((seg_w[1:] - seg_w[:-1]) * (seg_v[1:] + seg_v[:-1]) / 2.0))
    return {"left": int(left), "right": int(right), "area": area,
            "width_nm": float(wav[right] - wav[left])}


# ---------------------------------------------------------------- 状态装配
def assemble_status(blocked, suspects, confirmed, plan, sat, artificial=None):
    """按优先级装配状态矩阵（不覆盖原值）：saturated > artificial > unrecoverable > repaired > confirmed > suspect > valid。"""
    n_t, n_w = blocked.shape
    status = np.full((n_t, n_w), VALID, dtype=object)
    status[suspects] = SUSPECT
    status[confirmed] = CONFIRMED_BAD
    for (i, j), _ in plan.items():
        status[i, j] = REPAIRED
    status[blocked & (status != REPAIRED)] = UNRECOVERABLE
    status[sat] = SATURATED
    if artificial is not None:
        status[artificial] = ARTIFICIAL
    return status
