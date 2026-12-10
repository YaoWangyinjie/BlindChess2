# BlindChess2 实验总日志

本文件是**追加式**日志，记录代码、数据、方案和实验状态的每一次实质变更。不要删除旧记录；如果旧结论被推翻，追加新条目并说明。

## 记录格式

每条记录包含：

- **Entry**：递增编号（0001, 0002, ...），不复用。
- **Phase**：当前阶段（0 / 0.5 / 1 / 2 / 3 / 4 / 5 / 6）。
- **变更**：改了什么（代码/数据/方案/文档）。
- **为什么**：对应的假设、问题或决策。
- **测试**：跑了什么命令，结果如何；没有跑就写“未跑”并说明原因。
- **方案变更**：如果改了实验设计/条件/指标/来源，写清改了哪里；没有就写“无”。
- **下一步**：下一位接手者应该做什么。

---

## Entry 0001 — 项目骨架与接手文档

- **Phase**：0（离线核心）
- **变更**：
  - 创建 `README.md`、`AGENTS.md`、`EXPERIMENT_LOG.md`。
  - 创建 `guides/02_agent_handoff.md`、`guides/03_status.md`。
  - 明确接手顺序、不可违反的约定、日志/状态维护规则。
- **为什么**：让一个完全零基础的 agent 能读懂项目、知道当前阶段、知道下一步，不会把实验带偏。
- **测试**：未跑代码测试（本条目只涉及文档）。
- **方案变更**：无。方案仍是 `guides/00_project_plan.md` 的 v2.0 草案；Phase 0.5 是“能力全铺开、每个能力 1 个来源、4–10 题”。
- **下一步**：实现 `blindchess2/events.py` 的事件代数与状态回放，然后写 `tests/test_events.py`。

---

## Entry 0002 — 核心事件代数

- **Phase**：0
- **变更**：实现 `blindchess2/events.py`：COMMIT/ANALYSIS/PROPOSE/LINK/CANCEL/REBASE/ADOPT 的状态转移、查询、公开状态渲染。
- **为什么**：它是 A1/A2/B1 的共同地基；没有确定性事件代数，后面的评分/审计都不可信。
- **测试**：见 `tests/test_events.py`；记录实际运行结果。
- **方案变更**：无。
- **下一步**：A1 案例生成与反事实审计。

---

## Entry 0003 — A1 pilot 案例与审计

- **Phase**：0.5
- **变更**：实现 `blindchess2/cases.py` 的 A1 单来源家族（车往返/易位权）生成；实现 `blindchess2/audit.py` 的反事实/预算检查。
- **为什么**：先验证“同后缀、同终点占位、不同历史权利”的案例确实可构造、可审计。
- **测试**：`scripts/audit_pilot.py`。
- **方案变更**：无。
- **下一步**：A1 离线 runner + 确定性基线。

---

## Entry 0004 — A1 离线 runner、基线、指标

- **Phase**：0.5
- **变更**：实现 `blindchess2/metrics.py`、`blindchess2/agents.py`、`blindchess2/runner.py`、`scripts/run_offline_pilot.py`。
- **为什么**：在调用真实模型前，先验证评分、条件、预算和下界/上界行为。
- **测试**：`python -m unittest discover -s tests -v`；`scripts/run_offline_pilot.py`。
- **方案变更**：无。
- **下一步**：A2 事件/版本案例；A3/B1/B2 最小路径。

---

## Entry 0005 — Phase 0 离线核心与 A1/A2 薄切片验证

- **Phase**：0 / 0.5
- **变更**：
  - 实现 `blindchess2/events.py`、`cases.py`、`metrics.py`、`agents.py`、`runner.py`、`audit.py`。
  - 新增 `scripts/audit_pilot.py`、`scripts/run_offline_pilot.py`。
  - 新增 `tests/test_events.py`、`test_cases.py`、`test_metrics.py`、`test_runner.py`。
  - 新增 `guides/02_agent_handoff.md`、`guides/03_status.md`。
- **为什么**：在调用真实模型前，先验证事件代数、反事实案例、评分、条件 runner、预算和确定性基线；这是 Phase 0.5 的第一条可执行路径。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **14 tests OK**。
  - `.venv/bin/python scripts/audit_pilot.py` → `"passed": true`；A1 4 对通过；A2 12 个事件状态通过；`pending_capabilities` 为 A3/B1/B2。
  - `.venv/bin/python scripts/run_offline_pilot.py` → A1：scripted 4/4、summary 4/4、no_memory 0/4、recent_only 0/4、gold 4/4；成对判别 scripted/gold 2/2，下界 0/2。A2：scripted 12/12，no_memory/recent_only 0/12。
  - witness：A1 事件日志约 1577 字节，note budget 2048；A2 事件日志约 796 字节，diagnostic 约 687 字节。
