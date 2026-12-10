# BlindChess2 当前状态

本页是接手者的“现在在哪里、下一步做什么”。**每次阶段/完成项/阻塞变化都要更新本页**，并在 `EXPERIMENT_LOG.md` 追加记录。

最后更新：Entry 0015（2026-12-10）。

## 0. 三十秒读懂

- **项目想法**：没有棋盘，只给文字事件流（走子、提案、取消、采纳……），让 agent 自己在脑中维护多盘棋的状态，再回答状态/计划/协作问题。裁判用 `python-chess` 确定性判分。测的是 context 维护、多轮推理、条件计划、orchestration、多 agent 协作，**不是棋力**。
- **结构**：Track A（单 agent：A1 context、A2 事件/版本、A3 planning）+ Track B（多 agent：B1 orchestration、B2 team）+ Track C（整合 capstone，只出 C1–C5 剖面，不进主榜）。
- **做到哪**：所有能力的**离线代码路径**都通了（生成 → 审计 → 公开包渲染 + 泄漏审计 → 确定性基线 → 评分）；Phase 0 离线核心已完成；**没有任何真实模型结果**。
- **能说什么**：裁判、评分、条件、消融管线可用。
- **不能说什么**：题目有难度区分度、能区分不同能力、失败能归因到具体能力——这些都还**没有实证**（所有案例 `difficulty_status: structural_unvalidated`）。
- **模型**：具体模型**暂不指定**，开跑前由 owner 给出。实验分两段：先裸模型（本地开源权重，需含至少一个强模型），再通过 harness 接 agent。agent 要和裸模型归因，必须能用同一底座（方案 §0.4）。
- **卡在哪**：Phase 0.5 的 Go 需要至少 2 个裸模型的真实运行；模型列表还没给出。裸模型 harness（N2）已完成并用假模型测过，模型一给出就可以接。

## 1. 当前阶段

**Phase 0（离线核心）完成（Entry 0012 补齐公开包 + 泄漏审计） → Phase 0.5（横向薄切片）离线部分完成，真实模型 pilot 等 owner 给出模型 → Track C 组合 pilot 已提前做完（离线）；共享长 episode 未做。**

- 只做离线裁判、数据生成、评分、审计和确定性基线。
- **不调用真实模型**；`ModelAgent` 是占位。真实实验需 owner 给出模型列表并在日志记“模型冻结”后才开始。

## 2. 完成状态

| 项 | 状态 | 证据 |
|---|---|---|
| 方案/风险/日志/接手文档 | 完成 | `guides/00_project_plan.md`、`01_open_problems.md`、`EXPERIMENT_LOG.md`、本页 |
| 事件代数（COMMIT/ANALYSIS/PROPOSE/LINK/CANCEL/REBASE/ADOPT） | 完成 | `blindchess2/events.py`；`tests/test_events.py` |
| A1 反事实案例（车往返/易位权，2 局，26 事件，4 对） | 完成（离线） | `blindchess2/cases.py`；4 对审计通过 |
| A2 事件/版本案例（提案链、取消、旧基版本、非法采纳） | 完成（离线） | `blindchess2/cases.py`；12 个事件状态通过；**只有 1 个案例** |
| A3 planning（4 个 mate-in-2） | 完成（离线） | `blindchess2/planning.py`；审计通过；执行只走 1 个防守分支 |
| B1 orchestration（分布式权威 + 互补档案） | 完成（离线，脚本模拟） | `blindchess2/cooperation.py`；**只有 1 个案例** |
| B2 team（4 个 peer team 案例） | 完成（离线，脚本模拟） | `blindchess2/team.py` |
| Track C 组合 pilot（C1–C5，2 案例，7 条件） | 完成（离线） | `blindchess2/capstone.py`；**不是共享长 episode** |
| 评分/字段分解/成对判别 | 完成 | `blindchess2/metrics.py` |
| 确定性基线（scripted/no-memory/recent-only/oracle/scripted_planner） | 完成 | `blindchess2/agents.py` |
| 单一案例入口 `make_all_pilot_cases()` | 完成 | `blindchess2/cases.py`；返回 6 个 domain |
| 离线审计 / 离线 pilot 脚本 | 完成 | `scripts/audit_pilot.py`、`scripts/run_offline_pilot.py` |
| 单元测试 | 82/82 通过 | `.venv/bin/python -m unittest discover -s tests -v` |
| 公开包渲染 + 泄漏审计 | **完成**（Entry 0012） | `blindchess2/public.py`；`tests/test_public.py`；pilot 矩阵 119 个包全部通过 |
| 参评模型列表 | **暂不指定** | 开跑前由 owner 给出（方案 §0.4） |
| 裸模型 harness（公开包 → generate → 解析 → 评分 → 账本） | **完成**（Entry 0015，假模型测试） | `blindchess2/harness.py`；`tests/test_harness.py` 23 个测试 |
| 本地推理接入（开源权重） | 未做 | 等模型列表 |
| Phase 0.5 真实模型 pilot（2 裸模型 × 1–2 次） | **等模型** | 依赖 owner 给出模型 |
| Agent 适配器（阶段二） | 未做 | 按 owner 给出的 agent 逐个写；需验证能否同底座 |
| Reference agent（固定四阶段 LLM 流程） | **未做** | N3.5；旧仓库有实现，不直接搬 |
| Eval agent（LLM 辅助诊断，不参与评分） | **未做** | Phase 2 有真实轨迹后再做 |
| 难度/区分度/归因的实证 | **未做** | 需 Phase 0.5 真实 pilot + Phase 2 校准 |
| Phase 2 校准（3 个裸模型 × 20–30 题/能力 × 2 次） | 未开始 | 先扩到每能力 20–30 题 |
| 统计脚本（cluster bootstrap、pass^k、item-total） | 未做 | Phase 2 前 |
| Track C 共享长 episode | 未做 | Phase 3.5；前提是 A1/A2/A3/B1 已校准 |
| held-out test / 服务端评分 / canary / 人工审计 / 许可 / 隔离 | 未做 | Phase 2–6 |
| Arena、非棋迁移 | 备选，不做 | 仅在 Track A/B 有区分度后 |

