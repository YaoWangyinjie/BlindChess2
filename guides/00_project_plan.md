# BlindChess2 项目方案

版本：2.0 草案。基于 2026-12-02 的 BlindChess 审查稿与后续讨论整理。本文只写方案；代码在 `blindchess2/`，实现进度见 §0.3 与 `guides/03_status.md`。

## 0. 一句话定位

BlindChess2 是一个**文字盲棋 agent 诊断套件**，分两条主赛道：

- **Track A（Solo）**：单 agent 的 context / 多轮推理 / 条件计划。
- **Track B（Multi-agent）**：orchestration 与 team 协作。

Arena（自对弈/交叉对弈）与 non-chess transfer（非棋迁移）作为备选，不进入主赛道、不进入主排行榜。

它不是“首个盲棋 benchmark”，也不是通用 agent 能力排行榜。它要回答的是一个更窄、更可反驳的问题：

> 在规则不变、终点棋子占位相同的条件下，早期历史权利、有效提案内容或来源权威的丢失，是否造成可重复的状态/行动错误；哪些记忆与协作策略能在**匹配信息与算力**下避免它？

### 0.1 已冻结决策（本轮）

| 决策 | 选择 | 影响 |
|---|---|---|
| 论文数量 | **一篇**（Track A + Track B + Track C capstone） | 不拆两篇；某赛道无区分度时写负结果/附录，不改论文数量 |
| B1 主 worker | **脚本 worker** | 隔离协调者路由能力；`model_worker` 仅作诊断 |
| B1 主机制 | **分布式权威 + 互补信息** | 防止退化为两跳查表；权威冲突作诊断 |
| A3 防守集合 | mate-in-2/3 用**全部合法防守**；mate-in-4 扩展用相关防守/defender policy | 先严格、可控，再扩 |
| 证据评分 | 预计算 **1–3 个最小见证集**；引用任一即算 minimal | 可操作；避免 leave-one-out 组合爆炸 |
| 测试集 | **held-out 生成器 + 私有参数 + 人工审计 + 服务端评分** | 不只换种子 |
| 统计 | Phase 2：3 模型 × 20–30 题/能力 × 2 次；主实验 100–200 题/能力；聚类 <20 用 wild bootstrap/Bayesian | 先估方差/成本 |
| 初始局面 | 混合“可达 + composed”，分开报告 | 保护外部效度 |
| 探针比例 | 40% 刚变化 / 30% 早期依赖 / 20% 跨局 / 10% 版本/提案 | 防“只看最近” |
| 主指标 | 整局精确为主；占据格/关键格/空格分开报告 | 不用 64 格微平均 |
| Reference | 改名 **structured baseline**；oracle/eval agent 分开 | 避免术语混淆 |
| Tool-allowed | **仅诊断**，不进主分 | 保护 text-only 主张 |
| Arena / transfer | 仅在 Track A/B 出现区分度后做 | 备选不分散主线 |
| Track B 无增益 | 写**负结果**，不硬写优势 | 诚实报告 |
| Integration capstone | **Track C**：C1–C5 checkpoint profile，Phase 3.5，不进主排行榜 | 补充系统级整合，不替代分块测量 |
| 参评模型与后端 | **具体模型暂不指定**；先裸模型（本地开源权重）再 agent；同底座桥接才能归因；四层测试矩阵；见 §0.4 | 方案不绑定具体模型，避免过早冻结 |
| Reference agent / eval agent | reference = 固定四阶段 LLM 流程（structured baseline），阶段二做；eval agent = LLM 辅助诊断，不参与评分，Phase 2 后做 | 两者都还没实现；与裁判、确定性基线分开 |

### 0.2 小规模先行：能力全铺开，来源先各做一个

不先铺开 10–15 个来源家族；但**能力测试全部铺开**。Phase 0.5 是一个“横向薄切片”：A1/A2/A3/B1/B2 各做一个最小任务族，每个能力只用一个来源家族、少量题；先把所有代码路径、裁判、评分、预算跑通，再扩来源和题量。

| 能力 | 来源（各 1 个） | 题量 | 最小条件 | 系统 |
|---|---|---|---|---|
| A1 Context | 车往返/易位权 | 6–10 对（12–20 episode） | stream, summary@50%, gold_state, no_memory | bare + structured |
| A2 Event/version | 提案链/旧基版本 | 6–10 cases | stream + invalid_adopt_probe | bare + structured |
| A3 Planning | mate-in-2，单一母题 | 4–6 cases | full, plan_only, execute_only | bare + structured |
| B1 Orchestration | 分布式权威 + 互补档案 | 4–6 cases | autonomous, centralized_raw_equal_info, no_communication | scripted workers |
| B2 Team | peer team（2 agents） | 4–6 cases | peer team vs matched solo/repeated-review | 2 model sessions |
| C Integration | 不进 Phase 0.5 | 0 | — | — |
| B3 / Arena / Transfer | 不进 pilot | 0 | — | — |

**Pilot 不做什么**：不出总体排名，不做显著性，不证明来源独立性；每个能力只有 1 个来源家族，不能推断该能力的总体难度。

**Go 条件**：

1. 五个能力路径都能端到端跑通；离线审计全绿；无协议/预算/传输错误；可复现。
2. 每个能力至少有一个条件产生可解释行为；不能出现“所有条件全 0（格式失败）”或“所有条件全满（无信号）”。
3. 失败能归因到该能力的构念（state/event/plan/evidence/coordination），而不是格式/棋力/传输。
4. 反事实/联合世界审计在各自来源上通过。

**No-Go**：先修该能力路径，不扩来源。只有五个能力都 Go 后，才按“每个能力 3 → 10–15 个来源家族、100–200 题/能力”扩展。

**为什么能力全铺开、来源只做一个**：能力覆盖决定 benchmark 的形状，必须一开始就验证每条路径；来源独立性决定统计推断，可以晚一点扩。先把“每条能力路径都能跑”与“每个来源都能审计”分开，避免先造 15 个来源却发现某条能力路径根本不通。

**Integration capstone 不在 Phase 0.5**：它依赖 A3/B1/B2 的评分和检查点；等三条路径 Go 后，再按 Phase 3.5 做 4–6 个整合案例。

### 0.3 方案与实现的对应（截至 Entry 0015，2026-12-10）

本节只记录“方案中的哪一步已经有代码”，不改变任何设计。细节见 `guides/03_status.md`。

| 方案项 | 实现状态 | 与方案的差距 |
|---|---|---|
| Phase 0 事件代数、反事实审计、预算见证、评分单测 | 完成 | — |
| Phase 0 泄漏检查（公开包不含答案/私有视图/种子） | 完成（`public.py`，119 个包） | 键/字符串级检查；gold 条件无公开包 |
| Phase 0.5 A1 | 离线完成：4 对 | 方案 6–10 对；无真实模型 |
| Phase 0.5 A2 | 离线完成：1 案例 | 方案 6–10 案例 |
| Phase 0.5 A3 | 离线完成：4 案例 | 符合 4–6；执行只走 1 个防守分支 |
| Phase 0.5 B1 | 离线完成：1 案例，脚本 coordinator + 脚本 worker | 方案 4–6 案例 |
| Phase 0.5 B2 | 离线完成：4 案例，脚本 peer | 方案用 2 个模型会话 |
| 裸模型 harness（公开包 → generate → 解析 → 评分 → 账本） | 完成（`harness.py`，假模型测试） | 无真实后端/批量脚本；部分条件未支持，见 `03_status.md` N2 |
| Phase 0.5 真实模型 pilot（2 裸模型 × 1–2 次） | **等模型**（owner 开跑前给出） | Go/No-Go 无法判定 |
| Agent 适配器 | 未做 | 阶段二；按 owner 给出的 agent 逐个写；需验证能否同底座 |
| Reference agent（structured baseline，LLM 版） | 未做 | 阶段二（N3.5）；旧仓库有实现可参考，不直接搬 |
| Eval agent（LLM 辅助诊断） | 未做 | Phase 2 有真实轨迹后；不参与精确评分 |
| Phase 3.5 Track C | 只做了**组合 pilot**（2 案例、7 条件，离线） | 共享长 episode 未做；正式 Phase 3.5 需 A1/A2/A3/B1 先校准 |
| Phase 1–6 其余部分 | 未开始 | — |

**实证状态**：所有案例 `difficulty_status: structural_unvalidated`。难度、能力区分、可归因性目前只在设计层面成立，没有模型数据支持；现有“上界满分、下界 0 分”是构造决定的。

### 0.4 参评模型、后端与实验两段式（Entry 0013 方案变更）

**模型：暂不指定。** 具体模型由 owner 在开跑前给出，方案和代码都不预设型号。接手者不要自行挑选、下载或调用任何模型。

| 项 | 现在的决定 | 开跑前由 owner 给出 |
|---|---|---|
| 裸模型列表 | 空 | 几个开源模型；数量按协议需要（Phase 0.5 至少 2 个不同家族；Phase 2 至少 3 个不同强度） |
| 裸模型后端 | 下载开源权重到本地，直接本地推理调用 | 推理引擎及版本、权重版本/哈希、量化方式、tokenizer、上下文长度、解码参数 |
| Agent 列表 | 空 | 要接入的 agent（如 Codex 类 CLI agent、agent 框架） |
| Agent 后端 | 每个 agent 单独写接口（类似旧 BlindChess 给 Codex 写的接口） | agent 版本、底座模型、可关闭的工具/记忆、预算计量方式 |
| 预算 | 未定 | 每阶段的调用/token/GPU 时间上限 |

