#!/bin/bash
# 快速启动脚本

cd "$(dirname "$0")"

# 检查虚拟环境
if [ -z "$VIRTUAL_ENV" ]; then
    echo "提示: 建议在虚拟环境中运行"
    echo "创建虚拟环境: python -m venv venv"
    echo "激活虚拟环境: source venv/bin/activate"
    echo ""
fi

# 检查依赖
if ! python -c "import langgraph" 2>/dev/null; then
    echo "安装依赖..."
    pip install -r requirements.txt
fi

# 运行
python -m agents_debate.cli "$@"