- **方案变更**：无。记录两个实现语义：
  - `castle_legal` 只对当前行棋方可能为 true；非行棋方 false。
  - A1 关键事件的探针固定为 `e1,h1,e8,h8`，保证 pair 探针一致；非关键事件用事件涉及格。
  - 当前 `summary` 的 note 是“可重放事件日志”，不是压缩策略；2048 字节通过不等于是压缩能力证据。
- **下一步**：实现 A3 planning（mate-in-2，一个来源家族，4–6 案例，`full/plan_only/execute_only`，plan/execution/commitment/revision 分开评分）。

---

## Entry 0006 — 接手性文档与状态页

- **Phase**：0.5
- **变更**：
  - 新增 `guides/02_agent_handoff.md`：零基础接手的文件地图、语义、下一步、禁止事项。
  - 新增 `guides/03_status.md`：当前阶段、完成表、最近结果、下一步、阻塞。
  - `README.md`/`AGENTS.md` 已包含接手顺序与运行命令。
- **为什么**：确保把整个文件夹交给一个完全不了解项目的 agent 时，它能先读 `AGENTS.md` → 方案 → 状态 → 日志 → 交接，不会从错误的地方开始。
- **测试**：未跑代码测试（纯文档）；Entry 0005 的测试仍为当前基线。
- **方案变更**：无。
- **下一步**：A3 planning；之后 B1 orchestration、B2 team。

---

## Entry 0007 — 方案变更：加入 Track C Integration capstone

- **Phase**：3.5（计划）
- **变更**：
  - `guides/00_project_plan.md`：新增 Track C（Integration capstone）、C1–C5 检查点、条件、指标、基线、Phase 3.5、P2.5 和论文中的单独一节。
  - `guides/01_open_problems.md`：新增 §1.11 capstone 归因风险；冻结“Track C、checkpoint profile、Phase 3.5、不进主榜”；补充 Go/No-Go。
  - `guides/03_status.md`、`guides/02_agent_handoff.md`、`README.md`、`AGENTS.md`：同步 Track C 的定位、下一步和禁止事项。
- **为什么**：用户要求加入整合题；一道题覆盖所有能力可行，但必须用检查点、消融和等资源对照，否则无法归因。因此把它做成**独立 capstone**，不替代 A1/A2/A3/B1/B2 的分块测量，也不进主排行榜。
- **方案变更**：
  - 新增 Track C；C1 Context / C2 Event / C3 Planning / C4 Coordination / C5 Final。
  - 条件：`integration_full` / `history_removed` / `note_removed` / `communication_removed` / `planning_given` / `gold_checkpoints` / `matched_solo`。
  - 规模：Phase 3.5 先 1 个来源家族 × 4–6 案例；Go 后 10–20 案例、2–3 来源。
  - 论文：一篇，Track C 单独一节/图表；不合并总分。
- **测试**：本次只改文档，未改代码。Entry 0005 的 14/14 测试仍为当前代码基线；下一次跑测试时确认无回归。
- **下一步**：继续 A3 planning（Phase 0.5 当前任务），然后 B1、B2；全部稳定后做 Phase 3.5 capstone。

---

## Entry 0008 — A3 planning pilot

- **Phase**：0.5
- **变更**：
  - 新增 `blindchess2/planning.py`：mate-in-2 穷举搜索、计划评分、执行评分。
  - `cases.py` 新增 4 个 mate-in-2 案例与 `make_a3_cases()`。
  - `agents.py` 新增 `ScriptedPlannerAgent`（oracle/empty_replies/illegal_response 等模式）。
  - `runner.py` 新增 `run_a3()`：full / plan_only / given_plan / execute_only / revision。
  - `audit.py` 新增 `audit_a3()`；脚本与测试更新。
- **为什么**：把 planning 从“单步战术”拆成计划质量、覆盖、执行、履约、修订；先验证裁判与评分。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **23 tests OK**（A3 加入时）。
  - `scripts/audit_pilot.py` → A3 4 案例全部通过；`pending` 为 B1/B2。
  - `scripts/run_offline_pilot.py` → A3 oracle full/plan_only/given_plan 4/4；empty_replies plan 0/4；illegal_response exec 0/4。
