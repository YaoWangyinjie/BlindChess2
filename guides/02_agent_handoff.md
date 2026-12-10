# 零基础接手说明（BlindChess2）

本文件假设你**完全不了解这个项目**。读完它，你应该知道：项目想测什么、为什么这样设计、代码具体怎么实现、现在做到哪、下一步做什么、哪些事不能做。

当前进度以 `guides/03_status.md` 为准；本文件讲“是什么、怎么做的”。最后同步：Entry 0015（2026-12-10）。

---

## 1. 项目想法

### 1.1 一句话

BlindChess2 是一个**文字盲棋 agent 诊断套件**：不给棋盘，只给一串文字事件，参评者必须自己在上下文里维护多盘棋的状态，并回答状态、计划、协作问题。裁判用 `python-chess` 确定性判分，LLM 不参与评分。

### 1.2 为什么用盲棋

- 棋规是**可执行的真值**：任何时刻的局面、合法性、易位权都能被程序精确算出，评分没有主观性。
- “没有棋盘”迫使 agent 从**长历史**里重建状态，所以能测 context 维护和多轮推理。
- 我们**不测棋力**：大多数题只问“某格是什么子、还能不能易位、这个提案是否被采纳”。A3 的 planning 用 mate-in-2 这种裁判可穷举的小问题，并有 `gold_state`/`given_plan` 对照把棋力因素剥离。

### 1.3 核心研究问题

> 在规则不变、终点棋子占位相同的条件下，早期历史权利、有效提案内容或来源权威的丢失，是否造成可重复的状态/行动错误；哪些记忆与协作策略能在**匹配信息与算力**下避免它？

### 1.4 三条赛道

| 赛道 | 子任务 | 测什么 | 关键设计 |
|---|---|---|---|
| **Track A（Solo）** | A1 Context | 长历史下的状态维护 | **反事实对**：两个世界后缀相同、终点占位相同，只有早期历史（易位权）不同；只看最近几步的 agent 必然在其中一个世界答错 |
| | A2 Event/version | 事件语义、版本、提案链 | PROPOSE/LINK/CANCEL/REBASE/ADOPT；取消、旧基版本、非法采纳要**原子拒绝** |
| | A3 Planning | 条件计划与执行 | 先承诺首着 + 对**所有合法防守**的应对，再实际执行一个分支；计划质量、执行、履约、修订分开评分 |
| **Track B（Multi-agent）** | B1 Orchestration | coordinator 路由、有据回答 | **分布式权威 + 互补档案**：事件分在两个档案，权威版本在两个登记处，另有一个过期档案作诱饵；单一来源不够 |
| | B2 Team | peer team 协作 | 两个 peer 各持一部分事件，必须交换才能答对；与等资源的 matched_solo / repeated_review 对照 |
| **Track C（Integration capstone）** | C1–C5 | 一道题里整合各能力 | 输出 C1 context / C2 event / C3 planning / C4 coordination / C5 final 的**检查点剖面**，用消融归因；**不进主排行榜、不报单一总分** |

Arena（自对弈/交叉对弈）和非棋迁移是备选，不在主线。`tool-allowed`（允许代码/引擎）只作诊断对照，不进主分。

### 1.5 最重要的方法学原则

1. **分块测量 + 整合题补充**：A/B 分块保证可归因；C 只补充“整合时会不会出新错”。
2. **等资源对照**：多 agent 必须和等信息/等 token 的单 agent 比，否则“协作增益”可能只是多花了算力。
3. **上下界基线**：`oracle`/`scripted_memory` 是上界，`no_memory`/`recent_only` 是下界和捷径检测。它们**不是参评模型**。
4. **来源独立性**：同一模板换参数不算独立来源；统计按来源家族聚类。当前每个能力只有 1 个来源家族（方案 §0.2 的“能力全铺开、来源先各做一个”）。
5. **不夸大**：不写“首个/首次/已证明”；没有实证前不写“有区分度”。

---

## 2. 现在做到哪（详见 `03_status.md`）

