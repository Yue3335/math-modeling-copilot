"""只读数据审计与数据字典生成（对应 S2 数据审计）。"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .utils import (
    dataframe_to_markdown,
    load_table,
    parse_list_arg,
    require_columns,
    write_excel_sheets,
    write_json,
    write_text,
)


def _iqr_outlier_count(series: pd.Series) -> int:
    clean = series.dropna()
    if len(clean) < 4:
        return 0
    q1 = clean.quantile(0.25)
    q3 = clean.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return int(((clean < lower) | (clean > upper)).sum())


def audit_dataframe(
    df: pd.DataFrame,
    meta: dict[str, Any],
    keys: list[str] | None = None,
    top_n: int = 5,
) -> dict[str, Any]:
    n_rows, n_cols = df.shape
    dup_rows = int(df.duplicated().sum())
    memory_mb = float(df.memory_usage(deep=True).sum() / (1024 * 1024))

    dict_rows: list[dict[str, Any]] = []
    risks: list[str] = []

    for col in df.columns:
        s = df[col]
        non_null = int(s.notna().sum())
        missing = int(s.isna().sum())
        miss_rate = (missing / n_rows * 100.0) if n_rows > 0 else 0.0
        nunique = int(s.nunique(dropna=True))
        sample_vals = s.dropna().head(3).tolist()
        sample_str = ", ".join(str(v)[:24] for v in sample_vals) if sample_vals else "-"

        dict_rows.append(
            {
                "列名": str(col),
                "数据类型": str(s.dtype),
                "非空数": non_null,
                "缺失数": missing,
                "缺失率(%)": round(miss_rate, 2),
                "唯一值数": nunique,
                "示例值": sample_str,
            }
        )

        if miss_rate >= 20.0:
            risks.append(f"列 `{col}` 缺失率较高（{miss_rate:.2f}%，缺失 {missing}/{n_rows} 行），需核实缺失机制。")
        if n_rows > 0 and nunique <= 1:
            risks.append(f"列 `{col}` 唯一值数仅为 {nunique}（常量或全空列），可能无区分度。")
        if (pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s)) and non_null > 0:
            parsed_num = pd.to_numeric(s.dropna(), errors="coerce")
            convertible = float(parsed_num.notna().mean())
            if 0.8 <= convertible < 1.0:
                risks.append(f"文本列 `{col}` 有 {convertible * 100:.1f}% 可转为数值，可能混入异常符号、单位或缺失标记。")

    if dup_rows > 0:
        risks.append(f"存在 {dup_rows} 行完全重复记录（占比 {dup_rows / max(n_rows, 1) * 100:.2f}%），请核对是否应去重。")

    # 主键检查
    key_audit: dict[str, Any] | None = None
    if keys:
        require_columns(df, keys, label="主键列")
        null_key_rows = int(df[keys].isna().any(axis=1).sum())
        dup_mask = df.duplicated(subset=keys, keep=False)
        dup_key_rows = int(dup_mask.sum())
        dup_key_groups = int(df.loc[dup_mask, keys].drop_duplicates().shape[0]) if dup_key_rows > 0 else 0
        sample_dups = df.loc[dup_mask, keys].drop_duplicates().head(top_n).to_dict(orient="records")
        is_unique = (null_key_rows == 0) and (dup_key_rows == 0)
        key_audit = {
            "keys": keys,
            "is_unique_and_complete": is_unique,
            "null_key_rows": null_key_rows,
            "duplicate_key_rows": dup_key_rows,
            "duplicate_key_groups": dup_key_groups,
            "sample_duplicate_keys": sample_dups,
        }
        if not is_unique:
            risks.append(
                f"主键 {keys} 不满足唯一且非空：含空值行 {null_key_rows} 条，重复主键涉及 {dup_key_rows} 行（{dup_key_groups} 组）。"
            )

    # 数值列统计摘要
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    numeric_rows: list[dict[str, Any]] = []
    for col in num_cols:
        s = df[col].dropna()
        if len(s) == 0:
            continue
        numeric_rows.append(
            {
                "列名": str(col),
                "样本数": int(len(s)),
                "均值": float(s.mean()),
                "标准差": float(s.std(ddof=1)) if len(s) > 1 else 0.0,
                "最小值": float(s.min()),
                "Q1(25%)": float(s.quantile(0.25)),
                "中位数": float(s.median()),
                "Q3(75%)": float(s.quantile(0.75)),
                "最大值": float(s.max()),
                "IQR疑似异常数": _iqr_outlier_count(s),
            }
        )

    # 分类列 Top 值分布
    cat_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()
    categorical_rows: list[dict[str, Any]] = []
    for col in cat_cols:
        vc = df[col].dropna().astype(str).value_counts().head(top_n)
        summary = "; ".join(f"{k} ({int(v)})" for k, v in vc.items()) if len(vc) > 0 else "-"
        categorical_rows.append(
            {
                "列名": str(col),
                "唯一值数": int(df[col].nunique(dropna=True)),
                f"前 {top_n} 高频取值": summary,
            }
        )

    return {
        "meta": meta,
        "shape": {"rows": n_rows, "columns": n_cols},
        "duplicate_rows": dup_rows,
        "memory_mb": round(memory_mb, 3),
        "key_audit": key_audit,
        "data_dictionary": dict_rows,
        "numeric_summary": numeric_rows,
        "categorical_summary": categorical_rows,
        "risks": risks,
    }


def render_audit_markdown(report: dict[str, Any]) -> str:
    meta = report["meta"]
    shape = report["shape"]
    lines = [
        f"# 数据审计报告：{meta['file_name']}",
        "",
        "## 1. 文件与规模概览",
        "",
        f"- **原始路径**: `{meta['path']}`（只读核查，未修改原文件）",
        f"- **文件格式**: `{meta['format']}`，大小 `{meta['size_bytes'] / 1024:.2f} KB`",
    ]
    if "encoding" in meta:
        lines.append(f"- **文本编码**: `{meta['encoding']}`")
    if "sheets" in meta:
        lines.append(f"- **Excel 工作表**: 当前读取 `{meta['selected_sheet']}`，全部工作表 `{meta['sheets']}`")
    lines.extend([
        f"- **数据维度**: `{shape['rows']}` 行 × `{shape['columns']}` 列（内存约 `{report['memory_mb']} MB`）",
        f"- **完全重复行**: `{report['duplicate_rows']}` 行",
        "",
    ])

    if report["key_audit"]:
        ka = report["key_audit"]
        lines.extend([
            "## 2. 主键唯一性核查",
            "",
            f"- **检查主键**: `{ka['keys']}`",
            f"- **唯一且非空**: `{'通过' if ka['is_unique_and_complete'] else '未通过'}`",
            f"- **含空值行数**: `{ka['null_key_rows']}`，**重复主键行数**: `{ka['duplicate_key_rows']}`（`{ka['duplicate_key_groups']}` 组）",
            "",
        ])

    lines.extend([
        "## 数据字典（字段结构与缺失统计）",
        "",
        dataframe_to_markdown(pd.DataFrame(report["data_dictionary"]), float_fmt=".2f"),
        "",
    ])

    if report["numeric_summary"]:
        lines.extend([
            "## 数值列分布摘要",
            "",
            dataframe_to_markdown(pd.DataFrame(report["numeric_summary"]), float_fmt=".4f"),
            "",
        ])

    if report["categorical_summary"]:
        lines.extend([
            "## 非数值列高频取值预览",
            "",
            dataframe_to_markdown(pd.DataFrame(report["categorical_summary"])),
            "",
        ])

    lines.append("## 风险与待核实提示")
    lines.append("")
    if report["risks"]:
        for item in report["risks"]:
            lines.append(f"- {item}")
    else:
        lines.append("- 本轮自动规则未检出明显结构性异常（仍需人工核对业务口径、单位与时间泄漏）。")

    return "\n".join(lines) + "\n"


def run_audit(args: Any) -> int:
    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    keys = parse_list_arg(args.key)
    report = audit_dataframe(df, meta, keys=keys, top_n=args.top_n)
    md = render_audit_markdown(report)
    print(md)

    if args.out:
        out_path = write_text(args.out, md)
        print(f"[paperkit] 已保存审计报告: {out_path}")
    if args.json_out:
        json_path = write_json(args.json_out, report)
        print(f"[paperkit] 已保存审计 JSON 证据: {json_path}")
    if args.excel_out:
        sheets: dict[str, pd.DataFrame] = {
            "数据字典": pd.DataFrame(report["data_dictionary"]),
        }
        if report["numeric_summary"]:
            sheets["数值摘要"] = pd.DataFrame(report["numeric_summary"])
        if report["categorical_summary"]:
            sheets["非数值预览"] = pd.DataFrame(report["categorical_summary"])
        xlsx_path = write_excel_sheets(args.excel_out, sheets)
        print(f"[paperkit] 已保存审计 Excel 汇总: {xlsx_path}")
    return 0