- **方案变更**：无。A3 只执行一个防守分支；plan 评分覆盖全部防守；完整分支执行留到 Phase 2。
- **下一步**：B1 orchestration。

---

## Entry 0009 — B1 orchestration + B2 team pilots

- **Phase**：0.5
- **变更**：
  - 新增 `blindchess2/cooperation.py`：B1 分布式权威 + 互补档案；autonomous / fixed_necessary / centralized_raw_equal_info / no_communication / partial_route；证据 P/R/minimal。
  - 新增 `blindchess2/team.py`：B2 peer team；peer_team / matched_solo / repeated_review / partitioned_no_comm / dropout；团队级指标。
  - `audit.py`、`scripts/audit_pilot.py`、`scripts/run_offline_pilot.py` 接入 B1/B2。
  - 新增 `tests/test_cooperation.py`、`tests/test_team.py`。
- **为什么**：在模型接入前，验证路由/证据/弃答/团队合并/掉线等管线。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **33 tests OK**。
  - `scripts/audit_pilot.py` → A1 4 对、A2 1 例、A3 4 例、B1 1 例、B2 4 例全部通过；`pending_capabilities` 为 Track C capstone。
  - B1：autonomous/fixed_necessary/centralized_raw_equal_info fact+grounded；no_communication 正确弃答；partial_route 缺 E5–E8 正确弃答。
  - B2：peer_team 4/4；matched_solo/repeated_review 4/4；partitioned_no_comm/dropout 0/4。
- **方案变更**：无。B1/B2 目前是脚本模拟，不是真实模型团队；不能写成“多 agent 能力已验证”。
- **下一步**：Track C capstone（Phase 3.5）；先做组合评分路径，再做真正的共享长 episode。

---

## Entry 0010 — Track C capstone 组合 pilot

- **Phase**：3.5（组合 pilot；共享长 episode 未做）
- **变更**：
  - 新增 `blindchess2/capstone.py`：把 A1/A2/A3/B1 作为 C1–C5 检查点组合，输出 profile。
  - 条件：`integration_full` / `history_removed` / `note_removed` / `communication_removed` / `planning_given` / `gold_checkpoints` / `matched_solo`。
  - `audit.py`、`scripts/audit_pilot.py`、`scripts/run_offline_pilot.py` 接入 C3。
  - 新增 `tests/test_capstone.py`。
  - 方案 §5.5 增加实现顺序：先组合 pilot，再共享长 episode。
- **为什么**：先验证 C1–C5 profile、消融条件、成本统计和组合评分管线；避免直接做共享长 episode 时同时引入新生成器、角色和评分 bug。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **38 tests OK**。
  - `scripts/audit_pilot.py` → A1 4 对、A2 1、A3 4、B1 1、B2 4、C3 2 全部通过；pending 为 Shared-episode capstone generator。
  - `scripts/run_offline_pilot.py` → C3 七个条件均按预期 profile 通过；每个条件 2/2。
- **方案变更**：明确“组合 pilot ≠ 共享长 episode”。组合 pilot 不作为最终 Track C 结果；共享 episode 完成前不写“整合能力已验证”。
- **下一步**：实现共享长 episode（同一事件主干、C1–C5 真正交错、同预算消融）；然后才做 Phase 2 校准。

---

## Entry 0011 — 修复过期入口/存根，同步全部接手文档

- **Phase**：0 / 0.5
- **变更（代码）**：
  - `blindchess2/cases.py`：`make_b1_case`/`make_b2_case` 原为 `NotImplementedError` 旧存根，改为委托 `cooperation.py`/`team.py`；新增 `make_b2_cases`、`make_capstone_cases` wrapper、`PILOT_DOMAINS`；`make_all_pilot_cases(a1_pairs=4, capstone=2)` 现在返回全部 6 个 domain（原来只有 A1+A2）。
  - `scripts/audit_pilot.py`：改用单一入口；docstring 去掉过期的 “B2 pending”。
  - `blindchess2/audit.py`：docstring 不再声称已有泄漏审计；`pending_capabilities` 增加 “Public packet renderer + leakage audit (Phase 0 exit)”。
  - `tests/test_cases.py`：+3 回归测试（单入口覆盖 6 domain、wrapper 不是存根、`capstone=0` 时 5 块）。