- **离线部分**：6 个 domain（A1/A2/A3/B1/B2/C3 组合）都能生成 → 审计 → 渲染公开包并做泄漏审计 → 用确定性基线跑 → 评分。裸模型 harness 已完成（用假模型测试）。82 个单元测试全绿。Phase 0 已完成。
- **没有任何真实模型结果。** 具体模型暂不指定，开跑前由 owner 给出。实验分两段：先裸模型（本地开源权重），再通过 harness 接 agent（每个 agent 单独写接口）。见方案 §0.4。
- **难度/区分度/归因都未实证**：所有案例 `difficulty_status: structural_unvalidated`。现有的“scripted 满分、no_memory 0 分”是构造决定的上下界，不是模型难度。
- **下一步**：N1、N2 已完成 → N3 裸模型实验（Phase 0.5 → 1 → 2）→ N3.5 reference agent + 市面 agent → N4 共享长 episode → N5 eval agent。详见 `03_status.md` §5 与方案 §0.4。

---

## 3. 第一次运行

```sh
cd BlindChess2
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt     # 只有 python-chess>=1.11,<2
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/audit_pilot.py
.venv/bin/python scripts/run_offline_pilot.py
```

期望：

- `Ran 82 tests ... OK`。
- audit：`"passed": true`；A1 4 对、A2 1、A3 4、B1 1、B2 4、C3 2；`public_packets.packets = 119` 全部通过；`pending_capabilities` 只剩“共享长 episode”。
- offline pilot：上界满分、下界 0 分；这只是管线 sanity check。

所有命令都不调用模型。

---

## 4. 文件地图

| 文件 | 作用 |
|---|---|
| `blindchess2/events.py` | `State`（多盘棋裁判状态）、事件转移、`answer()` 查询、`RULES` 规则文本、`format_state`、`public_initial` |
| `blindchess2/cases.py` | A1/A2/A3 生成器；B1/B2/C3 的 wrapper；**单一入口 `make_all_pilot_cases()`**；`PILOT_DOMAINS` |
| `blindchess2/metrics.py` | `compare`（逐字段精确比较）、`state_breakdown`（占据/空格/权利/行棋方）、`paired_discrimination`、`first_error`、`summarize` |
| `blindchess2/agents.py` | 确定性基线；`ScriptedPlannerAgent`（A3 失败模式）；`ModelAgent` 占位 |
| `blindchess2/planning.py` | mate-in-N 穷举（`winning_moves`、`responses`、`plan_for`）、`grade_plan`、`execute_choice` |
| `blindchess2/runner.py` | `run_a1` / `run_a2` / `run_a1_pair` / `run_a3` 及条件常量 |
| `blindchess2/cooperation.py` | B1 案例、`resolve`（按权威取证据）、`run_b1`、`audit_b1` |
| `blindchess2/team.py` | B2 案例、`run_b2`、`audit_b2` |
| `blindchess2/capstone.py` | Track C 组合 pilot：`make_capstone_case(s)`、`run_capstone`、`audit_capstone` |
| `blindchess2/audit.py` | `audit_a1_pair`/`audit_a1`/`audit_a2`/`audit_a3`、汇总 `audit_cases`、`witness_bytes` |
| `blindchess2/public.py` | **公开包**：`render_public_packet`（参评者能看到的信息集）、`audit_leakage`、`packet_matrix`、`audit_public_packets` |
| `blindchess2/harness.py` | **裸模型 harness**：`prepare`（渲染 + 泄漏审计 + grade key）、`Session`、`run_model_a1/a2/a3/b1/b2`、`paired_result`、`save_run` |
| `scripts/audit_pilot.py` | 离线审计入口（用 `make_all_pilot_cases(a1_pairs=4, capstone=2)`；含公开包泄漏审计） |
| `scripts/run_offline_pilot.py` | 离线基线入口（各能力各条件一行结果） |
| `tests/` | 82 个单元测试：events 4、cases 7、metrics 3、runner 8、planning 4、cooperation 5、team 5、capstone 5、public 18、harness 23 |
| `guides/00_project_plan.md` | 完整方案（冻结决策、赛道、指标、基线、Phase −1…6、论文） |
| `guides/01_open_problems.md` | 风险、已决/未决问题、Go/No-Go |
| `guides/03_status.md` | 当前进度与下一步（**先看这个**） |
| `EXPERIMENT_LOG.md` | 追加式总日志 |

---

## 5. 实施细节

### 5.1 事件代数（`events.py`）