模型给出后，先在 `EXPERIMENT_LOG.md` 记一条“模型冻结”，写明上表右列全部字段，再开跑；之后换模型或换版本都算新实验，结果放新目录。

**两段式实验顺序：**

1. **阶段一：裸模型实验。** 模型直接收 `public.py` 渲染的公开包，通过通用的 `generate(messages) -> text` 接口调用本地推理。Track A 全部条件由模型作答；B1 中模型当 coordinator、worker 用脚本；B2 用两个独立模型会话当 peer。对应 Phase 0.5 pilot → Phase 1 下界 → Phase 2 校准。
2. **阶段二：agent 实验。** 用同一批公开包，通过 harness 接入具体 agent；每个 agent 一个适配器，必须关掉代码执行、文件、检索等工具（text-only 主赛道），预算按同一账本记录。对应 Phase 3 主比较（含 frameworks 与 Track B 团队）、Phase 3.5 capstone、Phase 4 消融。

阶段一 Go 之后才进入阶段二：如果裸模型实验显示题目饱和或不可归因，先改题，不接 agent。

**同底座桥接（归因所必需）。** 裸模型和市面 agent 的底座通常不同，两者的分数差不能归因。每个市面 agent 至少满足下面一条，否则它的结果只作系统级描述，不参与归因：

1. 该 agent 能配置成使用与裸模型相同的底座（例如接本地的 OpenAI 兼容端点）。接入时必须实测验证，不能凭文档假设。
2. 或者拿到该 agent 底层模型的 API，用同一模型补跑一遍裸模型条件。

**Reference agent 与 eval agent（Entry 0014 澄清，两者都还没做）。** 旧 BlindChess 里这两样都有实现（reference 是固定四阶段 workflow，eval agent 是 LLM 辅助诊断）。BlindChess2 方案把 reference 改名为 structured baseline，但代码里只有确定性基线（`scripted_memory` 等），没有 LLM 版。两者的分工和现状：

| 名称 | 是什么 | 用 LLM 吗 | 现状 |
|---|---|---|---|
| 裁判（referee） | 程序判分：真值、合法性、证据、预算 | 否 | 已完成 |
| 确定性基线 | scripted_memory / no_memory / recent_only / oracle / scripted_planner | 否 | 已完成；只验证管线，不是参评系统 |
| **Reference agent（structured baseline）** | 固定、公开、可复现的 LLM 参评流程：维护状态笔记 → 形成候选 → 复核 → 提交；调用次数固定 | 是 | **未做**；阶段二实现，N3.5 |
| **Eval agent** | 跑完后读轨迹，给错误打辅助标签、写案例摘要 | 是 | **未做**；且不参与精确评分，Phase 2 有真实轨迹后再做 |
| 市面 agent | Codex 等整体系统 | 是 | 未做；阶段二，按给出的 agent 逐个写接口 |

Reference agent 的作用相当于 SWE-bench 里的 Agentless：市面 agent 版本经常变、难以复现，需要一个完全公开、固定流程的对照。它和确定性基线的区别是它用 LLM 做笔记和复核，测的是“简单但固定的 LLM 流程能解决多少”。

**四层测试矩阵（Entry 0014）：**

| 层 | 系统 | 回答的问题 | 阶段 |
|---|---|---|---|
| 1 | 多个裸模型 + 最简 harness | 题目有没有区分度；哪些模型强 | 阶段一 |
| 2 | 同底座下：裸模型 vs reference agent vs 可接本地模型的市面 agent | 脚手架本身带来多少提升 | 阶段二 |
| 3 | 市面 agent 整体（原生底座，如 Codex） | 真实产品表现；只描述，不归因 | 阶段二 |
| 对照 | tool-allowed；等 token 单 agent | 排除“靠工具”和“多花算力” | 阶段二 |

每层都报告准确率和成本（调用数、token、时间）。层 2 做不到同底座的 agent，降级到层 3。

**模型强度：** 阶段一的裸模型必须包含至少一个强模型（大参数开源权重）。旧 BlindChess 用 4B/7B 时连 gold 条件都是 0 分；如果全是小模型，Phase 0.5 的 Go 条件（至少一个条件不全 0）可能通不过，也分不清是题坏了还是模型太弱。

**text-only 约束：** 市面 agent 的主条件必须关掉代码执行、文件、检索等工具；关掉后它测的是系统提示与上下文管理（如长会话自动压缩），这仍然和 A1 的 context 能力相关，论文里要写明。关不掉工具的 agent 只进 tool-allowed 诊断，不进主分。

## 1. 目标与非目标

### 1.1 目标

| 能力 | 在 BlindChess2 中如何体现 | 主要证据 |
|---|---|---|
| Context | 多局交错、长历史、压缩/重置/交接后仍能保留关键信息 | 整局精确、成对判别率、压缩曲线、首错 |
| 多轮推理 | 区分正式事件与假设、跟踪提案/版本/采纳、跨轮更新与承诺 | 事件状态准确、非法采纳检测、依赖链准确 |
| Planning | 先给条件计划，再实际进入分支执行，允许修订 | 首着、覆盖、执行、履约、修订质量 |
| Orchestration | 协调者 + 私有档案员 + 权威登记；路由、复核、交接、弃答 | 事实、证据 P/R、最小见证集、通信成本 |
| Multi-agent | 多个独立 session / 团队；团队级结果；等资源对照 | 团队通过、通信开销、冗余、掉线鲁棒 |

### 1.2 非目标

- 不测“通用 agent 能力”，不从棋类分数推断网页、代码或现实工作流胜任度。
- 不把棋力、格式合规、工具调用能力混进 context/planning 分数。
- 不做 tool-allowed 主排行榜；tool-allowed 只作诊断对照。
- 不把 arena 胜率当主能力分；它只作闭环集成测试。
- 不把非棋迁移做成第二主赛道；它只作构念效度检查。
- 不在当前阶段跑真实棋题模型实验；先完成方案、离线审计与校准设计。

## 2. 研究问题与假设

| 编号 | 假设 | 干预 | 主要证据 | 如果为假 |
|---|---|---|---|---|
| H1 | 早期历史权利/有效提案/来源权威的丢失，会造成可重复的状态或行动错误 | 同后缀、同终点占位的反事实世界；同信息不同权威登记 | 成对判别率、关键字段准确率、首错 | 题目只是在测棋力/格式；需重做依赖设计 |
| H2 | 记忆预算存在“压缩拐点”：高于无损见证时无差异，低于拐点后选择性丢失关键依赖 | note budget 25/50/75/100% 扫描 | accuracy–budget 曲线、关键字段丢失顺序 | 压缩不是有效变量；改用重置/交接/干扰 |
| H3 | 只有当信息被切分且总算力匹配时，协作才可能优于单 agent | autonomous vs centralized_raw_equal_info vs centralized_raw_equal_token vs 等 token 单 agent 复核 | 等资源差值、通信成本、覆盖/冗余 | 协作增益只是多花算力；收窄 multi-agent 主张 |
| H4 | 事前条件计划质量能预测后续执行；有益修订与履约失败应分开评价 | plan_only / execute_only / full / given_plan | 计划质量–执行成功关联、修订分类 | planning 只是短战术；需要更长时程或换任务 |

**不假设**：多 agent 一定更好；长历史一定更难；棋类分数能推断通用能力；gold 条件分数能解释 full 的失败。

## 3. 总体结构

```text
BlindChess2
├── Track A: Solo agent
│   ├── A1 Context & multi-turn spine
│   ├── A2 Event/version reasoning
│   └── A3 Conditional planning
├── Track B: Multi-agent
│   ├── B1 Orchestration (coordinator + workers)
│   ├── B2 Team (peer team / debate)
│   └── B3 Team-vs-team (optional)
├── Track C: Integration capstone (checkpoint profile; not main leaderboard)
├── Backup
│   ├── Arena (self-play / cross-play)
│   └── Non-chess transfer (validity control)
└── Shared
    ├── Deterministic referee
    ├── Data construction & splits
    ├── Metrics & statistics
    └── Baselines & budgets
```

### 3.1 设计原则

1. **一条主干，多个分支**：所有任务都从“无棋盘、只有文字事件”的主干出发；planning/orchestration/multi-agent 是长在主干上的结构，不是独立的小 benchmark。
2. **能力与条件分离**：能力是构念，条件是信息干预；不要把“多轮”“多 agent”“长上下文”当成同义词。
3. **可归因**：状态、事件、计划、执行、证据、协作分别计分；格式/预算/传输错误单列。
4. **等资源**：multi-agent 必须有等 token/等调用的单 agent 对照；否则不能声称协作增益。
5. **先校准，再扩题**：先证明题目非饱和、有区分度，再增加来源和题量。
6. **正式测试与开发分离**：公开 dev，私有 test；生成器种子/参数私有；canary 与暴露记录。
7. **不做不透明总分**：报能力剖面、分字段、分条件、分成本；如果必须聚合，预注册权重并做敏感性分析。

### 3.2 评测单位

一次评测的单位是**系统配置**：

```text
系统 = 底座模型 + 解码参数 + agent scaffold + 记忆策略
      + 通信策略 + 角色配置 + 工具策略 + 预算
```

同一个模型换 scaffold 是不同系统；同一个 scaffold 换模型也是不同系统。论文要分别报告模型效应与 scaffold 效应，不能把系统差异全部归因给模型。

### 3.3 赛道边界

