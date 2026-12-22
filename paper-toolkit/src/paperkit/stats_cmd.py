"""统计描述、相关性、假设检验、OLS 回归与基线模型评估（对应 S3 / S5 / S6 / S7）。"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from .utils import (
    PaperkitError,
    dataframe_to_latex_booktabs,
    dataframe_to_markdown,
    load_table,
    parse_list_arg,
    require_columns,
    write_excel_sheets,
    write_json,
    write_text,
)


def _sig_stars(p: float) -> str:
    if p is None or math.isnan(p):
        return ""
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return ""


def _select_numeric_cols(df: pd.DataFrame, cols_arg: str | None) -> list[str]:
    if cols_arg:
        cols = parse_list_arg(cols_arg) or []
        require_columns(df, cols)
        non_num = [c for c in cols if not pd.api.types.is_numeric_dtype(df[c])]
        if non_num:
            raise PaperkitError(f"以下列不是数值类型，无法进行数值统计: {non_num}")
        return cols
    cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if not cols:
        raise PaperkitError("数据表中未找到可用的数值列。")
    return cols


def _export_outputs(
    args: Any,
    md_text: str,
    primary_df: pd.DataFrame,
    json_payload: dict[str, Any],
    latex_caption: str = "",
    latex_label: str = "",
    excel_sheets: dict[str, pd.DataFrame] | None = None,
) -> None:
    print(md_text)
    if getattr(args, "out", None):
        p = write_text(args.out, md_text)
        print(f"[paperkit] 已保存 Markdown 报告: {p}")
    if getattr(args, "latex_out", None):
        tex = dataframe_to_latex_booktabs(primary_df, caption=latex_caption, label=latex_label)
        p = write_text(args.latex_out, tex)
        print(f"[paperkit] 已保存 LaTeX 三线表: {p}")
    if getattr(args, "json_out", None):
        p = write_json(args.json_out, json_payload)
        print(f"[paperkit] 已保存 JSON 证据: {p}")
    if getattr(args, "excel_out", None):
        sheets = excel_sheets or {"统计结果": primary_df}
        p = write_excel_sheets(args.excel_out, sheets)
        print(f"[paperkit] 已保存 Excel 汇总: {p}")


def run_describe(args: Any) -> int:
    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    cols = _select_numeric_cols(df, args.cols)

    rows: list[dict[str, Any]] = []
    if args.group:
        require_columns(df, [args.group], label="分组列")
        for g_val, g_df in df.groupby(args.group, dropna=False):
            g_name = "缺失" if pd.isna(g_val) else str(g_val)
            for col in cols:
                s = g_df[col].dropna()
                if len(s) == 0:
                    continue
                rows.append(_desc_row(col, s, group=g_name))
    else:
        for col in cols:
            s = df[col].dropna()
            if len(s) == 0:
                continue
            rows.append(_desc_row(col, s))

    res_df = pd.DataFrame(rows)
    title = f"# 描述性统计表（{meta['file_name']}）"
    md = "\n".join([title, "", dataframe_to_markdown(res_df), ""]) + "\n"
    _export_outputs(
        args,
        md,
        res_df,
        {"meta": meta, "group": args.group, "table": rows},
        latex_caption=f"描述性统计结果（{meta['file_name']}）",
        latex_label="tab:describe",
    )
    return 0


def _desc_row(col: str, s: pd.Series, group: str | None = None) -> dict[str, Any]:
    row: dict[str, Any] = {}
    if group is not None:
        row["分组"] = group
    row.update(
        {
            "变量": str(col),
            "样本数": int(len(s)),
            "均值": float(s.mean()),
            "标准差": float(s.std(ddof=1)) if len(s) > 1 else 0.0,
            "最小值": float(s.min()),
            "Q1": float(s.quantile(0.25)),
            "中位数": float(s.median()),
            "Q3": float(s.quantile(0.75)),
            "最大值": float(s.max()),
            "偏度": float(s.skew()) if len(s) > 2 else float("nan"),
            "峰度": float(s.kurt()) if len(s) > 3 else float("nan"),
        }
    )
    return row


def run_corr(args: Any) -> int:
    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    cols = _select_numeric_cols(df, args.cols)
    if len(cols) < 2:
        raise PaperkitError("相关性分析至少需要 2 个数值列。")

    method = args.method.lower()
    n = len(cols)
    r_mat = pd.DataFrame(index=cols, columns=cols, dtype=float)
    p_mat = pd.DataFrame(index=cols, columns=cols, dtype=float)
    fmt_mat = pd.DataFrame(index=cols, columns=cols, dtype=object)

    for i in range(n):
        for j in range(n):
            if i == j:
                r_mat.iloc[i, j] = 1.0
                p_mat.iloc[i, j] = 0.0
                fmt_mat.iloc[i, j] = "1.000"
                continue
            pair = df[[cols[i], cols[j]]].dropna()
            if len(pair) < 3 or pair[cols[i]].nunique() < 2 or pair[cols[j]].nunique() < 2:
                r_val, p_val = float("nan"), float("nan")
            elif method == "pearson":
                r_val, p_val = scipy_stats.pearsonr(pair[cols[i]], pair[cols[j]])
            elif method == "spearman":
                r_val, p_val = scipy_stats.spearmanr(pair[cols[i]], pair[cols[j]])
            elif method == "kendall":
                r_val, p_val = scipy_stats.kendalltau(pair[cols[i]], pair[cols[j]])
            else:
                raise PaperkitError(f"不支持的相关方法: {method}")

            r_mat.iloc[i, j] = float(r_val)
            p_mat.iloc[i, j] = float(p_val)
            fmt_mat.iloc[i, j] = "-" if math.isnan(r_val) else f"{r_val:.3f}{_sig_stars(float(p_val))}"

    display_df = fmt_mat.reset_index().rename(columns={"index": "变量"})
    p_df = p_mat.reset_index().rename(columns={"index": "变量"})

    lines = [
        f"# 相关性矩阵（{method.capitalize()}，{meta['file_name']}）",
        "",
        "注：`* p<0.05`，`** p<0.01`，`*** p<0.001`（成对删除缺失值后计算）。",
        "",
        dataframe_to_markdown(display_df),
        "",
        "## 对应 p 值矩阵",
        "",
        dataframe_to_markdown(p_df, float_fmt=".4g"),
        "",
    ]
    md = "\n".join(lines) + "\n"
    _export_outputs(
        args,
        md,
        display_df,
        {
            "meta": meta,
            "method": method,
            "columns": cols,
            "r_matrix": r_mat.to_dict(),
            "p_matrix": p_mat.to_dict(),
        },
        latex_caption=f"{method.capitalize()} 相关系数矩阵（* p<0.05, ** p<0.01, *** p<0.001）",
        latex_label="tab:correlation",
        excel_sheets={"相关系数(带星号)": display_df, "相关系数(数值)": r_mat.reset_index(), "p值矩阵": p_df},
    )
    return 0


def run_normality(args: Any) -> int:
    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    cols = _select_numeric_cols(df, args.cols)
    alpha = args.alpha

    rows: list[dict[str, Any]] = []
    for col in cols:
        s = df[col].dropna().to_numpy(dtype=float)
        n = len(s)
        if n < 3 or np.std(s, ddof=1) == 0:
            rows.append(
                {
                    "变量": col,
                    "样本数": n,
                    "检验方法": "无法检验",
                    "统计量": float("nan"),
                    "p值": float("nan"),
                    f"结论(α={alpha})": "样本不足或方差为 0",
                }
            )
            continue

        chosen = args.test
        if chosen == "auto":
            chosen = "shapiro" if n <= 5000 else "normaltest"

        if chosen == "shapiro":
            stat, p = scipy_stats.shapiro(s[:5000])
            method_name = "Shapiro-Wilk"
        elif chosen == "normaltest":
            if n < 8:
                stat, p = scipy_stats.shapiro(s)
                method_name = "Shapiro-Wilk (n<8回退)"
            else:
                stat, p = scipy_stats.normaltest(s)
                method_name = "D'Agostino-Pearson"
        elif chosen == "ks":
            z = (s - np.mean(s)) / np.std(s, ddof=1)
            stat, p = scipy_stats.kstest(z, "norm")
            method_name = "KS (标准化正态)"
        else:
            raise PaperkitError(f"不支持的正态性检验: {chosen}")

        verdict = "不拒绝正态分布" if p >= alpha else "显著偏离正态分布"
        rows.append(
            {
                "变量": col,
                "样本数": n,
                "检验方法": method_name,
                "统计量": float(stat),
                "p值": float(p),
                f"结论(α={alpha})": verdict,
            }
        )

    res_df = pd.DataFrame(rows)
    md = "\n".join([f"# 正态性检验（{meta['file_name']}）", "", dataframe_to_markdown(res_df), ""]) + "\n"
    _export_outputs(
        args,
        md,
        res_df,
        {"meta": meta, "alpha": alpha, "results": rows},
        latex_caption=f"变量正态性检验结果（α={alpha}）",
        latex_label="tab:normality",
    )
    return 0


def run_compare(args: Any) -> int:
    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    require_columns(df, [args.value, args.group])
    if not pd.api.types.is_numeric_dtype(df[args.value]):
        raise PaperkitError(f"目标指标列 '{args.value}' 必须为数值型。")

    sub = df[[args.group, args.value]].dropna()
    grouped = [(str(k), g[args.value].to_numpy(dtype=float)) for k, g in sub.groupby(args.group)]
    grouped = [(k, arr) for k, arr in grouped if len(arr) > 0]
    k_groups = len(grouped)
    if k_groups < 2:
        raise PaperkitError(f"分组列 '{args.group}' 有效组数不足 2 组（当前仅 {k_groups} 组）。")

    alpha = args.alpha
    group_rows = []
    normal_flags = []
    for name, arr in grouped:
        norm_p = float("nan")
        is_norm = False
        if 3 <= len(arr) <= 5000 and np.std(arr, ddof=1) > 0:
            _, norm_p = scipy_stats.shapiro(arr)
            is_norm = norm_p >= alpha
        normal_flags.append(is_norm)
        group_rows.append(
            {
                "组别": name,
                "样本数": int(len(arr)),
                "均值": float(np.mean(arr)),
                "标准差": float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0,
                "中位数": float(np.median(arr)),
                "IQR": float(np.percentile(arr, 75) - np.percentile(arr, 25)),
                "正态性p值": norm_p,
            }
        )

    arrays = [arr for _, arr in grouped]
    _, lev_p = scipy_stats.levene(*arrays) if all(len(a) >= 2 for a in arrays) else (float("nan"), float("nan"))
    equal_var = bool(not math.isnan(lev_p) and lev_p >= alpha)

    chosen = args.test.lower()
    if chosen == "auto":
        if k_groups == 2:
            if all(normal_flags) and equal_var:
                chosen = "ttest"
            elif all(normal_flags):
                chosen = "welch"
            else:
                chosen = "mannwhitney"
        else:
            chosen = "anova" if (all(normal_flags) and equal_var) else "kruskal"

    effect_name = ""
    effect_val = float("nan")
    if chosen in {"ttest", "welch", "mannwhitney"} and k_groups != 2:
        raise PaperkitError(f"检验 '{chosen}' 仅支持 2 组比较，当前有 {k_groups} 组；请使用 auto / anova / kruskal。")

    if chosen == "ttest":
        stat, p_val = scipy_stats.ttest_ind(arrays[0], arrays[1], equal_var=True)
        method_label = "独立样本 t 检验 (Student)"
        n1, n2 = len(arrays[0]), len(arrays[1])
        s_pool = math.sqrt(((n1 - 1) * np.var(arrays[0], ddof=1) + (n2 - 1) * np.var(arrays[1], ddof=1)) / max(n1 + n2 - 2, 1))
        effect_name = "Cohen's d"
        effect_val = float((np.mean(arrays[0]) - np.mean(arrays[1])) / s_pool) if s_pool > 0 else float("nan")
    elif chosen == "welch":
        stat, p_val = scipy_stats.ttest_ind(arrays[0], arrays[1], equal_var=False)
        method_label = "Welch 异方差 t 检验"
        s_avg = math.sqrt((np.var(arrays[0], ddof=1) + np.var(arrays[1], ddof=1)) / 2.0)
        effect_name = "Cohen's d"
        effect_val = float((np.mean(arrays[0]) - np.mean(arrays[1])) / s_avg) if s_avg > 0 else float("nan")
    elif chosen == "mannwhitney":
        stat, p_val = scipy_stats.mannwhitneyu(arrays[0], arrays[1], alternative="two-sided")
        method_label = "Mann-Whitney U 非参数检验"
        effect_name = "Rank-biserial r"
        effect_val = float(1.0 - (2.0 * stat) / (len(arrays[0]) * len(arrays[1])))
    elif chosen == "anova":
        stat, p_val = scipy_stats.f_oneway(*arrays)
        method_label = "单因素方差分析 (One-way ANOVA)"
        grand_mean = float(np.mean(np.concatenate(arrays)))
        ss_between = sum(len(a) * (float(np.mean(a)) - grand_mean) ** 2 for a in arrays)
        ss_total = sum(float(np.sum((a - grand_mean) ** 2)) for a in arrays)
        effect_name = "η² (Eta-squared)"
        effect_val = float(ss_between / ss_total) if ss_total > 0 else float("nan")
    elif chosen == "kruskal":
        stat, p_val = scipy_stats.kruskal(*arrays)
        method_label = "Kruskal-Wallis H 非参数检验"
        n_total = sum(len(a) for a in arrays)
        effect_name = "ε² (Epsilon-squared)"
        effect_val = float((stat - k_groups + 1) / (n_total - k_groups)) if n_total > k_groups else float("nan")
    else:
        raise PaperkitError(f"不支持的组间比较检验: {chosen}")

    summary_df = pd.DataFrame(group_rows)
    verdict = "组间存在统计显著差异" if p_val < alpha else "未检出统计显著差异"
    test_summary = {
        "method": method_label,
        "groups": k_groups,
        "levene_p": float(lev_p),
        "statistic": float(stat),
        "p_value": float(p_val),
        "significance": _sig_stars(float(p_val)),
        "effect_name": effect_name,
        "effect_value": effect_val,
        "alpha": alpha,
        "verdict": verdict,
    }

    lines = [
        f"# 组间差异检验：`{args.value}` 按 `{args.group}` 分组",
        "",
        f"- **选用检验**: `{method_label}`（Levene 方差齐性检验 `p = {lev_p:.4g}`）",
        f"- **检验结果**: 统计量 = `{stat:.4f}`，`p = {p_val:.4g}` `{_sig_stars(float(p_val))}`（α = {alpha} → **{verdict}**）",
        f"- **效应量**: `{effect_name} = {effect_val:.4f}`",
        "",
        "## 各组描述统计",
        "",
        dataframe_to_markdown(summary_df),
        "",
    ]
    md = "\n".join(lines) + "\n"
    _export_outputs(
        args,
        md,
        summary_df,
        {"meta": meta, "value": args.value, "group": args.group, "test": test_summary, "group_summary": group_rows},
        latex_caption=f"{args.value} 按 {args.group} 分组统计与 {method_label} 结果（p={p_val:.4g}）",
        latex_label="tab:compare",
    )
    return 0


def run_ols(args: Any) -> int:
    import statsmodels.api as sm
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    from statsmodels.stats.stattools import durbin_watson

    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    features = parse_list_arg(args.features)
    if not features:
        raise PaperkitError("请通过 --features 指定至少一个自变量列（逗号分隔）。")
    require_columns(df, [args.target] + features)

    work = df[[args.target] + features].apply(pd.to_numeric, errors="coerce").dropna()
    if len(work) <= len(features) + 1:
        raise PaperkitError(f"去除缺失值后样本量仅 {len(work)}，不足以拟合含 {len(features)} 个特征的 OLS 回归。")

    y = work[args.target]
    X = work[features]
    if not args.no_const:
        X = sm.add_constant(X, has_constant="add")

    model = sm.OLS(y, X)
    fit = model.fit(cov_type=args.robust) if args.robust else model.fit()

    # 计算 VIF（共线性诊断）
    vif_map: dict[str, float | None] = {}
    if X.shape[1] >= 2:
        X_vals = X.to_numpy(dtype=float)
        for idx, col_name in enumerate(X.columns):
            if col_name == "const":
                vif_map[col_name] = None
            else:
                try:
                    vif_map[col_name] = float(variance_inflation_factor(X_vals, idx))
                except Exception:
                    vif_map[col_name] = None
    else:
        for col_name in X.columns:
            vif_map[col_name] = None

    conf_int = fit.conf_int()
    coef_rows = []
    for name in X.columns:
        p_val = float(fit.pvalues[name])
        coef_rows.append(
            {
                "变量": name,
                "系数(Coef)": float(fit.params[name]),
                "标准误(SE)": float(fit.bse[name]),
                "t值": float(fit.tvalues[name]),
                "p值": p_val,
                "显著性": _sig_stars(p_val) or "ns",
                "95%CI下界": float(conf_int.loc[name, 0]),
                "95%CI上界": float(conf_int.loc[name, 1]),
                "VIF": vif_map.get(name),
            }
        )

    coef_df = pd.DataFrame(coef_rows)
    dw = float(durbin_watson(fit.resid))
    fit_stats = {
        "n_obs": int(fit.nobs),
        "r_squared": float(fit.rsquared),
        "adj_r_squared": float(fit.rsquared_adj),
        "f_statistic": float(fit.fvalue) if fit.fvalue is not None else float("nan"),
        "f_pvalue": float(fit.f_pvalue) if fit.f_pvalue is not None else float("nan"),
        "aic": float(fit.aic),
        "bic": float(fit.bic),
        "durbin_watson": dw,
        "cov_type": args.robust or "nonrobust",
    }

    lines = [
        f"# OLS 线性回归结果：因变量 `{args.target}`",
        "",
        f"- **有效样本量**: `n = {fit_stats['n_obs']}`（协方差类型: `{fit_stats['cov_type']}`）",
        f"- **拟合优度**: `R² = {fit_stats['r_squared']:.4f}`，`Adj-R² = {fit_stats['adj_r_squared']:.4f}`",
        f"- **整体显著性**: `F = {fit_stats['f_statistic']:.4f}`，`p(F) = {fit_stats['f_pvalue']:.4g}`",
        f"- **信息准则与残差**: `AIC = {fit_stats['aic']:.2f}`，`BIC = {fit_stats['bic']:.2f}`，`Durbin-Watson = {dw:.4f}`",
        "",
        "## 回归系数与共线性诊断（VIF）",
        "",
        dataframe_to_markdown(coef_df),
        "",
        "注：`* p<0.05`，`** p<0.01`，`*** p<0.001`，`ns` 表示不显著；一般 `VIF > 10` 提示较强多重共线性。",
        "",
    ]
    md = "\n".join(lines) + "\n"
    _export_outputs(
        args,
        md,
        coef_df,
        {"meta": meta, "target": args.target, "features": features, "fit": fit_stats, "coefficients": coef_rows},
        latex_caption=f"OLS 回归分析结果（因变量: {args.target}, R²={fit_stats['r_squared']:.4f}）",
        latex_label="tab:ols",
        excel_sheets={"回归系数": coef_df, "模型拟合度": pd.DataFrame([fit_stats])},
    )
    return 0


def run_baseline(args: Any) -> int:
    from sklearn.compose import ColumnTransformer
    from sklearn.dummy import DummyClassifier, DummyRegressor
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.model_selection import KFold, StratifiedKFold, cross_validate
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    df, meta = load_table(args.input, sheet=args.sheet, encoding=args.encoding)
    require_columns(df, [args.target], label="目标列")

    features = parse_list_arg(args.features)
    if features:
        require_columns(df, features, label="特征列")
    else:
        features = [c for c in df.columns if c != args.target]
    if not features:
        raise PaperkitError("没有可用于建模的特征列。")

    work = df[features + [args.target]].dropna(subset=[args.target]).copy()
    if len(work) < 6:
        raise PaperkitError(f"有效样本量仅 {len(work)}，无法运行交叉验证基线。")

    X = work[features]
    y = work[args.target]

    task = args.task.lower()
    if task == "auto":
        if pd.api.types.is_numeric_dtype(y) and y.nunique() > 10:
            task = "regression"
        else:
            task = "classification"

    num_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols = [c for c in features if c not in num_cols]

    transformers = []
    if num_cols:
        transformers.append(
            (
                "num",
                Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]),
                num_cols,
            )
        )
    if cat_cols:
        transformers.append(
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                cat_cols,
            )
        )

    preprocess = ColumnTransformer(transformers=transformers, remainder="drop")
    seed = args.seed

    if task == "regression":
        y_num = pd.to_numeric(y, errors="coerce")
        valid = y_num.notna()
        X, y_target = X.loc[valid], y_num.loc[valid]
        cv_splits = min(args.cv, len(y_target))
        cv = KFold(n_splits=cv_splits, shuffle=True, random_state=seed)
        models = [
            ("Dummy(均值基线)", DummyRegressor(strategy="mean")),
            ("Ridge(线性基线)", Ridge(alpha=1.0)),
            ("RandomForest(树集成)", RandomForestRegressor(n_estimators=120, random_state=seed, n_jobs=-1)),
        ]
        scoring = {
            "mae": "neg_mean_absolute_error",
            "rmse": "neg_root_mean_squared_error",
            "r2": "r2",
        }
    elif task == "classification":
        y_target = y.astype(str)
        class_counts = y_target.value_counts()
        if len(class_counts) < 2:
            raise PaperkitError("分类目标列少于 2 个类别，无法进行分类评估。")
        min_cls = int(class_counts.min())
        cv_splits = min(args.cv, min_cls)
        if cv_splits < 2:
            raise PaperkitError(f"最小类别样本数仅为 {min_cls}，无法执行分层交叉验证。")
        cv = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=seed)
        models = [
            ("Dummy(众数基线)", DummyClassifier(strategy="most_frequent")),
            ("LogisticRegression(线性基线)", LogisticRegression(max_iter=1000, random_state=seed)),
            ("RandomForest(树集成)", RandomForestClassifier(n_estimators=120, random_state=seed, n_jobs=-1)),
        ]
        scoring = {
            "accuracy": "accuracy",
            "f1_macro": "f1_macro",
        }
        if len(class_counts) == 2:
            scoring["roc_auc"] = "roc_auc"
    else:
        raise PaperkitError(f"不支持的任务类型: {task}（可选 auto / regression / classification）")

    result_rows: list[dict[str, Any]] = []
    rf_pipe: Pipeline | None = None

    for model_name, estimator in models:
        pipe = Pipeline([("prep", preprocess), ("model", estimator)])
        scores = cross_validate(pipe, X, y_target, cv=cv, scoring=scoring, return_train_score=False)
        row: dict[str, Any] = {"模型": model_name}
        if task == "regression":
            mae = -scores["test_mae"]
            rmse = -scores["test_rmse"]
            r2 = scores["test_r2"]
            row["MAE(均值±标准差)"] = f"{mae.mean():.4f} ± {mae.std():.4f}"
            row["RMSE(均值±标准差)"] = f"{rmse.mean():.4f} ± {rmse.std():.4f}"
            row["R²(均值±标准差)"] = f"{r2.mean():.4f} ± {r2.std():.4f}"
        else:
            acc = scores["test_accuracy"]
            f1 = scores["test_f1_macro"]
            row["Accuracy(均值±标准差)"] = f"{acc.mean():.4f} ± {acc.std():.4f}"
            row["Macro-F1(均值±标准差)"] = f"{f1.mean():.4f} ± {f1.std():.4f}"
            if "test_roc_auc" in scores:
                auc = scores["test_roc_auc"]
                row["ROC-AUC(均值±标准差)"] = f"{auc.mean():.4f} ± {auc.std():.4f}"
        result_rows.append(row)
        if "RandomForest" in model_name:
            rf_pipe = pipe

    # 拟合树模型提取前 10 特征重要性
    importance_rows: list[dict[str, Any]] = []
    if rf_pipe is not None:
        rf_pipe.fit(X, y_target)
        feat_names = rf_pipe.named_steps["prep"].get_feature_names_out()
        importances = rf_pipe.named_steps["model"].feature_importances_
        pairs = sorted(zip(feat_names, importances), key=lambda kv: kv[1], reverse=True)[:10]
        for fname, imp in pairs:
            clean_name = str(fname).replace("num__", "").replace("cat__", "")
            importance_rows.append({"特征": clean_name, "相对重要性": float(imp)})

    res_df = pd.DataFrame(result_rows)
    imp_df = pd.DataFrame(importance_rows)

    lines = [
        f"# 基线模型交叉验证对比（任务: `{task}`，目标: `{args.target}`）",
        "",
        f"- **有效样本**: `n = {len(y_target)}`，**特征数**: `{len(features)}`（数值 `{len(num_cols)}` / 类别 `{len(cat_cols)}`）",
        f"- **验证协议**: `{cv_splits}` 折交叉验证，`random_state = {seed}`；缺失填补、标准化与独热编码均在折内拟合，无数据泄漏。",
        "",
        "## 模型对比表",
        "",
        dataframe_to_markdown(res_df),
        "",
    ]
    if not imp_df.empty:
        lines.extend([
            "## RandomForest 前 10 特征重要性（参考）",
            "",
            dataframe_to_markdown(imp_df),
            "",
        ])

    md = "\n".join(lines) + "\n"
    sheets = {"基线对比": res_df}
    if not imp_df.empty:
        sheets["特征重要性"] = imp_df
    _export_outputs(
        args,
        md,
        res_df,
        {
            "meta": meta,
            "task": task,
            "target": args.target,
            "features": features,
            "cv_splits": cv_splits,
            "seed": seed,
            "comparison": result_rows,
            "feature_importance": importance_rows,
        },
        latex_caption=f"基线模型 {cv_splits} 折交叉验证对比（目标变量: {args.target}）",
        latex_label="tab:baseline",
        excel_sheets=sheets,
    )
    return 0