所有 Track A/B/C 题都建立在同一套事件上。每个事件是 dict：`{"id": "E0001", "game": "A", "kind": ..., ...}`。

| kind | 字段 | 效果 | 返回状态 |
|---|---|---|---|
| `COMMIT` | `moves` | 整条 UCI 线一次应用，该局版本 +1；非法则抛 `EventError` | `applied` |
| `ANALYSIS` | `moves` | 不改状态 | `ignored` |
| `PROPOSE` | `proposal, base, moves` | 存一个不可变提案（不落子）；名字不可复用 | `stored` |
| `LINK` | `proposal, source` | 复制已有提案为新提案（含 base） | `stored` |
| `REBASE` | `proposal, source, base` | 复制提案走法，换新 base | `stored` |
| `CANCEL` | `proposal` | 只取消该提案，不影响已创建的副本 | `cancelled` |
| `ADOPT` | `proposal` | 必须存在、未取消、`base == 当前版本`、整条合法；否则**原子拒绝**，状态不变 | `applied` / `rejected` |

`State.answer(query)`：`query = {"A": ["e1","h1"]}`，返回每局的指定格内容（空格为 `"."`）、`castling`（如 `"KQkq"`/`"-"`）、`castle_legal`、`turn`、`version`。

坑：`castle_legal` 只对**当前行棋方**可能为 true，非行棋方恒为 false；保留的权利看 `castling` 字符串。

### 5.2 A1 Context（`cases.make_a1_case(index, world)`）

- 初始局面 `rn2k2r/pppppppp/8/8/8/8/PPPPPPPP/RN2K2R w KQkq`（composed，非标准开局可达），2 局（A、B）。
- **关键历史**（`critical_line(bits)`）：bit0 让白车 h1→g1→h1（失去白短易位权），bit1 让黑车 h8→g8→h8；否则马出去再回来（保留权利）。两种走法**终点占位完全相同**。
- world 0/1 只在一个 `paired_game` 上翻转一个 bit，所以两世界后缀、终点占位相同，只有易位权不同。
- 之后是交错的中性马步（2 轮）和兵步尾巴（2 对），共 26 个事件。每步后探针问**另一局**的格子（强制同时维护多局）。
- 关键事件的探针固定为 `e1,h1,e8,h8`，保证两世界探针相同；非关键事件探针 = 事件涉及格 + 易位格。
- `memory_cut = 2`：`summary` 条件在这里让 agent 写 note、reset、再从 note 恢复。
- 成对判别：两世界都精确答对**且**答案确实不同才算 1。

### 5.3 A2 Event/version（`cases.make_a2_case()`）

单局标准开局，12 个事件：P1 提案 → LINK 成 Q1 → CANCEL P1 → ADOPT P1（rejected）→ ADOPT Q1（applied，副本不受取消影响）→ P2 → LINK Q2 → REBASE R1（base 1）→ ADOPT Q2（applied）→ ADOPT R1（rejected，base 已过期）→ ANALYSIS（ignored）→ ADOPT P1（rejected）。每步要求 agent 同时报 `event_status` 和状态。冻结的期望状态在 `event_statuses`。只看最后一个事件猜状态必错。

### 5.4 A3 Planning（`planning.py`、`cases.make_a3_case`、`runner.run_a3`）

- 4 个种子（`A3_SEEDS`）：给初始 FEN + 对手一步更新，得到 `target_fen`；`plan_for` 穷举出 mate-in-2 计划。各案例的合法防守数分别为 1、1、3、2。
- 计划格式：`{"move": 首着, "replies": [{"defense": d, "response": r}, ...]}`，必须覆盖所有合法防守。
- 条件：`full`（自己计划 + 执行）、`plan_only`、`given_plan`/`execute_only`（给定计划只执行）、`revision`（允许偏离承诺，判 honored/beneficial/harmful）。
- 评分分开：`plan_quality_passed`、`execution_success`、`commitment_honored`、`revision_quality`、`cost`（调用数、防守数）。
- 已知限制：执行时只走第一个防守分支；plan 评分覆盖全部分支。

### 5.5 B1 Orchestration（`cooperation.py`）