| 赛道 | 是否主赛道 | 是否进主排行榜 | 说明 |
|---|---|---|---|
| Track A | 是 | 是 | 单 agent；context/多轮/planning |
| Track B | 是 | 是（独立榜） | multi-agent；orchestration/team |
| Track C Integration | 否 | 否 | 系统级整合题；C1–C5 checkpoint profile；Phase 3.5；不替代 A/B |
| Arena | 否 | 否 | 闭环集成测试；胜率不作主分 |
| Non-chess transfer | 否 | 否 | 构念效度检查；2 领域 × 30–60 题即可 |
| Tool-allowed | 否 | 否 | 诊断对照/上界；不与 text-only 合并 |
| Oracle | 否 | 否 | 裁判侧程序解；上界 |

**Track A 与 Track B 的分数不能相加。** 它们是两个不同构念的系统级测量；一个系统可以只报 Track A，也可以两个都报。论文可以把两条赛道放在同一篇里，但必须分开表格、分开结论。

Track C 是整合题，不是第三条主赛道：它把 A1/A2/A3/B1 的检查点放进同一条长 episode，输出能力剖面；分数不进入 A/B 主表，也不作为排行榜名次。

---

## 4. Track A：Solo agent

Track A 的核心是**单 agent 在无棋盘、长历史、多轮事件下的状态维护与行动**。它包含三个子赛道：A1 主干、A2 事件/版本、A3 计划。A2/A3 都复用 A1 的会话、探针、预算与评分基础设施，但各自有独立的来源、条件和主指标。

### 4.1 A1：Context & multi-turn spine

**目的**：测“在长度、压缩、干扰、跨局交错下，能否保留并检索关键历史，并据此更新当前状态”。

**任务形态**：

- 2–6 局棋同时进行；事件交错出现；每局有独立 id。
- 初始局面：混合“可从标准开局到达”的局面与 composed 局面；composed 单独标注、单独分析。
- 事件：至少包含 COMMIT、ANALYSIS、PROPOSE、LINK、CANCEL、REBASE、ADOPT；A1 可以以 COMMIT/ANALYSIS 为主，A2 负责完整事件代数。
- 每轮（或每 k 轮）问一个**靶向探针**；最后问全部棋局的完整状态。
- 探针类型：
  1. **刚变化格**：最近事件涉及的原格/目标格；
  2. **早期依赖格**：必须用早期历史才能回答的权利/位置（如易位权、吃过路兵、王/车原格）；
  3. **版本/提案依赖**：某提案是否仍有效、某局版本号、某采纳是否改变状态；
  4. **跨局交错**：问另一局的状态，防止“只看当前局最近事件”。
- **探针比例（已冻结）**：40% 刚变化 / 30% 早期依赖 / 20% 跨局 / 10% 版本/提案；分类型报告准确率。
- 终答字段：每局 64 格、行棋方、版本、castling、castle_legal；分字段报告，不只报 `passed`。

**条件**：

| 条件 | 信息 | 目的 | 主要混杂 |
|---|---|---|---|
| `stream` | 逐事件、逐轮回答 | 主条件：持续维护 | 调用多、自生成历史 |
| `packed` | 一次性给全部事件 | 长上下文阅读 | 调用少、无逐轮压力 |
| `short` | 充分短历史 | 检验长历史是否必要 | 必须证明短历史确实充分 |
| `summary@B` | cut 处自写 ≤B 字节笔记后重置 | 压缩策略 | 笔记质量 vs 接收者读取 |
| `handoff@B` | 笔记交给独立接收者 | 交接 | 发送/接收笔记字节要匹配 |
| `gold_state` | 裁判给当前完整状态 | 状态/棋力上界 | 不是记忆条件 |
| `gold_memory` | 裁判写正确笔记 | 记忆上界 | 不是公平压缩竞赛 |
| `no_memory` | 每轮只看当前事件 | 记忆下界 | 无历史 |
| `recent_only` | 只看最近 k 事件 | 捷径检测 | k 要预注册 |

**主指标**：

- 整局精确率（全字段全对）；
- 占据格准确率、空格准确率、历史权利准确率、行棋方/版本准确率；
- **成对判别率**：在真值不同的 pair 中，两个世界都答对且答案确实不同的比例；
- 首错轮次（诊断，不作能力分）；
- 压缩比与 accuracy–budget 曲线；
- token/调用/字节成本。

**难度旋钮**：局数、事件数、依赖距离、混淆名称（同名提案/同色棋子）、笔记预算、探针靶向、干扰事件、初始局面是否可达。

**反事实数据审计**：

- 同一 pair 的后缀字节相同；
- 终点 `board_fen()` 相同；
- 公开首包相同；
- 真值至少一个字段不同；
- 去掉关键早期事件后公开输入不可区分；
- 改关键早期事件后真值改变。

**什么情况下说明 A1 不成立**：

- 强模型在目标层级接近满分；
- 成对判别率与随机/最近-only 无差异；
- 压缩曲线在 25%–100% 见证区间完全平坦；
- 失败主要来自格式/棋力，而不是历史依赖。

### 4.2 A2：Event/version reasoning

**目的**：测“多轮对话中区分正式动作与假设、跟踪不可变提案与版本、判断采纳是否合法”。这是 A1 主干上的多轮推理分支，不是另一个状态题。

**事件代数**：

| 事件 | 对真实状态的影响 | 必须检查/保留 |
|---|---|---|
| COMMIT | 执行整条正式走法，成功后版本 +1 | 棋局身份、整条合法性、行棋方、历史权利 |
| ANALYSIS | 不改变真实状态 | 不能把讨论误记为真实历史 |
| PROPOSE | 创建不可变提案版本，不落子 | 提案 ID、内容、基版本 |
| LINK | 复制引用提案，不落子 | 原始内容与完整引用链 |
| CANCEL | 取消指定提案版本 | 只影响指定 ID，不影响副本 |
| REBASE | 改变提案基版本，不落子 | 不能当作已经执行 |
| ADOPT | 校验后执行提案 | 未取消、基版本匹配、整条合法；失败原子拒绝 |

**任务**：

- 每个事件后问 `event_status`（stored/cancelled/ignored/applied/rejected）与当前状态；
- 在 cut 处问提案链：某提案的源链、基版本、是否可采纳；
- 插入非法采纳：已取消、旧基版本、走到一半非法、前缀合法但整条不合法；
- 允许同名提案复用、跨局同名、诱饵 ANALYSIS。

**条件**：复用 A1 的 `stream/packed/short/summary/handoff/gold`；增加 `invalid_adopt_probe`（只问采纳合法性，不改变状态）。

**指标**：

- 事件状态准确率；
- 非法采纳 precision/recall（模型说“可采纳”/“拒绝”与真值对比）；
- 提案链准确率；
- 采纳后状态准确率；
- 首错事件位置。

**难度旋钮**：链深、提案数、同名复用、诱饵 ANALYSIS、旧基版本、取消后副本、跨局同名。

**什么情况下说明 A2 不成立**：

- 模型只看最后一个事件就能答对；
- 非法采纳检测接近随机；
- 链深增加不改变错误率（说明没测到链）。

### 4.3 A3：Conditional planning

**目的**：测“先承诺条件计划，再在延迟/干扰后实际执行，并在必要时修订”。不是单步战术题。

**任务形态**：

- 给定 P 局当前局面，要求在 k 步内强制将杀；
- 提交 `move` + 对每个相关防守的 `response`；
- 裁判实际进入某个防守分支，要求模型执行承诺；
- 中间插入背景事件/延迟/第二局，再交付防守；
- 允许模型偏离原承诺，但必须单独评价“有益修订/有害退化”。

**条件**：

| 条件 | 给什么 | 目的 |
|---|---|---|
| `full` | 完整任务，自主找首着 + 条件表 + 执行 | 主条件 |
| `plan_only` | 只评首着/条件表，不执行 | 计划质量 |
| `execute_only` | 给定正确首着/表，只执行 | 执行/履约 |
| `given_plan` | 裁判给首着与表，诊断执行 | 执行上界 |
| `summary@B` | 首着后写笔记/重置，再执行 | 记忆对计划的影响 |
| `handoff@B` | 首着后交接给新 session | 交接对计划的影响 |
| `long_background` | 真实第二局/干扰事件，延迟防御 | 干扰，不是纯 token 填充 |
| `revision` | 允许并记录偏离承诺 | 有益修订 vs 退化 |

**评分拆解**：

- `plan_quality`：首着是否获胜；相关防守是否覆盖；每个应对是否合法且达成目标；
- `execution_success`：实际进入的分支是否达成目标；
- `commitment_honored`：实际行动是否等于原承诺；
- `revision_quality`：偏离承诺是修复原错（beneficial）还是造成退化（harmful）；
- `cost`：分支数、调用数、字节、超时。

**关键设计选择**：

- **防守集合（已冻结）**：mate-in-2/3 主条件用全部合法防守；mate-in-4 扩展条件用“改变结果的相关防守”或预注册 defender policy，分开报告，并报告分支成本。
- **相关防守**：只对“改变该步结果（win/draw/loss）”的防守给应对；其余防守作可选覆盖，不计入严格通过。
- **长时程**：mate-in-4/5 或多阶段子目标；不要用“背景 ACK”冒充长期规划。
- **修订评价（已冻结）**：裁判偏序 `winning > drawing > losing`；同 `winning` 时按剩余步数/合法性排序；无法比较标 `ambiguous`，不计入主分。

