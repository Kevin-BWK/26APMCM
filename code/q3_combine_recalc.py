# -*- coding: utf-8 -*-
"""A1/A2：从资产重算 SUG 组合对照与 gamma 曲线；弱折披露表。"""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(r'E:\26亚太\B题正式工作')
ASSETS = ROOT / 'results/q3/run4_assets'
OUT = ROOT / 'results/q3/run5_combine'
OUT.mkdir(parents=True, exist_ok=True)

rows = []
for p in sorted(ASSETS.glob('heat*_*.npz')):
    z = np.load(p, allow_pickle=True)
    heat = int(p.name[4:6])
    gas, task = p.name[7:-4].split('_')
    y = z['y_true']; over = z['p_sug_over']; grp = z['p_sug_group']; mix = z['p_sug_mix']
    anchor = z['anchor']
    for dom, mk in (('cond', z['mask_cond']), ('full', z['mask_full'])):
        m = mk & np.isfinite(y) & np.isfinite(anchor)
        if not m.any():
            continue
        pb = float(np.mean(np.abs(anchor[m] - y[m])))
        rec = {"heat": heat, "gas": gas, "task": task, "domain": dom, "n": int(m.sum()),
               "PB": pb, "H": float(z['H'])}
        for name, pred in (('SUG_overall', over), ('SUG_mix', mix)):
            mm = m & np.isfinite(pred)
            rec[name] = float(np.mean(np.abs(pred[mm] - y[mm])))
            rec[name + '_skill'] = 1 - rec[name] / pb if pb > 0 else None
        for g in (0.0, 0.25, 0.5, 1.0):
            pred = np.clip((1 - g) * over + g * grp, 0, None)
            mm = m & np.isfinite(pred)
            rec['g%g' % g] = float(np.mean(np.abs(pred[mm] - y[mm])))
        rows.append(rec)

keys = ["heat", "gas", "task", "domain", "n", "H", "PB", "SUG_overall", "SUG_overall_skill",
        "SUG_mix", "SUG_mix_skill", "g0", "g0.25", "g0.5", "g1"]
with open(OUT / "combine.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
    w.writeheader(); w.writerows(rows)


def macro(gas, task, key, dom='cond'):
    v = [r[key] for r in rows if r['gas'] == gas and r['task'] == task and r['domain'] == dom
         and r.get(key) is not None]
    return float(np.mean(v)) if v else None


summary = {}
for gas in ('co2', 'co'):
    for task in ('H20', 'Q2'):
        summary.setdefault(gas, {})[task] = {
            "SUG_overall_MAE": macro(gas, task, 'SUG_overall'),
            "SUG_mix_MAE": macro(gas, task, 'SUG_mix'),
            "SUG_overall_skill": macro(gas, task, 'SUG_overall_skill'),
            "SUG_mix_skill": macro(gas, task, 'SUG_mix_skill'),
            "gamma": {str(g): macro(gas, task, 'g%g' % g) for g in (0.0, 0.25, 0.5, 1.0)},
        }
(OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
for gas in ('co2', 'co'):
    for task in ('H20', 'Q2'):
        s = summary[gas][task]
        print('%s %s: overall %.3f (skill %+.3f) mix %.3f (skill %+.3f) gamma %s' % (
            gas.upper(), task, s['SUG_overall_MAE'], s['SUG_overall_skill'],
            s['SUG_mix_MAE'], s['SUG_mix_skill'],
            {k: round(v, 3) for k, v in s['gamma'].items()}))

# A2 弱折
core = list(csv.DictReader(open(ROOT / 'results/q3/run1_core/metrics.csv', encoding='utf-8-sig')))
weak = []
for r in core:
    if r['model'] != 'SUG_mix' or r['domain'] != 'cond' or not r['skill']:
        continue
    try:
        sk = float(r['skill'])
    except ValueError:
        continue
    if r['model'] == 'SUG_mix' and r['domain'] == 'cond' and sk < 0.15:
        weak.append({"heat": int(r['heat']), "gas": r['gas'], "task": r['task'],
                     "skill": sk, "MAE": float(r['MAE'])})
(OUT / "weak_folds.json").write_text(json.dumps(weak, ensure_ascii=False, indent=2), encoding="utf-8")
print('weak folds:', weak)
