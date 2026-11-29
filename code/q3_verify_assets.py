# -*- coding: utf-8 -*-
"""用导出的逐点资产独立复算 SUG/PB 指标，与 metrics.csv 对账。"""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(r'E:\26亚太\B题正式工作')
RUN = ROOT / 'results/q3/run1_core'
ASSETS = ROOT / 'results/q3/run4_assets'

rows = list(csv.DictReader(open(RUN / 'metrics.csv', encoding='utf-8-sig')))
ref = {}
for r in rows:
    ref[(int(r['heat']), r['gas'], r['task'], r['model'], r['domain'])] = float(r['MAE'])

bad = []
n = 0
for p in sorted(ASSETS.glob('heat*_*.npz')):
    z = np.load(p, allow_pickle=True)
    heat = int(p.name[4:6])
    rest = p.name[7:-4].split('_')
    gas, task = rest[0], rest[1]
    y = z['y_true']
    for model, key in (('SUG_mix', 'p_sug_mix'), ('PB', 'anchor')):
        pred = z[key]
        for dom, mk in (('cond', z['mask_cond']), ('full', z['mask_full'])):
            m = mk & np.isfinite(pred) & np.isfinite(y)
            if not m.any():
                continue
            mae = float(np.mean(np.abs(pred[m] - y[m])))
            n += 1
            want = ref.get((heat, gas, task, model, dom))
            if want is None or abs(mae - want) > 1e-6:
                bad.append({"file": p.name, "model": model, "domain": dom,
                            "computed": mae, "metrics_csv": want})
out = {"compared": n, "mismatch": len(bad), "examples": bad[:10]}
(ROOT / 'results/q3/asset_verification.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False, indent=2)[:800])
print('PASS' if not bad else 'FAIL')
