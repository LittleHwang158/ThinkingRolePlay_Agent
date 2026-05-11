#!/bin/bash

# ========================
# SRTP 项目启动脚本
# 版本: 1.0.0
# ========================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
LLAMA_FACTORY_DIR="$ROOT_DIR/LLaMA-Factory"
CONDA_ENV_NAME="${SRTP_CONDA_ENV:-roleplay_agent}"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查命令是否存在
check_command() {
    if ! command -v $1 &> /dev/null; then
        print_error "$1 未安装，请先安装"
        exit 1
    fi
}

activate_conda_env() {
    if [[ "${CONDA_DEFAULT_ENV:-}" == "$CONDA_ENV_NAME" ]]; then
        return
    fi

    if ! command -v conda &> /dev/null; then
        print_error "未检测到 conda，请先安装或将 conda 加入 PATH"
        exit 1
    fi

    eval "$(conda shell.bash hook)"

    if ! conda env list | awk '{print $1}' | grep -qx "$CONDA_ENV_NAME"; then
        print_error "conda 环境 $CONDA_ENV_NAME 不存在，请先执行 ./setup_conda_env.sh $CONDA_ENV_NAME"
        exit 1
    fi

    conda activate "$CONDA_ENV_NAME"
    print_info "已激活 conda 环境: $CONDA_ENV_NAME"
}

# 显示帮助信息
show_help() {
    echo "使用方法: $0 [选项]"
    echo ""
    echo "选项:"
    echo "  all        启动所有服务"
    echo "  api        只启动 Llama API"
    echo "  ollama     只启动 Ollama"
    echo "  qdrant     只启动 Qdrant"
    echo "  web        只启动 Web 界面"
    echo "  stop       停止所有服务"
    echo "  status     查看服务状态"
    echo "  help       显示此帮助信息"
    echo ""
    echo "示例:"
    echo "  $0 all     启动所有服务"
    echo "  $0 api     启动 Llama API"
}

# 启动 Llama API
start_llama_api() {
    print_info "启动 Llama API 服务..."
    activate_conda_env
    check_command "llamafactory-cli"
    
    # 检查是否在 LlamaFactory 目录
    if [ ! -d "$LLAMA_FACTORY_DIR" ]; then
        print_error "请确认 $LLAMA_FACTORY_DIR 目录存在"
        exit 1
    fi
    
    cd "$LLAMA_FACTORY_DIR"
    CUDA_VISIBLE_DEVICES=3 API_PORT=6006 API_MODEL_NAME=RolePlay \
    llamafactory-cli api \
    --model_name_or_path models/Qwen2.5-1.5B-Instruct-sft_trained \
    --template qwen
    
    if [ $? -eq 0 ]; then
        print_success "Llama API 启动成功"
    else
        print_error "Llama API 启动失败"
    fi
}

# 启动 Ollama
start_ollama() {
    print_info "启动 Ollama 服务..."
    
    # 检查 Ollama 是否已安装
    check_command "ollama"
    
    CUDA_VISIBLE_DEVICES=3 ollama serve
    
    if [ $? -eq 0 ]; then
        print_success "Ollama 启动成功"
    else
        print_error "Ollama 启动失败"
    fi
}

# 启动 Qdrant
start_qdrant() {
    print_info "启动 Qdrant 向量数据库..."
    
    # 检查 Docker 是否已安装
    check_command "docker"
    
    # 检查 Docker 服务是否运行
    if ! docker info > /dev/null 2>&1; then
        print_error "Docker 服务未运行，请先启动 Docker"
        exit 1
    fi
    
    # 创建存储目录
    mkdir -p qdrant_storage
    
    CUDA_VISIBLE_DEVICES=3 docker run -p 6333:6333 -p 6334:6334 \
        -v $(pwd)/qdrant_storage:/qdrant/storage:z \
        qdrant/qdrant
    
    if [ $? -eq 0 ]; then
        print_success "Qdrant 启动成功"
    else
        print_error "Qdrant 启动失败"
    fi
}

# 启动 Web 界面
start_web() {
    print_info "启动 Web 界面..."
    activate_conda_env
    check_command "python3"
    
    # 检查是否在启动包目录
    if [ ! -f "app_langchain.py" ]; then
        print_error "请在包含 app_langchain.py 的目录中运行此命令"
        exit 1
    fi
    
    CUDA_VISIBLE_DEVICES=3 python3 app_langchain.py
    
    if [ $? -eq 0 ]; then
        print_success "Web 界面启动成功"
    else
        print_error "Web 界面启动失败"
    fi
}

# 停止所有服务
stop_all() {
    print_info "停止所有服务..."
    
    # 停止 Web 界面
    pkill -f "python3 app_langchain.py"
    
    # 停止 Qdrant 容器
    if docker ps | grep -q "qdrant/qdrant"; then
        docker stop $(docker ps -q --filter ancestor=qdrant/qdrant)
    fi
    
    # 停止 Ollama
    pkill -f "ollama serve"
    
    # 停止 Llama API
    pkill -f "llamafactory-cli api"
    
    print_success "所有服务已停止"
}

# 检查服务状态
check_status() {
    print_info "检查服务状态..."
    
    echo ""
    echo "=== 服务状态 ==="
    
    # 检查 Llama API
    if pgrep -f "llamafactory-cli api" > /dev/null; then
        echo "Llama API:   ✅ 运行中"
    else
        echo "Llama API:   ❌ 未运行"
    fi
    
    # 检查 Ollama
    if pgrep -f "ollama serve" > /dev/null; then
        echo "Ollama:      ✅ 运行中"
    else
        echo "Ollama:      ❌ 未运行"
    fi
    
    # 检查 Qdrant
    if docker ps | grep -q "qdrant/qdrant"; then
        echo "Qdrant:      ✅ 运行中"
    else
        echo "Qdrant:      ❌ 未运行"
    fi
    
    # 检查 Web 界面
    if pgrep -f "python3 app_langchain.py" > /dev/null; then
        echo "Web 界面:    ✅ 运行中"
    else
        echo "Web 界面:    ❌ 未运行"
    fi
    
    echo ""
}

# 主函数
main() {
    case "$1" in
        "all")
            echo "启动所有服务..."
            echo "注意：每个服务将在不同的终端中运行"
            echo ""
            
            # 在后台启动所有服务
            gnome-terminal -- bash -c "cd '$SCRIPT_DIR' && source startup.sh api; exec bash"
            sleep 2
            gnome-terminal -- bash -c "cd '$SCRIPT_DIR' && source startup.sh ollama; exec bash"
            sleep 2
            gnome-terminal -- bash -c "cd '$SCRIPT_DIR' && source startup.sh qdrant; exec bash"
            sleep 5  # 给 Qdrant 更多时间启动
            gnome-terminal -- bash -c "cd '$SCRIPT_DIR' && source startup.sh web; exec bash"
            
            print_success "所有服务已启动"
            ;;
        "api")
            start_llama_api
            ;;
        "ollama")
            start_ollama
            ;;
        "qdrant")
            start_qdrant
            ;;
        "web")
            start_web
            ;;
        "stop")
            stop_all
            ;;
        "status")
            check_status
            ;;
        "help"|"-h"|"--help")
            show_help
            ;;
        *)
            print_error "未知选项: $1"
            echo ""
            show_help
            exit 1
            ;;
    esac
}

# 执行主函数
main "$1"