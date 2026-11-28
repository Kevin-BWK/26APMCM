# 代码索引

按问题前缀组织，`code/` 下平铺，避免相对导入与路径推断被目录层级改变：

| 前缀 | 范围 | 入口 |
|---|---|---|
| `q1_` | 问题一（光谱异常与 S1 曲面） | `q1_step0_freeze.py` → `q1_step6_compare.py` |
| `q2_` | 问题二（氧耗/烟气、关系、时延预研） | `q2_step0_freeze.py` → `q2_step6_compare.py` |
| 公共 | `q1_io.py`/`q2_io.py`、`q1_rules.py`/`q2_rules.py`、`q1_surface.py`、`q2_oxygen.py`、`q2_gas.py`、`q2_relations.py`、`q2_delay.py` | 被同问题的 step 脚本导入 |
| 配置 | `q1_config.json`、`q2_config.json` | 参数唯一来源 |

约定：脚本名 `q<问题>_step<步>[_子步]_<动作>.py`；运行产物写入 `results/q<问题>/run<批次>_<阶段>_<时间戳>/`，不覆盖历史；问题脚本之间不互相导入。