## 3. 难度、能力区分、归因：现在能说到哪一步

| 问题 | 设计层面 | 实证层面 | 现在的证据 |
|---|---|---|---|
| 有难度区分吗？ | 有旋钮（局数、事件数、提案链长度、mate 步数、证据切分） | **没有** | 只有构造的上下界：scripted/oracle 满分，no_memory/recent_only 0 分。这是构造决定的，不是模型难度 |
| 能测不同能力吗？ | 能：6 个 domain 各有独立入口、条件和指标 | **没有** | 尚无 A1/A2 相关性、A3 是否独立于棋力等数据；B1/B2 是脚本 |
| 能归因吗？ | 能：字段分解、首错、plan/execution 分离、证据 P/R、C1–C5 剖面 + 消融 | **没有** | C3 消融只改变对应检查点（离线，脚本 agent）；真实模型的错误类型分布未知 |

已知可能的问题（需要校准验证）：A1/A2 可能对强模型饱和；A3 的 4 个 mate-in-2 偏易；A2/B1 各只有 1 个案例。

## 4. 最近的离线结果

命令：`.venv/bin/python scripts/run_offline_pilot.py`（只跑确定性基线）

| 能力 | 结果 |
|---|---|
| A1（2 对 4 世界） | stream/summary/gold_state 4/4、成对判别 2/2；no_memory/recent_only 0/4、0/2 |
| A2（12 事件） | scripted_memory 12/12；no_memory/recent_only 0/12 |
| A3（4 案例） | oracle full/plan_only/given_plan 4/4；empty_replies plan 0/4；illegal_response plan 4/4、exec 0/4 |
| B1（1 案例） | autonomous/fixed_necessary/centralized_raw_equal_info grounded 1/1；no_communication、partial_route 正确弃答 |
| B2（4 案例） | peer_team/matched_solo/repeated_review 4/4；partitioned_no_comm/dropout 0/4 |
| C3 组合（2 案例） | 7 个条件全部符合预期剖面；如 history_removed → C1/C2/C5 失败、C3/C4 通过；communication_removed → 只有 C4 失败 |

审计（`scripts/audit_pilot.py`）：A1 4 对、A2 1、A3 4、B1 1、B2 4、C3 2 全部通过；公开包 119 个（所有能力 × 条件 × 角色）泄漏审计全部通过；note 预算 2048 字节，A1 事件日志约 1577 字节；`pending_capabilities` = 共享长 episode。

**这些结果只说明裁判/评分/管线可用，不说明真实模型能力，也不构成排名。**

## 5. 下一步（按顺序；以方案 §9 为准）

### N1. 公开包渲染 + 泄漏审计（已完成，Entry 0012）

`blindchess2/public.py`：

