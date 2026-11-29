# 结果怎么看（Q2）

Q2 的结论分三层：**先看交付说明 → 再看六曲线与关系表 → 最后看遮挡指标与时延证据**。全部数字以 `run6f_deliver_*`（交付）与 `run5b_conf_*`（确认评价）为准；`run6g_*` 是交付的同机复跑。

## 1 三步阅读

| 步骤 | 打开 | 看什么 |
|---|---|---|
| ① 结论 | [`docs/交付说明/Q2_交付说明.md`](../../docs/交付说明/Q2_交付说明.md) | 口径、现行数字、时延弱可辨识、限制 |
| ② 图与表 | `run6f_deliver_*/figures/heatNN_six.png` + `heat_summary.csv` | 六曲线形状、缺口、氧耗闭合、修复与可用率 |
| ③ 关系与时延 | `relations_ten.csv`、`delay_ten.csv`、`run5b_conf_*/conf_*.csv` | 五段 G/K、合格窗、常数基线误差 |

## 2 目录角色

| 角色 | 目录 | 说明 |
|---|---|---|
| **交付** | `run6f_deliver_20261128_190345` | 十炉六曲线、关系表、时延表、回传包 |
| 复跑 | `run6g_deliver_20261128_190518` | 与交付逐项一致（`q2_repro_compare.json`） |
| 确认评价 | `run5b_conf_20261128_190243` | 6 炉 × 3 种子；氧耗/烟气遮挡；常数基线 |
| 开发 | `run4b_dev_20261128_190208` | 五段关系 + 时延预研 + 预登记 |
| 烟气处理 | `run3_gas_20261128_184235` | 零段审计、修复审计、线性 vs PCHIP |
| 氧耗反演 | `run2_oxygen_20261128_165505` | 7 个合成用例、十炉求解、η 敏感性 |
| 规则边界 | `run1_boundary_20261128_164539` | 11 个边界用例 |
| 输入冻结 | `run0_freeze_20261128_150758` | 十炉哈希与结构 |

`run6*`（η=10 时期）、`run4_dev_*`、`run5_conf_*`、`run1_boundary_*` 的早期失败目录均为历史。

## 3 文件字典

### 3.1 `run6f_deliver_*/heat_summary.csv`（10 行）

| 列 | 含义 |
|---|---|
| `N` / `T_s` | 帧数 / 时长（s） |
| `Y_start` / `Y_end` | 累计氧耗首末读数（m³） |
| `q_median` / `q_max` | 反演氧流量中位 / 最大（m³/s） |
| `oxy_closure` | 积分闭合残差（m³），容差 1e-5 |
| `oxy_status` | 求解器状态（全部 optimal） |
| `{co2,co}_zero_segments` | 该气体零段数（按三分类审计） |
| `{co2,co}_confirmed` / `_repaired` | 确认坏点 / 实际修复数 |
| `{co2,co}_usable_frac` | 可用结点占比（不可用=疑似/饱和/技术无效） |
| `{co2,co}_integral` | 已知段积分（m³） |

### 3.2 `run6f_deliver_*/relations_ten.csv`（100 行 = 10 炉 × 2 气体 × 5 段）

| 列 | 含义 |
|---|---|
| `seg` / `t0_s` / `t1_s` / `len_s` | 第几段（按新增氧耗进度五等分）及其时间区间 |
| `T_A` | 该段内气体可用总时长（s） |
| `D_A` | 该段内氧耗增量（m³） |
| `V_A` | 该段内气体累计排放（m³） |
| `G` | `V_A/T_A`，时间平均气体流量（m³/s） |
| `K` | `V_A/D_A`，单位氧耗排放量（m³/m³）——**观测描述，不是化学收率** |
| `c_t` / `c_U` | 时间覆盖 / 氧耗覆盖（门槛 0.60） |
| `applicable` | 该段是否可计算（氧耗增量>0） |

### 3.3 `run6f_deliver_*/delay_ten.csv`（20 行 = 10 炉 × 2 气体）