- **变更（文档）**：
  - `guides/03_status.md` 重写：三十秒摘要、完成表（区分“离线完成/阻塞/未做”）、难度/区分/归因“设计 vs 实证”表、下一步 N1–N4。
  - `guides/02_agent_handoff.md` 重写：项目想法、各 domain 实施细节（事件代数、A1 反事实构造、A2 事件序列、A3 计划格式、B1 权威/档案、B2 切分、C 组合剖面、基线）、已知限制；清除过期的 “14 tests / A3/B1/B2 pending / make_* 抛 NotImplementedError”。
  - `guides/00_project_plan.md`：新增 §0.3 “方案与实现的对应”；更正文首“不含代码”的过期说法。
  - `README.md`、`AGENTS.md`：当前阶段、无真实模型结果、下一步顺序同步。
- **为什么**：旧存根与过期文档会让零基础接手者调用错入口、误以为已有泄漏审计、或误以为题目已有区分度。另外发现方案 §9 Phase 0 的泄漏检查从未实现，必须显式列为下一步。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **41 tests OK**。
  - `.venv/bin/python scripts/audit_pilot.py` → exit 0，`"passed": true`；A1 4 对、A2 1、A3 4、B1 1、B2 4、C3 2；pending = 公开包/泄漏审计、共享长 episode。
  - `.venv/bin/python scripts/run_offline_pilot.py` → exit 0，结果与 Entry 0010 相同。
- **方案变更**：无设计变更。两处澄清：
  1. Entry 0010 的“下一步：先共享长 episode，再 Phase 2 校准”与方案 §9 Phase 3.5 的前提（A1/A2/A3/B1 先校准）冲突；**以方案为准**：先 Phase 0.5 真实 pilot → Phase 2 校准 → 再共享长 episode。
  2. Phase 0 的泄漏检查未实现，记为 N1。
- **实证状态**：难度/区分度/归因均未实证；所有案例 `structural_unvalidated`。
- **下一步**：N1 公开包渲染 + 泄漏审计（离线）；N2 等 owner 冻结模型/预算后实现 `ModelAgent` 并跑 Phase 0.5 pilot；N3 Phase 2 校准；N4 共享长 episode。

---

## Entry 0012 — N1：公开包渲染 + 泄漏审计（补齐 Phase 0 退出条件）

- **Phase**：0
- **变更**：
  - 新增 `blindchess2/public.py`：
    - `render_public_packet(case, condition, role=None)`：返回参评者在该条件下的**信息集**。A1/A2：规则、文字初始状态、事件、探针、终问（`summary` 另给 `memory_cut`）。A3：文字初始状态（不给 FEN）、对手更新、任务说明；只有 `given_plan`/`execute_only` 给计划。B1：默认 coordinator，看目录不看视图；`centralized_raw_equal_info` 看全部视图；`no_communication` 两者都不看；worker 只看自己视图且看不到终问。B2：peer 只看自己视图；`matched_solo`/`repeated_review` 看全部。C3：按 `run_capstone` 的条件映射递归渲染 C1–C4。
    - `audit_leakage(packet, case)`：顶层键白名单；任意深度禁用键（expected、private、plan、defenses、event_statuses、canonical、provenance、seed、initial_fen(s)、target_fen、required_*、witness、world、pair_id 等）；禁止出现原始初始 FEN、终局 FEN、A3 目标局面（FEN、placement、文字形式）、裁判终答、`expected`；禁止跨角色视图；B1 worker 不得拿到终问；非 given-plan 条件不得带计划。
    - `packet_matrix(case)` + `audit_public_packets(cases)`：对 pilot 的全部（条件 × 角色）组合渲染并审计。
  - `scripts/audit_pilot.py`：接入公开包审计，结果写入 `public_packets`，并计入总 `passed`。
  - `blindchess2/audit.py`：`pending_capabilities` 去掉“公开包 + 泄漏审计”，只剩共享长 episode；docstring 同步。
  - 新增 `tests/test_public.py`（18 个测试）：各 domain 渲染规则 + 8 个“故意注入泄漏必须被抓到”的负例（答案、嵌套禁用键、原始 FEN、终局 FEN、A3 目标局面、full 条件带计划、跨角色视图、worker 带终问、capstone 子包）。