- `render_public_packet(case, condition, role=None)`：返回参评者在该条件下的信息集。A1/A2 给规则、文字初始状态、事件、探针、终问（`summary` 另给 `memory_cut`）；A3 给文字初始状态、对手更新、任务说明，只有 `given_plan`/`execute_only` 给计划；B1 默认是 coordinator（看目录不看视图；`centralized_raw_equal_info` 看全部视图；`no_communication` 两者都不看），worker 只看自己的视图且看不到终问；B2 peer 只看自己的视图，`matched_solo`/`repeated_review` 看全部；C3 递归渲染 C1–C4。
- `audit_leakage(packet, case)`：顶层键白名单；任意深度禁用键（expected/private/plan/defenses/seed/provenance/initial_fen(s)/target_fen 等）；禁止出现原始初始 FEN、终局 FEN、A3 目标局面、裁判终答、`expected`；禁止跨角色视图；worker 不得拿到终问。
- `audit_public_packets(cases)`：对 pilot 矩阵（能力 × 条件 × 角色）全部渲染并审计；`scripts/audit_pilot.py` 已接入。

已知限制：`gold_state`/`gold_memory` 这类注入裁判状态的上界条件还没有公开包（按设计它们会给真值，需要单独标注的渲染器）；包只描述信息集，逐事件发送/重置由 harness 负责（N2 已实现）。

### N2. 裸模型 harness（已完成，Entry 0015）

`blindchess2/harness.py` 把公开包变成多轮对话，调用注入的 `generate(messages) -> {"text", "usage"}`，解析 JSON，评分，记账。代码不绑定任何模型。

- **隔离**：`prepare(case, condition, role)` 先渲染公开包并强制过 `audit_leakage`（不过就抛错），同时用 `grade_key_for(case)` 抽出评分所需的最少字段。对话只由公开包拼出；grade key 只在评分时使用，从不进入 `messages`。harness 模块本身会导入裁判代码来评分，这是允许的；不允许的是让模型看到裁判数据。
- **投递方式**：`stream` 逐事件发并逐个回答探针；`packed` 一次给全；`summary` 在 `memory_cut` 让模型写笔记（超出 `note_bytes` 记 `note_budget`），然后开新会话只给笔记；`no_memory`/`recent_only` 每轮重建上下文，只给初始状态 + 当前事件 / 最近 4 个事件（与确定性基线的信息集相同，有测试保证）。A3 两步：先交计划，再收到防守后回应。B1 模型当 coordinator，脚本 worker 按 grade key 里的视图回复。B2 两个独立会话交换一轮消息。
- **失败分类**：非 JSON 记 `format`；后端抛异常或返回格式不对记 `transport`；超过 `max_calls` 记 `budget`。都不自动重试，都和“答错”分开。
- **账本**：每个会话记调用数、输入/输出 token、输出字节、耗时；失败调用单列在 `calls_detail`。
- **运行记录**：`save_run(dir, name, record)` 写到 `runs/<dir>/<name>.json`，文件已存在就拒绝写。
- **验收**：用“按所见事件回放裁判”的假模型跑 A1/A2/A3/B1/B2 都通过；同一假模型在 `no_memory`/`recent_only`/`stream` 下与对应确定性基线逐探针一致；格式错、超预算、后端异常、泄漏包被拒、不覆盖旧结果都有测试。

已知限制（N3 前或 N3 中再补）：

- 还没有真实后端，也没有批量运行脚本；N3 时写一个本地推理的 `generate` 实现和一个按矩阵批量调用、写 `runs/` 的脚本。
- 运行记录目前只有 harness 自己的字段；方案 §14.2 里的 `model`、`budget` 等字段要在 N3 的批量脚本里补上。
- 支持的条件：A1 `stream/packed/summary/no_memory/recent_only`；A2 `stream/summary/no_memory/recent_only`；A3 全部五个；B1 `autonomous/fixed_necessary/centralized_raw_equal_info/no_communication`；B2 `peer_team/matched_solo/partitioned_no_comm`。还不支持：B1 `centralized_raw_equal_token`、B2 `repeated_review/dropout`、C3 capstone 的模型版、gold 条件。
- B2 peer 只交换一轮消息；A3 只执行第一个防守分支（与离线 runner 一致）。
- token 数取后端返回的 `usage`；后端不返回就记 0，开跑前必须确认本地推理会返回。

### N3. 模型冻结 → 阶段一：裸模型实验（需要 owner 给出模型）

