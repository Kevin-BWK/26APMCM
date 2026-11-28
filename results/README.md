# 结果目录总览

`results/` 存放全部运行产物，按问题分目录；**每个问题目录下有一份 `README.md` 说明"结果怎么看"**。

```text
results/
├─ README.md          本文件：目录约定与阅读顺序
├─ q1/                问题一：运行目录 + README.md（阅读指南）
├─ q2/                问题二：运行目录 + README.md（阅读指南）
└─ logs/              控制台日志（原 results 根目录的 _*.txt）
```

## 1 阅读顺序

| 目的 | 打开 |
|---|---|
| 先看结论 | `docs/交付说明/Q1_交付说明.md`、`docs/交付说明/Q2_交付说明.md` |
| 再看数字 | `q1/README.md`、`q2/README.md` 中的"文件字典" |
| 核对单点 | `q1/run13_conf_*/step4_targets.csv`、`q1/run13_deliver_*/quality_audit.csv` |
| 复现 | 各问题 README 的"复跑"一节；比对结果见 `q1/step6_comparison.json`、`q2/q2_repro_compare.json` |

## 2 目录约定

- 运行目录：`run<批次>_<阶段>_<yyyyMMdd_HHmmss>`；阶段为 `freeze` / `boundary` / `oxygen` / `gas` / `dev` / `conf` / `deliver`。
- **只有各问题 README 中标注"交付"的目录才是现行版本**；其余为复跑、补验或历史，保留为证据。
- 每次运行独立目录，不覆盖历史；失败运行同样保留（见 `q1/_失败与更正记录.md`）。
- 日志集中在 `logs/`，命名 `<步>_<运行>_console.txt`。

## 3 常见问题

| 问题 | 回答 |
|---|---|
| 为什么同一问题有很多 `run*`？ | 每一步、每次修订各一次运行；角色见问题 README 的"目录角色"表 |
| 数字以谁为准？ | Q1 以 `run13_*`、Q2 以 `run6f_deliver_*` + `run5b_conf_*` 为准 |
| 复跑结果在哪？ | Q1 `run14_*` + `q1/step6_comparison.json`；Q2 `run6g_*` + `q2/q2_repro_compare.json` |
| 大文件在哪？ | Q1 十炉模型 `heatNN_S1_model.npz`；Q2 `heatNN_q2.npz`；均在对应运行目录内 |
| `logs/` 里有失败日志吗？ | 有；失败运行的目录与日志均保留，不删改 |