- 8 个事件（一局西班牙开局），分成两半：`archive-1/registry-1` 管 E1–E4，`archive-2/registry-2` 管 E5–E8；`archive-stale` 持 E1–E4 的错误副本（revision 2，非权威）。
- `resolve`：只采用 revision 与登记处一致的记录；缺任一必需事件就弃答。
- 条件：`autonomous`、`fixed_necessary`（直接给必需角色）、`centralized_raw_equal_info`（一次性给全部视图）、`no_communication`（应弃答）、`partial_route`（只联系一半，应弃答）。
- 指标：事实正确、证据 precision/recall、是否覆盖最小见证集、`grounded_passed`（四者全对）、弃答校准、通信字节。
- 审计保证：没有单个档案覆盖全部证据、登记处并集覆盖全部、存在过期记录。
- **现在是脚本 coordinator**，不是模型；`autonomous` 和 `fixed_necessary` 的路由是同一份写死列表。

### 5.6 B2 Team（`team.py`）

- 同样 8 个事件，按 `SPLITS = [4,3,5,2]` 切给 agent-a / agent-b，4 个案例问不同格子。
- 条件：`peer_team`（交换后各自求解、检查共识）、`matched_solo`、`repeated_review`、`partitioned_no_comm`（只看自己那份）、`dropout`（一方掉线）。
- 指标：`team_pass`、`consensus`、`per_agent_correct`、`error_propagation`、通信字节、交换次数。
- **现在是脚本 peer**。

### 5.7 Track C 组合 pilot（`capstone.py`）

- 每个案例把 A1（C1）、A2（C2）、A3（C3）、B1（C4）各取一题；C5 = 最终状态（目前复用 C1 的终答）。
- 7 个条件及预期剖面：`integration_full`/`planning_given`/`gold_checkpoints`/`matched_solo` → 全 True；`history_removed`/`note_removed` → C1、C2、C5 False；`communication_removed` → 只有 C4 False。
- `passed` = 实际剖面与预期剖面一致，用来验证“消融只打到对应检查点”的管线。
- **这是组合，不是共享长 episode**：C1–C5 来自独立 block，测不到能力之间的交互。

### 5.8 基线（`agents.py`）

| 基线 | 行为 | 角色 |
|---|---|---|
| `ScriptedMemoryAgent` | 记住所有事件并重放；note = 可重放事件日志 | 上界（管线验证） |
| `OracleAgent` | 同上，用于 `gold_state` | 上界 |
| `NoMemoryAgent` | 只看当前事件 | 下界 |
| `RecentOnlyAgent(k=4)` | 只看最近 k 个事件 | 捷径检测 |
| `ScriptedPlannerAgent(mode)` | A3：oracle / no_plan / missing_one_defense / empty_replies / illegal_response / beneficial_revision | 验证 A3 每类错误能被单独识别 |
| `ModelAgent` | 占位；`answer` 抛 `NotImplementedError` | 已被 `harness.py` 取代：真实模型走 harness（注入 `generate` 回调，模型只看公开包），不走 `ModelAgent`；保留它只为接口兼容 |

### 5.9 案例 dict 的公共字段

`id`、`domain`、`pair_id`、`world`、`source_family`、`split`（目前全是 `development`）、`difficulty_status`（全是 `structural_unvalidated`）、`budgets`、`private`、`provenance`（含 seed）。**整个 dict 是裁判材料，含答案**，绝不能直接给参评者。

### 5.10 公开包（`public.py`）

参评者只能收到 `render_public_packet(case, condition, role)` 的输出，并且必须先通过 `audit_leakage(packet, case)`。

| domain | 包里有什么 | 包里没有什么 |
|---|---|---|
| A1/A2 | 规则、文字初始状态（`format_state`，不是 FEN）、事件、探针、终问；`summary` 另给 `memory_cut` | 终局状态、`event_statuses`、`private` |
| A3 | 文字初始状态、对手更新、`mate_in`、任务说明；仅 `given_plan`/`execute_only` 给 `provided_plan` | `target_fen`（任何形式）、`plan`、`winning_first_moves`、`defenses` |
| B1 | coordinator：目录 + 终问（`centralized_raw_equal_info` 改为全部视图；`no_communication` 两者都无）；worker：只有自己的视图 | `expected`、`canonical`、`required_*`、`minimal_witness_sets`；worker 没有终问 |
| B2 | peer：自己的视图 + 问题；solo 对照：全部视图 | 另一个 peer 的视图、`expected` |
| C3 | C1–C4 子包（按 `run_capstone` 的条件映射） | 同上 |