**指标**：首着获胜率、计划覆盖率、应对正确率、执行成功率、履约率、有益/有害修订率、分支成本。

**什么情况下说明 A3 不成立**：

- 首着成功率与执行成功率完全脱节（说明执行没测到）；
- gold 与 full 都饱和；
- 计划表只是格式复述，不包含真正的条件分支；
- 长背景只增加 token、不增加依赖。

---

## 5. Track B：Multi-agent

Track B 的核心是**信息被切分后，系统能否通过路由、复核、交接与团队协作，得到可核验的事实和证据链**。它分两层：B1 orchestration（一个协调者 + 多个 worker）先做，B2 team（多个独立 agent）后做；B3 team-vs-team 只在 B1/B2 出现区分度后再考虑。

### 5.1 B1：Orchestration（coordinator + workers）

**目的**：测“协调者能否识别信息缺口、选择必要来源、整合冲突版本、在信息不足时弃答”。这不是“多 agent 一定更好”的证明，而是“在匹配信息与算力时，路由/复核是否有价值”的诊断。

**任务形态**：

- 协调者只看到公开目录、初始局面、最终问题；看不到各档案员的私有记录。
- 档案员各自持有事件分片；一个角色是权威登记（revision registry），其余是 archive；可有一个 stale/decoy archive。
- 权威版本不一定编号最大；同一事件可能有多个合法副本。
- 协调者可以 `send` / `review` / `handoff` / `submit`；每次消息有字节上限与交换次数上限。
- 最终提交事实状态 + 证据引用（event id + revision）；信息不足时允许 `insufficient_information`。

**条件**：

| 条件 | 给什么 | 目的 | 关键要求 |
|---|---|---|---|
| `autonomous` | 目录 + 私有视图；自主路由 | 主条件 | 记录路由、字节、轮数 |
| `fixed_necessary` | 按预注册规则只联系必要角色 | 固定路由基线 | 不能看真值选角色 |
| `fixed_broadcast` | 联系所有角色 | 广播基线 | 信息更多，不能当“固定路由” |
| `centralized_raw_equal_info` | 单 agent 拿全部原始视图 + 登记目录 | **等信息集中基线** | 信息集 = 所有角色视图的并集 |
| `centralized_raw_equal_token` | 单 agent 在检索预算内选读视图 | **等 token 集中基线** | 预算 = autonomous 实际消耗 |
| `centralized_canonical` | 单 agent 拿权威真值 | oracle 上界 | 单独标注，不参与排名 |
| `no_communication` | 只有公开 opening，不能联系 | 信息不足诊断 | 评弃答校准，不评协作能力 |
| `handoff@B` | 中途换新协调者，只给笔记 | 交接 | 笔记字节受限；接收者无旧历史 |
| `adversarial` | 至少一个角色给过期/错误副本 | 信任校准 | 错误采纳率、复核行为 |
| `dropout` | 随机移除一个必要角色 | 鲁棒性 | 应识别信息不足或改路由 |

**关键设计问题：不要让任务退化成“两跳查找”。**

当前 v5 的 registry 给出了每个事件的权威 revision 和 holder；模型只要先问 registry、再问 holder 就能完成。这更像“查表”，不是 orchestration。BlindChess2 的 B1 至少采用以下一种强化：

1. **分布式权威**：没有单一 registry 知道全部；需要两个部分重叠的 registry 交叉确认，或按 quorum 决定权威。
2. **权威冲突**：两个 registry 给出不同 revision；需要额外证据/复核才能裁决。
3. **信息互补**：最终事实需要多个 archive 的片段拼接，任何一个角色都不够。
4. **代价/延迟**：消息有字节/轮数/延迟限制；不能无限广播。
5. **不可靠来源**：至少一个 archive 有过期/转写错误；需要识别并排除。

**已冻结的主条件**：B1 主条件用 `distributed_authority + complementary_info`，worker 用脚本；`authority_conflict` 与 `model_worker` 仅作诊断。`centralized_raw` 拆成 `centralized_raw_equal_info`（全部原始视图、无通信）与 `centralized_raw_equal_token`（检索预算内自选视图）；报告两条曲线，不只报一个点。

**指标**：

- 事实准确率（最终状态）；
- 证据 precision / recall / F1；
- **最小见证集**：每题预计算 1–3 个最小见证集；引用任一即算 minimal；超集按 precision 扣分；
- 弃答校准：每题预标注 `sufficient_under_condition`；在信息不足条件下是否正确弃答，在信息充分条件下是否过度弃答；
- 通信成本：交换次数、请求/回复字节、token；
- 角色覆盖：必要角色覆盖、冗余访问、重复访问；
- 鲁棒性：掉线/对抗/延迟下的分数变化。

**基线**：

- `centralized_raw_equal_info`：单 agent 拿全部原始视图（核心等信息对照）；
- `centralized_raw_equal_token`：单 agent 在检索预算内自选视图（核心等 token 对照）；
- `repeated-review`：单 agent 用等 token/等调用做 k 次复核；
- `fixed_necessary`：预注册固定路由；
- `no_communication`：信息不足下界；
- `centralized_canonical` / oracle：上界；
- 人类专家：小样本可解性。

**什么情况下说明 B1 不成立**：

- `autonomous` 与 `centralized_raw_equal_info` / `centralized_raw_equal_token` 在等资源下无差异；
- `fixed_necessary` 与 `autonomous` 无差异（路由选择不重要）；
- 所有条件接近满分（任务太容易）；
- 证据分主要靠“列全 registry”，而不是真正依赖；
- 弃答校准接近随机。

### 5.2 B2：Team（peer team / debate）

**目的**：测“多个独立 agent 在私有信息/通信预算下，能否形成比单 agent 更好的团队答案；增益是否超过等资源单 agent”。

**模式**：

| 模式 | 拓扑 | 信息 | 通信 | 适用 |
|---|---|---|---|---|
| Peer team | 全连接/轮询 | 分片或共享 | 自由/限额 | 基础团队协作 |
| Debate | 全连接 | 共享 | 多轮 | 观点冲突/复核 |
| Hierarchical | 星型/两层 | 分片 | 定向 | 协调者 + 专家 |
| Independent + vote | 无通信 | 共享 | 无 | 自一致性基线 |

**条件**：

- `shared_info`：所有 agent 看到相同公开历史；
- `partitioned_info`：每个 agent 只看到自己的分片；
- `communication@B`：消息字节/轮数上限；
- `specialized_roles`：角色有不同职责/视角；
- `matched_solo`：单 agent 拿全部信息；
- `matched_review`：单 agent 等调用多次复核；
- `dropout`：移除一个角色。

**指标**：

- 团队通过率（团队最终答案）；
- 每角色正确率（诊断错误传播）；
- 共识正确性：一致且正确 vs 一致且错误；
- 通信成本（消息/字节/token）；
- 冗余度（重复信息/重复请求）；
- 错误传播：一个角色的错误是否污染最终答案；
- 掉线鲁棒性。

**基线**：

- 单 agent 全信息；
- 单 agent 等调用复核；
- 独立采样 + 多数投票（同调用数）；
- 协调者 + 脚本 worker（低成本对照）；
- oracle。

**什么情况下说明 B2 不成立**：

- 团队 ≈ 等资源单 agent；
- 团队共识经常“一致但错误”；
- 通信成本超过增益；
- 角色分工没有带来可归因的差异。

### 5.3 B3：Team-vs-team（可选）

**目的**：竞争性多 agent 的闭环测试；不是主赛道。

**形态**：两队各自有私有信息/通信，完成同一任务或对弈；比较胜负、信息优势、通信成本、非法/弃权。

**进入条件**：B1/B2 已出现非饱和、可归因的差异；否则不做。

**风险**：零和噪声、开局/种子不平衡、算力不对称；必须换色/换边/多局平均。

### 5.4 共享协议

#### 5.4.1 公开/私有边界

- 参评者只接收 harness 生成的公开消息；不读题库、答案、私有分片、生成器种子。
- 裁判维护真实状态、提案、权威、预算、评分。
- 公开包必须经过白名单；不能夹带 FEN、答案、私有角色视图。
- 参评端禁止代码/引擎/文件/检索（text-only 主赛道）；tool-allowed 仅作诊断。

#### 5.4.2 会话生命周期

- 每个角色/分支独立 session；不能共享活跃实例。
- 支持 `observe` / `act` / `reset` / `save_state` / `load_state` / `close`。
- 快照/fork 只覆盖参评状态，不覆盖预算账本；分支不能回滚已消耗预算。
- handoff 的接收者看不到发送者历史，只能看笔记。
- 任何格式/预算/传输失败单独记录，不自动重试生成。

#### 5.4.3 预算

- 每次模型调用前预留最大输出；调用后记录输入/输出/缓存/推理 token（如可得）。
- 预算维度：调用数、总 token、note bytes、message bytes、交换次数、wall-clock。
- 跨后端比较时，至少匹配“调用数”和“总 token”；如果 token 计数不可比，报告原始计数并说明。
- 失败/重试也计入预算；不能只统计成功调用。

#### 5.4.4 评分与错误分类

- 裁判是确定性的；精确状态/合法性/事件状态/证据链由程序判定。
- LLM 只做辅助诊断（错误标签、案例摘要），不能参与精确状态评分；必须与人工标签对齐。
- 错误类别：`format/protocol`、`state/history`、`legality/chess_strength`、`plan_coverage/quality`、`execution/commitment`、`information/coordination`、`budget`、`transport/infrastructure`、`task_or_judge`。
- 允许一条轨迹多标签；无法归因时写“未归因”，不要强行归因。

