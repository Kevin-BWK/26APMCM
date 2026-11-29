# -*- coding: utf-8 -*-
"""A3：Q2 流量分档的时延描述（仅描述，不拟合递减律）。"""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(r'E:\26亚太\B题正式工作')
W = ROOT / 'results/q2/run4b_dev_20261128_190208/delay_windows.csv'
OUT = ROOT / 'results/q2/delay_by_flow.csv'

rows = list(csv.DictReader(open(W, encoding='utf-8-sig')))
acc = []
for r in rows:
    if r['status'] != 'scanned':
        continue
    try:
        if float(r['abs_r']) < 0.35 or float(r['margin']) < 0.03 or float(r['q_cv']) < 0.10:
            continue
        tau = float(r['tau_s']); q = float(r['q_mean'])
    except (TypeError, ValueError):
        continue
    if tau <= 0 or r.get('peak_at_edge') == 'True':
        continue
    acc.append((r['gas'], float(r['heat']), tau, q))

out = []
summary = {}
for gas in ('co2', 'co'):
    sub = [a for a in acc if a[0] == gas]
    if not sub:
        continue
    qs = np.array([a[3] for a in sub]); taus = np.array([a[2] for a in sub])
    cuts = np.quantile(qs, [1 / 3, 2 / 3])
    bins = [(-np.inf, cuts[0]), (cuts[0], cuts[1]), (cuts[1], np.inf)]
    rec = {"gas": gas, "n": len(sub), "q_range": [float(qs.min()), float(qs.max())],
           "tau_median": float(np.median(taus)), "bins": []}
    for lo, hi in bins:
        m = (qs >= lo) & (qs < hi) if hi < np.inf else (qs >= lo)
        if not m.any():
            continue
        rec["bins"].append({"q_lo": None if lo == -np.inf else float(lo),
                            "q_hi": None if hi == np.inf else float(hi),
                            "n": int(m.sum()), "tau_median": float(np.median(taus[m])),
                            "tau_iqr": [float(np.percentile(taus[m], 25)), float(np.percentile(taus[m], 75))],
                            "q_mean": float(qs[m].mean())})
    if len(taus) >= 5:
        rho, p = spearmanr(qs, taus)
        rec["spearman_q_tau"] = {"rho": float(rho), "p": float(p), "n": len(taus)}
    summary[gas] = rec

with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh)
    w.writerow(["gas", "q_lo", "q_hi", "n", "q_mean", "tau_median_s", "tau_q25_s", "tau_q75_s"])
    for gas, rec in summary.items():
        for b in rec["bins"]:
            w.writerow([gas, b["q_lo"], b["q_hi"], b["n"], round(b["q_mean"], 3),
                        round(b["tau_median"], 2), round(b["tau_iqr"][0], 2), round(b["tau_iqr"][1], 2)])
(ROOT / 'results/q2/delay_by_flow_summary.json').write_text(
    json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=2))
