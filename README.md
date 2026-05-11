# Agent 启动包

这个目录是从原始 `Langchain` 项目里整理出来的启动包，目标是把启动角色扮演 Agent 所需的核心代码集中到一个地方，方便部署、调试和交接。



## 1. 核心文档

本目录建议以三份文档协同使用：

| 文档 | 主要回答的问题 |
|---|---|
| `README.md` | 项目全貌、阅读顺序、入口命令 |
| `CLIENT_DEPLOYMENT_GUIDE.md` | 用户机器如何部署、依赖怎么核验 |
| `ARCHITECTURE_OVERVIEW.md` | 系统如何编排、记忆如何检索、知识图如何更新 |



---

## 2. 两份核心文档重点摘要

### 2.1 `CLIENT_DEPLOYMENT_GUIDE.md`（部署主文档）

重点内容：

1. 用户机器依赖：Python、Conda、Docker、Ollama、CUDA 驱动环境。
2. 外部服务准备：LLaMAFactory、Qdrant、DeepSeek API。
3. 可配置项：显卡号、端口、模型路径、仓库路径。
4. 启动顺序与部署检查单：确保“从空环境到可访问服务”闭环。

定位：部署、交付、迁移与环境核查的主说明文档。

### 2.2 `ARCHITECTURE_OVERVIEW.md`（机制主文档）

重点内容：

1. 会话编排：角色创建、单轮处理、会话恢复。
2. 记忆体系：短期窗口、长期向量记忆、本地持久化。
3. 知识图更新：三元组抽取、近重过滤、连通性过滤。
4. 前端可观测：图谱 API、渲染流程、刷新触发点。

定位：研发维护、问题定位与交接培训的主说明文档。

---

## 3. 最小启动入口（概览）

以下仅为快速入口，完整部署步骤与参数说明请以 `CLIENT_DEPLOYMENT_GUIDE.md` 为准。

```bash
cd /data4/prev_data4/intern/srtp/agent_bundle
./setup_conda_env.sh roleplay_agent
conda activate roleplay_agent
bash startup.sh web
```

如果需要多服务手动拉起、端口核验和模型路径替换，请直接执行 `CLIENT_DEPLOYMENT_GUIDE.md` 中对应章节。

---

## 4. 目录说明

- `app_langchain.py`：Flask 网关，提供角色创建、聊天、图谱读取等 API。
- `agents/`：Agent 主逻辑，核心文件为 `role_play_agent.py`。
- `core/`：状态模型、记忆管理、图状态持久化。
- `workflows/`：回复生成、知识抽取、图更新流程。
- `templates/`：前端页面模板与图谱展示逻辑。
- `graph_states/`：会话图状态与对话历史本地持久化目录。
- `qdrant_storage/`：Qdrant 本地数据挂载目录。
- `startup.sh`：统一启动脚本。


---


