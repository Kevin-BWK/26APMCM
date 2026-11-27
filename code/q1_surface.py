# -*- coding: utf-8 -*-
"""问题一（Q1）曲面模型：S1 双线性 / S2（波长 PCHIP、时间线性）。

只做两件事：在“有效域”内求值、在域外/无效处返回明确状态。规则全部来自 q1_config.json：
  * 饱和、不可恢复点不参与任何插值，也不被跨越；
  * 有效单元要求四角可用（S1）或两帧同一波长段可用（S2）；
  * 不外推：查询落在时间/波长范围外返回 outside_domain。

状态返回（字符串）：
  ok / outside_domain / no_valid_cell / saturated / unrecoverable / isolated_node / bad_query
"""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

import q1_rules as R

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 状态编码统一由 q1_rules 提供（与 q1_config.json 的 status.codes 对应）
CODES = R.CODES
USABLE = R.USABLE

OK = "ok"
OUTSIDE = "outside_domain"
NO_CELL = "no_valid_cell"
ISOLATED = "isolated_node"
NODE_ONLY = "node_only"          # 孤立有效结点：返回观测值，但不生成面积
BAD_QUERY = "bad_query"


class SpectrumSurface:
    """离线曲面（题(1)用）：可用域内求值，域外返回状态，不做外推。"""

    def __init__(self, times, wav, values, status, method="S1"):
        assert method in ("S1", "S2")
        self.times = np.asarray(times, dtype=float)
        self.wav = np.asarray(wav, dtype=float)
        self.values = np.asarray(values, dtype=float)
        self.status = np.asarray(status, dtype=np.int8)
        self.method = method
        self._usable = np.isin(self.status, USABLE)
        self._pchip_cache = {}

    # ---------------------------------------------------------------- 通用
    def _frame_segments(self, i):
        """第 i 帧的可用波长段 [(s,e)]。"""
        return R.wavelength_segments(self._usable[i, :])

    def _find_cell(self, t, lam):
        t = float(t); lam = float(lam)
        if not (self.times[0] <= t <= self.times[-1]) or not (self.wav[0] <= lam <= self.wav[-1]):
            return None
        i = int(np.searchsorted(self.times, t, side="right") - 1)
        i = min(max(i, 0), len(self.times) - 2)
        j = int(np.searchsorted(self.wav, lam, side="right") - 1)
        j = min(max(j, 0), len(self.wav) - 2)
        a = (t - self.times[i]) / (self.times[i + 1] - self.times[i])
        b = (lam - self.wav[j]) / (self.wav[j + 1] - self.wav[j])
        return i, j, float(a), float(b)

    # ---------------------------------------------------------------- S1
    def _query_S1(self, t, lam):
        cell = self._find_cell(t, lam)
        if cell is None:
            return None, OUTSIDE
        i, j, a, b = cell
        corners = [(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)]
        if not all(self._usable[p] for p in corners):
            # 孤立有效结点：查询点恰为可用结点时返回该结点观测值，但不生成面积（B5）
            ti = int(np.searchsorted(self.times, t))
            wi = int(np.searchsorted(self.wav, lam))
            if (ti < len(self.times) and self.times[ti] == t
                    and wi < len(self.wav) and self.wav[wi] == lam
                    and self._usable[ti, wi]):
                return float(self.values[ti, wi]), NODE_ONLY
            return None, NO_CELL
        v = ((1 - a) * (1 - b) * self.values[i, j] + a * (1 - b) * self.values[i + 1, j]
             + (1 - a) * b * self.values[i, j + 1] + a * b * self.values[i + 1, j + 1])
        return float(v), OK

    # ---------------------------------------------------------------- S2
    def _pchip(self, i, s, e):
        key = (i, s, e)
        if key not in self._pchip_cache:
            x = self.wav[s:e + 1]
            y = self.values[i, s:e + 1]
            if e - s + 1 >= 3:
                self._pchip_cache[key] = PchipInterpolator(x, y, extrapolate=False)
            else:  # 两点段：线性
                self._pchip_cache[key] = ("linear", x, y)
        return self._pchip_cache[key]

    def _eval_frame(self, i, lam):
        for s, e in self._frame_segments(i):
            if self.wav[s] <= lam <= self.wav[e]:
                if e - s + 1 == 1:
                    return (float(self.values[i, s]), OK) if lam == self.wav[s] else (None, ISOLATED)
                p = self._pchip(i, s, e)
                if isinstance(p, tuple):
                    _, x, y = p
                    v = y[0] + (y[1] - y[0]) * (lam - x[0]) / (x[1] - x[0])
                else:
                    v = float(p(lam))
                return float(v), OK
        return None, NO_CELL

    def _query_S2(self, t, lam):
        cell = self._find_cell(t, lam)
        if cell is None:
            return None, OUTSIDE
        i, _, a, _ = cell
        v0, st0 = self._eval_frame(i, lam)
        v1, st1 = self._eval_frame(i + 1, lam)
        if st0 != OK or st1 != OK:
            # 明确区分：落在饱和/不可恢复处，还是该帧在 λ 处无有效段
            return None, (st0 if st0 != OK else st1)
        return float((1 - a) * v0 + a * v1), OK

    # ---------------------------------------------------------------- 公共
    def query(self, t, lam):
        if not np.isfinite(t) or not np.isfinite(lam):
            return None, BAD_QUERY
        return self._query_S1(t, lam) if self.method == "S1" else self._query_S2(t, lam)

    def query_many(self, pts):
        return [self.query(t, lam) for t, lam in pts]

    # ---------------------------------------------------------------- 存取
    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, times=self.times, wav=self.wav,
                            values=self.values, status=self.status,
                            method=np.array(self.method), codes=np.array(json.dumps(CODES)))
        return path

    @classmethod
    def load(cls, path):
        z = np.load(Path(path), allow_pickle=False)
        return cls(z["times"], z["wav"], z["values"], z["status"], str(z["method"]))


def query_area_available(surface, i, j):
    """S1 单元是否可生成面积（四角可用）；S2 用两帧同段可用判定。"""
    if surface.method == "S1":
        return all(surface._usable[p] for p in [(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)])
    a = surface._eval_frame(i, surface.wav[j])[1] == OK
    b = surface._eval_frame(i + 1, surface.wav[j])[1] == OK
    c = surface._eval_frame(i, surface.wav[j + 1])[1] == OK
    d = surface._eval_frame(i + 1, surface.wav[j + 1])[1] == OK
    return a and b and c and d
