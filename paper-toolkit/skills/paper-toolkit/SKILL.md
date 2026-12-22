---
name: paper-toolkit
description: 在数学建模与论文写作中使用单环境命令行工具 paperkit 完成环境复现核验、数据审计、统计检验与三线表导出、基线建模评估、科研论文高清/交互绘图及论文配图批处理。
---

# paper-toolkit 使用指南

本技能将 `paperkit` 命令行工具与数学建模协作流程（`S2 数据审计`、`S3/S5/S6 基线与检验`、`S7/S8 论文图表与三线表`、`S10 复现留档`）结合，所有功能均运行在单一 Python 命令环境中。

## 1. 确认命令环境

优先按以下顺序调用 `paperkit`：

1. 直接尝试 `paperkit env`（当前终端已激活虚拟环境或全局已安装）。
2. 若未在 `PATH` 中，调用本插件目录下的独立虚拟环境可执行文件：
   - Windows: `<plugin-dir>\.venv\Scripts\paperkit.exe`
   - macOS / Linux: `<plugin-dir>/.venv/bin/paperkit`
3. 若 `.venv` 尚未创建，先执行一键安装脚本（仅需执行一次）：
   - Windows: `powershell -ExecutionPolicy Bypass -File "<plugin-dir>\install.ps1"`（国内网络可追加 `-Mirror tsinghua`）
   - macOS / Linux: `bash "<plugin-dir>/install.sh"`（国内网络可追加 `--mirror tsinghua`）

## 2. 按论文写作阶段选用子命令

### 环境留档与自检（对应 S5 / S10 复现）

```bash
paperkit env --out results/env_report.md --json-out results/env_report.json
```

检查 Python 及 11 个常用论文库（NumPy、Pandas、Matplotlib、Seaborn、SciPy、Statsmodels、Openpyxl、Pillow、Plotly、SciencePlots、Scikit-learn）的版本、可用中文字体与 LaTeX 状态，生成可直接附入附录或复现说明的环境清单。

### 数据体检与数据字典（对应 S2 数据审计）

```bash
paperkit audit data/raw.xlsx --sheet 0 --key id --out results/audit.md --json-out results/audit.json
```

只读解析 CSV/TSV/Excel，自动输出维度、工作表清单、字段类型、缺失率、唯一值、主键唯一性与重复行检查、数值分布摘要，不修改原始附件。

### 统计检验、三线表与基线模型（对应 S3 / S5 / S6 / S7）

```bash
# 1) 描述统计三线表（同时支持 Markdown、LaTeX 与 Excel 输出）
paperkit stats describe data.csv --cols x1,x2,y --out results/desc.md --latex-out results/desc.tex

# 2) 相关性矩阵与显著性 p 值（pearson 或 spearman）
paperkit stats corr data.csv --method spearman --out results/corr.md --json-out results/corr.json

# 3) 正态性检验（Shapiro-Wilk / KS）
paperkit stats normality data.csv --cols x1,y --out results/normality.md

# 4) 组间差异检验（自动支持 t-test / Welch / Mann-Whitney / ANOVA / Kruskal）
paperkit stats compare data.csv --value score --group treatment --test auto --out results/compare.md

# 5) OLS 回归分析与 VIF 共线性诊断
paperkit stats ols data.csv --target y --features x1,x2,x3 --out results/ols.md --latex-out results/ols.tex

# 6) 快速基线模型（K 折交叉验证 + StandardScaler 防泄漏 + 特征重要性）
paperkit stats baseline data.csv --target y --task regression --cv 5 --seed 42 --out results/baseline.md
```

### 科研论文绘图与交互图（对应 S7 / S8）

```bash
# 折线图 / 柱状图 / 散点图 / 相关性热图 / 直方图 / 箱线图 / 小提琴图
paperkit plot line data.csv --x year --y gdp,cpi --style science --dpi 600 --title "趋势对比" --out figures/fig1.png --interactive-out figures/fig1.html
paperkit plot bar data.csv --x group --y mean_score --hue method --style ieee --out figures/fig2.pdf
paperkit plot corr data.csv --method pearson --annot --style default --out figures/fig3.png
paperkit plot scatter data.csv --x x1 --y y --hue category --reg --out figures/fig4.png
```

- `--style` 支持 `default`、`science`、`ieee`、`nature`、`grid`；当系统未安装 LaTeX 时自动安全切换为 `no-latex` 模式并保留中文显示，不会报错中断。
- 可通过 `--interactive-out` 同步输出 Plotly 交互式 HTML，便于人工核查离群点与精确数值。

### 论文配图批处理（对应 S8 定稿排版）

```bash
# 检查目录内所有图片的分辨率、DPI、色彩模式和文件大小
paperkit img info figures/

# 统一裁除白边、调整期刊宽度（如 1600px）并转换为 300 DPI PNG/TIFF/PDF
paperkit img convert figures/raw.png --out figures/fig1_final.png --trim --width 1600 --dpi 300

# 多图网格拼接并自动标注 (a) (b) (c) (d)
paperkit img grid figures/a.png figures/b.png figures/c.png figures/d.png --cols 2 --labels auto --dpi 300 --out figures/fig_combined.png
```

## 3. 写作与核验纪律

- **原始数据只读**：任何审计、统计与制图命令都不得覆盖原始输入文件，结果统一写入独立输出目录（如 `results/`、`figures/`）。
- **证据可追溯**：生成论文数字或图表时，优先附带 `--json-out` 或保留完整复跑命令与随机种子（`--seed`），确保正文数字可追回实际运行结果。
- **严谨表述**：若检验未通过或样本量过小，如实报告统计量、p 值和样本量，禁止省略检验条件或夸大结论。
