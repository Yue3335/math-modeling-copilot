"""paperkit 主命令行入口。"""

from __future__ import annotations

import argparse
import sys
import traceback

from . import __version__
from .audit import run_audit
from .env_check import run_env
from .img_cmd import run_img_convert, run_img_grid, run_img_info
from .plot_cmd import (
    run_plot_bar,
    run_plot_box,
    run_plot_corr,
    run_plot_hist,
    run_plot_line,
    run_plot_scatter,
)
from .stats_cmd import (
    run_baseline,
    run_compare,
    run_corr,
    run_describe,
    run_normality,
    run_ols,
)
from .utils import PaperkitError, configure_stdio


def _add_table_io_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", help="输入数据文件（.csv / .tsv / .xlsx / .json）")
    parser.add_argument("--sheet", default=None, help="Excel 工作表名称或索引（默认 0）")
    parser.add_argument("--encoding", default=None, help="文本文件编码（默认自动探测 UTF-8/GBK）")


def _add_stats_export_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", default=None, help="导出 Markdown 报告路径")
    parser.add_argument("--latex-out", default=None, help="导出 LaTeX 三线表路径（booktabs）")
    parser.add_argument("--json-out", default=None, help="导出 JSON 证据路径")
    parser.add_argument("--excel-out", default=None, help="导出 Excel 汇总表路径（.xlsx）")


