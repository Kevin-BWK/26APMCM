# 结果怎么看（Q1）

Q1 的结论分三层：**先看结论 → 再看数字 → 最后看证据**。全部数字以 `run13_*` 为准；`run14_*` 是它的同机复跑。

## 1 三步阅读

| 步骤 | 打开 | 看什么 |
|---|---|---|
| ① 结论 | [`docs/交付说明/Q1_交付说明.md`](../../docs/交付说明/Q1_交付说明.md) | 最终交付版本、S1 主方案、现行指标、限制 |
| ② 图与汇总 | `run13_deliver_20261127_170631/figures/heatNN_S1_surface.png` | 十炉三维曲面；看形状、缺口（空白）、饱和位置 |
| ③ 数字 | `run13_conf_20261127_170631/step4_metrics.csv` | 6 炉 × 3 种子的逐类型误差/覆盖/失败原因 |

需要逐点核对时再进 `step4_targets.csv`（372,600 行逐目标）与 `quality_audit.csv`（82,064 行审计）。

## 2 目录角色

| 角色 | 目录 | 说明 |
|---|---|---|
| **交付** | `run13_dev_*` / `run13_conf_*` / `run13_deliver_*` | 冻结配置、确认评价、十炉成果 |
| 复跑 | `run14_dev_*` / `run14_conf_*` / `run14_deliver_*` | 与 run13 逐项一致（见 `../step6_comparison.json`） |
| 补验 | `run15_boundary_20261127_172237` | 九类边界在批量路径 9/9 |
| 历史 | `run0`–`run12` | 早期步骤与修订，保留为证据，不作交付 |

## 3 文件字典

### 3.1 `run13_deliver_*/heat_summary.csv`（10 行）

| 列 | 含义 |
|---|---|
| `heat` | 炉次 |
| `rows` / `duration_s` | 记录帧数、时长 |
| `wav_first` / `wav_last` | 原生波长范围（两套网格不同） |
| `saturated` | 65535 饱和点数（不修复、不作支撑） |
| `suspect` / `confirmed` / `repaired` | 未确认疑似 / 确认坏点 / 实际修复数 |
| `unrecoverable` | 无可靠支撑、不输出数值的点 |
| `valid_area_fraction` | 有效域面积占比（按单元面积×帧数加权） |

### 3.2 `run13_deliver_*/quality_audit.csv`（82,064 行）

每条记录对应一个"非常规"位置：`status` 为 `repaired` / `suspect` / `saturated`；`original` 原值；`replacement` 修复值（饱和与疑似为空）；`reason`、`method`；`support_i0/j0/i1/j1` 为修复所用两侧支撑（时间索引×波长索引）；`offline_online` 标 `offline`。

### 3.3 `run13_conf_*/step4_metrics.csv`（18 行 = 6 炉 × 3 种子）

每行是"一炉一种子"的全部指标，按留出类型分块（`frame` 整帧、`iso` 孤立点、`gap2` 连续 2 帧缺口、`wav_S1`、`wav_S2`）。每块同构：

| 列 | 含义 |
|---|---|
| `*_n_total` | 该类型**合格非饱和**目标数（固定分母） |
| `*_n_sat` | 其中因真值为 65535 被剔除的数量（单列，不进分母） |
| `*_n_eval` / `*_n_fail` | 成功恢复 / 失败（含原因见 `*_fail_reasons`） |
| `*_MAE` / `*_RMSE` | 原始单位误差 |
| `*_norm_all` | 归一化尺度：该类型全部合格目标真值均值 |
| `*_nMAE_pct` | `100×MAE/norm_all` |
| `*_cover` | `n_eval/n_total` |
| `*_n_overshoot` / `*_n_negative` | 超出局部支撑范围（超容限）/ 负值计数 |
| `wav_common_n` / `wav_common_MAE_S1|S2` | S1 与 S2 都给出预测的共同集合及其 MAE |

### 3.4 `run13_conf_*/step4_peaks.csv`（60 峰）

固定参考区间口径：`area_ref` 参考峰面积；`area_clean` 清洗后；`area_signed_rel`/`area_abs_rel` 有符号/绝对相对偏差；`pos_bias_nm` 峰位偏差；`retained_1spacing` 是否保持在一个采样间隔内。**不做峰匹配**，不要把它读成"漏检/多检"。

### 3.5 `run13_dev_*/dev_comparison.csv`（20 行 = 4 炉 × 5 配置）

候选配置比较：`config/window/kappa/span`、`suspect/confirmed/repaired_total`、`*_nMAE_pct`、`*_cover`、`ov_s1/ov_s2/neg`、`peak_*`。选型依据：误差在 5% 相对范围内视为并列，取干预最少者。

### 3.6 配置与复现

`run13_dev_*/q1_config_frozen.json`（+ `.sha256`）：冻结参数（κ=8、窗 11、跨度 2、缺口 1、峰匹配关闭）。`../step6_comparison.json`：与 run14 的 15 项一致性。`../_step6_hashes_before.json` / `_after.json`：输入哈希。

## 4 常见误读

1. **结点误差为 0 不等于去异常有效**：曲面在可用结点上必然穿过输入值，异常是否被处理要看 `quality_audit.csv` 与注入代理指标。
2. **时间类 nMAE（22%–27%）高于波长类（1.2%）不是方法劣化**：0.5 s 内光谱本身变化大，两类难度不同，不要用 1.2% 概括全部重建误差。
3. **覆盖不是准确率**：`cover` 只说明"有预测"，失败目标单列在 `n_fail`；不能用"少恢复"换低误差。
4. **饱和是真值 65535**：它被单列在 `n_sat`，不参与评分；不要把 65535 当普通异常。
5. **图像空白是有效域边界**：面片按覆盖的原始单元连面，跨洞不画；空白不等于 0。

## 5 复跑

```text
python code/q1_step3_dev.py    --output results/q1/<new_dev>
python code/q1_step4_confirmation.py --frozen results/q1/<new_dev> --output results/q1/<new_conf>
python code/q1_step5_deliver.py      --frozen results/q1/<new_dev> --output results/q1/<new_deliver>
python code/q1_step6_compare.py      # 比对新建运行与 run13
```

依赖：`numpy 2.5.5`、`scipy 1.18.1`、`matplotlib 3.11.2`、`pyxlsb 1.0.10`（`E:\26亚太\B题工作\deps`）。原始数据只读，不写回。
## 6 顶层文件

| 文件 | 含义 |
|---|---|
| step6_comparison.json | 与 
un14_* 的 15 项一致性比对结果 |
| _step6_hashes_before.json / _after.json | 运行前后十炉输入与代码哈希（证明输入未改写） |
| _step6_compare*.txt | 比对脚本的控制台输出（保留失败版本） |
| _失败与更正记录.md | 每一步的失败尝试、原因与更正 |
| modeling_doc_alignment.json | 建模文档与冻结配置的 17 项对齐核查 |