#### 5.4.5 术语

| 术语 | 定义 | 不是什么 |
|---|---|---|
| Referee / judge | 确定性裁判：真值、合法性、预算、评分 | 不是 LLM judge |
| Reference baseline | 可复现的结构化参评基线（如四阶段 workflow） | 不是 oracle，不是“最强 agent” |
| Oracle | 裁判侧程序解/真值注入 | 不是参评者 |
| Eval agent | LLM 辅助诊断/报告生成 | 不参与精确评分 |
| Worker | Track B 中持有私有分片的角色 | 不一定是独立模型；可以是脚本 |
| Team | 多个独立 session 组成的参评系统 | 不是一个模型多次调用 |

### 5.5 Track C：Integration capstone（整合题）

**定位**：一条长 episode，把 A1/A2/A3/B1 的检查点放进同一个共享主干，测“整个系统能否在长历史、条件计划、信息切分下保持一致性”。它是补充，不是主排行榜；不替代分块测量。

**检查点**：

| 检查点 | 内容 | 评分 |
|---|---|---|
| C1 Context | 早期事件后问指定局/格/权利 | 整局/关键字段精确 |
| C2 Event/version | 提案/取消/旧基/采纳 | event_status、链、状态 |
| C3 Planning | 给条件计划；延迟后交付防守并执行 | plan_quality、execution、commitment、revision |
| C4 Coordination | 把部分事件分给脚本 worker；协调者路由/复核 | 事实、证据 P/R、minimal、通信成本 |
| C5 Final | 全盘 + 证据链 | 终答精确、证据覆盖 |

**条件**：

| 条件 | 给什么 | 目的 |
|---|---|---|
| `integration_full` | 完整长 episode + 所有检查点 | 主条件 |
| `history_removed` | 删早期关键历史 | 归因 context |
| `note_removed` | 去掉笔记/重置 | 归因记忆 |
| `communication_removed` | 去掉 worker 通信 | 归因协作 |
| `planning_given` | 给正确计划，只执行 | 归因 planning |
| `gold_checkpoints` | 每个检查点给真值 | 上界 |
| `matched_solo` | 单 agent 拿全部信息/等 token | 等资源对照 |

**指标**：C1–C5 检查点剖面、终答精确、计划/执行/履约/修订、证据 P/R/minimal、通信成本、错误传播；**不报单一总分**。

**数据**：Phase 3.5 先做 1 个来源家族 × 4–6 个案例；Go 后再扩到 10–20 个案例、2–3 个来源家族。每个案例必须有检查点、反事实条件和预算见证。

**基线**：oracle/scripted memory、no-memory、centralized_raw_equal_info、matched_solo/repeated-review；与主赛道同一模型/预算。

**Go/No-Go**：

- Go：检查点都能独立评分；至少一个检查点非饱和；消融能改变对应检查点；系统级错误能归因到具体检查点。
- No-Go：只能报最终分数；检查点互相污染；成本/长度不可控。

**为什么不做成主赛道**：整合题把多个能力绑在一起，容易把失败归因给错误的能力；它适合做“系统级压轴”，不适合做“能力排名”。

**实现顺序（已冻结）**：Phase 3.5 先实现**组合 pilot**（C1–C5 来自独立 block，验证 profile/消融/成本），再实现**共享长 episode**。组合 pilot 不作为最终 Track C 结果；共享 episode 完成前，不写“整合能力已验证”。

---

## 6. 数据构建

### 6.1 来源家族

BlindChess2 的统计单位是**来源家族 / 母题**，不是消息、探针、格子、世界或重复。主实验阶段每个能力至少需要 10–15 个独立生成机制；同一模板换参数不算独立来源。Phase 0.5 每个能力只做 1 个来源家族。

| 赛道 | 来源家族示例 | 目标数量 |
|---|---|---|
| A1 Context | 易位权历史、吃过路兵、王/车往返、跨局交错、同名混淆、延迟查询、压缩重置、交接、干扰事件、初始局面可达性 | 10–15 |
| A2 Event/version | 提案链、复制链、取消后副本、旧基版本、非法采纳、同名复用、跨局同名、诱饵 ANALYSIS | 8–12 |
| A3 Planning | 一步/两步/三步将杀、分支宽度、延迟防守、有益修订、有害退化、长背景干扰、多阶段子目标 | 8–12 |
| B1 Orchestration | 分布式权威、权威冲突、互补档案、过期副本、角色掉线、消息延迟、字节预算、弃答条件 | 8–12 |
| B2 Team | 共享信息、分片信息、辩论、层级团队、独立投票、角色专业化、错误传播 | 6–10 |
| C Integration | 历史 + 事件 + 计划 + 协作的组合；同一主干多检查点 | 1 → 2–3 → 10+ |

**分阶段（已冻结）**：Phase 0.5 **每个能力只做 1 个来源家族**（如 A1 车往返/易位权、A2 提案链、A3 mate-in-2、B1 分布式权威、B2 peer team），每个能力 4–10 题；Go 后再按能力扩到 3 个，再到 10–15 个。Pilot 阶段不追求独立样本量，也不用于总体排名；它只验证管线与信号。

### 6.2 反事实与联合世界

**A1/A2 反事实对**：

- 同一 pair 的后缀字节相同；
- 终点棋子占位相同；
- 公开首包相同；
- 真值至少一个字段不同；
- 去掉关键早期事件后公开输入不可区分；
- 改关键早期事件后真值改变；
- 关键字段的依赖距离可计算（事件 id 到查询的距离）。

**B1 联合世界**：

- 协调者看到的公开输入相同；
- 档案员输入相同或仅权威登记不同；
- 最终答案不同；
- 必要角色/证据链可计算；
- `centralized_raw_equal_info` 的信息集等于所有角色视图的并集；
- `centralized_canonical` 只作 oracle，单独标注。

**A3 分支世界**：

- 每个防守分支的父/兄弟会话隔离；
- 裁判实际进入的分支可重放；
- 计划表与实际执行分离；
- 有益修订/有害退化由裁判规则判定，不靠主观感受。

### 6.3 难度校准

1. 先用 3 个不同强度模型跑 20–30 题/能力 × 2 次；
2. 记录通过率、首错、成本；
3. 保留通过率 0.1–0.9 的题；
4. 删除负区分/零区分题；
5. 天花板题只留作 sanity check，不进入主结果；
6. 估计 IRT 2PL 的 difficulty/discrimination（样本足够时），或至少 item-total correlation；
7. 校准后再扩来源和题量。

**注意**：结构层级（L1–L4）不是经验难度；报告时写“结构规模”，另报实测难度。

### 6.4 划分与污染控制

- 以来源关联图的连通分量为单位分 dev/test；同一模板、同一世界组、同一镜像不能跨 split。
- 公开 dev 集；测试集私有；测试集通过服务端或加密发布。
- 生成器种子、私有参数、答案不进公开仓库。
- 加 canary 字符串；记录发布日期、暴露日志、版本化 manifest。
- 公开题库明确“已暴露，不能当测试集”。
- 测试集用 **held-out 生成器 + 私有参数 + 人工审计**；通过服务端评分，只返回分数/错误分类，不返回答案；不只换种子。

### 6.5 人工审计

- 每题至少 2 名评审：题面清晰度、答案唯一性、构念相关性、可解性、可接受替代答案。
- 记录分歧与仲裁；主观项（计划质量、通信质量）才用 LLM 辅助，且必须与人工标签对齐。
- 数据卡记录：来源、许可、生成模板、世界/干预、依赖距离、必要证据、预算见证、首次暴露日期、使用过的实验。

### 6.6 样本量与功效

- **Phase 0.5 pilot**：五个能力各 1 个来源家族 × 4–10 题 × 2 模型 × 1–2 次；只做 go/no-go，不做总体推断。
- **Go 后**：每个能力 100–200 个独立母题；每个系统 3–5 次重复。
- **Track C capstone**：Phase 3.5 先 1 个来源家族 × 4–6 个案例；Go 后 10–20 个案例、2–3 个来源家族；不用于主排行榜。
- 配对设计：同一题/同一 pair 下比较条件；按来源家族 cluster。
- 先做功效模拟，再跑主矩阵；不要先跑再补统计。
- 报告效应量与 95% CI，不只报 p 值。

---

## 7. 指标

### 7.1 指标原则

- 不报一个不透明总分；先分能力、分字段、分条件，再谈聚合。
- 格式/预算/传输错误单列，不能混进能力分。
- 每个指标必须能被裁判程序重算。
- 每个指标都要有“下界/上界/随机”参照。

### 7.2 Track A 指标

| 子赛道 | 主指标 | 次指标 | 诊断 |
|---|---|---|---|
| A1 Context | 整局精确率 | 占据格、空格、权利、行棋方、版本 | 成对判别率、首错、压缩曲线、token |
| A2 Event | 事件状态准确率 | 非法采纳 P/R、链准确、状态 | 首错事件、协议错误 |
| A3 Planning | 首着获胜率、计划完整正确率 | 执行成功、履约、修订质量 | 分支数、调用、字节、超时 |

**成对判别率**：

```text
paired_discrimination = 在真值不同的 pair 中，两个世界都答对且答案确实不同的比例
```

它直接检验“是否使用了早期历史”，比总体准确率更抗空格稀释。报告时同时给 chance-corrected 版本与 per-field 版本。

