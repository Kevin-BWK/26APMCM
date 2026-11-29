# -*- coding: utf-8 -*-
"""把跨度扫描结果写入文档、回传包与 README。"""
from pathlib import Path

ROOT = Path(r'E:\26亚太\B题正式工作')

# 1) 文档 §11.7 追加扫描小节
doc = ROOT / 'docs/建模文档/Q3_建模文档.md'
t = doc.read_text(encoding='utf-8')
add = '''**跨度扫描（SUG 主模型，条件域宏平均，MAE / 相对 PB 技能）**

| 气体 | 8 s | 12 s | 16 s | 20 s（核心） | 30 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| CO₂ | 0.380 / +0.336 | 0.526 / +0.389 | 0.713 / +0.356 | 0.867 / +0.359 | 1.135 / +0.414 |
| CO | 0.807 / +0.382 | 1.152 / +0.404 | 1.528 / +0.384 | 1.910 / +0.361 | 2.629 / +0.374 |

宏 MAE 随跨度增大而增大（8 s→30 s：CO₂ 0.380→1.135，CO 0.807→2.629），但**相对保持值的技能稳定在 +0.34—+0.41**，未随跨度衰减。这说明增量预测的收益不是某个提前量的偶然；扫描只作敏感性，不用于选 H（部署 H 须在训练炉内确定）。

'''
anchor = '**质量与限制**：因果与数值检查 4/4 通过'
assert anchor in t
t = t.replace(anchor, add + anchor, 1)
doc.write_text(t, encoding='utf-8')

# 2) 回传包追加
fb = ROOT / 'results/q3/run1_core/Q3_FEEDBACK.md'
f = fb.read_text(encoding='utf-8')
f = f.rstrip() + '''

## 5 跨度扫描（SUG，条件域宏平均）

| 气体 | 8 s | 12 s | 16 s | 20 s | 30 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| CO₂ MAE / 技能 | 0.380 / +0.336 | 0.526 / +0.389 | 0.713 / +0.356 | 0.867 / +0.359 | 1.135 / +0.414 |
| CO MAE / 技能 | 0.807 / +0.382 | 1.152 / +0.404 | 1.528 / +0.384 | 1.910 / +0.361 | 2.629 / +0.374 |

MAE 随 H 增大是任务难度使然；技能稳定在 +0.34—+0.41，说明 SUG 相对保持值的增益不依赖特定跨度。运行 `run3_sweep`，1943 s，10 折 × 2 气体 × 4 跨度。
'''
fb.write_text(f, encoding='utf-8')

# 3) 结果说明追加文件行
rd = ROOT / 'results/q3/README.md'
r = rd.read_text(encoding='utf-8')
old = '| `run2_ablate/ablate.csv` | U（仅氧耗）与 G（仅已到达烟气）的逐炉结果 |'
new = old + '\n| `run3_sweep/sweep.csv` | 8/12/16/30 s 跨度扫描（SUG 与 PB，逐炉） |'
assert old in r
rd.write_text(r.replace(old, new, 1), encoding='utf-8')

# 4) 根 README 补一行
rm = ROOT / 'README.md'
m = rm.read_text(encoding='utf-8')
old_zh = '- 同网格组修正（25%）与整体模型差异很小，无稳定收益。'
new_zh = old_zh + '\n- 跨度扫描：8/12/16/30 s 的技能 +0.34—+0.41，MAE 随跨度增大但技能不衰减。'
if old_zh in m:
    m = m.replace(old_zh, new_zh, 1)
rm.write_text(m, encoding='utf-8')
print('已更新文档、回传包、结果说明与 README')
