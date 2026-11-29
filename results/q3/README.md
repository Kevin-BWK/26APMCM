# 结果怎么看（Q3）

首轮核心实施：`run1_core`（十折、两任务、四模型）与 `run2_ablate`（U/G 消融）。

## 1 三步阅读

| 步骤 | 打开 | 看什么 |
|---|---|---|
| ① 结论 | [`Q3_FEEDBACK.md`](run1_core/Q3_FEEDBACK.md) | 宏平均表、消融、四条结论 |
| ② 数字 | [`run1_core/metrics.csv`](run1_core/metrics.csv) | 逐炉 × 气体 × 任务 × 模型 × 域 |
| ③ 细节 | [`run1_core/detail.json`](run1_core/detail.json)、[`run2_ablate/ablate.csv`](run2_ablate/ablate.csv) | 每折提前量、样本数、消融 |

## 2 文件

| 文件 | 含义 |
|---|---|
| `run1_core/metrics.csv` | 320 行：heat, gas, task(H20/Q2), model(SU_mix/SU_overall/SUG_mix/PB), domain(cond/full), n, MAE, RMSE, cover, skill, H |
| `run1_core/detail.json` | 每折每气体的训练/测试行数、前导边界 b、Q2 常数来源与窗数 |
| `run1_core/summary.json` | 宏平均与最差炉 |
| `run2_ablate/ablate.csv` | U（仅氧耗）与 G（仅已到达烟气）的逐炉结果 |
| `run3_sweep/sweep.csv` | 8/12/16/30 s 跨度扫描（SUG 与 PB，逐炉） |
| `run4_assets/heatNN_<gas>_<task>.npz` | 逐点资产：源/目标时刻、真值、SUG 分量与组合、锚点、前导边界、两域掩码 |
| `run4_assets/manifest.json` | 40 个资产的状态、提前量、样本数 |
| `asset_verification.json` | 用资产复算 160 组指标与 `metrics.csv` 的对账 |
| `run5_combine/combine.csv` | 用资产重算 SUG_overall 与 γ=0/0.25/0.5/1 |
| `run5_combine/weak_folds.json` | 技能 <0.15 的弱折 |
| `run6_ablate2/ablate2.csv` | 同结构去光谱对照（SUG_noSpec） |
| `cache/build_audit.json` | 每炉带有效率、完整帧比例、疑似比例、耗时 |
| `cache/causal_checks.json` | 带积分解析、无效段缺失、未来扰动不变性 |

## 3 常见误读

1. **SU 技能为负不是实现失败**：它没有当前气体读数，而 PB 有；负值说明“仅光谱+氧耗”不足以恢复绝对水平。
2. **Q2 任务与 H=20 不可直接比**：两气体提前量不同（CO₂ 约 13.75—16.5 s，CO 8.25—8.5 s），误差表分开列。
3. **组修正 25% 不是调出来的最优权重**：实测与整体模型差异很小，不能称“组合有效”。
4. **光谱增量只在给定气体历史时成立**：U→SU 无增量、G→SUG 降 5—6%，归因要按这个配对说。
