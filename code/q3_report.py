# -*- coding: utf-8 -*-
"""Q3 结果汇总：宏平均、逐炉表、Q2 折常数与 NA、回传包。"""
import csv
import json
from pathlib import Path

ROOT = Path(r'E:\26亚太\B题正式工作')
RUN = ROOT / 'results/q3/run1_core'


def load():
    return list(csv.DictReader(open(RUN / 'metrics.csv', encoding='utf-8-sig')))


def fnum(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def main():
    rows = load()
    detail = json.loads((RUN / 'detail.json').read_text(encoding='utf-8'))
    out = {}
    for gas in ('co2', 'co'):
        for task in ('H20', 'Q2'):
            for model in ('SU_mix', 'SU_overall', 'SUG_mix', 'PB'):
                for dom in ('cond', 'full'):
                    sub = [r for r in rows if r['gas'] == gas and r['task'] == task
                           and r['model'] == model and r['domain'] == dom]
                    maes = [fnum(r['MAE']) for r in sub if fnum(r['MAE']) is not None]
                    skills = [fnum(r['skill']) for r in sub if fnum(r['skill']) is not None]
                    out.setdefault(gas, {}).setdefault(task, {}).setdefault(model, {})[dom] = {
                        "folds": len(maes),
                        "macro_MAE": sum(maes) / len(maes) if maes else None,
                        "worst_MAE": max(maes) if maes else None,
                        "mean_skill": sum(skills) / len(skills) if skills else None,
                        "NA_folds": sum(1 for r in sub if r['model'] == 'NA') if False else None,
                    }
    (RUN / 'summary.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')

    lines = ['# Q3 核心结果（自动汇总）', '']
    for gas in ('co2', 'co'):
        lines.append('## %s' % gas.upper())
        lines.append('')
        lines.append('| 任务 | 模型 | 域 | 折数 | 宏 MAE | 最差炉 MAE | 平均技能 |')
        lines.append('| --- | --- | --- | ---: | ---: | ---: | ---: |')
        for task in ('H20', 'Q2'):
            for model in ('SU_mix', 'SU_overall', 'SUG_mix', 'PB'):
                d = out.get(gas, {}).get(task, {}).get(model, {}).get('cond')
                if not d or not d['folds']:
                    continue
                lines.append('| %s | %s | cond | %d | %.3f | %.3f | %s |' % (
                    task, model, d['folds'], d['macro_MAE'], d['worst_MAE'],
                    ('%.3f' % d['mean_skill']) if d['mean_skill'] is not None else 'NA'))
        lines.append('')
    # Q2 折常数
    lines.append('## Q2 逐折常数')
    lines.append('')
    lines.append('| 炉 | 气体 | 提前量 H/s | 来源 |')
    lines.append('| ---: | --- | ---: | --- |')
    for d in detail:
        if d['task'] != 'Q2':
            continue
        c = d.get('constant', {})
        H = d.get('H')
        lines.append('| %d | %s | %s | %s |' % (
            d['heat'], d['gas'], ('%.2f' % H) if H else 'NA',
            json.dumps({k: v for k, v in c.items() if k != 'kind'}, ensure_ascii=False)))
    text = '\n'.join(lines)
    (RUN / 'Q3_FEEDBACK.md').write_text(text + '\n', encoding='utf-8')
    print(text[:2000])


if __name__ == '__main__':
    main()