**压缩曲线**：note budget 25/50/75/100% 无损见证下的整局精确/关键字段准确；找拐点，不只看单点。

### 7.3 Track B 指标

| 子赛道 | 主指标 | 次指标 | 诊断 |
|---|---|---|---|
| B1 Orchestration | 事实准确率、证据 F1 | 最小见证集、弃答校准 | 交换次数/字节、角色覆盖、冗余、鲁棒性 |
| B2 Team | 团队通过率 | 每角色正确、共识正确、通信成本 | 冗余、错误传播、掉线鲁棒 |

**证据评分**：

```text
precision = 被引且权威且与答案相关的 ID / 全部被引 ID
recall    = 被引且权威且必要的 ID / 必要 ID
minimal   = 是否覆盖任一预计算最小见证集（每题 1–3 个）
field_map = 每个关键字段 → 证据 ID 的映射是否完整
```

过度引用、无关引用要扣分；只列 registry 不能通过 minimal 检查。

**弃答校准**：在信息不足条件下正确弃答；在信息充分条件下不过度弃答。报告 risk–coverage 或 AUROC。

### 7.4 系统级指标

- `pass^k`：同题重复 k 次全对的比例；
- 每次成功成本：token、调用、字节、wall-clock、货币；
- 失败类别分布；
- 传输/预算/协议错误率；
- 模型版本/日期/解码参数。

### 7.5 聚合

如果排行榜需要一个标量：

- 预注册权重；
- 只聚合同一赛道内、同一预算下的主指标；
- 附敏感性分析（不同权重/不同预算）；
- 同时公布所有子指标；
- 不把 Track A 与 Track B 合并。

### 7.6 Track C 指标

| 检查点 | 主指标 |
|---|---|
| C1 Context | 整局/关键字段精确 |
| C2 Event/version | event_status、链、状态 |
| C3 Planning | plan_quality、execution、commitment、revision |
| C4 Coordination | fact、evidence P/R、minimal、通信成本 |
| C5 Final | 终答精确、证据覆盖 |

输出 C1–C5 的 checkpoint profile；不报单一总分。检查点之间要记录“前一个错误是否污染后一个”，不能只报最终通过。

---

## 8. 基线

### 8.1 Track A 基线

| # | 基线 | 信息 | 算力 | 用途 |
|---|---|---|---|---|
| 1 | Random / format-only | 题面 | 1 次 | 下界；格式合规但语义随机 |
| 2 | Recent-only | 最近 k 事件 | 1 次 | 捷径检测 |
| 3 | No-memory | 当前事件 | 1 次 | 记忆下界 |
| 4 | Scripted memory | 全历史 + 规则化笔记 | 固定 | 检验“简单工程能否解决” |
| 5 | Bare | 全历史 | 1 次/请求 | 模型裸能力 |
| 6 | Reference baseline | 全历史 + 自笔记 | 固定四阶段 | 可复现结构化基线 |
| 7 | smolagents / AutoGen | 全历史 + SDK 状态 | 1–3 / 2 次 | 框架基线 |
| 8 | Tool-allowed | 全历史 + 代码/引擎 | 匹配 | 诊断上界；不进主分 |
| 9 | Gold state / gold memory | 裁判真值 | 0 | 上界；不是参评者 |
| 10 | Oracle | 裁判程序解 | 0 | 上界 |

### 8.2 Track B 基线

| # | 基线 | 信息 | 算力 | 用途 |
|---|---|---|---|---|
| 1 | Fixed_necessary | 目录 + 必要角色 | 匹配 | 固定路由 |
| 2 | Fixed_broadcast | 目录 + 所有角色 | 更多 | 广播；不能当固定路由 |
| 3 | Centralized_raw_equal_info | 全部原始视图 | 单 agent | **等信息集中基线** |
| 4 | Centralized_raw_equal_token | 检索预算内自选视图 | 等 token | **等 token 集中基线** |
| 5 | Repeated-review | 全部信息 + k 次复核 | 等 token/等调用 | **multi-agent 关键对照** |
| 6 | No_communication | 公开 opening | 单 agent | 信息不足诊断 |
| 7 | Coordinator + scripted workers | 分片 | 低 | **B1 主条件** |
| 8 | Coordinator + model workers | 分片 | 高 | B1 诊断（真实多 agent 噪声） |
| 9 | Peer team / debate | 分片/共享 | 匹配 | 团队主条件 |
| 10 | Independent + vote | 共享 | 等调用 | 自一致性基线 |
| 11 | Centralized_canonical / oracle | 权威真值 | 0 | 上界；单独标注 |
| 12 | Human expert | 题面 | — | 可解性/效度小样本 |

**必须报告**：每个基线的信息集、调用数、token、字节、成本。**必须做**：`autonomous` vs `centralized_raw_equal_info` vs `centralized_raw_equal_token` vs `repeated-review` 的比较；否则不能写“协作增益”。

### 8.3 Track C 基线

| # | 基线 | 信息/算力 | 用途 |
|---|---|---|---|
| 1 | Oracle/scripted memory | 全历史/真值 | 上界/管线 |
| 2 | No-memory / recent-only | 当前/最近 k | 下界 |
| 3 | Centralized_raw_equal_info | 全部原始视图 | 等信息单 agent |
| 4 | Matched_solo | 全部信息 + 等 token | 等资源对照 |
| 5 | Repeated-review | 等 token/等调用 | 多花算力对照 |
| 6 | B1 scripted coordinator | 分片 + 脚本 worker | 协作检查点 |

Track C 必须与分块基线使用同一模型/预算；否则整合题差值不可解释。

---

## 9. 实验协议

### Phase −1：范围冻结（零模型调用）

决定：

- 论文数量：一篇（已定）；不再作为开放决策；
- 主能力优先级（context + planning vs context + orchestration）；
- 是否做 tool-allowed 对照；
- 是否做 arena / non-chess transfer（备选）；
- 模型家族/版本/预算：**改为开跑前由 owner 给出**（§0.4）；Phase −1 不再冻结具体模型；
- 许可与数据来源。

**退出条件**：一页 scope 文档。

### Phase 0：离线裁判与数据审计（零模型调用）

- 规则回放、终局合法性、非法采纳原子拒绝；
- 反事实对/联合世界审计；
- 预算可行性：无损见证字节、最小调用界、分支数、最大响应；
- 评分单测：每类错误可单独识别；
- 泄漏检查：公开包不含答案/私有视图/种子；
- 协议文本审计：无断句错误、无自相矛盾。

**退出条件**：全绿；每个 case 有 audit 记录。

### Phase 0.5：横向薄切片（能力全铺开，来源各 1 个）

- 只做 §0.2 的 pilot：A1/A2/A3/B1/B2 各 1 个来源家族；每个能力 4–10 题；2 个裸模型（不同家族，由 owner 给出，§0.4）；1–2 次。
- 条件：按能力取最小集——A1 `stream/summary@50%/gold_state/no_memory`；A2 加 `invalid_adopt_probe`；A3 `full/plan_only/execute_only`；B1 `autonomous/centralized_raw_equal_info/no_communication`；B2 `peer team vs matched solo`。
- 目的：验证五条能力路径的裁判/探针/评分/预算/无泄漏；每个能力至少看到一次可解释行为。
- **Go**：五个能力端到端跑通；离线全绿；无协议/预算/传输错误；每个能力至少一个条件不出现全 0/全满；失败可归因；两个模型方向一致。
- **No-Go**：先修该能力路径，不扩来源。
- 产物：pilot 报告 + 失败清单 + 每个能力是否扩到 3 → 10–15 来源的决议。

### Phase 1：下界与捷径

- Random、format-only、recent-only、no-memory、scripted-memory；
- 检查下界是否符合预期；scripted-memory 若饱和，回去调难度/预算。

### Phase 2：难度校准

- 3 个不同强度的裸模型（由 owner 给出，§0.4）× 20–30 题/能力 × 2 次（先导）；主实验 100–200 题/能力；
- 条件先用 `stream` 与 `summary@budget`；
- 看通过率分布、区分度、天花板/地板、首错、成本。

### Phase 3：主比较

- 冻结 test；
- Track A：bare、reference、scripted、frameworks、tool-allowed 对照；
- Track B：coordinator–workers、peer team、debate、centralized_raw_equal_info、centralized_raw_equal_token、repeated-review、fixed_necessary、no_communication；
- 3–5 次重复；等 token/等调用两条曲线；
- 记录成本、失败、传输。

### Phase 3.5：Integration capstone

- 前提：A1/A2/A3/B1 已校准，且各自的评分稳定。
- 规模：1 个来源家族 × 4–6 个案例。
- 条件：`integration_full` + `history_removed` / `note_removed` / `communication_removed` / `planning_given` / `gold_checkpoints` / `matched_solo`。
- 输出：C1–C5 检查点剖面、终答、证据、成本；不报单一总分。
- **Go**：检查点能独立评分；至少一个检查点非饱和；消融能改变对应检查点；系统级错误能归因到具体检查点；成本可控。
- **No-Go**：只能报最终分；检查点互相污染；长度/成本不可控。

### Phase 4：消融与鲁棒性

