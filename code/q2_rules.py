# -*- coding: utf-8 -*-
"""Q2 规则原语：零值分类、稳健筛查、短段修复、氧耗尺度与端点触发。"""
import json
from pathlib import Path

import numpy as np

CONFIG_PATH = Path(__file__).resolve().parent / "q2_config.json"

STATUS = {
    "OBSERVED": "observed",
    "ZERO": "zero_uncertain",
    "REPAIRED": "repaired_short",
    "SUSPECT": "suspect_unresolved",
    "INVALID": "technical_invalid",
}
ZERO_CLASS = {
    "LOW": "low_or_startup_compatible",
    "DROP": "drop_candidate",
    "UNKNOWN": "insufficient_context",
}


def load_config(path=None) -> dict:
    return json.loads(Path(path or CONFIG_PATH).read_text(encoding="utf-8"))


def close(a, b, cfg) -> bool:
    tol = cfg["engineering_tolerance"]
    return abs(float(a) - float(b)) <= tol["abs"] + tol["rel"] * max(abs(float(a)), abs(float(b)))


# ------------------------------------------------------------------ 零值
def zero_scale(g: np.ndarray, cfg: dict) -> float:
    """r_k = max(abs_scale, rel_factor * Q_{0.95}(正读数))；无正读数时取 abs_scale。"""
    z = cfg["zero"]
    pos = g[g > 0]
    q = float(np.quantile(pos, z["rel_quantile"])) if pos.size else 0.0
    return max(float(z["abs_scale"]), float(z["rel_factor"]) * q)


def zero_segments(g: np.ndarray) -> list:
    """连续零段 [(start, end)]，闭区间。"""
    z = np.asarray(g) == 0
    d = np.diff(np.concatenate([[0], z.astype(np.int8), [0]]))
    starts = np.where(d == 1)[0]
    ends = np.where(d == -1)[0] - 1
    return [(int(s), int(e)) for s, e in zip(starts, ends)]


def classify_zero_segment(g: np.ndarray, s: int, e: int, r: float, cfg: dict) -> dict:
    """按方案 §5.2：低值/启动期相容、突降掉数候选、上下文不足。"""
    half = int(cfg["zero"]["half_window"])
    n = len(g)
    left = np.asarray(g[max(0, s - half):s], dtype=float)
    right = np.asarray(g[e + 1:e + 1 + half], dtype=float)
    left_obs = left.size > 0
    right_obs = right.size > 0
    merged = np.concatenate([left, right]) if (left_obs or right_obs) else np.array([])
    med_merged = float(np.median(merged)) if merged.size else float("nan")
    med_left = float(np.median(left)) if left_obs else float("nan")
    med_right = float(np.median(right)) if right_obs else float("nan")
    imm_left = float(g[s - 1]) if s > 0 else float("nan")
    imm_right = float(g[e + 1]) if e + 1 < n else float("nan")
    imm_ok = all((not np.isfinite(v)) or v <= r for v in (imm_left, imm_right))
    both_high = (left_obs and right_obs and med_left > r and med_right > r
                 and np.isfinite(imm_left) and np.isfinite(imm_right)
                 and imm_left > r and imm_right > r)
    if np.isfinite(med_merged) and med_merged <= r and imm_ok:
        cls = ZERO_CLASS["LOW"]
    elif both_high:
        cls = ZERO_CLASS["DROP"]
    else:
        cls = ZERO_CLASS["UNKNOWN"]
    return {"start": int(s), "end": int(e), "length": int(e - s + 1),
            "class": cls, "r_k": float(r),
            "median_left": med_left, "median_right": med_right,
            "imm_left": imm_left, "imm_right": imm_right,
            "missing_side": bool(not left_obs or not right_obs)}


def classify_all_zero_segments(g: np.ndarray, cfg: dict) -> list:
    r = zero_scale(g, cfg)
    return [classify_zero_segment(g, s, e, r, cfg) for s, e in zero_segments(g)]


# ------------------------------------------------------------------ 检测
def _neighbours(g, valid, i, half, exclude=None):
    """中心两侧连续有效段内的正值邻点；exclude 为需剔除的掩码。"""
    n = len(g)
    out = []
    for sign in (-1, 1):
        for d in range(1, half + 1):
            j = i + sign * d
            if j < 0 or j >= n or not valid[j]:
                break
            if g[j] > 0 and not (exclude is not None and exclude[j]):
                out.append(float(g[j]))
    return out


def _judge(vals, x, cfg):
    """返回 True/False 判定；邻点不足返回 None。"""
    det = cfg["detection"]
    if len(vals) < int(det["min_valid_neighbors"]):
        return None
    arr = np.asarray(vals)
    med = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med)))
    scale = max(float(det["mad_scale"]) * mad, float(det["s_min"]))
    return abs(float(x) - med) > float(det["kappa"]) * scale


