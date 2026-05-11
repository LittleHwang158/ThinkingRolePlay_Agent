# 用户部署与环境准备说明

本文档用于交付给用户，说明本项目在用户机器上部署和启动时需要安装什么、准备什么环境，以及哪些配置需要根据用户本机情况修改。

## 1. 项目组成

当前交付包建议至少包含以下部分：

- `agent_bundle/`：角色扮演 Agent 主程序与前端入口。
- `LLaMA-Factory/`：模型 API 服务仓库，用于启动对话模型接口。
- `qdrant_storage/`：Qdrant 本地持久化目录。
- 模型权重目录：例如 `models/Qwen2.5-1.5B-Instruct-sft_trained`。

其中，`agent_bundle` 负责前端、Agent 逻辑、知识图谱更新和记忆检索；`LLaMA-Factory` 负责提供推理 API；`Qdrant` 负责向量数据库存储。

## 2. 用户需要安装的软件

### 2.1 系统基础依赖

用户机器至少需要以下基础软件：

- Linux 系统，推荐 Ubuntu 20.04 或更高版本。
- NVIDIA 显卡驱动。
- CUDA 运行环境，建议与用户机器上实际显卡驱动兼容。
- Python 3.9 及以上。
- Conda 或 Miniconda，用于创建独立 Python 环境。
- Docker，用于启动 Qdrant 容器。
- Ollama，用于 embedding 服务。

### 2.2 Python 依赖

`agent_bundle/requirements.txt` 中的核心依赖包括：

- `langchain`
- `langgraph`
- `pydantic`
- `requests`
- `openai`
- `numpy`
- `pandas`
- `qdrant-client`
- `mem0ai`
- `transformers`
- `torch`

用户需要在 `agent_bundle` 对应的 Python 环境中安装这些依赖。

### 2.3 模型与服务依赖

除了 Python 包，用户还需要准备以下服务：

- LLaMAFactory API 服务。
- Ollama 服务。
- Qdrant 服务。
- DeepSeek API 可用。

## 3. 用户需要准备的仓库和文件

### 3.1 必需仓库

用户机器上至少要有以下两个代码仓库：

1. 当前交付的 `agent_bundle`。
2. `LLaMA-Factory` 仓库。

如果用户没有现成的 `LLaMA-Factory`，需要先单独获取一份，并放到与 `agent_bundle` 同级的位置，或者按实际脚本配置修改路径。

### 3.2 必需模型文件

当前启动命令依赖这个模型目录：

- `models/Qwen2.5-1.5B-Instruct-sft_trained`

如果用户机器上的模型路径不同，需要修改启动脚本里的模型路径参数。

### 3.3 Qdrant 持久化目录

需要准备一个可写目录：

- `qdrant_storage/`

它会被 Docker 挂载为 Qdrant 的存储目录，用于保存向量数据库数据。

## 4. 推荐目录结构

建议用户侧目录结构类似下面这样：

```text
srtp/
├── agent_bundle/
├── LLaMA-Factory/
├── qdrant_storage/
└── models/
    └── Qwen2.5-1.5B-Instruct-sft_trained/
```

如果目录结构不同，也可以，只要把脚本中的路径改成用户本机实际路径即可。

## 5. 环境变量与可配置项

### 5.1 必须配置的环境变量

重要提醒：当前代码在运行时仍会读取 `DEEPSEEK_API_KEY`，否则知识抽取和对话总结功能会不可用。但从交付和运维角度，不建议把密钥长期写死在代码里，也不建议把它当作唯一的长期配置方案。若用户侧有自己的密钥管理方式，建议在接收项目后先统一改造这一点。

如果临时采用环境变量方式，请确保运行服务的进程在启动前已经拿到该变量：

- `DEEPSEEK_API_KEY`：用于知识抽取和对话总结。

示例：

```bash
export DEEPSEEK_API_KEY="你的 DeepSeek Key"
```

如果用户不希望使用环境变量，请务必在部署前先修改代码或增加配置层，否则相关功能无法正常工作。

### 5.2 建议可配置的参数

以下参数目前在脚本和代码中是写死的，用户部署时通常需要按机器情况修改：

- `CUDA_VISIBLE_DEVICES=3`：如果用户机器上没有第 3 张卡，需要改成可用显卡编号。
- `API_PORT=6006`：如果 6006 端口被占用，需要修改。
- `API_MODEL_NAME=RolePlay`：如果用户想换模型名称，可以修改。
- `--model_name_or_path models/Qwen2.5-1.5B-Instruct-sft_trained`：如果模型路径不同，需要修改。
- `Qdrant` 端口 `6333/6334`：如有冲突需调整。