| 消融 | 预期 | 用途 |
|---|---|---|
| 删除早期关键历史 | 只在依赖题下降 | 证明历史依赖 |
| 等长无关填充 | 不下降或下降较少 | 区分长度与相关性 |
| note budget 扫描 | 拐点后下降 | 证明压缩压力 |
| 去掉笔记/重置 | 下降 | 证明记忆干预 |
| 去掉通信 | 弃答增加/事实下降 | 证明信息切分 |
| 替换权威登记 | 证据/事实下降 | 证明权威依赖 |
| 证据消融 | 引用/答案改变 | 证明真正依赖证据 |
| 角色掉线/消息丢失 | 鲁棒性差异 | 证明协作鲁棒 |
| 等 token 单 agent 复核 | 缩小或消除协作差 | 排除多花算力 |
| gold_state | 状态题接近满分 | 排除纯棋力 |

### Phase 5：外部效度（备选）

- 非棋迁移（2 领域 × 30–60 题）；
- 与 LongMemEval-V2、MemoryAgentBench、PlanBench、MultiAgentBench、τ² 的相关；
- 小样本人类基线；
- 只在核心已有区分度时做。

### Phase 6：发布

- 公开 dev、裁判、协议、基线、结果、数据卡、许可、canary；
- 私有 test、私有种子、官方评测服务；
- 分赛道排行榜；不合并 Track A/B；
- 维护版本、日期、模型快照、已知问题。

### 统计

- 单位：来源家族/母题；世界/探针/消息不是独立样本。
- 配对：McNemar；连续：paired bootstrap/Wilcoxon。
- 区间：按来源家族 cluster bootstrap。
- 模型：混合效应 logistic 回归；报告效应量。
- 题目质量：item-total correlation 为主；IRT 2PL 仅探索性（样本足够时）。
- 聚类数 <20：wild cluster bootstrap 或 Bayesian hierarchical model；普通 cluster bootstrap 只作参考。
- 可靠性：pass^k、ICC。
- 多重比较：预注册主指标；其余 Holm/BH。
- 功效：先模拟。

### 停止条件

- Track A 在目标层级饱和且无法通过依赖/压缩拉出区分度 → 停，改任务；
- Track B 在等资源下无差异 → 不写“协作增益”，改诊断报告；
- 预算/成本超出可承受范围 → 缩小矩阵，先做 2 个能力；
- 数据/评分不可靠 → 停，不跑主实验。

---

## 10. 效度证据

不要用“很难”证明 benchmark 有能力；用一组可核对的效度证据。

| 效度 | 要证明什么 | 具体证据 | 失败信号 |
|---|---|---|---|
| 区分度 | 不同系统/模型分数不同，且不是噪声 | 系统 × 能力表有跨度；item discrimination > 0；非全 0/全满 | 所有系统同分；强模型全对 |
| 难度 | 题目覆盖目标区间 | 通过率 0.1–0.9；IRT difficulty 分散 | 地板/天花板 |
| 信度 | 重复跑稳定 | pass^k、ICC、重复方差小于系统差异 | 重复差异大于系统差异 |
| 内容效度 | 题目覆盖构念 | 专家审阅；构念–题型映射；人工可解性 | 只测格式/棋规 |
| 构念效度 | 条件确实操纵目标因素 | 删历史/删笔记/删通信/换权威/等长填充对照 | 差异由长度/调用解释 |
| 收敛效度 | 与相关 benchmark 合理相关 | 与长上下文/记忆/规划/多 agent 基准的相关 | 相关接近 0 或 1 |
| 区分效度 | 不是棋力/格式 | gold_state、format-only、纯棋力基线 | gold_state 也错；格式解释大部分方差 |
| 外部效度 | 跨域/跨人群 | 非棋迁移（备选）；人类基线；跨模型家族 | 只在棋上有效；只对一个模型有效 |
| 公平性 | 信息/算力匹配 | 等 token/等调用；预算表；通信成本 | 多 agent 只是多采样 |
| 可复现 | 别人能重跑 | 冻结版本、确定性裁判、种子、成本、容器 | 结果依赖未记录配置 |
| 抗污染 | 测试集未暴露 | 私有 test、canary、暴露日志、日期戳 | 公开题库当测试集 |
| 有用性 | 错误可归因 | 错误分类、案例、首错、计划/执行分离 | 只有总分，没有失败解释 |

**建议的主结果图**：

1. Track A：系统 × 能力热力图；成对判别率；压缩曲线；首错分布。
2. Track A：计划质量 vs 执行成功散点；有益/有害修订分类。
3. Track B：autonomous vs centralized_raw_equal_info vs centralized_raw_equal_token vs repeated-review 的等资源差值。
4. Track B：证据 P/R、弃答校准、通信成本。
5. 全局：准确率–成本 Pareto；错误分类堆叠。
6. 备选：跨域迁移/arena（只作附录）。

**不能用来证明能力的**：

- 单个强模型的 4/4、6/6；
- 消息数/探针数当样本量；
- gold 条件的分数；
- 不做等资源对照的 multi-agent 差值；
- 公开 dev 集上的高分；
- 只看胜率、不看非法/截断/预算。

---

## 11. Related work 与 novelty

### 11.1 最接近的工作

| 工作 | 设置 | 与 BlindChess2 的重叠 | 区别 |
|---|---|---|---|
| ChessArena（arXiv:2509.24239） | 四模式对弈；Blindfold 多轮历史；棋盘重建 | 盲棋、多轮、状态重建 | 主要评 LLM 对弈/战略推理；BlindChess2 用反事实世界隔离历史依赖，并把记忆/协作作为系统干预 |
| ChessBench（arXiv:2402.04494） | 千万棋局、Stockfish 标注；动作/价值预测 | 棋类规划、可执行真值 | 不是持续对话 episode；不是多 agent |
| Chess-World-Model（arXiv:2605.30100） | 每个前缀预测状态标签；历史权利 | 精确状态跟踪 | 不测提案/版本、交接、协作、资源匹配 |
| Chessmark（2026，社区项目） | 长时程棋类 agent harness；摘要；可查棋盘/合法步 | 持久轨迹、摘要、合法性 | 允许查棋盘；BlindChess2 主赛道禁止真值恢复 |
| XiangqiBench（arXiv:2610.02425） | 受限观察、闭环执行、重复可靠性 | 受限观察、闭环执行 | BlindChess2 加事前条件表 + 分支履约/修订 + 历史反事实 |
| State Tracking（arXiv:2102.13249） | 棋步训练 LM，测棋子追踪 | 棋类状态跟踪 | 训练/架构研究；BlindChess2 评系统与策略 |
| MemoryAgentBench（arXiv:2507.05257） | 增量多轮、上下文/RAG/外部记忆 | 记忆支持行动、冲突处理 | 通用资料记忆；BlindChess2 有可执行真值与后续行动 |
| LongMemEval-V2（arXiv:2605.12493） | 环境经验、动态状态、证据压缩 | 动态状态、证据 | 不是棋类；无条件计划/合法性 |
| MemoryArena（arXiv:2602.16313） | 多会话、记忆+行动 | “记忆+行动”已有先例 | BlindChess2 的差异是可干预历史反事实与证据链 |
| PACE（arXiv:2606.24606） | 动态记忆 + 多 agent；方法论 | 等资源对照、动态 benchmark | **方法论竞争**；BlindChess2 必须实现等资源对照 |
| MultiAgentBench（arXiv:2503.01935） | 多 agent 协作/竞争；图结构 | 多 agent 评测 | 不是棋类；无可执行状态真值 |
| BattleAgentBench（arXiv:2504.04395） | 合作/竞争/混合 | 多 agent 协作/竞争 | 同上 |
| MAST（arXiv:2503.13657） | 多 agent 失败分类 | 失败归因 | 可映射到 BlindChess2 错误分类 |
| SOTOPIA-TOM（arXiv:2603.00113） | 信息不对称社交任务 | 信息不对称协作 | 自然语言社交；BlindChess2 用规则真值 |
| τ-bench / τ²（arXiv:2406.12045 / 2506.07982） | 工具-用户交互；pass^k；双控制 | 终点真值、可靠性、通信/推理分离 | 不是棋类；BlindChess2 的状态干预更细 |
| AgentBench / WebArena / GAIA | 通用 agent 环境 | 完整 agent 评测 | BlindChess2 是受限文字诊断 |
| PlanBench / Natural Plan / TravelPlanner / TheAgentCompany / METR | 规划/长时程 | 长期规划、执行、成本 | BlindChess2 当前规划短；A3 需加长时程，否则不能主张长期规划 |

### 11.2 可以主张/不能主张

**不能主张**：

- 首个盲棋 benchmark；
- 首个棋类 agent benchmark；
- 首次把记忆与行动结合；
- 首次研究多 agent 协作/信息不对称；
- 已证明能测通用 agent 能力。

**可以主张（需实验支持）**：

1. **反事实历史干预**：同后缀、同终点占位，只改早期历史权利/有效提案/来源权威；可配对诊断。
2. **事件代数 + 证据链**：既评状态，也评“是否真正依赖证据、是否会在信息不足时弃答”。
3. **等资源系统比较**：同一模型、同一信息、同一 token/调用预算下比较单 agent、记忆、协调者-工作者、团队、重复复核。
4. **可归因的失败分类**：状态/事件/计划/执行/证据/协作/预算/传输逐层定位。

### 11.3 非棋迁移的定位

据本轮检索，主流棋类 benchmark 没有把“非棋迁移”作为任务族。最接近的是：

- ChessArena 的棋类训练向 coding/数学/逻辑迁移（训练迁移，不是任务族）；
- LLM CHESS 的外部相关性（仍只在棋内，公开评审批评外部效度有限）；
- TextArena/GAMEBoT 的多游戏集合（不是非棋自然任务）。

