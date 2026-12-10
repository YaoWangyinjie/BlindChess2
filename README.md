# BlindChess2

BlindChess2 是一个**文字盲棋 agent 诊断套件**，用于研究：

- **Track A（Solo）**：单 agent 的 context / 多轮推理 / 条件计划。
- **Track B（Multi-agent）**：orchestration 与 team 协作。
- **Track C（Integration capstone）**：把 A1/A2/A3/B1 的检查点放进同一条长 episode，输出 C1–C5 profile；不进主排行榜。

Arena（自对弈/交叉对弈）与非棋迁移（non-chess transfer）是备选，不进入主赛道。

这是一个**研究与工程并重**的仓库：代码、裁判、数据生成、实验日志和方案文档放在一起，目标是让一个完全不了解项目的 agent 读完 `AGENTS.md` 后能直接从当前进度继续。

## 先读什么

如果你是完全零基础的接手 agent，按这个顺序读：

1. [AGENTS.md](AGENTS.md) —— 工作约定、当前阶段、下一步、禁止事项。
2. [guides/00_project_plan.md](guides/00_project_plan.md) —— 完整方案（Track A/B、指标、基线、实验协议）。
3. [guides/03_status.md](guides/03_status.md) —— 当前进度、已完成、下一步、阻塞。
4. [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) —— 按时间记录代码/方案变更、测试结果、决策。
5. [guides/02_agent_handoff.md](guides/02_agent_handoff.md) —— 详细交接：文件地图、设计决策、如何继续。
6. [guides/01_open_problems.md](guides/01_open_problems.md) —— 已知风险与决议。

## 当前阶段

**Phase 0：离线核心 + Phase 0.5 横向薄切片的离线部分（A1/A2/A3/B1/B2 与 Track C 组合 pilot 已跑通）。**

当前只做离线裁判、数据生成、评分、审计和确定性基线；**不调用真实模型**。具体模型暂不指定，开跑前由 owner 给出；实验先做裸模型（本地开源权重），再通过 harness 接 agent。见 [方案 §0.4](guides/00_project_plan.md)。

现在**没有任何真实模型结果**，题目的难度/区分度/归因能力都还没有实证。Phase 0（含公开包泄漏审计）和裸模型 harness 已完成；下一步是 owner 给出模型后接本地推理、跑 Phase 0.5 pilot；详见 [guides/03_status.md](guides/03_status.md)。

## 快速开始

需要 Python 3.9+，推荐独立虚拟环境：

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/audit_pilot.py
.venv/bin/python scripts/run_offline_pilot.py
```

`audit_pilot.py` 和 `run_offline_pilot.py` 都不调用模型；它们只验证裁判、数据、评分和确定性基线。

## 目录

| 路径 | 内容 |
|---|---|
| `AGENTS.md` | 接手约定、当前状态、下一步、禁止事项 |
| `guides/` | 方案、风险、状态、交接文档 |
| `EXPERIMENT_LOG.md` | 实验总日志（追加式） |
| `blindchess2/` | 核心代码：事件代数、案例、评分、agent、runner、审计 |
| `scripts/` | 离线审计与离线 pilot 入口 |
| `tests/` | 单元测试 |
| `data/` | 生成的数据（默认不提交；pilot 可再生成） |
| `runs/` | 离线运行输出（默认不提交） |

## 设计边界

- 主赛道是 **text-only**：参评者不能执行代码、查棋盘、用引擎、读文件或检索。
- 裁判是确定性的：真实状态、合法性、事件状态、证据链由程序判定。
- `tool-allowed` 只作诊断对照，不进主分。
- Track A 与 Track B 分开报告，不合并成一个总分。
- 公开 dev 与私有 test 分开；生成器种子/参数/答案不进公开包。

## 许可

尚未指定代码/数据开放许可。在许可明确前，不要把本仓库内容再分发为正式数据集。