### 5.3 路径配置

`agent_bundle/startup.sh` 中已经改为从脚本自身位置推导路径，但用户仍需保证：

- `agent_bundle` 与 `LLaMA-Factory` 的相对位置符合脚本预期，或者自行修改 `LLAMA_FACTORY_DIR`。
- `qdrant_storage` 目录存在且可写。

## 6. 安装与初始化步骤

### 6.1 创建 Python 环境

建议用户单独创建一个环境，例如：

```bash
conda create -n roleplay_agent python=3.10 -y
conda activate roleplay_agent
```

如果用户已有可用环境，也可以直接使用，但要保证依赖安装完整。

推荐方式是直接使用项目提供的一键脚本（默认环境名 `roleplay_agent`）：

```bash
cd /path/to/srtp/agent_bundle
./setup_conda_env.sh roleplay_agent
conda activate roleplay_agent
```

如果用户阶段性联调，仅先验证 Web/Agent 侧，可先跳过 LLaMA-Factory 安装：

```bash
SKIP_LLAMA_FACTORY=1 ./setup_conda_env.sh roleplay_agent
```

该脚本会安装：

- `agent_bundle/requirements.txt`
- `LLaMA-Factory/requirements.txt`（若存在）
- `LLaMA-Factory` 可编辑包（提供 `llamafactory-cli`）

### 6.2 安装 Python 依赖

进入 `agent_bundle` 后安装依赖：

```bash
cd /path/to/srtp/agent_bundle
pip install -r requirements.txt
```

### 6.3 安装 Ollama

用户需要安装 Ollama，并确保 `ollama` 命令可用：

```bash
ollama serve
```

如果用户没有安装 Ollama，需要先按其官方方式安装。

### 6.4 安装 Docker

Qdrant 使用 Docker 启动，因此用户需要先安装 Docker，并确保 Docker 服务已启动。

### 6.5 准备 LLaMA-Factory

用户需要准备 `LLaMA-Factory` 仓库，并确认其中存在可用的 `llamafactory-cli` 命令。

如果用户使用的是不同模型，必须同步修改启动脚本中的模型参数。

## 7. 启动顺序

推荐按下面顺序启动：

### 7.1 激活 Python 环境

```bash
conda activate roleplay_agent
```

### 7.2 启动 LLaMAFactory API

```bash
cd /path/to/srtp/LLaMA-Factory
CUDA_VISIBLE_DEVICES=3 API_PORT=6006 API_MODEL_NAME=RolePlay \
  llamafactory-cli api \
  --model_name_or_path models/Qwen2.5-1.5B-Instruct-sft_trained \
  --template qwen
```

### 7.3 启动 Ollama

```bash
CUDA_VISIBLE_DEVICES=3 ollama serve
```

### 7.4 启动 Qdrant

```bash
docker run -p 6333:6333 -p 6334:6334 \
  -v /path/to/srtp/qdrant_storage:/qdrant/storage:z \
  qdrant/qdrant
```

### 7.5 启动 Agent Web 服务

```bash
cd /path/to/srtp/agent_bundle
CUDA_VISIBLE_DEVICES=3 python3 app_langchain.py
```

启动后可通过浏览器访问 Flask 服务监听的地址。

## 8. 用户需要验证的服务端口

启动成功后，建议检查以下端口：

- `5000`：Agent Web 服务。
- `6006`：LLaMAFactory API。
- `11434`：Ollama。
- `6333`：Qdrant HTTP 接口。
- `6334`：Qdrant gRPC 接口。

## 9. 部署前必须修正的事项

这是交付前最重要的一组检查项：

1. 删除或替换代码中的硬编码密钥，统一改为环境变量注入。
2. 检查 `LLaMA-Factory` 路径是否与用户实际目录一致。
3. 检查模型路径是否与用户实际模型目录一致。
4. 检查显卡编号是否与用户机器一致。
5. 检查端口是否被占用。
6. 检查 Docker 和 Ollama 是否已经安装并可启动。

## 10. 当前项目的特别说明

当前实现中，`agent_bundle` 依赖以下外部能力：

- DeepSeek API 用于三元组抽取和对话总结。
- mem0 用于记忆存储。
- Qdrant 用于向量数据库。
- Ollama 用于 embedding。
- LLaMAFactory 用于对话生成。

如果用户机器缺少其中任意一项，Agent 将无法完整运行。