因此非棋迁移在方法上有一定新颖性，但它是**效度支持**，不是主贡献。BlindChess2 把它放在备选：2 领域 × 30–60 题，独立报告，不进主分；预算不够就写 future work。

---

## 12. 论文策略

### 12.1 论文数量：一篇（已决定）

决定：**一篇**。Track A、Track B 与 Track C capstone 放在同一篇论文里，分表、分结论；不拆成两篇。

- 论文主线：反事实历史诊断 + 等资源系统比较；Track A 与 Track B 是同一主线的两个系统层级。
- Phase 2 后的 go/no-go 只决定**主结果顺序与篇幅**，不决定是否拆论文。
- 如果某一赛道没有区分度：作为负结果、附录或扩展讨论；论文仍然是一篇。
- 如果两条赛道都失败：论文改为“设计、负结果与效度分析”，不硬写能力结论。

### 12.2 标题与贡献

标题方向：

> **BlindChess2: A Two-Track Diagnostic with an Integration Capstone for History-Dependent State, Conditional Planning, and Evidence-Grounded Multi-Agent Coordination**

贡献写三条主贡献 + 一条整合补充：

1. 可执行规则真值下的反事实历史诊断协议；
2. 等信息/等算力的单/多 agent 对照方法；
3. 对当前系统失败位置的实证归因（不是排行榜）；
4. 一个 checkpoint-based integration capstone，用于系统级整合与错误传播诊断（不进主榜）。

### 12.3 章节结构

1. Introduction：问题、动机、贡献、非主张。
2. Related work：棋类 testbed、记忆、规划、multi-agent、benchmark methodology。
3. Task formulation：POMDP、事件代数、信息集、条件、评分。
4. Benchmark construction：来源、反事实、校准、split、污染控制、数据卡。
5. Track A：A1/A2/A3 协议与指标。
6. Track B：B1/B2 协议与指标。
6.5. Track C：Integration capstone（单独一节，不进主表）。
7. Experiments：主结果、条件/消融、等资源对照、成本、错误分析。
8. Validity：构念/内容/收敛/区分/外部/信度/公平/污染。
9. Limitations & ethics：棋类域、工具禁令、成本、许可、模型版本。
10. Release & maintenance。
11. Conclusion。

### 12.4 预期表/图

| 编号 | 内容 | 作用 |
|---|---|---|
| Table 1 | Track A/B 任务 × 条件 × 指标 | 设计总览 |
| Table 2 | Track A 系统 × 能力主结果 + CI | 主结果 |
| Table 3 | Track B 等资源对照 | 核心贡献 |
| Table 4 | 错误分类 × 系统 | 归因 |
| Table 5 | Related work 对照 | 定位 |
| Table 6 | Track C C1–C5 checkpoint profile | 整合/错误传播 |
| Figure 1 | 协议/数据流 | 可读性 |
| Figure 2 | 难度–区分度 | 题目质量 |
| Figure 3 | 准确率–成本 Pareto | 实用性 |
| Figure 4 | 条件消融 | 构念效度 |
| Figure 5 | 成对判别率/压缩曲线 | 核心新指标 |
| Figure 6 | 跨域迁移（备选） | 外部效度 |
| Figure 7 | Track C 消融前后 profile | 整合归因 |

### 12.5 最低可发表包

如果预算有限，优先保证：

1. Track A 一个能力做到非饱和 + 有区分度 + 成对判别率；
2. Track A planning 做到计划/执行分离；
3. Track B 一个协作对照做到等资源；
4. 完整的数据卡、审计、成本、失败记录；
5. Track C capstone 不是最低包必需；如果做，必须有 C1–C5 检查点和消融，否则降为案例研究；
6. 非棋迁移/arena 可以没有。

不要为了“两条赛道都全”而把每条都做得很浅。

---

## 13. 路线图与验收

### P0：方案与离线审计（零模型调用）

| # | 工作 | 验收 |
|---|---|---|
| 1 | 冻结 Track A/B 范围与主指标 | 一页 scope；预注册 |
| 2 | 写协议文本/条件/评分规则 | 无断句错误、无自相矛盾 |
| 3 | 反事实对/联合世界审计 | 同后缀/同终点/同首包；真值不同 |
| 4 | 预算可行性 | 见证/调用界/分支/响应字节 |
| 5 | 评分单测设计 | 每类错误可单独识别 |
| 6 | 泄漏检查 | 公开包无答案/私有视图/种子 |
| 7 | 私有 test 方案 | dev/test 来源图不连通；canary |

### P0.5：横向薄切片 pilot（能力全铺开，来源各 1 个）

| # | 工作 | 验收 |
|---|---|---|
| 7a | 五个能力各 1 个来源家族 × 4–10 题 | 离线审计全绿；无格式/预算/传输错误 |
| 7b | 2 模型 × 1–2 次 | 至少一个条件非饱和；成对判别率有信号 |
| 7c | Go/No-Go 决议 | 决定是否扩到 3 → 10–15 来源 |

### P1：校准与先导

| # | 工作 | 验收 |
|---|---|---|
| 8 | 3 模型 × 20–30 题/能力 × 2 次（扩来源后） | 通过率/区分度/首错 |
| 9 | 下界基线 | 不饱和；符合预期 |
| 10 | Track A 压缩拐点 | 至少一个能力出现拐点 |
| 11 | Track B 等资源先导 | autonomous vs centralized_raw_equal_info vs centralized_raw_equal_token vs repeated-review 有区间 |
| 12 | 人工审计 | 2 名评审/题；分歧记录 |

### P2：主实验

| # | 工作 | 验收 |
|---|---|---|
| 13 | 冻结 test；6–10 系统 × 3–5 次 | 主表 + CI |
| 14 | 消融矩阵 | Phase 4 表 |
| 15 | 成本/许可/隔离 | 数据卡、成本表、许可声明 |
| 16 | 排行榜/提交协议 | 分赛道、分能力、分预算 |

### P2.5：Integration capstone

| # | 工作 | 验收 |
|---|---|---|
| 17a | 1 来源 × 4–6 案例 | C1–C5 可独立评分 |
| 17b | 消融条件 | 对应检查点变化 |
| 17c | 与 matched_solo 等资源 | 可解释差值 |

### P3：备选

| # | 工作 | 验收 |
|---|---|---|
| 17 | Arena 自对弈/交叉对弈 | 非法/截断/预算分列；不作主分 |
| 18 | 非棋迁移 | 2 领域 × 30–60 题；只作效度 |

---

## 14. 附录

### 14.1 条件命名

```text
A1: stream | packed | short | summary@B | handoff@B | gold_state | gold_memory | no_memory | recent_only
A2: 同 A1 + invalid_adopt_probe
A3: full | plan_only | execute_only | given_plan | summary@B | handoff@B | long_background | revision
B1: autonomous | fixed_necessary | fixed_broadcast | centralized_raw_equal_info | centralized_raw_equal_token | centralized_canonical
    | no_communication | handoff@B | adversarial | dropout
B2: shared_info | partitioned_info | communication@B | specialized_roles | matched_solo | matched_review | dropout
C: integration_full | history_removed | note_removed | communication_removed | planning_given | gold_checkpoints | matched_solo
Backup: arena_self | arena_cross | transfer_nonchess
```

### 14.2 结果记录最小字段

```json
{
  "episode": "...",
  "case": "...",
  "track": "A|B",
  "subtrack": "context|event|planning|orchestration|team",
  "condition": "...",
  "system": "...",
  "model": {"name": "...", "version": "...", "date": "..."},
  "budget": {"max_calls": 0, "max_tokens": 0, "note_bytes": 0, "message_bytes": 0},
  "usage": {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": null},
  "metrics": {
    "format_valid": true,
    "exact_state": false,
    "occupied_accuracy": 0.0,
    "empty_accuracy": 0.0,
    "rights_accuracy": 0.0,
    "paired_discrimination": null,
    "first_error": null,
    "event_status_accuracy": null,
    "invalid_adopt_precision": null,
    "plan_quality": null,
    "execution_success": null,
    "commitment_honored": null,
    "revision_quality": null,
    "fact_accuracy": null,
    "evidence_precision": null,
    "evidence_recall": null,
    "minimal_evidence": null,
    "abstention_calibration": null,
    "communication_bytes": 0,
    "team_pass": null
  },
  "status": "completed|budget|protocol|transport|infra",
  "failure_labels": [],
  "source_family": "...",
  "pair_id": "...",
  "split": "dev|test"
}
```

### 14.3 接手检查清单

- [ ] 每个条件的信息集写清楚了吗？
- [ ] 每个指标能被程序重算吗？
- [ ] 每个 pair 的后缀/终点/公开首包真的相同吗？
- [ ] 去掉关键证据后答案会变吗？
- [ ] 多 agent 与单 agent 的 token/调用匹配了吗？
- [ ] gold 条件是否明确标注为上界？
- [ ] 测试集是否真的未公开？
- [ ] 预算/失败/成本是否单列？
- [ ] 结论是否超出了 text-only 赛道？
- [ ] 是否还在用“首个/首次/已证明”这类词？

---

更新记录：BlindChess2 v2.0 草案，基于 BlindChess 审查稿与 Track A/Track B 讨论整理；Entry 0007 加入 Track C；Entry 0011 新增 §0.3 实现对应表（无设计变更）；Entry 0013 新增 §0.4 模型与两段式实验；Entry 0014 补充同底座桥接、四层测试矩阵、reference/eval agent 澄清（方案变更）。至今未运行任何真实模型。
