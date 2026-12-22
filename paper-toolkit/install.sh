#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"
MIRROR="default"
SKIP_CHECK=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python)
      PYTHON_BIN="$2"
      shift 2
      ;;
    --venv)
      VENV_DIR="$2"
      shift 2
      ;;
    --mirror)
      MIRROR="$2"
      shift 2
      ;;
    --skip-check)
      SKIP_CHECK=1
      shift
      ;;
    -h|--help)
      echo "用法: ./install.sh [--python python3] [--venv PATH] [--mirror default|tsinghua|aliyun] [--skip-check]"
      exit 0
      ;;
    *)
      echo "未知参数: $1" >&2
      exit 1
      ;;
  esac
done

echo "[paperkit] 使用 Python: ${PYTHON_BIN}"
"${PYTHON_BIN}" --version

if [[ ! -d "${VENV_DIR}" ]]; then
  echo "[paperkit] 正在创建独立虚拟环境: ${VENV_DIR}"
  "${PYTHON_BIN}" -m venv "${VENV_DIR}"
else
  echo "[paperkit] 复用已有虚拟环境: ${VENV_DIR}"
fi

VENV_PYTHON="${VENV_DIR}/bin/python"
PAPERKIT_BIN="${VENV_DIR}/bin/paperkit"

PIP_ARGS=(-m pip install -e "${SCRIPT_DIR}")
if [[ "${MIRROR}" == "tsinghua" ]]; then
  PIP_ARGS+=(-i "https://pypi.tuna.tsinghua.edu.cn/simple")
elif [[ "${MIRROR}" == "aliyun" ]]; then
  PIP_ARGS+=(-i "https://mirrors.aliyun.com/pypi/simple/")
fi

echo "[paperkit] 正在安装依赖与命令行工具..."
"${VENV_PYTHON}" "${PIP_ARGS[@]}"

if [[ "${SKIP_CHECK}" -eq 0 ]]; then
  echo ""
  echo "[paperkit] 正在执行环境自检..."
  "${PAPERKIT_BIN}" env
fi

echo ""
echo "[paperkit] 安装完成！"
echo "  方式 1（直接运行，无需激活环境）："
echo "    \"${PAPERKIT_BIN}\" --help"
echo "  方式 2（在当前终端激活环境后直接用 paperkit）："
echo "    source \"${VENV_DIR}/bin/activate\""
echo "    paperkit --help"