- **为什么**：方案 §5.4.1 与 §9 Phase 0 要求公开包经白名单、不含 FEN/答案/私有视图/种子。Entry 0011 发现这项从未实现；任何真实模型运行前必须先有它。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **59 tests OK**（41 + 18）。
  - `.venv/bin/python scripts/audit_pilot.py` → exit 0，`"passed": true`；case 审计同 Entry 0011；`public_packets.packets = 119`，全部通过；`pending_capabilities = ["Shared-episode capstone generator (Phase 3.5)"]`。
  - `.venv/bin/python scripts/run_offline_pilot.py` → exit 0，结果不变。
- **方案变更**：无。Phase 0 退出条件现已满足。
- **已知限制**：
  1. `gold_state`/`gold_memory` 等注入真值的上界条件没有公开包渲染（按设计会给真值，需另行标注）；`render_public_packet` 对它们抛 `ValueError`。
  2. 包只描述信息集；逐事件发送（stream）、一次给全（packed）、在 `memory_cut` 重置（summary）由 harness 负责，属于 N2。
  3. 泄漏审计是字符串/键级检查，不能发现“换一种写法”的泄漏（如把答案改写成自然语言）；新增渲染字段时必须同时更新白名单和测试。
- **下一步**：N2，需要 owner 冻结模型/后端/预算后实现 `ModelAgent` + harness，先冒烟再跑 Phase 0.5 pilot。

---

## Entry 0013 — 方案变更：参评模型暂不指定；实验分“裸模型 → agent”两段

- **Phase**：0.5（准备）
- **变更（仅文档）**：
  - `guides/00_project_plan.md`：§0.1 新增“参评模型与后端”冻结行；新增 §0.4（模型与后端表、模型冻结记录要求、两段式实验顺序）；Phase −1 不再冻结具体模型；Phase 0.5/Phase 2 写明“裸模型、由 owner 给出”；§0.3 增加裸模型 harness、agent 适配器两行。
  - `guides/01_open_problems.md`：“模型家族/后端”从未决改为已决。
  - `guides/03_status.md`：三十秒摘要加模型说明；完成表加模型列表/harness/本地推理/agent 适配器；下一步改为 N2 裸模型 harness → N3 模型冻结 + 裸模型实验 → N3.5 agent 实验 → N4 共享长 episode。
  - `guides/02_agent_handoff.md`、`AGENTS.md`、`README.md`：同步。
- **为什么**：owner 决定：具体模型先不设定，跑实验时再给出几个模型；先做裸模型实验（直接下载开源权重到本地调用），再用本仓库 harness 接入 agent（针对具体 agent 写接口，类似旧 BlindChess 给 Codex 写的接口）。
- **测试**：未改代码；Entry 0012 的结果仍为当前基线（59 tests OK；审计通过，119 个公开包）。
- **方案变更**：
  1. 不再预设模型家族；原“两个非 Qwen 家族”的建议撤下，改为开跑前由 owner 给出。数量要求保留：Phase 0.5 至少 2 个不同家族，Phase 2 至少 3 个不同强度。
  2. 后端：裸模型 = 本地开源权重直接推理；agent = 每个 agent 单独适配器。原先“HTTP API + 注入回调”的默认去掉；harness 仍只通过注入的 `generate` 接口调用，不绑定后端。
  3. 实验顺序：裸模型（Phase 0.5 → 1 → 2）Go 之后才做 agent（Phase 3/4）。
  4. 模型给出后必须先在本日志记“模型冻结”，写全模型名、权重版本/哈希、量化、推理引擎及版本、tokenizer、上下文长度、解码参数、预算。
- **下一步**：N2 裸模型 harness（用假模型离线开发，不需要真实模型）。

---

## Entry 0014 — 方案变更：同底座桥接、四层测试矩阵、reference/eval agent 澄清

- **Phase**：0.5（准备）
- **变更（仅文档）**：
  - `guides/00_project_plan.md` §0.4：补充同底座桥接、四层测试矩阵、模型强度要求、text-only 约束的说明；新增 reference agent 与 eval agent 对照表。§0.1 新增一行；§0.3 新增 reference agent、eval agent 两行。
  - `guides/03_status.md`：完成表加 reference agent、eval agent（均为未做）；N3.5 重写；新增 N5。
  - `guides/02_agent_handoff.md`、`AGENTS.md`：同步。