审计方法：顶层键白名单 + 任意深度禁用键 + 秘密值字符串扫描（原始/终局 FEN、A3 目标局面、裁判终答、`expected`、其他角色视图）。限制：它是键/字符串级检查，抓不到“换写法”的泄漏；新增字段时必须同步白名单和测试。`gold_state`/`gold_memory` 这类注入真值的条件还没有公开包（渲染时抛 `ValueError`）。包只描述信息集，怎么逐事件发送由 harness 负责（N2）。

---

### 5.11 裸模型 harness（`harness.py`）

接真实模型时只需要写一个 `generate(messages) -> {"text": str, "usage": {"input_tokens", "output_tokens"}}`，其余不动：

```python
packet, key = prepare(case, "stream")          # 渲染 + 泄漏审计 + 评分键
record = run_model_a1(packet, key, generate, "stream")
save_run("2027-01-01_modelX_pilot", case["id"] + "_stream", record)
```

- 模型看到的 `messages` 只由公开包拼出；`key`（含答案）只用于评分。
- `no_memory`/`recent_only` 每轮重建上下文，信息集与确定性基线相同（`WINDOW_K = 4`，必须与 `RecentOnlyAgent` 的 k 一致）。
- 失败状态：`format`（非 JSON）、`transport`（后端异常）、`budget`（超 `max_calls`）、`note_budget`；都不重试，和答错分开报告。
- 支持的条件与限制见 `03_status.md` N2。

## 6. 关键语义与易错点

- note/summary：`ScriptedMemoryAgent.note` 是可重放事件日志，不是压缩策略；2048 字节通过只因 A1 事件约 1577 字节。预算扫描是 Phase 2 的事。
- 不要用“最后一个事件”推 A2 状态；A2 就是测这个。
- 不要把上界/下界基线的分数写成模型能力。
- 不要把 Track A/B 合并成总分；不要给 Track C 报单一总分。

---

## 7. 已知问题/限制

- 泄漏审计是键/字符串级；gold 条件没有公开包。
- 没有模型适配器；`ModelAgent.answer` 抛 `NotImplementedError`（有意）。
- **Reference agent 和 eval agent 都还没做**。reference 是固定四阶段的 LLM 参评流程（N3.5）；eval agent 是跑完后的 LLM 辅助诊断，不参与评分（N5）。旧 BlindChess 里两者都有实现，可参考但不直接搬。
- A2、B1 各只有 1 个案例，少于方案要求的 4–10。
- A3 只执行一个防守分支；mate-in-2 可能偏易。
- B1/B2 是脚本模拟；B1 的 `autonomous` 与 `fixed_necessary` 目前路由相同。
- Capstone 组合 pilot 不是共享长 episode；C5 复用 C1。
- A1 初始局面是 composed，`standard_start_reachability` 未建立；报告时要标注。
- note 预算未校准。
- 没有统计脚本、held-out test、服务端评分、人工审计、许可、OS 级隔离。

---

## 8. 绝对不要做

- 不要调用真实模型、下载大权重、跑大矩阵。
- 不要修改已冻结的 `runs/`、`data/` 或历史结果；新实验用新目录/新版本。
- 不要在 Phase 0.5 Go 前扩来源家族或铺 100–200 题。
- 不要改变研究定位、主指标、来源独立性规则或 Track A/B/C 边界；有冲突先在日志记录、改方案，再改代码。
- 不要用“首个/首次/已证明/有区分度”这类词。

---

## 9. 如何维护这个仓库

每次实质变更：

1. 改代码，跑相关测试（全量测试 + `audit_pilot.py`）。
2. 在 `EXPERIMENT_LOG.md` 追加 Entry（标记行之上）：改了什么、为什么、测试命令/结果、方案是否变更、下一步。
3. 更新 `guides/03_status.md` 的完成表/下一步。
4. 如果改了实验设计/条件/指标/来源，同步 `guides/00_project_plan.md`，并在日志标“方案变更”。
5. 新增文件登记到本文件第 4 节；新增命令写进 README/AGENTS。

不确定下一步时：先读 `guides/03_status.md` §5，再读方案 §9。