def _add_common_plot_args(parser: argparse.ArgumentParser) -> None:
    _add_table_io_args(parser)
    parser.add_argument("--out", required=True, help="输出图片路径（.png / .pdf / .svg / .tiff）")
    parser.add_argument("--interactive-out", default=None, help="同步导出 Plotly 交互式 HTML 路径")
    parser.add_argument(
        "--style",
        default="default",
        choices=["default", "science", "ieee", "nature", "grid", "seaborn"],
        help="科研绘图样式（默认 default；支持 SciencePlots 的 science/ieee/nature/grid）",
    )
    parser.add_argument("--dpi", type=int, default=300, help="导出分辨率 DPI（默认 300，印刷推荐 600）")
    parser.add_argument("--figsize", default="6.5,4.2", help="图像宽高（英寸），格式 宽,高（默认 6.5,4.2）")
    parser.add_argument("--title", default=None, help="图标题")
    parser.add_argument("--xlabel", default=None, help="X 轴标签")
    parser.add_argument("--ylabel", default=None, help="Y 轴标签")
    parser.add_argument("--palette", default=None, help="Seaborn 调色板名称（如 Set2 / deep / viridis）")
    parser.add_argument("--font", default=None, help="手动指定字体名称（默认自动检测中文字体）")
    parser.add_argument("--transparent", action="store_true", help="输出透明背景")
    parser.add_argument("--latex", action="store_true", help="启用系统 LaTeX 渲染（需已安装 TeX，默认使用安全 no-latex）")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paperkit",
        description="数学建模与学术论文单环境命令行工具包（数据审计 / 统计三线表 / 科研绘图 / 基线建模 / 图片处理）",
    )
    parser.add_argument("--version", action="version", version=f"paperkit {__version__}")
    parser.add_argument("--debug", action="store_true", help="出错时打印完整 Python 堆栈")

    sub = parser.add_subparsers(dest="command", required=True)

    # 1. env
    p_env = sub.add_parser("env", help="环境自检与 11 个论文核心库版本留档（S5/S10）")
    p_env.add_argument("--out", default=None, help="导出 Markdown 环境报告路径")
    p_env.add_argument("--json-out", default=None, help="导出 JSON 环境清单路径")
    p_env.set_defaults(func=run_env)

    # 2. audit
    p_audit = sub.add_parser("audit", help="只读数据体检、数据字典与主键唯一性核查（S2）")
    _add_table_io_args(p_audit)
    p_audit.add_argument("--key", default=None, help="主键列（复合主键用逗号分隔，如 id,year）")
    p_audit.add_argument("--top-n", type=int, default=5, help="非数值列展示前 N 个高频值（默认 5）")
    p_audit.add_argument("--out", default=None, help="导出 Markdown 审计报告路径")
    p_audit.add_argument("--json-out", default=None, help="导出 JSON 证据路径")
    p_audit.add_argument("--excel-out", default=None, help="导出 Excel 审计工作簿路径")
    p_audit.set_defaults(func=run_audit)

    # 3. stats
    p_stats = sub.add_parser("stats", help="统计描述、相关性、假设检验、OLS 回归与基线模型（S3/S5/S6/S7）")
    stats_sub = p_stats.add_subparsers(dest="stats_cmd", required=True)

    p_desc = stats_sub.add_parser("describe", help="描述性统计三线表（支持分组）")
    _add_table_io_args(p_desc)
    p_desc.add_argument("--cols", default=None, help="指定数值列（逗号分隔；默认全部数值列）")
    p_desc.add_argument("--group", default=None, help="可选分组列")
    _add_stats_export_args(p_desc)
    p_desc.set_defaults(func=run_describe)

    p_corr = stats_sub.add_parser("corr", help="相关系数与显著性 p 值矩阵")
    _add_table_io_args(p_corr)
    p_corr.add_argument("--cols", default=None, help="指定数值列（逗号分隔；默认全部数值列）")
    p_corr.add_argument("--method", default="pearson", choices=["pearson", "spearman", "kendall"], help="相关系数类型")
    _add_stats_export_args(p_corr)
    p_corr.set_defaults(func=run_corr)

    p_norm = stats_sub.add_parser("normality", help="正态性检验（Shapiro-Wilk / D'Agostino / KS）")
    _add_table_io_args(p_norm)
    p_norm.add_argument("--cols", default=None, help="指定数值列（逗号分隔）")
    p_norm.add_argument("--test", default="auto", choices=["auto", "shapiro", "normaltest", "ks"], help="检验方法")
    p_norm.add_argument("--alpha", type=float, default=0.05, help="显著性水平（默认 0.05）")
    _add_stats_export_args(p_norm)
    p_norm.set_defaults(func=run_normality)

    p_cmp = stats_sub.add_parser("compare", help="组间差异检验（t / Welch / Mann-Whitney / ANOVA / Kruskal）")
    _add_table_io_args(p_cmp)
    p_cmp.add_argument("--value", required=True, help="待比较的数值指标列")
    p_cmp.add_argument("--group", required=True, help="分组列")
    p_cmp.add_argument(
        "--test",
        default="auto",
        choices=["auto", "ttest", "welch", "mannwhitney", "anova", "kruskal"],
        help="检验方法（默认 auto，根据正态性与方差齐性自动选择）",
    )
    p_cmp.add_argument("--alpha", type=float, default=0.05, help="显著性水平（默认 0.05）")
    _add_stats_export_args(p_cmp)
    p_cmp.set_defaults(func=run_compare)

    p_ols = stats_sub.add_parser("ols", help="OLS 线性回归、显著性检验与 VIF 共线性诊断")
    _add_table_io_args(p_ols)
    p_ols.add_argument("--target", required=True, help="因变量列 y")
    p_ols.add_argument("--features", required=True, help="自变量列（逗号分隔）")
    p_ols.add_argument("--robust", default=None, choices=["HC0", "HC1", "HC2", "HC3"], help="异方差稳健标准误类型")
    p_ols.add_argument("--no-const", action="store_true", help="不添加截距项")
    _add_stats_export_args(p_ols)
    p_ols.set_defaults(func=run_ols)

    p_base = stats_sub.add_parser("baseline", help="快速无泄漏交叉验证基线模型（Scikit-learn）")
    _add_table_io_args(p_base)
    p_base.add_argument("--target", required=True, help="目标列")
    p_base.add_argument("--features", default=None, help="特征列（逗号分隔；默认除目标外全部列）")
    p_base.add_argument("--task", default="auto", choices=["auto", "regression", "classification"], help="任务类型")
    p_base.add_argument("--cv", type=int, default=5, help="交叉验证折数（默认 5）")
    p_base.add_argument("--seed", type=int, default=42, help="随机种子（默认 42）")
    _add_stats_export_args(p_base)
    p_base.set_defaults(func=run_baseline)

    # 4. plot
    p_plot = sub.add_parser("plot", help="论文级高清静态绘图（SciencePlots/Seaborn）与交互 HTML（Plotly）")
    plot_sub = p_plot.add_subparsers(dest="plot_cmd", required=True)

    p_line = plot_sub.add_parser("line", help="折线图")
    _add_common_plot_args(p_line)
    p_line.add_argument("--x", required=True, help="X 轴列")
    p_line.add_argument("--y", required=True, help="Y 轴列（多条曲线用逗号分隔）")
    p_line.add_argument("--hue", default=None, help="分组着色列")
    p_line.add_argument("--markers", action="store_true", help="显示数据点标记")
    p_line.set_defaults(func=run_plot_line)

    p_bar = plot_sub.add_parser("bar", help="柱状图")
    _add_common_plot_args(p_bar)
    p_bar.add_argument("--x", required=True, help="分类轴列")
    p_bar.add_argument("--y", required=True, help="数值轴列")
    p_bar.add_argument("--hue", default=None, help="分组着色列")
    p_bar.add_argument("--errorbar", default="sd", choices=["sd", "se", "ci", "none"], help="误差棒类型（默认 sd）")
    p_bar.add_argument("--horizontal", action="store_true", help="绘制水平条形图")
    p_bar.set_defaults(func=run_plot_bar)

    p_scat = plot_sub.add_parser("scatter", help="散点图（可选拟合线）")
    _add_common_plot_args(p_scat)
    p_scat.add_argument("--x", required=True, help="X 轴列")
    p_scat.add_argument("--y", required=True, help="Y 轴列")
    p_scat.add_argument("--hue", default=None, help="分组着色列")
    p_scat.add_argument("--size", default=None, help="点大小映射列")
    p_scat.add_argument("--reg", action="store_true", help="叠加线性回归拟合趋势线")
    p_scat.set_defaults(func=run_plot_scatter)

    p_hist = plot_sub.add_parser("hist", help="直方图与核密度分布图")
    _add_common_plot_args(p_hist)
    p_hist.add_argument("--x", required=True, help="数值列")
    p_hist.add_argument("--hue", default=None, help="分组着色列")
    p_hist.add_argument("--bins", type=int, default=20, help="分箱数量（默认 20）")
    p_hist.add_argument("--kde", action="store_true", help="叠加 KDE 核密度曲线")
    p_hist.set_defaults(func=run_plot_hist)

    p_box = plot_sub.add_parser("box", help="箱线图或小提琴图")
    _add_common_plot_args(p_box)
    p_box.add_argument("--x", required=True, help="分组列")
    p_box.add_argument("--y", required=True, help="数值列")
    p_box.add_argument("--hue", default=None, help="次级分组着色列")
    p_box.add_argument("--violin", action="store_true", help="改为绘制小提琴图")
    p_box.set_defaults(func=run_plot_box)

    p_pcorr = plot_sub.add_parser("corr", help="相关性热图")
    _add_common_plot_args(p_pcorr)
    p_pcorr.add_argument("--cols", default=None, help="指定数值列（逗号分隔；默认全部数值列）")
    p_pcorr.add_argument("--method", default="pearson", choices=["pearson", "spearman", "kendall"], help="相关系数方法")
    p_pcorr.add_argument("--annot", action="store_true", help="在热图格子中标注数值")
    p_pcorr.add_argument("--cmap", default="RdBu_r", help="配色方案（默认 RdBu_r）")
    p_pcorr.add_argument("--mask-upper", action="store_true", help="隐藏上三角以减少冗余")
    p_pcorr.set_defaults(func=run_plot_corr)

    # 5. img
    p_img = sub.add_parser("img", help="论文配图检查、白边裁剪、DPI 转换与多图拼接（Pillow）")
    img_sub = p_img.add_subparsers(dest="img_cmd", required=True)

    p_iinfo = img_sub.add_parser("info", help="批量检查图片分辨率、DPI 与印刷尺寸")
    p_iinfo.add_argument("inputs", nargs="+", help="图片文件或包含图片的目录")
    p_iinfo.add_argument("--json-out", default=None, help="导出 JSON 检查结果路径")
    p_iinfo.set_defaults(func=run_img_info)

    p_iconv = img_sub.add_parser("convert", help="单图白边裁剪、等比缩放与 DPI/格式转换")
    p_iconv.add_argument("input", help="输入图片路径")
    p_iconv.add_argument("--out", required=True, help="输出图片路径（.png / .jpg / .tiff / .pdf）")
    p_iconv.add_argument("--trim", action="store_true", help="自动裁除多余白边")
    p_iconv.add_argument("--pad", type=int, default=0, help="裁边后保留的均匀留白像素（默认 0）")
    p_iconv.add_argument("--width", type=int, default=None, help="目标像素宽度（单设时等比缩放）")
    p_iconv.add_argument("--height", type=int, default=None, help="目标像素高度（单设时等比缩放）")
    p_iconv.add_argument("--dpi", type=int, default=300, help="输出 DPI（默认 300）")
    p_iconv.add_argument("--quality", type=int, default=95, help="JPEG 压缩质量（默认 95）")
    p_iconv.add_argument("--bg", default="white", help="透明背景填充色（默认 white）")
    p_iconv.set_defaults(func=run_img_convert)

    p_igrid = img_sub.add_parser("grid", help="将多张图片拼成带 (a)(b)(c) 标签的论文组合图")
    p_igrid.add_argument("inputs", nargs="+", help="按顺序排列的子图文件或目录")
    p_igrid.add_argument("--out", required=True, help="输出组合图路径")
    p_igrid.add_argument("--cols", type=int, default=2, help="每行列数（默认 2）")
    p_igrid.add_argument("--gap", type=int, default=24, help="子图间距像素（默认 24）")
    p_igrid.add_argument("--pad", type=int, default=24, help="外边距像素（默认 24）")
    p_igrid.add_argument("--cell-width", type=int, default=None, help="统一子图宽度像素（默认取最大宽度）")
    p_igrid.add_argument("--trim", action="store_true", help="拼接前自动裁除各子图多余白边")
    p_igrid.add_argument("--labels", default="auto", help="子图标签：auto=(a)(b)... / none / 自定义逗号分隔")
    p_igrid.add_argument("--label-pos", default="bottom-center", choices=["bottom-center", "top-left"], help="标签位置")
    p_igrid.add_argument("--dpi", type=int, default=300, help="输出 DPI（默认 300）")
    p_igrid.add_argument("--bg", default="white", help="画布背景色（默认 white）")
    p_igrid.set_defaults(func=run_img_grid)

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except PaperkitError as exc:
        print(f"[paperkit] 错误: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        if getattr(args, "debug", False):
            traceback.print_exc()
        else:
            print(f"[paperkit] 运行异常: {exc}（追加 --debug 可查看完整堆栈）", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
