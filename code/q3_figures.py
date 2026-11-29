# -*- coding: utf-8 -*-
"""Q3 结果图：逐炉对比、U/G 消融、跨度曲线。"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(r'E:\26亚太\B题正式工作')
Q3 = ROOT / 'results/q3'
FIG = Q3 / 'figures'
FIG.mkdir(parents=True, exist_ok=True)


def f(x):
    v = float(x)
    return v if v == v else np.nan


core = list(csv.DictReader(open(Q3 / 'run1_core/metrics.csv', encoding='utf-8-sig')))
ab = list(csv.DictReader(open(Q3 / 'run2_ablate/ablate.csv', encoding='utf-8-sig')))
sweep = list(csv.DictReader(open(Q3 / 'run3_sweep/sweep.csv', encoding='utf-8-sig')))


def per_heat(gas, model, dom='cond', task='H20'):
    out = {}
    for r in core:
        if r['gas'] == gas and r['task'] == task and r['model'] == model and r['domain'] == dom:
            out[int(r['heat'])] = f(r['MAE'])
    return out


# 图1 逐炉对比
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
for ax, gas in zip(axes, ('co2', 'co')):
    hs = list(range(1, 11))
    su = [per_heat(gas, 'SU_mix')[h] for h in hs]
    sg = [per_heat(gas, 'SUG_mix')[h] for h in hs]
    pb = [per_heat(gas, 'PB')[h] for h in hs]
    x = np.arange(len(hs)); w = 0.27
    ax.bar(x - w, su, w, label='SU (spectra+O2)', color='#9aa7b8')
    ax.bar(x, sg, w, label='SUG (main)', color='#2b6cb0')
    ax.bar(x + w, pb, w, label='PB', color='#c05621')
    ax.set_xticks(x); ax.set_xticklabels(hs, fontsize=8)
    ax.set_xlabel('heat'); ax.set_ylabel('MAE (m³/s)')
    ax.set_title(('CO$_2$' if gas == 'co2' else 'CO') + ', H=20 s, conditional domain', fontsize=9)
    ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(FIG / 'q3_per_heat.png', dpi=150); plt.close(fig)

# 图2 消融
fig, ax = plt.subplots(figsize=(7.2, 3.6))
ab2 = list(csv.DictReader(open(Q3 / 'run6_ablate2/ablate2.csv', encoding='utf-8-sig')))
labels = ['U\n(oxygen only)', 'SU\n(+spectra)', 'G\n(gas only)', 'noSpec\n(gas+O2)', 'SUG\n(+spectra)', 'PB']
x = np.arange(len(labels)); w = 0.36
for j, gas in enumerate(('co2', 'co')):
    u = np.mean([f(r['MAE']) for r in ab if r['gas'] == gas and r['model'] == 'U' and r['domain'] == 'cond'])
    g = np.mean([f(r['MAE']) for r in ab if r['gas'] == gas and r['model'] == 'G' and r['domain'] == 'cond'])
    ns = np.mean([f(r['MAE']) for r in ab2 if r['gas'] == gas and r['domain'] == 'cond'])
    su = np.mean(list(per_heat(gas, 'SU_mix').values()))
    sg = np.mean(list(per_heat(gas, 'SUG_mix').values()))
    pb = np.mean(list(per_heat(gas, 'PB').values()))
    vals = [u, su, g, ns, sg, pb]
    ax.bar(x + (j - 0.5) * w, vals, w, label=('CO$_2$' if gas == 'co2' else 'CO'))
ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
ax.set_ylabel('macro MAE (m³/s)'); ax.set_title('Ablation at H=20 s (conditional domain)', fontsize=9)
ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(FIG / 'q3_ablation.png', dpi=150); plt.close(fig)

# 图3 跨度曲线
fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharex=True)
for ax, gas in zip(axes, ('co2', 'co')):
    for model, color, mk in (('SUG_mix', '#2b6cb0', 'o'), ('PB', '#c05621', 's')):
        Hs, maes = [], []
        for H in (8.0, 12.0, 16.0, 30.0):
            v = [f(r['MAE']) for r in sweep if r['gas'] == gas and float(r['H']) == H
                 and r['model'] == model and r['domain'] == 'cond']
            if v:
                Hs.append(H); maes.append(np.mean(v))
        # H=20 核心
        if model == 'SUG_mix':
            Hs.append(20.0); maes.append(np.mean(list(per_heat(gas, 'SUG_mix').values())))
        else:
            Hs.append(20.0); maes.append(np.mean(list(per_heat(gas, 'PB').values())))
        order = np.argsort(Hs)
        ax.plot(np.array(Hs)[order], np.array(maes)[order], marker=mk, ms=4, color=color, label=model)
    ax.set_xlabel('horizon H (s)'); ax.set_ylabel('macro MAE (m³/s)')
    ax.set_title(('CO$_2$' if gas == 'co2' else 'CO'), fontsize=9)
    ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(FIG / 'q3_horizon.png', dpi=150); plt.close(fig)
print('figures ->', FIG)
