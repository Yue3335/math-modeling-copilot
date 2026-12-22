"""公共读写、表格格式化、字体检测与证据导出工具。"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


class PaperkitError(Exception):
    """面向用户的友好错误，CLI 将简洁打印而非输出冗长堆栈。"""


def configure_stdio() -> None:
    """在 Windows 等终端环境中尽量启用 UTF-8 输出，避免中文打印报错。"""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def parse_list_arg(value: str | None) -> list[str] | None:
    """解析逗号分隔参数，返回去空白后的字符串列表。"""
    if value is None:
        return None
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or None


def ensure_parent(path: str | Path) -> Path:
    """确保输出文件的父目录存在。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def write_text(path: str | Path, content: str) -> Path:
    target = ensure_parent(path)
    target.write_text(content, encoding="utf-8")
    return target


def _json_default(obj: Any) -> Any:
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        val = float(obj)
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if isinstance(obj, Path):
        return str(obj)
    if pd.isna(obj):
        return None
    return str(obj)


def _sanitize_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, (np.floating,)):
        val = float(obj)
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, (np.integer,)):
        return int(obj)
    return obj


def write_json(path: str | Path, payload: Any) -> Path:
    target = ensure_parent(path)
    cleaned = _sanitize_json(payload)
    text = json.dumps(cleaned, ensure_ascii=False, indent=2, default=_json_default)
    target.write_text(text + "\n", encoding="utf-8")
    return target


def write_excel_sheets(path: str | Path, sheets: dict[str, pd.DataFrame]) -> Path:
    """使用 openpyxl 将多个 DataFrame 写入同一个 Excel 工作簿。"""
    target = ensure_parent(path)
    with pd.ExcelWriter(target, engine="openpyxl") as writer:
        for name, df in sheets.items():
            safe_name = str(name)[:31] or "Sheet1"
            df.to_excel(writer, sheet_name=safe_name, index=False)
    return target


def parse_sheet_arg(sheet: str | None) -> str | int:
    if sheet is None:
        return 0
    try:
        return int(sheet)
    except ValueError:
        return sheet


