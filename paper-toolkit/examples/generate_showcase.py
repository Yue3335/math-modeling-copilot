"""使用 paperkit 生成仓库 README 展示用的科研图表样式与示例数据。"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from paperkit.cli import main


def build_demo_dataset(csv_path: Path) -> None:
    rng = np.random.default_rng(2026)
    years = np.arange(2019, 2027)
    methods = ["基线方案", "改进模型", "联合优化"]
    rows = []
    idx = 1
    for yr_i, year in enumerate(years):
        for m_i, method in enumerate(methods):
            for _ in range(5):
                load_peak = float(rng.normal(68 + yr_i * 3.5, 5.2))
                temp_idx = float(rng.normal(22 + yr_i * 0.6, 2.8))
                base_err = 9.2 - yr_i * 0.45 - m_i * 1.85 + rng.normal(0, 0.42)
                cost = 120 + 0.85 * load_peak - m_i * 11.5 + rng.normal(0, 3.2)
                carbon = 42 + 0.42 * load_peak + 0.55 * temp_idx - m_i * 6.2 + rng.normal(0, 1.9)
                score = 62 + yr_i * 2.1 + m_i * 8.4 - 0.18 * (load_peak - 70) + rng.normal(0, 1.8)
                rows.append(
                    {
                        "样本ID": f"S{idx:03d}",
                        "年份": int(year),
                        "方案": method,
                        "负荷峰值(MW)": round(load_peak, 2),
                        "温度指数": round(temp_idx, 2),
                        "预测误差RMSE": round(max(1.2, base_err), 3),
                        "调度成本(万元)": round(cost, 2),
                        "碳排强度": round(carbon, 2),
                        "综合评分": round(score, 2),
                    }
                )
                idx += 1

    df = pd.DataFrame(rows)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")


def generate_all(repo_root: Path) -> None:
    assets_dir = repo_root / "docs" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    data_path = assets_dir / "demo_benchmark.csv"
    build_demo_dataset(data_path)

    # 1. SciencePlots 折线趋势图（含分组误差带）
    fig_line = assets_dir / "fig_line_science.png"
    assert main(
        [
            "plot",
            "line",
            str(data_path),
            "--x",
            "年份",
            "--y",
            "综合评分",
            "--hue",
            "方案",
            "--style",
            "science",
            "--markers",
            "--palette",
            "Set2",
            "--dpi",
            "300",
            "--figsize",
            "6.2,4.0",
            "--title",
            "不同建模方案年度综合评分趋势对比",
            "--xlabel",
            "年份",
            "--ylabel",
            "综合评分",
            "--out",
            str(fig_line),
        ]
    ) == 0

    # 2. Nature 科研风格分组柱状图
    fig_bar = assets_dir / "fig_bar_nature.png"
    assert main(
        [
            "plot",
            "bar",
            str(data_path),
            "--x",
            "方案",
            "--y",
            "预测误差RMSE",
            "--style",
            "nature",
            "--errorbar",
            "sd",
            "--palette",
            "deep",
            "--dpi",
            "300",
            "--figsize",
            "6.2,4.0",
            "--title",
            "各方案预测误差对比（均值 ± 标准差）",
            "--xlabel",
            "建模方案",
            "--ylabel",
            "预测误差 RMSE",
            "--out",
            str(fig_bar),
        ]
    ) == 0

    # 3. 散点图 + 线性回归拟合线
    fig_scatter = assets_dir / "fig_scatter_reg.png"
    assert main(
        [
            "plot",
            "scatter",
            str(data_path),
            "--x",
            "负荷峰值(MW)",
            "--y",
            "碳排强度",
            "--hue",
            "方案",
            "--reg",
            "--style",
            "default",
            "--palette",
            "Set1",
            "--dpi",
            "300",
            "--figsize",
            "6.2,4.0",
            "--title",
            "负荷峰值与碳排强度关系及线性拟合",
            "--out",
            str(fig_scatter),
        ]
    ) == 0

    # 4. 相关性热图（下三角 + 数值标注）
    fig_corr = assets_dir / "fig_corr_heatmap.png"
    assert main(
        [
            "plot",
            "corr",
            str(data_path),
            "--cols",
            "负荷峰值(MW),温度指数,预测误差RMSE,调度成本(万元),碳排强度,综合评分",
            "--method",
            "pearson",
            "--annot",
            "--mask-upper",
            "--style",
            "default",
            "--dpi",
            "300",
            "--figsize",
            "6.2,5.0",
            "--title",
            "核心指标 Pearson 相关性热图",
            "--out",
            str(fig_corr),
        ]
    ) == 0

    # 5. Pillow 多图自动裁边 + 2x2 组合图带 (a)(b)(c)(d)
    fig_grid = assets_dir / "fig_grid_combined.png"
    assert main(
        [
            "img",
            "grid",
            str(fig_line),
            str(fig_bar),
            str(fig_scatter),
            str(fig_corr),
            "--cols",
            "2",
            "--trim",
            "--cell-width",
            "920",
            "--gap",
            "36",
            "--pad",
            "32",
            "--labels",
            "auto",
            "--label-pos",
            "bottom-center",
            "--dpi",
            "300",
            "--out",
            str(fig_grid),
        ]
    ) == 0

    # 同步导出真实审计与 OLS 摘要供 GIF 演示使用（输出到临时 json）
    meta_out = {
        "data": str(data_path),
        "figures": [str(fig_line), str(fig_bar), str(fig_scatter), str(fig_corr), str(fig_grid)],
    }
    print(json.dumps(meta_out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    generate_all(root)