1. owner 给出几个开源模型后，下载权重到本地，接本地推理（`generate` 的一个实现）。
2. 在 `EXPERIMENT_LOG.md` 记“模型冻结”：模型名、权重版本/哈希、量化、推理引擎及版本、tokenizer、上下文长度、解码参数、预算上限。
3. 冒烟：1 个 A1 pair × 1 个模型，只检查格式、预算和传输。
4. Phase 0.5 pilot：五个能力 × 2 个不同家族的裸模型 × 1–2 次；按方案 §0.2 判 Go/No-Go。
5. Phase 1 下界检查；Go 后每个能力扩到 20–30 题（A2、B1 先加变体），Phase 2 用 3 个不同强度的裸模型 × 2 次校准；补统计脚本（cluster bootstrap、pass^k、item-total）。
6. 根据校准结果决定：A1/A2 是否合并、A3 是否加 mate-in-3、B1/B2 是否换成模型 worker。

### N3.5 阶段二：reference agent + 市面 agent（裸模型阶段 Go 之后）

1. **Reference agent**：固定四阶段（维护状态笔记 → 候选 → 复核 → 提交），调用次数固定，完全公开可复现。旧 BlindChess 的 `ReferenceSession` 可作参考，但要按本仓库的公开包和事件代数重写，不直接搬代码。
2. owner 给出要测的市面 agent；每个写一个适配器，输入仍是同一批公开包。
3. 适配器必须关掉代码执行、文件、检索等工具（text-only 主赛道）；做不到的只能进 tool-allowed 诊断，不进主分。
4. **同底座验证**：每个 agent 要么能配置成使用与裸模型相同的底座（接入时实测，不凭文档假设），要么补跑该 agent 底层模型的裸模型条件。两者都不满足的，结果只作系统级描述，不参与归因。
5. 预算与裸模型阶段用同一账本；多 agent 系统必须有等信息/等 token 的单 agent 对照。
6. 对应 Phase 3 主比较、Phase 4 消融。四层测试矩阵见方案 §0.4。

### N5. Eval agent（Phase 2 有真实轨迹之后）

读轨迹，给错误打辅助标签、写案例摘要。它**不参与精确评分**（精确分由裁判程序算），标签必须和人工标签对齐后才能引用。

### N4. Track C 共享长 episode（Phase 3.5）

把 C1–C5 放进同一条事件主干（同一局面、真正交错），并保持同预算消融。**前提：A1/A2/A3/B1 已校准（方案 §9 Phase 3.5）。** 可以在等待模型期间先写离线生成器原型，但不要把它当作当前主线，也不要因此扩来源家族。

## 6. 当前阻塞/风险

1. **模型未给出**：具体模型由 owner 开跑前给出；在此之前不要下载权重或调用任何模型。这是 Phase 0.5 Go 的唯一硬阻塞。
2. **只能把公开包交给模型**：case dict 本身含答案；模型只能收到 `render_public_packet()` 的输出，且必须先过 `audit_leakage()`。
3. **A3 分支成本**：mate-in-2 小，但所有合法防守会 fork；先限制案例规模，记录调用界。
4. **A3 只执行一个防守分支**：plan 评分覆盖全部防守；实际执行只走第一个防守。不能写成“全分支执行”。
5. **B1 任务退化**：必须用分布式权威 + 互补信息，不能退回“两跳查表”。
6. **B1/B2 仍是脚本模拟**：只验证管线，不代表真实模型团队能力。
7. **A2/B1 各只有 1 个案例**：Phase 0.5 方案要求 4–10 题；扩展前要加变体。
8. **note 预算**：当前 2048 字节；A1 事件日志 1577 字节可过，但 note 是“可重放事件日志”，不代表压缩能力；Phase 2 再做预算扫描。
9. **`castle_legal` 语义**：只对“当前行棋方”可能为 true；非行棋方为 false。
10. **Capstone 归因**：必须用 C1–C5 检查点、消融和等资源对照；只能报最终分时降为案例研究。
11. **Capstone 组合 pilot 不是共享长 episode**：C1–C5 来自独立 block；不能写成“共享 episode 已实现”。

## 7. 不要做的事

- 不要调用真实模型、下载大权重或跑大矩阵。
- 不要修改已冻结的 `runs/`、`data/` 或历史结果。
- 不要把 `scripted_memory`/`oracle` 的分数当模型能力。
- 不要把 Track A/Track B 合并成一个总分；不要给 Track C 报单一总分。
- 不要在 Phase 0.5 Go 前扩来源家族或铺 100–200 题。
- 不要把组合 pilot 当最终 Track C 结果。
- 不要写“题目有区分度/已证明/首个/首次”。
