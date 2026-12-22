"""科研论文高清静态绘图（Matplotlib + Seaborn + SciencePlots）与交互式导出（Plotly）。"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from typing import Any
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .utils import (
    PaperkitError,
    detect_cjk_font,
    ensure_parent,
    has_latex,
    load_table,
    parse_list_arg,
    require_columns,
)


def _parse_figsize(raw: str | None) -> tuple[float, float]:
    if not raw:
        return (6.5, 4.2)
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 2:
        raise PaperkitError("--figsize 格式应为 宽,高（单位英寸），例如 6.5,4.2")
    try:
        w, h = float(parts[0]), float(parts[1])
    except ValueError as exc:
        raise PaperkitError("--figsize 必须为两个正数，例如 6.5,4.2") from exc
    if w <= 0 or h <= 0:
        raise PaperkitError("--figsize 宽高必须大于 0。")
    return (w, h)


def _apply_style(style_name: str, font_override: str | None, use_latex: bool) -> str | None:
    """应用论文绘图样式并保证中文字体不乱码、缺 LaTeX 时不报错。"""
    plt.rcdefaults()
    style_key = (style_name or "default").lower()

    real_latex = bool(use_latex and has_latex())
    if use_latex and not real_latex:
        print("[paperkit] 提示：未检测到系统 LaTeX，已自动回退到 no-latex 安全模式。")

    if style_key in {"science", "ieee", "nature", "grid"}:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", module=r"scienceplots.*")
            import scienceplots  # noqa: F401  # 触发 Matplotlib 样式注册

        styles = ["science"]
        if style_key != "science":
            styles.append(style_key)
        if not real_latex:
            styles.append("no-latex")
        plt.style.use(styles)
    elif style_key == "seaborn":
        sns.set_theme(style="whitegrid", context="paper")
    elif style_key == "default":
        plt.rcParams.update(
            {
                "axes.spines.top": False,
                "axes.spines.right": False,
                "axes.grid": True,
                "grid.alpha": 0.25,
                "grid.linestyle": "--",
                "figure.facecolor": "white",
                "axes.facecolor": "white",
                "savefig.bbox": "tight",
            }
        )
    else:
        raise PaperkitError(f"不支持的样式 '{style_name}'，可选: default / science / ieee / nature / grid / seaborn")

    # 样式加载后再配置中文字体与负号，避免被 scienceplots 覆盖
    chosen_font = font_override or detect_cjk_font()
    if chosen_font and not real_latex:
        plt.rcParams["font.family"] = "sans-serif"
        existing = list(plt.rcParams.get("font.sans-serif", []))
        plt.rcParams["font.sans-serif"] = [chosen_font] + [f for f in existing if f != chosen_font]
    plt.rcParams["axes.unicode_minus"] = False
    return chosen_font


def _finalize_matplotlib(fig: plt.Figure, ax: plt.Axes, args: Any) -> None:
    if args.title:
        ax.set_title(args.title, pad=10)
    if args.xlabel:
        ax.set_xlabel(args.xlabel)
    if args.ylabel:
        ax.set_ylabel(args.ylabel)
    fig.tight_layout()
    out_path = ensure_parent(args.out)
    fig.savefig(
        out_path,
        dpi=args.dpi,
        bbox_inches="tight",
        transparent=bool(args.transparent),
    )
    plt.close(fig)
    print(f"[paperkit] 已输出论文图片: {out_path} (DPI={args.dpi}, style={args.style})")


def _save_plotly(fig: Any, path: str | None) -> None:
    if not path:
        return
    out_path = ensure_parent(path)
    fig.write_html(str(out_path), include_plotlyjs="cdn")
    print(f"[paperkit] 已输出交互式 HTML 图表: {out_path}")


def run_plot_line(args: Any) -> int:
    df, _ = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    y_cols = parse_list_arg(args.y)
    if not y_cols:
        raise PaperkitError("折线图需要通过 --y 指定至少一个纵轴列。")
    need = [args.x] + y_cols + ([args.hue] if args.hue else [])
    require_columns(df, need)

    _apply_style(args.style, args.font, args.latex)
    fig, ax = plt.subplots(figsize=_parse_figsize(args.figsize))
    marker = "o" if args.markers else None

    if args.hue and len(y_cols) == 1:
        sns.lineplot(
            data=df,
            x=args.x,
            y=y_cols[0],
            hue=args.hue,
            marker=marker,
            palette=args.palette or None,
            ax=ax,
        )
    else:
        for col in y_cols:
            ax.plot(df[args.x], df[col], marker=marker, linewidth=1.8, label=col)
        if len(y_cols) > 1:
            ax.legend(frameon=False)

    ax.set_xlabel(args.xlabel or args.x)
    ax.set_ylabel(args.ylabel or (y_cols[0] if len(y_cols) == 1 else "Value"))
    _finalize_matplotlib(fig, ax, args)

    if args.interactive_out:
        import plotly.express as px

        if args.hue and len(y_cols) == 1:
            pfig = px.line(df, x=args.x, y=y_cols[0], color=args.hue, markers=args.markers, title=args.title)
        else:
            pfig = px.line(df, x=args.x, y=y_cols, markers=args.markers, title=args.title)
        _save_plotly(pfig, args.interactive_out)
    return 0


def run_plot_bar(args: Any) -> int:
    df, _ = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    need = [args.x, args.y] + ([args.hue] if args.hue else [])
    require_columns(df, need)

    _apply_style(args.style, args.font, args.latex)
    fig, ax = plt.subplots(figsize=_parse_figsize(args.figsize))

    errorbar = None if args.errorbar == "none" else args.errorbar
    x_col, y_col = (args.y, args.x) if args.horizontal else (args.x, args.y)

    bar_hue = args.hue if args.hue else (x_col if (args.palette and not args.horizontal) else (y_col if (args.palette and args.horizontal) else None))
    bar_legend = bool(args.hue)

    sns.barplot(
        data=df,
        x=x_col,
        y=y_col,
        hue=bar_hue,
        legend=bar_legend,
        errorbar=errorbar,
        palette=args.palette or None,
        ax=ax,
    )
    if args.hue and ax.get_legend() is not None:
        ax.get_legend().set_frame_on(False)

    _finalize_matplotlib(fig, ax, args)

    if args.interactive_out:
        import plotly.express as px

        pfig = px.bar(
            df,
            x=x_col,
            y=y_col,
            color=args.hue,
            barmode="group" if args.hue else "relative",
            title=args.title,
        )
        _save_plotly(pfig, args.interactive_out)
    return 0


def run_plot_scatter(args: Any) -> int:
    df, _ = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    need = [args.x, args.y] + ([args.hue] if args.hue else []) + ([args.size] if args.size else [])
    require_columns(df, need)

    _apply_style(args.style, args.font, args.latex)
    fig, ax = plt.subplots(figsize=_parse_figsize(args.figsize))

    sns.scatterplot(
        data=df,
        x=args.x,
        y=args.y,
        hue=args.hue,
        size=args.size,
        palette=args.palette or None,
        alpha=0.85,
        ax=ax,
    )
    if args.reg:
        clean = df[[args.x, args.y]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(clean) >= 2:
            sns.regplot(
                data=clean,
                x=args.x,
                y=args.y,
                scatter=False,
                ax=ax,
                line_kws={"linestyle": "--", "linewidth": 1.6},
            )

    _finalize_matplotlib(fig, ax, args)

    if args.interactive_out:
        import plotly.express as px

        pfig = px.scatter(
            df,
            x=args.x,
            y=args.y,
            color=args.hue,
            size=args.size,
            title=args.title,
        )
        _save_plotly(pfig, args.interactive_out)
    return 0


def run_plot_hist(args: Any) -> int:
    df, _ = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    need = [args.x] + ([args.hue] if args.hue else [])
    require_columns(df, need)

    _apply_style(args.style, args.font, args.latex)
    fig, ax = plt.subplots(figsize=_parse_figsize(args.figsize))

    sns.histplot(
        data=df,
        x=args.x,
        hue=args.hue,
        bins=args.bins,
        kde=bool(args.kde),
        palette=args.palette or None,
        ax=ax,
    )
    _finalize_matplotlib(fig, ax, args)

    if args.interactive_out:
        import plotly.express as px

        pfig = px.histogram(df, x=args.x, color=args.hue, nbins=args.bins, title=args.title)
        _save_plotly(pfig, args.interactive_out)
    return 0


def run_plot_box(args: Any) -> int:
    df, _ = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    need = [args.x, args.y] + ([args.hue] if args.hue else [])
    require_columns(df, need)

    _apply_style(args.style, args.font, args.latex)
    fig, ax = plt.subplots(figsize=_parse_figsize(args.figsize))

    if args.violin:
        sns.violinplot(data=df, x=args.x, y=args.y, hue=args.hue, palette=args.palette or None, ax=ax)
    else:
        sns.boxplot(data=df, x=args.x, y=args.y, hue=args.hue, palette=args.palette or None, ax=ax)

    _finalize_matplotlib(fig, ax, args)

    if args.interactive_out:
        import plotly.express as px

        if args.violin:
            pfig = px.violin(df, x=args.x, y=args.y, color=args.hue, box=True, title=args.title)
        else:
            pfig = px.box(df, x=args.x, y=args.y, color=args.hue, title=args.title)
        _save_plotly(pfig, args.interactive_out)
    return 0


def run_plot_corr(args: Any) -> int:
    df, _ = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    cols = parse_list_arg(args.cols)
    if cols:
        require_columns(df, cols)
        work = df[cols]
    else:
        work = df.select_dtypes(include=[np.number])

    if work.shape[1] < 2:
        raise PaperkitError("相关性热图至少需要 2 个数值列。")

    corr = work.corr(method=args.method)
    _apply_style(args.style, args.font, args.latex)
    fig, ax = plt.subplots(figsize=_parse_figsize(args.figsize))

    mask = np.triu(np.ones_like(corr, dtype=bool), k=1) if args.mask_upper else None
    sns.heatmap(
        corr,
        mask=mask,
        annot=bool(args.annot),
        fmt=".2f",
        cmap=args.cmap,
        vmin=-1.0,
        vmax=1.0,
        center=0.0,
        square=True,
        linewidths=0.5,
        cbar_kws={"shrink": 0.82},
        ax=ax,
    )
    ax.tick_params(axis="x", rotation=35)
    ax.tick_params(axis="y", rotation=0)
    _finalize_matplotlib(fig, ax, args)

    if args.interactive_out:
        import plotly.express as px

        pfig = px.imshow(
            corr,
            text_auto=".2f" if args.annot else False,
            zmin=-1,
            zmax=1,
            color_continuous_scale="RdBu_r",
            title=args.title or f"{args.method.capitalize()} Correlation Heatmap",
        )
        _save_plotly(pfig, args.interactive_out)
    return 0
