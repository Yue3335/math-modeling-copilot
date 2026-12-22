# paper-toolkit · 数学建模与论文写作单环境插件

一个**只需装在单个 Python 虚拟环境里即可直接运行**的命令行工具包与 AI 插件，把写数学建模论文和学术论文时最常用的 11 个 Python 库打包成统一命令 `paperkit`，并直接对应本仓库的 `S2 数据审计`、`S3/S5/S6 基线与检验`、`S7/S8 图表与三线表`、`S10 复现留档`。

## 集成的 Python 库清单

| 分类 | 工具 / Python 库 | 在 `paperkit` 中的用途 |
| --- | --- | --- |
| 必备 | Python (>=3.10) | 单环境命令行运行基础 |
| 必备 | NumPy / Pandas | 数据体检、表格整理与数值统计（`audit` / `stats`） |
| 必备 | Matplotlib / Seaborn | 论文高清折线图、柱状图、散点图、分布图与相关性热图（`plot`） |
| 推荐 | SciPy / Statsmodels | 正态性检验、组间差异检验、OLS 回归与 VIF 共线性诊断（`stats`） |
| 推荐 | Openpyxl | 直接读写 `.xlsx` 多工作表数据并导出 Excel 汇总（`audit` / `stats`） |
| 推荐 | Pillow | 图片 DPI 核验、白边裁剪、尺寸/格式转换与 `(a)(b)(c)` 多图拼接（`img`） |
| 进阶 | Plotly | 同步导出可悬停查看精确值的交互式 HTML 图表（`plot --interactive-out`） |
| 进阶 | SciencePlots | 科研绘图样式（`science`/`ieee`/`nature`/`grid`），自动兼容中文且缺 LaTeX 不报错 |
| 进阶 | Scikit-learn | 无数据泄漏的 K 折交叉验证基线模型与特征重要性对比（`stats baseline`） |

## 一步安装（独立单环境，不污染全局 Python）

**Windows (PowerShell)**

```powershell
cd paper-toolkit
powershell -ExecutionPolicy Bypass -File .\install.ps1
# 国内网络建议加速：
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Mirror tsinghua
```

**macOS / Linux**

```bash
cd paper-toolkit
bash ./install.sh
# 国内网络建议加速：
bash ./install.sh --mirror tsinghua
```

也可以在任意已激活的虚拟环境中直接安装：

```bash
pip install -e ./paper-toolkit
```

安装完成后，无需激活环境即可直接调用 `paper-toolkit/.venv/Scripts/paperkit.exe`（Windows）或 `paper-toolkit/.venv/bin/paperkit`（macOS/Linux），也可激活 `.venv` 后直接输入 `paperkit`。

## 写论文高频命令速查

### 1. 环境自检与版本留档（S5 / S10）

```bash
paperkit env --out results/env_report.md --json-out results/env_report.json
```

### 2. 只读数据审计与主键核查（S2）

```bash
paperkit audit data/raw.xlsx --sheet 0 --key id --out results/audit.md --json-out results/audit.json --excel-out results/audit.xlsx
```

### 3. 统计检验、三线表（Markdown / LaTeX）与基线模型（S3 / S5 / S6 / S7）

```bash
# 描述统计三线表（可按分组汇总）
paperkit stats describe data.csv --cols x1,x2,y --group treatment --out results/desc.md --latex-out results/desc.tex

# 相关系数矩阵（带显著性星号与精确 p 值）
paperkit stats corr data.csv --method spearman --out results/corr.md --latex-out results/corr.tex

# 正态性检验（Shapiro-Wilk / D'Agostino / KS）
paperkit stats normality data.csv --cols x1,y

# 组间差异检验（auto 根据正态性与方差齐性自动选 t / Welch / Mann-Whitney / ANOVA / Kruskal）
paperkit stats compare data.csv --value score --group method --test auto --out results/compare.md

# OLS 回归分析 + 异方差稳健标准误 + VIF 共线性诊断
paperkit stats ols data.csv --target y --features x1,x2,x3 --robust HC3 --out results/ols.md --latex-out results/ols.tex

# 无泄漏 K 折交叉验证基线（Dummy vs 线性模型 vs RandomForest）
paperkit stats baseline data.csv --target y --task auto --cv 5 --seed 42 --out results/baseline.md
```

### 4. 科研论文高清绘图 + 交互式 HTML（S7 / S8）

```bash
# 折线图（SciencePlots 风格 + 600 DPI + 同步输出 Plotly 交互 HTML）
paperkit plot line data.csv --x year --y score --hue method --style science --markers --dpi 600 --title "方法趋势对比" --out figures/fig1.png --interactive-out figures/fig1.html

# 分组柱状图（IEEE 风格，导出矢量 PDF）
paperkit plot bar data.csv --x group --y value --hue method --style ieee --out figures/fig2.pdf

# 散点图叠加线性拟合线
paperkit plot scatter data.csv --x x1 --y y --hue group --reg --out figures/fig3.png

# 相关性热图（仅下三角 + 数值标注）
paperkit plot corr data.csv --method pearson --annot --mask-upper --out figures/fig4.png
```

> 默认自动检测系统中文字体（如微软雅黑 / 黑体 / 苹方 / Noto Sans CJK）并启用 `no-latex` 安全模式；若本机已安装 TeX Live / MiKTeX 且希望用原生 LaTeX 渲染公式，可追加 `--latex`。

### 5. 论文配图检查、裁边与多图拼接（S8 定稿排版）

```bash
# 检查目录内所有图片的像素、DPI 与印刷尺寸
paperkit img info figures/

# 自动裁白边 + 统一宽度 1600px + 300 DPI 转存
paperkit img convert figures/raw.png --out figures/fig1_final.png --trim --pad 12 --width 1600 --dpi 300

# 4 张图拼成 2×2 组合图并自动标注 (a)(b)(c)(d)
paperkit img grid figures/fig1.png figures/fig2.png figures/fig3.png figures/fig4.png --cols 2 --trim --labels auto --dpi 300 --out figures/fig_combined.png
```

## 作为 AI 助手插件使用

`paper-toolkit/` 目录内置了标准 `plugin.json` 与 `skills/paper-toolkit/SKILL.md`：

- **Antigravity**：将 `paper-toolkit` 目录复制或软链接到 `%USERPROFILE%\.gemini\config\plugins\paper-toolkit`（macOS/Linux 为 `~/.gemini/config/plugins/paper-toolkit`），即可在对话中直接让 AI 调用 `paperkit` 跑审计、统计三线表和出图。
- **Claude Code / Codex 等支持 `SKILL.md` 的命令行工具**：将 `paper-toolkit/skills/paper-toolkit` 放入对应的 skills 目录，或在项目提示词中指明使用 `paperkit`。
