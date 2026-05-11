# Agent 系统内部机制说明

## 1. 总概述

![Agent 总展示图](pictures/p1.png)

当前 Agent 是一个“角色对话驱动的知识闭环系统”，核心目标是把多轮对话变成可检索、可更新、可展示的结构化知识。

系统主链路如下：

1. 角色设定作为初始知识来源。
2. 每轮回复前进行记忆检索增强。
3. 每轮回复后抽取新知识并更新图谱。
4. 图谱状态实时同步到前端 Web 可视化。

系统边界：当前实现只维护与主角色连通的知识子图，不追求开放世界知识覆盖。

从系统行为上看，它由四条并行能力共同支撑：

1. 会话编排能力：确保每一轮都按固定流程执行，不因上下文变化而丢步骤。
2. 记忆检索能力：把历史知识在当前问题下语义召回，减少“前后矛盾”。
3. 建图更新能力：把对话中的新事实做过滤后入图，避免图谱失控增长。
4. 前端可观测能力：把后端知识状态持续映射成图谱，支持实时查看结构变化。


| 能力 | 主要模块 | 输出结果 |
|---|---|---|
| 会话编排 | agents/role_play_agent.py、app_langchain.py | 每轮流程稳定执行 |
| 记忆检索 | core/memory_manager.py | 检索增强上下文 |
| 建图更新 | workflows/knowledge_extractor.py、workflows/graph_manager.py | 增量知识图 |
| 前端可观测 | app_langchain.py、templates/index.html | 可交互图谱展示 |


代码定位速览：

