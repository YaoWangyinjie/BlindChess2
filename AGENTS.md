# AGENTS.md —— BlindChess2 接手约定

你正在接手 **BlindChess2**：一个文字盲棋 agent 诊断套件。目标不是“让模型下棋更强”，而是测单/多 agent 在无棋盘、长历史、多轮事件下的状态维护、条件计划、有据协作与团队能力。

如果你完全不了解这个项目，先按顺序读：

1. `guides/00_project_plan.md`：完整方案、Track A/B、指标、基线、实验协议。
2. `guides/03_status.md`：当前进度、已完成、下一步、阻塞。
3. `EXPERIMENT_LOG.md`：代码/方案变更、测试结果、决策的时间线。
4. `guides/02_agent_handoff.md`：文件地图、设计决策、如何继续。
5. `guides/01_open_problems.md`：已知风险和决议。

## 当前阶段

**Phase 0：离线核心 + Phase 0.5 横向薄切片准备。**

- 只做离线裁判、数据生成、评分、审计和确定性基线。
- **不调用真实模型**。具体模型暂不指定，开跑前由 owner 给出；给出后先在日志记“模型冻结”（版本、量化、引擎、tokenizer、解码参数、预算）再跑。
- 实验分两段：先**裸模型**（下载开源权重到本地直接调用），再通过 harness 接 **agent**（每个 agent 单独写接口）。见 `guides/00_project_plan.md` §0.4。
- 当前代码 A1/A2/A3/B1/B2 与 Track C 组合 pilot 的**离线路径**均已跑通（82 tests OK，审计全绿，119 个公开包通过泄漏审计）。Phase 0 已完成；裸模型 harness 已完成（假模型测试）。
- **没有任何真实模型结果**；难度/区分度/归因都还没有实证（`difficulty_status: structural_unvalidated`）。
- 尚缺：模型列表（owner 给）、本地推理 `generate` 实现与批量运行脚本（N3）、Phase 0.5 真实 pilot、Phase 2 校准、agent 适配器、共享长 episode。
- **参评者只能收到 `blindchess2/public.py` 渲染的公开包**，不能收到 case dict。
- Track C integration capstone 正式实验在 Phase 3.5；它不进主排行榜，只输出 C1–C5 checkpoint profile。

## 不可违反的约定

1. **主赛道 text-only**：参评者不能执行代码、查棋盘、用引擎、读文件、检索或调用外部工具。
2. **裁判确定性**：真实状态、合法性、事件状态、证据链由程序判定；LLM 不参与精确评分。
3. **公开/私有分离**：公开包不得包含 FEN、答案、私有角色视图、生成器种子；测试集与 dev 分开。
4. **不混分**：格式/预算/传输错误单列；Track A 与 Track B 分开；Track C capstone 不进主表；tool-allowed 只作诊断。
5. **来源独立**：同一模板换参数不算独立来源；正式实验按来源家族 cluster。
6. **不篡改历史**：不要修改已冻结的 `datasets/`、`runs/` 或历史结果；新实验用新目录/新版本。
7. **先校准再扩题**：Phase 0.5 只做“每个能力 1 个来源 × 4–10 题”；Go 后再扩。
8. **不写“首个/首次/已证明”**：除非有独立证据；当前是诊断套件，不是已验证排行榜。

## 如何运行

需要 Python 3.9+：

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/audit_pilot.py
.venv/bin/python scripts/run_offline_pilot.py
```

所有命令默认不调用模型。不要为了“让测试通过”去调用外部 API。

## 每次工作必须做的事

1. **改代码**：小步提交；每步跑相关测试。
2. **写日志**：在 `EXPERIMENT_LOG.md` 追加一条，写清：改了什么、为什么、测试结果、下一步。
3. **更新状态**：如果阶段/完成项/下一步变了，更新 `guides/03_status.md`。
4. **更新方案**：如果实验设计/条件/指标变了，同步 `guides/00_project_plan.md`，并在日志里记录“方案变更”。
5. **保持接手性**：新增文件要在 `guides/02_agent_handoff.md` 的文件地图里登记；新增命令要在 README/AGENTS 里写清。

## 当前“从这里继续”

以 `guides/03_status.md` 的“Next task”为准。若它过期，按以下顺序判断：

1. 先跑 `python -m unittest discover -s tests -v` 和 `scripts/audit_pilot.py`，确认基线绿（82 tests OK；`"passed": true`）。
2. **N1**：公开包渲染 + 泄漏审计（已完成，Entry 0012）。
3. **N2**：裸模型 harness（已完成，Entry 0015，`blindchess2/harness.py`）。
4. **N3**：owner 给出模型后，记“模型冻结”，跑裸模型实验：Phase 0.5 pilot（五个能力 × 2 个裸模型 × 1–2 次）→ Phase 1 → Phase 2 校准（3 个裸模型）。不要自行选模型。
5. **N3.5**：裸模型阶段 Go 后，实现 reference agent（固定四阶段 LLM 流程），并为 owner 给出的市面 agent 逐个写适配器。agent 要参与归因，必须能用与裸模型相同的底座（方案 §0.4）。
6. **N4**：A1/A2/A3/B1 校准后，按 Phase 3.5 做共享长 episode。
7. **N5**：Phase 2 有真实轨迹后做 eval agent（LLM 辅助诊断，不参与精确评分）。

## 文件地图（快速）

| 路径 | 作用 |
|---|---|
| `blindchess2/events.py` | 事件代数、状态回放、查询 |
| `blindchess2/cases.py` | A1/A2/A3 案例生成；单一入口 `make_all_pilot_cases()`（6 个 domain） |
| `blindchess2/metrics.py` | 评分、字段分解、成对判别 |
| `blindchess2/agents.py` | 确定性基线；规划基线；模型适配器接口 |
| `blindchess2/planning.py` | mate-in-2 搜索、计划评分、执行评分 |
| `blindchess2/runner.py` | 条件运行器（A1/A2/A3） |
| `blindchess2/cooperation.py` | B1 orchestration 与证据评分 |
| `blindchess2/team.py` | B2 peer team |
| `blindchess2/capstone.py` | Track C 组合 pilot、C1–C5 profile |
| `blindchess2/audit.py` | 反事实/事件状态/预算审计 |
| `blindchess2/public.py` | 公开包渲染与泄漏审计 |
| `blindchess2/harness.py` | 裸模型 harness：公开包 → 对话 → 注入的 `generate` → 解析 → 评分 → 账本 |
| `scripts/audit_pilot.py` | 离线审计入口 |
| `scripts/run_offline_pilot.py` | 离线基线运行入口 |
| `tests/` | 单元测试 |

## 遇到不确定时

- 先读 `guides/00_project_plan.md` 的“已冻结决策”和 `guides/03_status.md`。
- 不要自行改变研究定位、主指标、来源独立性或 Track A/B 边界。
- 如果发现方案冲突：在 `EXPERIMENT_LOG.md` 记录冲突，更新方案，再改代码；不要默默改。
- 如果依赖/环境问题无法解决：记录阻塞，不要用假数据绕过审计。
