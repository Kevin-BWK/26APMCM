# -*- coding: utf-8 -*-
"""问题一（Q1）读取与状态装配。

职责单一：按显式文件名读取原始工作簿，产出 (wav, times, values, status_codes)。
不做检测、不做修复（那属于 q1_rules），不做曲面（q1_surface）。
"""
import os
from pathlib import Path

import numpy as np
from pyxlsb import open_workbook

import q1_rules as R

PROJECT_ROOT = Path(__file__).resolve().parents[1]
_input_path = Path(os.environ.get("APMCM_DATA_DIR", "data/raw"))
INPUT_DIR = (_input_path if _input_path.is_absolute() else PROJECT_ROOT / _input_path).resolve()


def read_heat(filename, n_wav=2047):
    """读取单炉：返回 dict(wav, times, values, seq, sheet)。

    values 为 float64、形状 (n_t, n_wav)，第 0 列为序号之外的纯光谱列。
    """
    path = INPUT_DIR / filename
    with open_workbook(str(path)) as wb:
        sheet = wb.sheets[0]
        with wb.get_sheet(1) as sh:
            it = sh.rows()
            header = [c.v for c in next(it)]
            ncols = len(header)
            wav = [v for v in header[1:] if isinstance(v, (int, float))]
            rows = []
            buf = [None] * ncols
            for row in it:
                for c in row:
                    if 0 <= c.c < ncols:
                        buf[c.c] = c.v
                rows.append(buf[:])
                for j in range(ncols):
                    buf[j] = None
    arr = np.asarray(rows, dtype=float)
    return {
        "sheet": sheet,
        "wav": np.asarray(wav, dtype=float),
        "times": (arr[:, 0] - 1.0) * 0.5,
        "values": arr[:, 1:1 + n_wav],
        "seq": arr[:, 0],
    }


def initial_status(values, cfg):
    """初始状态：饱和点 -> saturated，其余 -> valid（非有限值记为 unrecoverable）。"""
    sat_value = cfg["data"]["saturation_value"]
    codes = np.full(values.shape, R.CODES[R.VALID], dtype=np.int8)
    codes[values == sat_value] = R.CODES[R.SATURATED]
    bad = ~np.isfinite(values)
    codes[bad] = R.CODES[R.UNRECOVERABLE]
    return codes


def status_to_codes(status_str, cfg=None):
    """把字符串状态矩阵转成 int8 编码。"""
    mapping = dict(R.CODES)
    mapping[R.UNRECOVERABLE] = R.CODES[R.UNRECOVERABLE]
    out = np.zeros(status_str.shape, dtype=np.int8)
    for name, code in mapping.items():
        out[status_str == name] = code
    return out


def fill_repairs(values, status_str, plan):
    """按修复计划生成填值后的矩阵（原位保留；只填 repaired 位置）。"""
    out = values.copy()
    for (i, j), item in plan.items():
        out[i, j] = item["value"]
    return out


def crop(data, i0, i1, j0, j1):
    """按时间/波长索引裁剪，返回新的 dict（wav/times/values 同步裁剪）。"""
    return {
        "sheet": data["sheet"],
        "wav": data["wav"][j0:j1].copy(),
        "times": data["times"][i0:i1].copy(),
        "values": data["values"][i0:i1, j0:j1].copy(),
        "seq": data["seq"][i0:i1].copy(),
    }
