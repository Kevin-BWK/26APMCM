# -*- coding: utf-8 -*-
"""Q3 数据读取：原始光谱（Q1 读取器）+ Q2 连续标签（run6f npz）+ Q2 合格窗台账。"""
import csv
from pathlib import Path

import numpy as np

import q1_io
import q2_io
import q2_rules as R

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_config():
    import json
    with open(PROJECT_ROOT / "code" / "q3_config.json", encoding="utf-8") as fh:
        return json.load(fh)


def read_spectra(heat: int):
    """返回 wav(n_wav,)、times(n,)、I(n, n_wav)。"""
    d = q1_io.read_heat(q2_io.FILES[heat], n_wav=2047)
    return d["wav"], d["times"], d["values"]


def read_raw_gas(heat: int):
    d = q2_io.read_tail(heat)
    return {"t": np.arange(len(d["Y"])) * 0.5, "Y": d["Y"],
            "co2": d["co2"], "co": d["co"]}


def read_q2_labels(heat: int, cfg):
    p = PROJECT_ROOT / cfg["labels"]["q2_run"] / ("heat%02d_q2.npz" % heat)
    z = np.load(p, allow_pickle=True)
    return {"t": z["t"], "Y": z["Y"], "q": z["q"], "u": z["u"],
            "g_co2": z["g_co2"], "usable_co2": z["usable_co2"].astype(bool),
            "g_co": z["g_co"], "usable_co": z["usable_co"].astype(bool)}


def load_delay_windows(cfg):
    """读取 Q2 开发窗台账，按 Q2 接受规则返回 {gas: {heat: [tau,...]}}。"""
    p = PROJECT_ROOT / cfg["labels"]["q2_windows"]
    d = cfg["labels"]
    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    out = {"co2": {}, "co": {}}
    for r in rows:
        gas = r["gas"]
        if gas not in out:
            continue
        if r["status"] != "scanned":
            continue
        try:
            if float(r["abs_r"]) < 0.35 or float(r["margin"]) < 0.03 or float(r["q_cv"]) < 0.10:
                continue
            tau = float(r["tau_s"])
        except (TypeError, ValueError):
            continue
        if tau <= 0 or r.get("peak_at_edge") == "True":
            continue
        out[gas].setdefault(int(r["heat"]), []).append(tau)
    return out
