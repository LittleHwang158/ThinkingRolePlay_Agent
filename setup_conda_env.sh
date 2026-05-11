#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
LLAMA_FACTORY_DIR="$ROOT_DIR/LLaMA-Factory"
ENV_NAME="${1:-roleplay_agent}"
PYTHON_VERSION="${PYTHON_VERSION:-3.10}"
SKIP_LLAMA_FACTORY="${SKIP_LLAMA_FACTORY:-0}"

if ! command -v conda >/dev/null 2>&1; then
  echo "[ERROR] conda 未安装或未加入 PATH。"
  exit 1
fi

# Activate conda in non-interactive shell.
eval "$(conda shell.bash hook)"

if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  echo "[INFO] conda 环境 $ENV_NAME 已存在，跳过创建。"
else
  echo "[INFO] 创建 conda 环境: $ENV_NAME (python=$PYTHON_VERSION)"
  conda create -y -n "$ENV_NAME" "python=$PYTHON_VERSION"
fi

echo "[INFO] 安装 agent_bundle 依赖..."
conda run -n "$ENV_NAME" env PYTHONNOUSERSITE=1 python -m pip install --upgrade --ignore-installed -r "$SCRIPT_DIR/requirements.txt"

if [[ "$SKIP_LLAMA_FACTORY" == "1" ]]; then
  echo "[INFO] SKIP_LLAMA_FACTORY=1，已跳过 LLaMA-Factory 安装。"
elif [[ -d "$LLAMA_FACTORY_DIR" ]]; then
  if [[ -f "$LLAMA_FACTORY_DIR/requirements.txt" ]]; then
    echo "[INFO] 安装 LLaMA-Factory 依赖..."
    conda run -n "$ENV_NAME" env PYTHONNOUSERSITE=1 python -m pip install --upgrade --ignore-installed -r "$LLAMA_FACTORY_DIR/requirements.txt"
  fi

  echo "[INFO] 安装 LLaMA-Factory 可编辑包..."
  conda run -n "$ENV_NAME" env PYTHONNOUSERSITE=1 python -m pip install -e "$LLAMA_FACTORY_DIR"
else
  echo "[WARN] 未找到 $LLAMA_FACTORY_DIR，已跳过 LLaMA-Factory 安装。"
fi

echo "[INFO] 环境安装完成。"
echo "[INFO] 使用方式: conda activate $ENV_NAME"
