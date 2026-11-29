# -*- coding: utf-8 -*-
"""跨度扫描汇总：按 H 与气体输出 SUG/PB 宏平均与技能。"""
import csv
from pathlib import Path

RUN = Path(r'E:\26亚太\B题正式工作\results/q3/run3_sweep')


def f(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def main():
    rows = list(csv.DictReader(open(RUN / 'sweep.csv', encoding='utf-8-sig')))
    print('| 气体 | H/s | SUG MAE | PB MAE | 技能 | 折数 |')
    print('| --- | ---: | ---: | ---: | ---: | ---: |')
    out = {}
    for gas in ('co2', 'co'):
        for H in (8.0, 12.0, 16.0, 30.0):
            sug = [f(r['MAE']) for r in rows if r['gas'] == gas and float(r['H']) == H
                   and r['model'] == 'SUG_mix' and r['domain'] == 'cond' and f(r['MAE']) is not None]
            pb = [f(r['MAE']) for r in rows if r['gas'] == gas and float(r['H']) == H
                  and r['model'] == 'PB' and r['domain'] == 'cond' and f(r['MAE']) is not None]
            sk = [f(r['skill']) for r in rows if r['gas'] == gas and float(r['H']) == H
                  and r['model'] == 'SUG_mix' and r['domain'] == 'cond' and f(r['skill']) is not None]
            if not sug:
                continue
            out[(gas, H)] = (sum(sug) / len(sug), sum(pb) / len(pb), sum(sk) / len(sk))
            print('| %s | %g | %.3f | %.3f | %+.3f | %d |' % (
                gas.upper(), H, out[(gas, H)][0], out[(gas, H)][1], out[(gas, H)][2], len(sug)))


if __name__ == '__main__':
    main()
