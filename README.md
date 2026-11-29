# 26APMCM



[中文版](#中文版) · [English Version](#english-version)



## 中文版



本仓库用于 **2026 年亚太地区大学生数学建模竞赛（APMCM）B 题：转炉炼钢过程的双模态时序信息融合建模**。使用 Python 分析炉口火焰光谱、累积氧耗及 CO₂/CO 烟气信息。



目前已实现问题一的异常检测、分有效域连续重建、十炉三维光谱图及验证流程。主方案为 **S1 双线性插值**，S2 波长 PCHIP 加时间线性插值作为对照。问题二、问题三仍在研究，前期探索结果不视为正式解答。



当前技术记录为**已修复待复核**：验收发现的问题已有修复、回归检查和同机同环境复跑证据；历史核查及署名原样保留。此 README 不代替团队签核，也不声称最终论文已完成。以 [Q1 交付说明](docs/交付说明/Q1_交付说明.md) 和 [仓库发布说明](docs/REPOSITORY_RELEASE.md) 区分现行结果与历史记录。



### 运行环境



记录的数值环境：



- Python 3.12.14

- NumPy 2.5.5

- SciPy 1.18.1

- Matplotlib 3.11.2

- pyxlsb 1.0.10



依赖版本见 [requirements.txt](requirements.txt)。原始结果在 Windows 上产生；是否适用于其他环境须实际运行验证，不能仅凭版本清单认定一致。仓库不包含本地 `deps`、虚拟环境和原始数据。



### 项目结构



```text

code/          Q1 数值实现、固定配置、边界与回归检查

scripts/       一键执行入口

docs/          任务方案、决策、验收、交付及发布说明

data/          数据放置说明；data/raw/ 为本地输入，不入库

results/q1/    精选的现行指标、冻结配置、索引与历史验证证据

```



沿用现有代码文件布局，不为发布重新拆分算法模块。目录中的 `run13_*` 为现行本地交付记录，`run14_*` 为同机复跑记录；新运行写入独立输出目录，不覆盖这些证据。



### 数据处理



十炉共 **13,589 条时间记录**。每表 2,051 列：序号、2,047 个光谱点、累积氧耗、CO₂ 和 CO。采样间隔按题面为 0.5 s。



- 附件 1–4：340.535–1027.963 nm；附件 5–10：339.390–1023.303 nm。两套非等距波长网格不能直接按列视作同一波长。

- 第一问保留各炉原生时间与波长坐标，不强制截取公共波段。

- 附件 1 已更新，当前沿用英文文件名；原压缩包中的旧版烟气列全零。须校验文件哈希，不按语言判断新旧。

- **65535 按饱和处理是建模假设**：保留原值，不恢复真实峰高，不参与普通插值支撑或作为精确恢复真值。

- 原始文件只读。异常标记、修复、人工遮挡、饱和与不可恢复状态分别记录。



原始 `.xlsb` 不进入仓库。将十个文件放入 `data/raw/`，或通过 `--data` / `APMCM_DATA_DIR` 指定目录。文件名、行数和哈希见 [输入清单](results/q1/run0_freeze_20261127_1409/manifest.json)，具体操作见 [数据说明](data/README.md)。



### 问题1



**核心流程：** 数据核查 → 对数尺度局部稳健检测 → 有限跨度时间修复 → S1/S2 连续曲面 → 遮挡与保峰评价 → 十炉交付 → 复跑比较。



当前配置：



| 项目 | 设定 |

|---|---|

| 检测 | 时间窗 11 帧、κ=8、MAD 尺度下限 1e−6、最少有效邻点 4 |

| 时间修复 | 最多 2 个连续缺失帧，使用原始有效两侧支撑，不级联、不跨饱和 |

| 波长人工缺口 | 最多 1 个结点；超出允许跨度不预测 |

| 主模型 | S1：有效单元内双线性插值 |

| 对照 | S2：有效波长段 PCHIP，再时间线性连接 |

| 数据角色 | 开发炉 1/2/5/6；确认炉 3/4/7/8/9/10 |

| 随机设计 | 20261126、20261127、20261128 三个固定种子；显式索引落盘 |



六个确认炉、三个种子的现行汇总：



| 留出类型 | 归一 MAE | 恢复覆盖率 |

|---|---:|---:|

| 整帧 | 22.2811% | 94.68% |

| 孤立点 | 21.9781% | 90.39% |

| 连续 2 帧缺口 | 26.9196% | 94.30% |

| 波长结点：S1 | **1.2091%** | 93.61% |

| 波长结点：S2 | 1.2213% | 93.61% |



归一尺度采用该留出类型全部合格非饱和目标的真值均值；指标按炉次和种子等权汇总，不是 MAPE。时间恢复与波长恢复的难度明显不同，不能用约 1.21% 的波长误差概括全部重建误差。MAE 接近时选择结构更简单的 S1，不宣称其在所有指标上占优。



十炉模型记录修复 63,964 点、饱和 14,805 点；审计表共 82,064 行。有效域面积占比约 99.39%–99.996%，绘图按原始有效单元检查连面。峰指标采用**固定参考区间积分偏差**，不强求峰容差匹配；检测效果仅按合成注入和未注入点标记代理评价，不宣称真实故障准确率。



**结果查阅：**



- [冻结配置](results/q1/run13_dev_20261127_170631/q1_config_frozen.json)

- [确认炉逐类型 MAE/RMSE 与覆盖](results/q1/run13_conf_20261127_170631/step4_metrics.csv)

- [确认评价汇总](results/q1/run13_conf_20261127_170631/step4_summary.json)

- [十炉汇总](results/q1/run13_deliver_20261127_170631/heat_summary.csv)

- [十炉图（附件1示例）](results/q1/run13_deliver_20261127_170631/figures/heat01_S1_surface.png)

- [图—模型拓扑检查](results/q1/run13_deliver_20261127_170631/figure_model_consistency.json)

- [Q1 回传包](results/q1/run13_deliver_20261127_170631/Q1_FEEDBACK.md)

- [同机复跑比较](results/q1/step6_comparison.json)

- [问题一建模文档](docs/建模文档/Q1_建模文档.md)：模型、参数、推导与评价口径（与冻结配置一致）



完整模型、82,064 行审计和逐目标预测可由入口重新生成，不将多轮大文件重复提交。已跟踪与未跟踪产物及其哈希见 [产物清单](results/q1/artifact_manifest.json)。



### 问题2



**已完成交付（2026-11-28）**：累计氧耗与烟气重建、六曲线、五段 G/K 关系、时延预研。



| 项目 | 设定/结果 |

|---|---|

| 氧耗反演 | Huber + 平方差 + 积分约束，η=100；十炉闭合 ≤5.5e-12 m³ |

| 烟气 | 两遍检测（交集）、零段三分类、短段 ≤2 帧修复；修复 58 处 |

| 遮挡误差（确认炉） | 氧耗 MAE 1.622 m³；CO₂ 0.042、CO 0.101 m³/s；覆盖 100% |

| 关系 | 五段 G/K：CO₂ G 7.35–23.23 m³/s、K 1.08–4.64；CO G 0.95–58.76、K 0.25–11.78 |

| 时延 | **弱可辨识**：dev 合格窗 CO₂ 13/CO 12，确认炉 7/160 与 12/160；不拟合 τ(q)，只报常数基线（CO₂ 16.5 s、CO 8.25 s） |



**结果查阅：** [建模文档](docs/建模文档/Q2_建模文档.md) · [交付说明](docs/交付说明/Q2_交付说明.md) · [十炉汇总](results/q2/run6f_deliver_20261128_190345/heat_summary.csv) · [关系表](results/q2/run6f_deliver_20261128_190345/relations_ten.csv) · [时延表](results/q2/run6f_deliver_20261128_190345/delay_ten.csv) · [回传包](results/q2/run6f_deliver_20261128_190345/Q2_FEEDBACK.md) · [复跑比较](results/q2/q2_repro_compare.json)



### 问题3



任务是利用光谱预测滞后烟气，并进行整体或分组模型组合和十炉泛化验证。**首轮核心已实施（十折 × 2 气体 × 2 任务），结论是“只有加入已到达烟气才有效”。**

- 条件域宏平均：SU（光谱+氧耗）技能 −0.45（CO₂）/ −0.69（CO），不如保持值 PB；SUG（加已到达烟气）技能 +0.36，逐炉为正。
- 消融：G（仅烟气）加光谱降 4.9%（CO₂）/ 6.1%（CO）；U（仅氧耗）加光谱基本无增量。
- 同网格组修正（25%）与整体模型差异很小，无稳定收益。
- 跨度扫描（SUG）：8/12/16/30 s 的技能 +0.34—+0.41，宏 MAE 随跨度增大但技能不衰减。
- 详见 [回传包](results/q3/run1_core/Q3_FEEDBACK.md) 与 [结果说明](results/q3/README.md)。





| 项目 | 方案要点 |

|---|---|

| 主模型 | 光谱 24 公共带 + 5 秒因果历史 + 氧耗状态，直方图梯度提升树；整体与同网格组按 75%/25% 组合 |

| 两个对照 | SU 整体单模型；SUG（加入已到达烟气历史、预测有符号增量） |

| 提前量 | 必做 20 s 与 Q2 弱常数任务（逐折重算 16.5/8.25 s）；8/12/16/30 s 为次要扫描 |

| 评价 | 十炉留出；MAE/RMSE、条件域与全合法域覆盖、PB 技能分数；前导零段只作事后评分边界 |

| 已做的裁剪 | 核心 160 次树拟合先跑通；PLS、岭回归、峰区面积等列为暂不实施（见文档第 0 节） |



**结果查阅：** [建模文档](docs/建模文档/Q3_建模文档.md)（含实施优先级、停止规则与风险）。



### 复现



以下命令在仓库根目录执行；Windows 可用 `.venv\Scripts\python.exe` 替换 `python`，无需更改执行策略。



```bash

python -m venv .venv

# Windows

.venv\Scripts\python.exe -m pip install -r requirements.txt

# macOS/Linux: .venv/bin/python -m pip install -r requirements.txt

```



不需要原始数据的最小检查：



```bash

python scripts/run_q1.py --checks-only --output results/reproduced/checks

```



指定当前十炉数据，运行完整 Q1 两次并比较：



```bash

python scripts/run_q1.py --data "path/to/current/Data" --output results/reproduced/q1 --repeat

```



不加 `--repeat` 只运行一遍。默认输入为 `data/raw/`。输出目录必须为空或不存在；重跑时换一个输出目录，不覆盖历史证据。新产物包含各阶段配置、指标、审计、模型、图和比较记录。完整流程耗时与机器、数据读取和环境有关。



代码已将输入路径改为仓库相对路径／环境变量；原始本地代码哈希因此不应与发布代码直接混用。方法参数未因发布调整，相关说明见 [仓库发布说明](docs/REPOSITORY_RELEASE.md)。



### 当前状态



- 已确定选 B，当前正式实现范围为 Q1。

- S1 主方案、S2 对照；保持低干预检测、有限跨度恢复和显式无效域。

- 仓库发布副本已执行完整Q1两次，15项一致性比较全部通过，确认指标与run13一致；见 [发布验证记录](docs/repository_validation.json)。验证使用既有依赖，全新环境安装和跨机器一致性未获验证。

- 真实核验与署名保留在原文档；本文不改判历史验收。
- 全题（Q1—Q3）自动复核确认：见 [复核确认](docs/验收与核查/全题复核确认_20261129.md)；这是自动复核，不是人工签核。

- Q2 已交付（`run6f`，待复核）；Q3 首轮核心已实施（十折、两任务、U/G 消融），结果见 [回传包](results/q3/run1_core/Q3_FEEDBACK.md)；待团队确认是否改以 SUG 为主模型。最终论文和提交包尚未完成。



## English Version



This repository contains the work for **Problem B of the 2026 Asia and Pacific Mathematical Contest in Modeling (APMCM): Dual-modal Temporal Information Fusion for Converter Steelmaking**. Python is used to analyze flame spectra, cumulative oxygen consumption, and CO₂/CO measurements.



The current implementation covers **Question 1**: outlier detection, continuous reconstruction over valid domains, ten spectral surfaces, and validation. **S1 bilinear interpolation is the primary model**, with wavelength-wise PCHIP followed by linear interpolation in time as S2. Questions 2 and 3 remain under development; preliminary experiments are not presented as completed solutions.



The delivery record remains **“fixed, pending review.”** Fixes, regression tests, and same-machine rerun evidence are included. Historical review records and signatures are preserved; this README does not replace team sign-off. See the [Q1 delivery note](docs/交付说明/Q1_交付说明.md) and [repository release note](docs/REPOSITORY_RELEASE.md).



### Requirements



Recorded numerical environment: Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2, and pyxlsb 1.0.10. Versions are pinned in [requirements.txt](requirements.txt). The original runs used Windows. Matching version numbers alone does not establish reproducibility on another platform. Installed dependencies and virtual environments are not committed.



### Project Structure



```text

code/          Q1 implementation, configuration, and regression checks

scripts/       Single-command runner

docs/          Design, decisions, review records, and delivery notes

data/          Input instructions; data/raw/ remains local

results/q1/    Selected metrics, configurations, indices, and evidence

```



Existing algorithm modules retain their layout. `run13_*` denotes the current recorded delivery and `run14_*` the same-environment rerun. Newly generated results use separate directories.



### Data Placement and Processing



Place the ten organizer-provided `.xlsb` files directly in `data/raw/`, or use `--data` / `APMCM_DATA_DIR`. Raw data are not included. The [input manifest](results/q1/run0_freeze_20261127_1409/manifest.json) lists filenames and SHA-256 checksums; see [data instructions](data/README.md).



- 13,589 time records; each workbook has 2,051 columns, including 2,047 spectral channels.

- The problem specifies a 0.5 s sampling interval.

- Attachments 1–4 use 340.535–1027.963 nm; attachments 5–10 use 339.390–1023.303 nm. Q1 preserves each native, nonuniform grid.

- Attachment 1 must be the updated version under its English filename. Do not mix in the old all-zero gas columns or recursively read backups.

- Treating 65535 as saturation is an explicit modeling assumption, not an independently verified instrument specification. Saturated readings are retained but excluded from reconstruction supports and exact recovery targets; hidden peak heights are not inferred.



### Question 1



The pipeline audits inputs, detects candidates using local robust statistics on a log scale, repairs permitted short gaps, compares S1/S2 surfaces, evaluates held-out reconstruction, and generates ten audited outputs.



The selected configuration uses an 11-frame window, κ=8, a MAD scale floor of 1e−6, at least four valid neighbors, a maximum two-frame time gap, and a maximum one-node artificial wavelength gap. Reconstruction does not cross saturation or cascade through newly filled supports. Development heats are 1/2/5/6; confirmation heats are 3/4/7/8/9/10. Seeds are 20261126, 20261127, and 20261128.



| Held-out target | Normalized MAE | Recovery coverage |

|---|---:|---:|

| Full frame | 22.2811% | 94.68% |

| Isolated point | 21.9781% | 90.39% |

| Two consecutive frames | 26.9196% | 94.30% |

| Wavelength node — S1 | **1.2091%** | 93.61% |

| Wavelength node — S2 | 1.2213% | 93.61% |



Normalization uses the mean truth value of all eligible nonsaturated targets for that held-out type; results are averaged equally across heats and seeds. This is not MAPE. The wavelength score must not be used to describe temporal reconstruction accuracy. S1 is preferred for simplicity when method differences are small, not claimed to dominate every metric.



The ten-heat delivery records 63,964 repaired points, 14,805 saturated points, and 82,064 audit rows. Valid-domain area coverage is approximately 99.39%–99.996%. Peak evaluation uses a fixed reference integration interval, without asserting one-to-one peak matching. Detection metrics describe synthetic injections and un-injected marking proxies, not real fault-classification accuracy.



**Outputs:** [configuration](results/q1/run13_dev_20261127_170631/q1_config_frozen.json), [confirmation metrics](results/q1/run13_conf_20261127_170631/step4_metrics.csv), [confirmation summary](results/q1/run13_conf_20261127_170631/step4_summary.json), [ten-heat summary](results/q1/run13_deliver_20261127_170631/heat_summary.csv), [example surface](results/q1/run13_deliver_20261127_170631/figures/heat01_S1_surface.png), [topology checks](results/q1/run13_deliver_20261127_170631/figure_model_consistency.json), [feedback](results/q1/run13_deliver_20261127_170631/Q1_FEEDBACK.md), and [rerun comparison](results/q1/step6_comparison.json). The full model specification is in the [Q1 modeling document](docs/建模文档/Q1_建模文档.md).



Full models, audit tables, and per-target predictions are regenerated rather than duplicated across Git history. The [artifact manifest](results/q1/artifact_manifest.json) records included and excluded files with hashes.



### Question 2



**Delivered (2026-11-28):** reconstruction of cumulative oxygen and flue gas, six curves, five-segment G/K relations, and a delay pre-study.



| Item | Setting / result |

|---|---|

| Oxygen inversion | Huber + squared-difference smoothing + integral constraints, η=100; closure ≤5.5e-12 m³ |

| Gas | Two-pass detection (intersection), zero-segment classes, short-gap repair (≤2 frames); 58 repairs |

| Holdout (confirmation) | Oxygen MAE 1.622 m³; CO₂ 0.042, CO 0.101 m³/s; coverage 100% |

| Relations | Five-segment G/K: CO₂ G 7.35–23.23 m³/s, K 1.08–4.64; CO G 0.95–58.76, K 0.25–11.78 |

| Delay | **Weakly identifiable**: dev accepted windows CO₂ 13 / CO 12; confirmation 7/160 and 12/160. No τ(q) fit; only a constant baseline (CO₂ 16.5 s, CO 8.25 s) is reported |



**Outputs:** [modeling document](docs/建模文档/Q2_建模文档.md) · [delivery note](docs/交付说明/Q2_交付说明.md) · [ten-heat summary](results/q2/run6f_deliver_20261128_190345/heat_summary.csv) · [relations](results/q2/run6f_deliver_20261128_190345/relations_ten.csv) · [delay table](results/q2/run6f_deliver_20261128_190345/delay_ten.csv) · [feedback](results/q2/run6f_deliver_20261128_190345/Q2_FEEDBACK.md) · [rerun comparison](results/q2/q2_repro_compare.json)



### Question 3



Real-time spectrum-based gas prediction, model combination, and validation across all ten heats are planned. **A first ten-fold core implementation is complete: only the gas-assisted model improves on persistence.**

- Conditional-domain macro MAE: SU (spectra + oxygen) scores −0.45 (CO₂) / −0.69 (CO) skill, worse than persistence; SUG (with arrived gas) scores +0.36 and is positive on every heat.
- Ablation: adding spectra to gas-only improves MAE by 4.9% (CO₂) and 6.1% (CO); adding spectra to oxygen-only adds little.
- The 25% same-grid group correction is close to the pooled model with no stable gain.
- Horizon sweep (SUG): skill stays at +0.34 to +0.41 from 8 s to 30 s while MAE grows with the horizon.
- See the [feedback package](results/q3/run1_core/Q3_FEEDBACK.md) and [results guide](results/q3/README.md).

The main model uses 24 common spectral bands with a 5 s causal history plus oxygen state in a histogram gradient-boosted tree, with a 75/25 mix of the pooled and same-grid-group models. Two controls are a pooled-only SU model and a gas-assisted SUG model that predicts a signed increment from arrived gas readings. Core tasks are a 20 s horizon and a Q2 weak-constant task (16.5/8.25 s recomputed per fold); 8/12/16/30 s sweeps are secondary. Evaluation uses ten-heat leave-one-out with MAE/RMSE, conditional and full-domain coverage, and a persistence skill score. PLS, ridge diagnostics and peak-area extensions are deferred (see §0 of the [modeling document](docs/建模文档/Q3_建模文档.md)).



### Reproduce



Create an isolated environment and install the pinned dependencies. Use its Python executable for subsequent commands.



```bash

python -m venv .venv

# Windows: .venv\Scripts\python.exe -m pip install -r requirements.txt

# macOS/Linux: .venv/bin/python -m pip install -r requirements.txt



# Synthetic checks only; no organizer data required

python scripts/run_q1.py --checks-only --output results/reproduced/checks



# Full Q1 chain, two runs, and comparison

python scripts/run_q1.py --data "path/to/current/Data" --output results/reproduced/q1 --repeat

```



Omit `--repeat` for a single run. The output directory must be new or empty. The runner executes Q1 only and writes new evidence without overwriting the archived delivery. Repository portability edits change source hashes but do not alter the scientific parameter choices; see [release notes](docs/REPOSITORY_RELEASE.md).



### Status



A full Q1–Q3 review confirmation (automated, not a human sign-off) is available at [review confirmation](docs/验收与核查/全题复核确认_20261129.md).

Q1 is the implemented scope, with S1 primary and S2 as a comparator. The repository copy completed two full Q1 runs and passed all 15 consistency comparisons; confirmation metrics match run13. See the [release validation record](docs/repository_validation.json). Existing dependencies were used; fresh-install and cross-environment reproducibility remain unverified. Historical reviews and signatures remain unchanged. Q2/Q3, the final paper, and the submission package are not complete.