- 网关入口与 API 路由：[app_langchain.py](app_langchain.py#L1)（负责对外接口编排、会话实例管理）
- 单会话主控制器：[agents/role_play_agent.py](agents/role_play_agent.py#L16)（负责单轮执行、状态推进与持久化回写）
- 记忆管理：[core/memory_manager.py](core/memory_manager.py#L6)（负责向量记忆写入、检索和会话隔离）
- 图状态持久化：[core/graph_state_manager.py](core/graph_state_manager.py#L10)（负责图状态与对话历史落盘/恢复）
- 回复生成：[workflows/response_generator.py](workflows/response_generator.py#L8)（负责提示词拼装、模型调用与回复解析）
- 三元组抽取：[workflows/knowledge_extractor.py](workflows/knowledge_extractor.py#L7)（负责候选知识抽取与近重过滤）
- 图结构更新：[workflows/graph_manager.py](workflows/graph_manager.py#L5)（负责节点/边更新、连通性约束与去重）
- 前端图谱渲染：[templates/index.html](templates/index.html#L1261)（负责拉取数据并可视化交互展示）

---

## 2. 各模块板块内容


| 模块 | 输入 | 核心职责 | 输出 |
|---|---|---|---|
| app_langchain.py | HTTP 请求、session_id | 路由分发、会话实例池管理、格式转换 | API 响应、前端可读图数据 |
| agents/role_play_agent.py | 当前用户输入、历史状态 | 驱动单轮流程（生成 -> 更新）、协调记忆和图谱 | agent 回复、更新后的 GraphState |
| core/memory_manager.py | 三元组文本、检索 query | 向量记忆写入与召回 | 相关记忆片段 |
| workflows/* | 对话片段、候选三元组 | 回复生成、知识抽取、图结构更新 | 结构化知识与回复内容 |
| templates/index.html | 图谱 API 数据 | 节点边转换、渲染和交互 | 实时知识图可视化 |

### 2.1 网关与会话编排

网关层负责请求路由，会话编排层负责单会话的完整执行。

- 网关层：app_langchain.py
  - 负责会话路由与 API 编排。
  - 管理内存中的 agents[session_id] 实例池。
  - 对外提供角色创建、聊天、图谱读取、会话恢复等入口。

- 会话编排层：agents/role_play_agent.py
  - 单会话主控制器。
  - 维护 GraphState。
  - 通过 LangGraph 固定两阶段流程：generate_response -> update_knowledge。


会话生命周期可以进一步细分为三个动作：

1. 创建动作：创建代理对象并决定是加载旧状态还是初始化新状态。
2. 交互动作：执行一轮完整工作流并回写状态。
3. 恢复动作：在无内存实例时，通过持久化文件重建运行态。

代码定位：

- 创建角色 API：[app_langchain.py](app_langchain.py#L87)（新建 session，并决定是否初始化图谱）
- 聊天 API 入口：[app_langchain.py](app_langchain.py#L220)（接收用户消息并触发单轮工作流）
- 会话状态检查 API：[app_langchain.py](app_langchain.py#L370)（探测 session 是否可直接复用）
- 会话恢复 API：[app_langchain.py](app_langchain.py#L394)（从持久化状态重建内存态实例）
- 单轮处理主函数：[agents/role_play_agent.py](agents/role_play_agent.py#L374)（执行本轮输入处理到状态回写的完整链路）
- 工作流定义：[agents/role_play_agent.py](agents/role_play_agent.py#L181)（定义 generate_response -> update_knowledge 的固定顺序）



### 2.2 状态与记忆管理

系统采用三层记忆协同，而非单一记忆池。

三层记忆职责对比：

| 记忆层 | 数据形态 | 生命周期 | 主要用途 |
|---|---|---|---|
| 短期对话记忆 | 最近若干轮消息 | 进程内 | 保持上下文连续性 |
| 长期向量记忆 | 三元组文本 embedding | 跨轮、跨进程（依赖存储） | 语义召回历史事实 |
| 本地持久化记忆 | 图状态文件、历史 JSON | 跨进程 | 会话恢复与故障后延续 |

1. 短期对话记忆
- 结构：ConversationBufferWindowMemory(k=10)
- 内容：最近窗口问答
- 作用：保证对话连续性

2. 长期向量记忆
- 结构：mem0 + Qdrant，按 session_id 隔离 collection
- 内容：三元组文本化后的知识项
- 作用：回复前语义检索，补足短期窗口限制

3. 本地持久化记忆
- 图状态：graph_states/{session_id}_graph_state.pkl
- 对话历史：graph_states/{session_id}_conversation.json
- 作用：跨进程恢复与会话延续

4. 周期性压缩
- 每 10 轮触发一次摘要，压缩历史上下文，控制上下文长度增长


每轮对话中的调用顺序通常是：

1. 从向量记忆检索相关知识。
2. 与短期窗口消息拼装成增强输入。
3. 生成回复后写回短期窗口。
4. 抽取知识并写入向量记忆。
5. 将状态快照与历史消息落盘。


代码定位：

- 短期窗口初始化：[agents/role_play_agent.py](agents/role_play_agent.py#L87)（设置窗口长度与基础 memory 对象）
- 写入短期记忆：[agents/role_play_agent.py](agents/role_play_agent.py#L272)（把本轮问答写回窗口）
- 向量记忆配置：[core/memory_manager.py](core/memory_manager.py#L12)（按 session 隔离 collection 与 embedding 后端）
- 语义检索函数：[core/memory_manager.py](core/memory_manager.py#L115)（按 query 召回相关历史知识）
- 图状态保存/加载：[core/graph_state_manager.py](core/graph_state_manager.py#L19)（保障图结构可恢复）
- 对话历史保存/加载：[core/graph_state_manager.py](core/graph_state_manager.py#L74)（保障消息历史可恢复）
- 10 轮摘要触发：[agents/role_play_agent.py](agents/role_play_agent.py#L236)（控制上下文增长速度）
- 调用摘要模型：[workflows/response_generator.py](workflows/response_generator.py#L63)（把长历史压缩为摘要片段）



### 2.3 回复生成与知识图构建

回复生成采用“检索增强 + 角色约束”，知识更新采用“抽取后过滤再入图”。

- 回复生成
  - 输入拼装：系统提示词 + 检索上下文 + 当前问题
  - 输出解析：优先解析 `<think>...</think>`，拆分 reasoning 与角色回复

- 知识图构建
  - 初始建图：角色创建时从角色描述抽取候选三元组
  - 对话增量建图：每轮对话后抽取候选三元组
  - 过滤策略：语义近重过滤 + 主角色连通性过滤
  - 入图策略：节点分类、边去重、同步写入状态

该板块可以理解为“生成链”和“建图链”两条子流水线。

生成链：

1. 读取当前问题与历史状态。
2. 检索相关记忆并拼装增强输入。
3. 调用模型生成原始回复。
4. 解析 reasoning 与角色回复。

建图链：

1. 从当前轮对话抽取候选三元组。
2. 执行相似度过滤，避免语义重复写入。
3. 执行连通性过滤，保证知识围绕主角色。
4. 入向量记忆并同步更新图状态。


代码定位：

- 回复节点入口：[agents/role_play_agent.py](agents/role_play_agent.py#L196)
- 系统提示词构造：[workflows/response_generator.py](workflows/response_generator.py#L15)
- 增强用户消息构造：[workflows/response_generator.py](workflows/response_generator.py#L21)
- 模型调用：[workflows/response_generator.py](workflows/response_generator.py#L138)
- 回复解析：[workflows/response_generator.py](workflows/response_generator.py#L184)
- 初始建图主逻辑：[agents/role_play_agent.py](agents/role_play_agent.py#L119)
- 对话后更新入口：[agents/role_play_agent.py](agents/role_play_agent.py#L286)
- 当前轮三元组抽取：[workflows/knowledge_extractor.py](workflows/knowledge_extractor.py#L125)
- 近重检查：[workflows/knowledge_extractor.py](workflows/knowledge_extractor.py#L256)
- 连通性判断：[workflows/graph_manager.py](workflows/graph_manager.py#L77)
- 图状态同步写入：[workflows/graph_manager.py](workflows/graph_manager.py#L11)
- 边去重与节点分类：[workflows/graph_manager.py](workflows/graph_manager.py#L34)

关键约束说明：

1. 相似度阈值默认 0.8，目的是减少重复事实写入。
2. 连通性检查使用 DFS，确保新增知识能回到主角色节点。
3. 节点类型由 relation 推断，便于前端展示时区分语义层级。

---

## 3. 知识图如何呈现到前端 Web

这一部分是系统可观测性的核心，完整链路是：

后端图状态生成 -> 网关格式转换 -> 前端拉取 -> 前端渲染 -> 图谱刷新


### 3.1 后端：图状态生成与格式化

1. Agent 在会话中持续维护内部图状态（nodes、edges、character_name）。
2. 网关提供图谱读取 API。
3. 网关把内部结构转换成前端可视化字段。



后端格式化阶段建议保持三条原则：

1. 稳定主键：节点 id 在同一会话内应稳定，避免前端重复建点。
2. 容错字段：缺失关系名时提供默认 relation，避免前端渲染中断。
3. 前后兼容：新增字段不影响旧前端，旧字段不随意改名。


后端链路代码：

1. 读取当前图状态：[agents/role_play_agent.py](agents/role_play_agent.py#L474)
2. 图谱 API 出口：[app_langchain.py](app_langchain.py#L238)
3. 可视化格式转换：[app_langchain.py](app_langchain.py#L253)

在排查“前端无图但后端有数据”时，优先检查第 3 步是否把内部字段完整映射为前端字段。

### 3.2 前端：拉取、渲染与交互

1. 前端通过 loadKnowledgeGraph() 拉取图数据。
2. renderKnowledgeGraph() 将节点和边转成 vis DataSet。
3. 使用 vis.Network 完成图谱渲染。
4. 更新图统计信息作为实时反馈。

这一步在实现上通常可拆成 6 个子步骤：

1. 请求阶段：携带 session_id 调图谱 API。
2. 数据校验：判空、判类型、判关键字段（nodes/edges）。
3. 节点标准化：补 label、按 id 生成稳定颜色、设置大小/形状。
4. 边标准化：补 relation 文本、按关系着色、设置 smooth/arrow。
5. 网络实例化：创建或复用 vis.Network，并应用布局与物理参数。
6. 交互绑定：点击高亮、聚焦、fit、统计更新、错误提示。


前端链路代码：

1. 拉取图谱接口：[templates/index.html](templates/index.html#L1261)
2. 图谱渲染函数：[templates/index.html](templates/index.html#L1316)
3. vis-network 实例化：[templates/index.html](templates/index.html#L1530)
4. 统计更新函数：[templates/index.html](templates/index.html#L1565)

前端展示逻辑可以拆成 4 步：

1. 数据校验：如果 nodes 为空显示无数据提示。
2. 节点加工：按节点 id 做稳定配色，保证同节点颜色不漂移。
3. 边加工：按关系生成颜色并开启平滑曲线，减少重叠。
4. 图交互：支持点击、聚焦、布局稳定后 fit、自适应统计刷新。


因此，用户在 Web 上看到的不只是静态点线，而是可交互的会话知识网络。

### 3.3 图谱刷新触发点

图谱在以下时机刷新，因此前端展示的是动态图谱而非静态快照：

1. 角色创建完成后。
2. 单轮对话完成后。
3. 加载历史角色后。
4. 会话恢复后。
5. 手动点击刷新。

触发点代码：

- 创建角色后刷新：[templates/index.html](templates/index.html#L1188)
- 对话完成后刷新：[templates/index.html](templates/index.html#L1248)
- 加载历史角色后刷新：[templates/index.html](templates/index.html#L1102)
- 会话恢复后刷新：[templates/index.html](templates/index.html#L1933)