def detect_suspects(g: np.ndarray, valid: np.ndarray, cfg: dict) -> tuple:
    """两遍检测（交集）：第二遍剔除第一遍疑似点作背景，只用于清除污染，不新增疑似。

    中心零值不参与尖峰筛查；背景只取正值邻点（零值成因未明）。
    """
    half = int(cfg["detection"]["window_frames"]) // 2
    n = len(g)
    suspect1 = np.zeros(n, dtype=bool)
    no_judge1 = np.zeros(n, dtype=bool)
    for i in range(n):
        if not valid[i] or g[i] == 0:
            continue
        verdict = _judge(_neighbours(g, valid, i, half), g[i], cfg)
        if verdict is None:
            no_judge1[i] = True
        elif verdict:
            suspect1[i] = True
    suspect = np.zeros(n, dtype=bool)
    cleared = np.zeros(n, dtype=bool)
    for i in np.where(suspect1)[0]:
        verdict = _judge(_neighbours(g, valid, i, half, exclude=suspect1), g[i], cfg)
        if verdict:
            suspect[i] = True
        else:
            cleared[i] = True
    return suspect, no_judge1


def promote_suspects(suspect: np.ndarray, valid: np.ndarray, cfg: dict) -> np.ndarray:
    """疑似段长 ≤ max_run 且两侧紧邻有效且非疑似 → 确认。"""
    max_run = int(cfg["promotion"]["max_run_frames"])
    n = len(suspect)
    confirmed = np.zeros(n, dtype=bool)
    d = np.diff(np.concatenate([[0], suspect.astype(np.int8), [0]]))
    starts = np.where(d == 1)[0]; ends = np.where(d == -1)[0] - 1
    for s, e in zip(starts, ends):
        if e - s + 1 > max_run:
            continue
        left_ok = s - 1 >= 0 and valid[s - 1] and not suspect[s - 1]
        right_ok = e + 1 < n and valid[e + 1] and not suspect[e + 1]
        if left_ok and right_ok:
            confirmed[s:e + 1] = True
    return confirmed


def repair_series(g: np.ndarray, blocked: np.ndarray, valid: np.ndarray, cfg: dict) -> tuple:
    """时间线性修复；返回 (filled, repaired_mask, support)。"""
    span = int(cfg["repair"]["max_span_frames"])
    n = len(g)
    filled = np.asarray(g, dtype=float).copy()
    repaired = np.zeros(n, dtype=bool)
    support = {}
    d = np.diff(np.concatenate([[0], blocked.astype(np.int8), [0]]))
    starts = np.where(d == 1)[0]; ends = np.where(d == -1)[0] - 1
    for s, e in zip(starts, ends):
        if e - s + 1 > span:
            continue
        a, b = s - 1, e + 1
        if a < 0 or b >= n or not (valid[a] and valid[b]):
            continue
        for k in range(s, e + 1):
            w = (k - a) / (b - a)
            filled[k] = (1 - w) * g[a] + w * g[b]
            repaired[k] = True
            support[k] = (int(a), int(b))
    return filled, repaired, support


def assemble_status(g: np.ndarray, filled: np.ndarray, suspect: np.ndarray,
                    confirmed: np.ndarray, repaired: np.ndarray, invalid: np.ndarray,
                    zero_class: dict) -> np.ndarray:
    """逐点状态：technical_invalid > repaired_short > suspect_unresolved > zero_uncertain > observed。"""
    n = len(g)
    status = np.full(n, STATUS["OBSERVED"], dtype=object)
    for i in range(n):
        if invalid[i]:
            status[i] = STATUS["INVALID"]
        elif repaired[i]:
            status[i] = STATUS["REPAIRED"]
        elif suspect[i]:
            status[i] = STATUS["SUSPECT"]
        elif g[i] == 0:
            status[i] = STATUS["ZERO"]
    return status


# ------------------------------------------------------------------ 氧耗
def oxygen_scales(Y: np.ndarray, dt: float, cfg: dict) -> tuple:
    """s_U（正增量中位数，带下限）、s_q（首末差/时长，带下限）。"""
    o = cfg["oxygen"]
    dY = np.diff(Y)
    pos = dY[dY > 0]
    s_U = max(float(np.median(pos)) if pos.size else 0.0, float(o["s_U_floor"]))
    T = (len(Y) - 1) * dt
    s_q = max((Y[-1] - Y[0]) / T if T > 0 else 0.0, float(o["s_q_floor"]))
    return s_U, s_q


def endpoint_trigger(Y: np.ndarray, dt: float, cfg: dict) -> dict:
    """§6.1 触发：末跳 |Y_N-Y_{N-1}|>3 s_U，或末尾 3 个连续零增量。"""
    o = cfg["oxygen"]
    s_U = oxygen_scales(Y, dt, cfg)[0]
    jumps = np.diff(Y)
    last_jump = float(jumps[-1]) if jumps.size else 0.0
    zero_run = int(o["end_zero_run"])
    tail_zero = bool(len(jumps) >= zero_run and np.all(np.abs(jumps[-zero_run:]) < 1e-12))
    big_jump = bool(abs(last_jump) > float(o["end_jump_factor"]) * s_U)
    return {"triggered": bool(big_jump or tail_zero), "big_jump": big_jump,
            "tail_zero_run": tail_zero, "last_jump": last_jump, "s_U": s_U,
            "reason": ("big_jump" if big_jump else "") + ("+tail_zero_run" if tail_zero else "")}
