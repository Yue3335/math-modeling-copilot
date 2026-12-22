"""环境检测与可复现版本清单（对应 S5 / S10）。"""

from __future__ import annotations

import importlib
import importlib.metadata
import platform
import sys
import warnings
from typing import Any

import pandas as pd

from . import __version__
from .utils import (
    dataframe_to_markdown,
    detect_cjk_font,
    has_latex,
    write_json,
    write_text,
)

# 对应论文常用工具清单（必备 + 推荐 + 进阶）
TOOL_SPECS = [
    ("numpy", "numpy", "必备", "数值计算、数组与矩阵运算"),
    ("pandas", "pandas", "必备", "数据整理、CSV 及表格处理"),
    ("matplotlib", "matplotlib", "必备", "柱状图、折线图、散点图及论文绘图"),
    ("seaborn", "seaborn", "必备", "热图、统计图、相关性分析图"),
    ("scipy", "scipy", "推荐", "科学计算、统计分析"),
    ("statsmodels", "statsmodels", "推荐", "统计检验、回归分析"),
    ("openpyxl", "openpyxl", "推荐", "Excel 文件读取与写入"),
    ("Pillow", "PIL", "推荐", "图片处理与格式转换"),
    ("plotly", "plotly", "进阶", "交互式数据可视化"),
    ("SciencePlots", "scienceplots", "进阶", "科研绘图样式配置"),
    ("scikit-learn", "sklearn", "进阶", "机器学习与数据分析"),
]


def collect_env_info() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    missing_count = 0

    for dist_name, import_name, tier, purpose in TOOL_SPECS:
        status = "可用"
        version = "-"
        error = ""
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", module=r"scienceplots.*")
                mod = importlib.import_module(import_name)
            try:
                version = importlib.metadata.version(dist_name)
            except importlib.metadata.PackageNotFoundError:
                version = getattr(mod, "__version__", "unknown")
        except Exception as exc:
            status = "缺失"
            missing_count += 1
            error = str(exc)

        rows.append(
            {
                "工具/库": dist_name,
                "推荐程度": tier,
                "状态": status,
                "版本": version,
                "主要功能": purpose,
                "error": error,
            }
        )

    cjk_font = detect_cjk_font()
    latex_ok = has_latex()
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)

    return {
        "paperkit_version": __version__,
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "in_venv": in_venv,
        "cjk_font": cjk_font,
        "latex_available": latex_ok,
        "missing_count": missing_count,
        "packages": rows,
    }


def render_env_markdown(info: dict[str, Any]) -> str:
    df = pd.DataFrame(info["packages"])[["工具/库", "推荐程度", "状态", "版本", "主要功能"]]
    lines = [
        "# 论文计算环境核验报告",
        "",
        f"- **paperkit 版本**: `{info['paperkit_version']}`",
        f"- **Python 版本**: `{info['python_version']}`",
        f"- **解释器路径**: `{info['python_executable']}`",
        f"- **运行平台**: `{info['platform']}`",
        f"- **独立虚拟环境**: `{'是' if info['in_venv'] else '否'}`",
        f"- **检测到的中文字体**: `{info['cjk_font'] or '未检测到（建议手动通过 --font 指定）'}`",
        f"- **系统 LaTeX**: `{'已安装' if info['latex_available'] else '未安装（paperkit plot 将自动启用 no-latex 安全模式）'}`",
        "",
        "## 已集成 Python 库清单",
        "",
        dataframe_to_markdown(df),
        "",
    ]
    if info["missing_count"] > 0:
        lines.append(f"> 警告：检测到 {info['missing_count']} 个依赖库缺失，请重新运行一键安装脚本或 `pip install -e .`。")
    else:
        lines.append("> 全部 11 个通用数模与论文核心库均已就绪，可直接运行所有子命令。")
    return "\n".join(lines) + "\n"


def run_env(args: Any) -> int:
    info = collect_env_info()
    md = render_env_markdown(info)
    print(md)
    if args.out:
        out_path = write_text(args.out, md)
        print(f"[paperkit] 已保存环境核验报告: {out_path}")
    if args.json_out:
        json_path = write_json(args.json_out, info)
        print(f"[paperkit] 已保存环境 JSON 清单: {json_path}")
    return 0 if info["missing_count"] == 0 else 1