- **为什么**：
  1. 调研主流 agent benchmark（SWE-bench、SWE-agent、Agentless、AgentBench、τ-bench、Terminal-Bench、HAL）后，确认“先裸模型、再市面 agent”可行，但裸模型与市面 agent 底座不同时差值不可归因，需要同底座桥接；比脚手架需要一个固定、公开、可复现的对照（reference agent）。
  2. owner 问 reference agent 和 eval agent 是否被放弃。结论：没有放弃，但 BlindChess2 里两者都还没实现；方案 §8.1 第 6 行的 reference baseline 和 §5.4.5 的 eval agent 只是设计。旧 BlindChess 有实现（`ReferenceSession` 四阶段；eval agent 做辅助诊断）。
- **测试**：未改代码；Entry 0012 的结果仍为当前基线（59 tests OK；审计通过，119 个公开包）。
- **方案变更**：
  1. 市面 agent 参与归因的前提：能用与裸模型相同的底座，或补跑其底层模型的裸模型条件；否则结果只作系统级描述。
  2. 测试矩阵定为四层：裸模型 / 同底座脚手架对比 / 市面 agent 整体 / 对照（tool-allowed、等 token）。
  3. 阶段一裸模型必须含至少一个强模型。
  4. reference agent 排期到 N3.5，eval agent 排期到 N5；两者此前都未实现。
- **下一步**：N2 裸模型 harness（用假模型离线开发）。

---

## Entry 0015 — N2：裸模型 harness

- **Phase**：0.5（准备）
- **变更**：
  - 新增 `blindchess2/harness.py`：
    - `prepare(case, condition, role)`：渲染公开包，强制通过 `audit_leakage`（不过就抛 `HarnessError`），并用 `grade_key_for(case)` 抽出评分所需的最少字段。
    - `Session`：一段对话，调用注入的 `generate(messages) -> {"text", "usage"}`；记调用数、token、字节、耗时；非 JSON 记 `format`，后端异常/返回格式错记 `transport`，超 `max_calls` 记 `budget`；不自动重试。
    - `run_model_a1/a2/a3/b1/b2`：A1/A2 支持 stream/packed(A1)/summary/no_memory/recent_only；A3 支持五个条件；B1 模型当 coordinator、脚本 worker，支持 autonomous/fixed_necessary/centralized_raw_equal_info/no_communication；B2 支持 peer_team/matched_solo/partitioned_no_comm。
    - `paired_result`（A1 成对判别）、`save_run`（写 `runs/<dir>/`，拒绝覆盖）。
  - 新增 `tests/test_harness.py`（23 个测试）：假模型在各能力上通过；`no_memory`/`recent_only`/`stream` 的信息集与确定性基线逐探针一致；格式错、超预算、后端异常、泄漏包被拒、B1 未知角色、B1 等信息集中、B2 分区失败、不覆盖旧结果。
- **开发中修掉的问题**：
  1. 初版 runner 直接拿含答案的 case 回放，隔离不严；改为“公开包 + grade key”两路，grade key 不进对话。
  2. 初版 `recent_only` 是在同一会话里追加窗口，模型其实能看到全部旧事件；`no_memory` 看不到初始状态。都改为每轮重建上下文，并加了与确定性基线对齐的测试。
  3. A2 终问接受裸状态或 `{event_status, state}` 两种形状；A3 非 JSON 回答记 `format` 而不是 `no_plan`。
- **为什么**：Phase 0.5 真实 pilot 需要一个不绑定模型的 harness；旧 BlindChess 的 harness 与新事件代数、公开包、评分不兼容，只借鉴了会话隔离/预算/失败分类的思路，没有引入旧代码。
- **测试**：
  - `.venv/bin/python -m unittest discover -s tests -v` → **82 tests OK**（59 + 23）。
  - `.venv/bin/python scripts/audit_pilot.py` → exit 0，`"passed": true`（119 个公开包）。
  - `.venv/bin/python scripts/run_offline_pilot.py` → exit 0，结果不变。
  - 未调用任何真实模型。
- **方案变更**：无。
- **已知限制**：无真实后端与批量运行脚本；运行记录尚未包含 §14.2 的 `model`/`budget` 字段；不支持 B1 `centralized_raw_equal_token`、B2 `repeated_review/dropout`、C3 模型版、gold 条件；B2 只交换一轮；A3 只执行第一个防守；后端不返回 `usage` 时 token 记 0。
- **下一步**：N3。owner 给出模型后：记“模型冻结” → 写本地推理的 `generate` 和批量脚本（补 §14.2 字段）→ 1 个 A1 pair 冒烟 → Phase 0.5 pilot。

<!-- APPEND NEW ENTRIES ABOVE THIS LINE -->
