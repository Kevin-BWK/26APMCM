# -*- coding: utf-8 -*-
"""验收阻断项回归测试（B1/B2/B5）：先写失败用例，修复后必须全过。

用例来源：`_work/Q1_acceptance_20261127/blocking_reproductions.py` 的独立复现。
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_rules as R  # noqa: E402
from q1_step3_dev import recovery_wavelength  # noqa: E402
from q1_step4_confirmation import process  # noqa: E402
from q1_surface import SpectrumSurface, OK  # noqa: E402

BASE = Path(__file__).resolve().parents[1]
CFG = json.loads((BASE / 'results/q1/run13_dev_20261127_170631/q1_config_frozen.json').read_text(encoding='utf-8'))


def case_b1_hidden_frame_saturation():
    """整帧留出中含真实饱和：该饱和格不得被标 repaired、不得产生替换值。"""
    x = np.full((15, 7), 10.0)
    x[7, 3] = 65535.0
    sat = x == 65535.0
    hold = np.zeros_like(sat); hold[7, :] = True
    filled, repaired, *_ = process(x, sat, CFG, 8, 11, 2, hold)
    return {"saturated_marked_repaired": bool(repaired[7, 3]),
            "replacement": float(filled[7, 3]),
            "pass": (not repaired[7, 3])}


def case_b1_wavelength_cross_saturation():
    """波长方向：支撑区间跨真实饱和时不得给出 S1/S2 预测。"""
    x = np.array([[1.0, 2.0, 65535.0, 4.0, 5.0, 6.0, 7.0]])
    usable = np.ones_like(x, dtype=bool); usable[0, 2:4] = False
    barrier = x == 65535.0
    out = recovery_wavelength(x, usable, np.arange(7, dtype=float), [(0, 3)],
                                        barrier=barrier, max_gap=1)
    return {"returned": out, "pass": len(out) == 0}


def case_b5_isolated_node():
    """孤立有效结点：可查该结点观测值，但不生成面积单元。"""
    n_t, n_w = 5, 5
    times = np.arange(n_t, dtype=float); wav = np.arange(n_w, dtype=float)
    values = np.full((n_t, n_w), np.nan)
    status = np.full((n_t, n_w), R.CODES[R.UNRECOVERABLE], dtype=np.int8)
    values[2, 2] = 50.0
    status[2, 2] = R.CODES[R.VALID]
    surf = SpectrumSurface(times, wav, values, status, method="S1")
    v, st = surf.query(2.0, 2.0)
    from q1_surface import query_area_available
    area = bool(query_area_available(surf, 2, 2))
    return {"value": v, "status": st, "area_available": area,
            "pass": (st in (OK, "node_only") and abs(float(v) - 50.0) < 1e-12 and not area)}


def case_gap_limit():
    """波长缺口上限：1 个缺失结点可补，2 个不可补。"""
    wav = np.arange(7, dtype=float)
    x = np.array([[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]])
    u1 = np.ones_like(x, dtype=bool); u1[0, 3] = False          # 只缺 1 个
    r1 = recovery_wavelength(x, u1, wav, [(0, 3)], barrier=None, max_gap=1)
    u2 = np.ones_like(x, dtype=bool); u2[0, 3:5] = False        # 缺 2 个
    r2 = recovery_wavelength(x, u2, wav, [(0, 3)], barrier=None, max_gap=1)
    return {"one_node_gap_predictions": len(r1), "two_node_gap_predictions": len(r2),
            "pass": len(r1) == 1 and len(r2) == 0}


def main() -> int:
    cases = [("B1_隐藏帧含饱和", case_b1_hidden_frame_saturation),
             ("B1_波长跨饱和", case_b1_wavelength_cross_saturation),
             ("B5_孤立结点查值", case_b5_isolated_node),
             ("G_波长缺口上限", case_gap_limit)]
    ok = True
    for name, fn in cases:
        try:
            r = fn()
            good = bool(r.pop("pass"))
        except Exception as exc:      # noqa: BLE001
            r, good = {"error": repr(exc)}, False
        ok &= good
        print("[%s] %-18s %s" % ("PASS" if good else "FAIL", name, r))
    print("\n阻断项回归:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