def load_table(
    path: str | Path,
    sheet: str | None = None,
    encoding: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """只读方式加载 CSV/TSV/Excel/JSON 表格，返回 (DataFrame, 元信息)。"""
    file_path = Path(path)
    if not file_path.exists():
        raise PaperkitError(f"找不到输入文件: {file_path}")

    suffix = file_path.suffix.lower()
    meta: dict[str, Any] = {
        "path": str(file_path.resolve()),
        "file_name": file_path.name,
        "size_bytes": file_path.stat().st_size,
        "format": suffix.lstrip(".") or "unknown",
    }

    if suffix in {".csv", ".tsv", ".txt"}:
        sep = "\t" if suffix == ".tsv" else ","
        encodings = [encoding] if encoding else ["utf-8-sig", "utf-8", "gb18030", "gbk", "latin1"]
        last_err: Exception | None = None
        for enc in encodings:
            try:
                df = pd.read_csv(file_path, sep=sep, encoding=enc)
                meta["encoding"] = enc
                meta["separator"] = sep
                return df, meta
            except UnicodeDecodeError as exc:
                last_err = exc
        raise PaperkitError(f"无法解码文本表格 {file_path}（最后错误: {last_err}），请通过 --encoding 指定编码。")

    if suffix in {".xlsx", ".xlsm"}:
        with pd.ExcelFile(file_path, engine="openpyxl") as excel:
            sheet_names = list(excel.sheet_names)
            sheet_target = parse_sheet_arg(sheet)
            if isinstance(sheet_target, int):
                if sheet_target < 0 or sheet_target >= len(sheet_names):
                    raise PaperkitError(f"工作表索引 {sheet_target} 超出范围，共 {len(sheet_names)} 个工作表: {sheet_names}")
                resolved_sheet = sheet_names[sheet_target]
            else:
                if sheet_target not in sheet_names:
                    raise PaperkitError(f"找不到工作表 '{sheet_target}'，可用工作表: {sheet_names}")
                resolved_sheet = sheet_target
            df = pd.read_excel(excel, sheet_name=resolved_sheet)
        meta["sheets"] = sheet_names
        meta["selected_sheet"] = resolved_sheet
        return df, meta

    if suffix == ".json":
        df = pd.read_json(file_path)
        return df, meta

    raise PaperkitError(f"暂不支持的表格格式 '{suffix}'，支持 .csv / .tsv / .xlsx / .xlsm / .json")


def require_columns(df: pd.DataFrame, cols: list[str], label: str = "列") -> list[str]:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        available = ", ".join(map(str, df.columns.tolist()[:20]))
        raise PaperkitError(f"找不到指定的{label}: {missing}。当前表包含列: [{available}]")
    return cols


def format_cell(value: Any, float_fmt: str = ".4f") -> str:
    if value is None:
        return "-"
    if isinstance(value, (bool, np.bool_)):
        return "是" if bool(value) else "否"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        val = float(value)
        if math.isnan(val) or math.isinf(val):
            return "-"
        return format(val, float_fmt)
    try:
        if pd.isna(value):
            return "-"
    except Exception:
        pass
    return str(value)


def dataframe_to_markdown(df: pd.DataFrame, float_fmt: str = ".4f", index: bool = False) -> str:
    """不依赖额外第三方库，直接输出标准 Markdown 表格。"""
    work = df.reset_index() if index else df.copy()
    headers = [str(c).replace("|", "\\|") for c in work.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        cells = [
            format_cell(val, float_fmt=float_fmt).replace("|", "\\|").replace("\n", " ")
            for val in row.tolist()
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _escape_latex(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    out = []
    for ch in text:
        out.append(replacements.get(ch, ch))
    return "".join(out)


def dataframe_to_latex_booktabs(
    df: pd.DataFrame,
    caption: str = "",
    label: str = "",
    float_fmt: str = ".4f",
    index: bool = False,
) -> str:
    """输出论文常用的 booktabs 三线表 LaTeX 代码。"""
    work = df.reset_index() if index else df.copy()
    col_spec = []
    for col in work.columns:
        if pd.api.types.is_numeric_dtype(work[col]):
            col_spec.append("r")
        else:
            col_spec.append("l")
    align = "".join(col_spec)

    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
    ]
    if caption:
        lines.append(rf"\caption{{{_escape_latex(caption)}}}")
    if label:
        lines.append(rf"\label{{{label}}}")
    lines.extend([
        rf"\begin{{tabular}}{{{align}}}",
        r"\toprule",
        " & ".join(_escape_latex(str(c)) for c in work.columns) + r" \\",
        r"\midrule",
    ])
    for _, row in work.iterrows():
        cells = [_escape_latex(format_cell(v, float_fmt=float_fmt)) for v in row.tolist()]
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
    ])
    return "\n".join(lines) + "\n"


def has_latex() -> bool:
    return shutil.which("latex") is not None or shutil.which("pdflatex") is not None


CJK_FONT_CANDIDATES = [
    "Microsoft YaHei",
    "SimHei",
    "PingFang SC",
    "Hiragino Sans GB",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "WenQuanYi Micro Hei",
    "STHeiti",
    "SimSun",
    "Songti SC",
    "Arial Unicode MS",
]


def detect_cjk_font() -> str | None:
    """检测系统中可用的中文字体名称。"""
    try:
        from matplotlib import font_manager

        available = {f.name for f in font_manager.fontManager.ttflist}
        for candidate in CJK_FONT_CANDIDATES:
            if candidate in available:
                return candidate
        for name in sorted(available):
            low = name.lower()
            if any(k in low for k in ("yahei", "simhei", "pingfang", "noto sans cjk", "source han", "heiti", "songti")):
                return name
    except Exception:
        return None
    return None
