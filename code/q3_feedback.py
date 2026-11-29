# -*- coding: utf-8 -*-
"""写 Q3 首轮结果：回传包、文档回填、结果索引。"""
import csv
import json
from pathlib import Path

ROOT = Path(r'E:\26亚太\B题正式工作')
Q3 = ROOT / 'results/q3'
CORE = Q3 / 'run1_core'
ABL = Q3 / 'run2_ablate'


def f(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def macro(rows, gas, task, model, dom='cond'):
    v = [f(r['MAE']) for r in rows if r['gas'] == gas and r['task'] == task
         and r['model'] == model and r['domain'] == dom and f(r['MAE']) is not None]
    return sum(v) / len(v) if v else None


core = list(csv.DictReader(open(CORE / 'metrics.csv', encoding='utf-8-sig')))
ab = list(csv.DictReader(open(ABL / 'ablate.csv', encoding='utf-8-sig')))
detail = json.loads((CORE / 'detail.json').read_text(encoding='utf-8'))
audit = json.loads((Q3 / 'cache/build_audit.json').read_text(encoding='utf-8'))

q2h = {}
for d in detail:
    if d['task'] == 'Q2' and d.get('H'):
        q2h.setdefault(d['gas'], []).append(d['H'])

lines = ['# Q3 回传包（首轮核心实施）', '',
         '运行：`run1_core`（十折 × 2 气体 × 2 任务 × 4 模型）、`run2_ablate`（U/G 消融）。',
         '配置：`q3_config.json`（`q3-step0-2026-11-29`）。总拟合耗时约 1888 s。', '',
         '## 1 核心结果（条件域，逐炉宏平均，单位 m³/s）', '',
         '| 气体 | 任务 | SU（光谱+氧耗） | SU 技能 | SUG（加已到达烟气） | SUG 技能 | PB |',
         '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
for gas in ('co2', 'co'):
    for task in ('H20', 'Q2'):
        su = macro(core, gas, task, 'SU_mix')
        sug = macro(core, gas, task, 'SUG_mix')
        pb = macro(core, gas, task, 'PB')
        sk_su = [f(r['skill']) for r in core if r['gas'] == gas and r['task'] == task
                 and r['model'] == 'SU_mix' and r['domain'] == 'cond' and f(r['skill']) is not None]
        sk_sug = [f(r['skill']) for r in core if r['gas'] == gas and r['task'] == task
                  and r['model'] == 'SUG_mix' and r['domain'] == 'cond' and f(r['skill']) is not None]
        lines.append('| %s | %s | %.3f | %+.3f | %.3f | %+.3f | %.3f |' % (
            gas.upper(), task, su, sum(sk_su) / len(sk_su), sug, sum(sk_sug) / len(sk_sug), pb))

lines += ['', '## 2 消融（H=20，条件域，宏平均）', '',
          '| 气体 | U（仅氧耗/时间） | SU（加光谱） | G（仅已到达烟气） | SUG（加光谱） | PB |',
          '| --- | ---: | ---: | ---: | ---: | ---: |']
for gas in ('co2', 'co'):
    u = macro(ab, gas, 'H20', 'U') if any(r['task'] if 'task' in r else True for r in []) else None
    u = macro([dict(r, task='H20') for r in ab], gas, 'H20', 'U')
    g = macro([dict(r, task='H20') for r in ab], gas, 'H20', 'G')
    lines.append('| %s | %.3f | %.3f | %.3f | %.3f | %.3f |' % (
        gas.upper(), u, macro(core, gas, 'H20', 'SU_mix'), g,
        macro(core, gas, 'H20', 'SUG_mix'), macro(core, gas, 'H20', 'PB')))

lines += ['', '## 3 结论（如实）', '',
          '1. **SU 不如保持值 PB**：条件域技能 −0.45（CO₂）/ −0.69（CO）。仅凭光谱与氧耗无法恢复 20 s 后的绝对流量水平。',
          '2. **SUG 稳定优于 PB**：技能约 +0.36（两气体、两任务一致），且逐炉为正（0.21—0.64）。',
          '3. **光谱增量条件于气体历史**：对 G（仅烟气）加光谱，CO₂ 0.912→0.867（−4.9%）、CO 2.035→1.910（−6.1%）；'
          '对 U（仅氧耗）加光谱，CO₂ 1.839→1.904（反而变差）、CO 5.061→4.942（−2.4%）。',
          '4. **同网格组修正无稳定收益**：SU 组合 1.904 vs 整体 1.953；CO 4.942 vs 4.911，方向不一致。', '',
          '## 4 质量与限制', '',
          '- 因果与数值检查 4/4 通过（带积分常数解析、无效段缺失、未来光谱/氧耗扰动不变）。',
          '- 特征完整帧比例 0.479—0.609；带有效率 0.915—0.965；疑似比例 0.17%—3.41%（附件6 最高，单侧窗偏置待查）。',
          '- Q2 逐折常数：CO₂ %.2f—%.2f s，CO %.2f—%.2f s；无 NA 折。' % (
              min(q2h['co2']), max(q2h['co2']), min(q2h['co']), max(q2h['co'])),
          '- 未导出逐点预测资产；未做 8/12/16/30 s、PLS、岭回归与 24/48 带比较。',
          '- 原文以 SU 为主模型；按本轮结果，**建议改为 SUG 为主、SU 为诊断**，需团队确认后回填方案。']
text = '\n'.join(lines) + '\n'
(CORE / 'Q3_FEEDBACK.md').write_text(text, encoding='utf-8')
print(text)