| 列 | 含义 |
|---|---|
| `n_windows` / `n_scanned` | 计划窗口数 / 实际可扫（有足够共同支撑） |
| `n_accepted` | 满足全部预登记条件的窗口数（\|r\|≥0.35、峰差≥0.03、CV≥0.10、τ>0、非边界峰） |
| `tau_median` | 合格窗的 τ 中位（s） |
| `constant_tau` | 采用的常数基线（CO₂ 16.5 s、CO 8.25 s，来自 dev 合格窗中位） |
| `mae_vs_constant` | 合格窗 τ 与常数基线的平均绝对差（s） |

### 3.4 `run5b_conf_*/conf_oxygen.csv`（18 行）与 `conf_gas.csv`（36 行）

| 列 | 含义 |
|---|---|
| `n_target` / `n_recovered` | 计划遮挡数 / 成功恢复数（覆盖=前者/后者） |
| `MAE` / `RMSE` | 遮挡点恢复误差（氧耗 m³；气体 m³/s） |
| `closure` / `min_q` / `status` | 该次求解的闭合、最小流量、求解状态 |

### 3.5 `run5b_conf_*/conf_delay.csv`（12 行）

逐炉逐气体的描述性扫描：`n_scanned`、`n_accepted`、`tau_median`/`tau_min`/`tau_max`、`constant_tau`、`mae_vs_constant`。**这是弱证据记录，不能当 τ(q) 拟合结果。**

### 3.6 `run4b_dev_*/delay_windows.csv`（168 行）与 `delay_prereg.json`

逐窗口：`tau_s`、`abs_r`、`margin`（峰差）、`q_mean`、`q_cv`、`n_common`、`peak_at_edge`、`status`。`delay_prereg.json` 是预登记规则与"合格窗 <20 只报常数基线"的决定。

### 3.7 图 `figures/heatNN_six.png`

六面板：氧流量 q（m³/s）、累计氧耗 U（m³，原始点 + 拟合线）、CO₂/CO 流量（缺口断开为空白）、CO₂/CO 累计排放（画最长连续段，段内从 0 起算；其余段积分在表里）。

### 3.8 模型 `heatNN_q2.npz`

`t, Y, u, q, g_co2, usable_co2, g_co, usable_co, E_co2, E_co, status_co2, status_co`——可直接复算表与图。

## 4 常见误读

1. **q 的小幅波动不是真实调节**：累计表是阶梯更新，η=100 已把阶梯脉动压到很小；残余波动属正常，不要读成氧枪振荡。
2. **常数时延不是测量值**：合格窗 dev 25 个、确认 19 个，逐炉 τ 在 3–40 s 跳动；常数基线只是弱先验。
3. **τ(q) 没有拟合**：不要把 `τ_median` 当"流量—时延规律"的系数。
4. **G/K 是观测比，不是化学收率**：K 的单位是 m³/m³，随燃烧阶段变化不代表反应计量比。
5. **累计排放缺口后从 0 重新起算**：图中只画最长段，不能把两段接成总量。
6. **η=100 有例外**：附件5 的残差 RMS 增幅 34.8%，超过 20% 判据，已在配置和交付说明中记录。

## 5 复跑

```text
python code/q2_step2_oxygen.py --output results/q2/<new_oxygen>
python code/q2_step3_gas.py    --output results/q2/<new_gas>
python code/q2_step4_dev.py    --output results/q2/<new_dev>
python code/q2_step5_conf.py   --output results/q2/<new_conf> --dev-run results/q2/<new_dev>
python code/q2_step6_deliver.py --output results/q2/<new_deliver>
python code/q2_step6_compare.py <baseline> <new_deliver>
```

依赖：`numpy 2.5.5`、`scipy 1.18.1`、`matplotlib 3.11.2`、`pyxlsb 1.0.10`、`cvxpy 1.9.3`、`clarabel 0.11.1`（`E:\26亚太\B题工作\deps_q2` + `deps`）。原始数据只读。
## 6 顶层文件

| 文件 | 含义 |
|---|---|
| q2_repro_compare.json | 交付与复跑的逐项比对（表/模型/图/反馈） |
| q2_doc_alignment.json | 建模文档与实现的 11 项对齐核查 |
| stoich_check.csv | 化学计量核验：β=(0.5·CO+CO₂)/q 中位、炉内离散度、与 q 的相关、二次燃烧指标 R |
| ../logs/q2_*.txt | 各步控制台日志（含失败版本） |
