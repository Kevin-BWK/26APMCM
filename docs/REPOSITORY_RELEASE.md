# 仓库发布说明 / Repository release notes

日期 / Date: 2026-11-27

## 中文

本仓库发布的是 `B题正式工作` 的代码与精选证据，参考 Math-Competition 仓库的双语 README 章节组织；没有复制其模型、数据或实验结果。

### 发布内容与边界

- `code/` 收录当前 Q1 实现及边界/回归/复现工具，包含模型依赖的辅助模块。
- `docs/` 从正式工作区原样复制，包括真实核验署名；没有改签、补签或将历史“未通过”强改为“通过”。文档中既有本地绝对路径及未入库历史目录作为原始追溯信息保留；跨机器运行以根 README、`data/README.md` 和本文件为准。
- `results/q1/` 保留 run13 当前交付与 run14 复跑的小型表格、索引、配置、拓扑检查、最终图，以及必要的前期边界证据。
- 原始赛题和工作簿、旧 `B题工作` 全目录、运行依赖、虚拟环境、重复大模型、完整审计和逐目标明细不入 Git。原始文件应由参赛队合法取得并按输入清单核对。
- `artifact_manifest.json` 中 `tracked=false` 的文件仍保留本地，完整复跑可重新生成；清单不是宣称这些文件已经上传。历史文件中的“原始产物哈希”只对应原始版本，不能与发布后路径适配代码的哈希混用。

### 为仓库可运行做的局部修改

1. 读取目录统一为仓库内 `data/raw/` 或 `APMCM_DATA_DIR`，审计入口和数值入口使用相同规则。
2. 去除运行时依赖 `E:\26亚太` 的绝对路径；阻断回归使用入库的 run13 冻结配置。
3. 新增 `scripts/run_q1.py`，以当前解释器顺序执行现有 Q1 入口；支持合成检查、完整运行和两次运行比较，不调用 Q2/Q3。
4. 比较入口允许指定本次原始/复跑目录与哈希记录；本地旧运行证据不覆盖。默认比较历史大模型需要先生成这些未入库文件，推荐直接使用一键入口 `--repeat`。
5. 参数、检测算法和 S1/S2 数值公式没有为发布重新调优。阶段3仍执行原先五个固定开发候选的比较；完整重跑包含该固定比较，不新增搜索空间。

### 本次发布验证结果

发布副本完成9项原语边界、9项批量边界、16项曲面公式/状态检查及4项阻断回归。完整Q1从原始十炉输入运行两次，15项一致性比较全部通过；新确认指标与入库run13表一致。验证记录见 `repository_validation.json`。原始数据未改写，历史签核文档逐字节保留。

### 复现与审查范围

安装要求列出历史记录的四个核心库版本。本文不声称依赖清单本身保证任意环境复现。发布副本的实际验证情况记录在 [repository_validation.json](repository_validation.json)；同机已有依赖验证与全新虚拟环境安装要区分。

本轮新建虚拟环境的 pip 安装尝试未完成，已停止安装进程；没有将本地依赖打包上传。运行验证使用已存在、版本与记录一致的库，通过显式运行环境加载；仓库本身不包含该本机路径。全新环境安装尚未独立验收，使用者应按 requirements 安装后执行最小检查和输入审计。

`run13` 文稿的技术状态仍为“已修复待复核”；发布检查不替代团队对最终论文、比赛提交包或人工签核的决定。Q2/Q3 尚未完成。

## English

This release contains current Q1 code and selected evidence from the formal workspace. README organization follows the bilingual reference repository; its algorithms, data, and results were not copied.

The historical documents, including review signatures, are preserved byte-for-byte. Local paths and references to excluded historical runs remain provenance records. The root README and data instructions define the portable repository workflow.

Raw organizer inputs, old exploratory workspaces, installed dependencies, environments, repeated model archives, full audit tables, and per-target predictions are excluded from Git. Excluded artifacts are identified by path and SHA-256 in the artifact manifest and can be regenerated. A local hash is not evidence that a file has been uploaded.

Portability edits introduce `data/raw/` / `APMCM_DATA_DIR`, replace machine-specific runtime roots, add the single Q1 runner, and allow explicit rerun-comparison paths. Numerical formulas and scientific parameter choices were not retuned. The fixed five-candidate development comparison is still part of the pipeline; no additional search space is introduced.

Validation details are recorded in [repository_validation.json](repository_validation.json). A fresh virtual-environment pip installation attempt did not complete and was stopped. Execution checks use existing libraries matching the recorded versions; no installed libraries are committed. Fresh-environment installation and cross-machine equivalence remain unverified.

Historical “fixed, pending review” status remains unchanged. Repository publication does not imply final-paper completion or replace human sign-off. Q2 and Q3 have no formal delivery in this release.

Repository-copy validation completed: 9 primitive boundary cases, 9 batch boundary cases, 16 surface checks, and 4 blocking regressions passed. Two full Q1 runs passed all 15 consistency comparisons. Confirmation metrics match the archived run13 table. Original inputs and signed historical documents were preserved. This does not establish fresh-install or cross-machine reproducibility.
