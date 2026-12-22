"""生成仓库 README 首页演示用的全流程动画 GIF（基于 Pillow，零外部录制依赖）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 620
BG = (15, 23, 42)          # 深石板蓝外背景
CARD = (22, 31, 52)        # 终端窗体底色
BAR = (30, 41, 68)         # 标题栏
BORDER = (51, 65, 95)
TEXT = (226, 232, 240)
MUTED = (148, 163, 184)
ACCENT = (56, 189, 248)    # 青蓝高亮
GREEN = (74, 222, 128)
AMBER = (251, 191, 36)
WHITE = (255, 255, 255)


def load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = []
    if mono:
        candidates.extend(["consolab.ttf" if bold else "consola.ttf", "msyhbd.ttc" if bold else "msyh.ttc"])
    else:
        candidates.extend(["msyhbd.ttc" if bold else "msyh.ttc", "simhei.ttf", "arialbd.ttf" if bold else "arial.ttf"])
    for name in candidates:
        try:
            return ImageFont.truetype(name, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def base_frame(step_idx: int, subtitle: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # 终端主卡片
    mx, my = 28, 22
    cw, ch = W - 2 * mx, H - 78
    draw.rounded_rectangle([mx, my, mx + cw, my + ch], radius=14, fill=CARD, outline=BORDER, width=2)
    # 顶栏
    draw.rounded_rectangle([mx, my, mx + cw, my + 44], radius=14, fill=BAR)
    draw.rectangle([mx, my + 30, mx + cw, my + 44], fill=BAR)
    draw.line([mx, my + 44, mx + cw, my + 44], fill=BORDER, width=1)

    # 窗口三色圆点
    for i, color in enumerate([(248, 113, 113), (251, 191, 36), (74, 222, 128)]):
        cx = mx + 22 + i * 20
        cy = my + 22
        draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=color)

    f_title = load_font(16, bold=True)
    draw.text((mx + 92, my + 12), f"math-modeling-copilot  ·  {subtitle}", fill=TEXT, font=f_title)

    # 底部四步进度条
    steps = [
        "1. 单环境自检 (env)",
        "2. 只读数据审计 (audit)",
        "3. 统计与三线表 (stats)",
        "4. 科研出图与组图 (plot + img)",
    ]
    f_step = load_font(15, bold=True)
    pill_w = (W - 56 - 36) // 4
    py = H - 44
    for i, label in enumerate(steps):
        px = 28 + i * (pill_w + 12)
        active = i == step_idx
        fill = (14, 116, 144) if active else (30, 41, 59)
        outline = ACCENT if active else BORDER
        txt_col = WHITE if active else MUTED
        draw.rounded_rectangle([px, py, px + pill_w, py + 30], radius=8, fill=fill, outline=outline, width=1)
        bbox = draw.textbbox((0, 0), label, font=f_step)
        tw = bbox[2] - bbox[0]
        draw.text((px + (pill_w - tw) // 2, py + 5), label, fill=txt_col, font=f_step)

    return img, draw


def draw_cmd(draw: ImageDraw.ImageDraw, cmd: str, y: int = 84) -> None:
    size = 16 if len(cmd) > 76 else 18
    f_cmd = load_font(size, bold=True)
    draw.text((54, y), "$", fill=GREEN, font=f_cmd)
    draw.text((74, y), cmd, fill=ACCENT, font=f_cmd)


def add_typing_frames(
    frames: list[Image.Image],
    durations: list[int],
    step_idx: int,
    subtitle: str,
    full_cmd: str,
    chunks: int = 5,
) -> None:
    for k in range(1, chunks + 1):
        cut = max(1, round(len(full_cmd) * k / chunks))
        img, draw = base_frame(step_idx, subtitle)
        draw_cmd(draw, full_cmd[:cut] + ("▌" if k < chunks else ""))
        frames.append(img)
        durations.append(120)


def build_demo_gif(repo_root: Path) -> Path:
    assets = repo_root / "docs" / "assets"
    grid_img_path = assets / "fig_grid_combined.png"
    out_gif = assets / "paperkit_demo.gif"

    f_body = load_font(16)
    f_bold = load_font(16, bold=True)
    f_small = load_font(14)

    frames: list[Image.Image] = []
    durations: list[int] = []

    # --- Scene 1: env ---
    cmd1 = "paperkit env --out results/env_report.md"
    add_typing_frames(frames, durations, 0, "单环境一键自检与版本留档", cmd1)

    img, draw = base_frame(0, "单环境一键自检与版本留档")
    draw_cmd(draw, cmd1)
    y = 128
    draw.text((54, y), "# 论文计算环境核验报告  (Python 3.12 · 独立 .venv · 中文字体 Microsoft YaHei)", fill=WHITE, font=f_bold)
    y += 38

    libs = [
        ("必备核心", "NumPy 2.5  |  Pandas 3.1  |  Matplotlib 3.11  |  Seaborn 0.13", GREEN),
        ("推荐统计", "SciPy 1.18 |  Statsmodels 0.15  |  Openpyxl 3.1  |  Pillow 13.0", GREEN),
        ("进阶科研", "Plotly 7.2 |  SciencePlots 2.2  |  Scikit-learn 1.10", GREEN),
    ]
    for tag, desc, col in libs:
        draw.rounded_rectangle([54, y, 1020, y + 60], radius=10, fill=(30, 41, 64), outline=BORDER, width=1)
        draw.rounded_rectangle([70, y + 15, 165, y + 45], radius=6, fill=(20, 83, 45))
        draw.text((83, y + 20), tag, fill=col, font=f_bold)
        draw.text((186, y + 20), desc, fill=TEXT, font=f_body)
        y += 74

    draw.rounded_rectangle([54, y + 8, 1020, y + 58], radius=10, fill=(17, 55, 42), outline=(34, 197, 94), width=1)
    draw.text((74, y + 22), "[OK] 全部 11 个通用数模与论文核心库均已就绪，可直接运行所有子命令与 AI 插件。", fill=GREEN, font=f_bold)
    frames.append(img)
    durations.append(2400)

    # --- Scene 2: audit ---
    cmd2 = "paperkit audit demo_benchmark.csv --key 样本ID --out results/audit.md"
    add_typing_frames(frames, durations, 1, "S2 只读数据审计与主键核查", cmd2)

    img, draw = base_frame(1, "S2 只读数据审计与主键核查")
    draw_cmd(draw, cmd2)
    y = 126
    draw.text((54, y), "[OK] 只读核查完成（未修改原始文件） | 维度: 120 行 × 9 列 | 重复行: 0 | 主键[样本ID]: 唯一且非空", fill=GREEN, font=f_bold)
    y += 40

    headers = ["列名", "类型", "非空/总数", "缺失率", "均值", "标准差", "IQR异常"]
    col_x = [64, 240, 355, 480, 595, 725, 860]
    draw.rounded_rectangle([54, y, 1020, y + 38], radius=6, fill=(30, 41, 68))
    for h, cx in zip(headers, col_x):
        draw.text((cx, y + 9), h, fill=ACCENT, font=f_bold)
    y += 44

    audit_rows = [
        ["负荷峰值(MW)", "float64", "120 / 120", "0.00%", "80.28", "9.17", "0"],
        ["温度指数", "float64", "120 / 120", "0.00%", "24.11", "3.52", "1"],
        ["预测误差RMSE", "float64", "120 / 120", "0.00%", "5.82", "1.80", "0"],
        ["调度成本(万元)", "float64", "120 / 120", "0.00%", "176.49", "13.12", "0"],
        ["碳排强度", "float64", "120 / 120", "0.00%", "82.89", "7.41", "0"],
        ["综合评分", "float64", "120 / 120", "0.00%", "76.11", "7.92", "0"],
    ]
    for idx_r, row in enumerate(audit_rows):
        row_bg = (26, 36, 58) if idx_r % 2 == 0 else (20, 29, 48)
        draw.rectangle([54, y, 1020, y + 40], fill=row_bg)
        for val, cx in zip(row, col_x):
            draw.text((cx, y + 10), val, fill=TEXT, font=f_body)
        y += 42

    draw.text((54, y + 16), "[paperkit] 已同步输出 Markdown 报告、JSON 证据文件与 Excel 多工作表数据字典", fill=AMBER, font=f_small)
    frames.append(img)
    durations.append(2500)

    # --- Scene 3: stats ols + LaTeX booktabs ---
    cmd3 = "paperkit stats ols demo_benchmark.csv --target 碳排强度 --features 负荷峰值(MW),温度指数 --latex-out ols.tex"
    add_typing_frames(frames, durations, 2, "S6/S7 统计检验、OLS+VIF 与 LaTeX 三线表", cmd3)

    img, draw = base_frame(2, "S6/S7 统计检验、OLS+VIF 与 LaTeX 三线表")
    draw_cmd(draw, cmd3)

    # 左侧：统计回归结果
    draw.rounded_rectangle([54, 128, 565, 515], radius=10, fill=(26, 36, 58), outline=BORDER, width=1)
    draw.text((74, 146), "OLS 线性回归 + VIF 共线性诊断", fill=WHITE, font=f_bold)
    draw.text((74, 180), "n = 120  |  R² = 0.4513  |  F = 48.12  (p < 0.001)", fill=GREEN, font=f_small)

    ols_lines = [
        ("变量", "Coef", "t 值", "p 值", "VIF"),
        ("const", "35.46", "7.26", "<0.001***", "-"),
        ("负荷峰值(MW)", "0.446", "7.47", "<0.001***", "1.16"),
        ("温度指数", "0.482", "3.10", "0.0024**", "1.16"),
    ]
    oy = 224
    for ri, rvals in enumerate(ols_lines):
        col = ACCENT if ri == 0 else TEXT
        for val, cx in zip(rvals, [74, 218, 298, 376, 488]):
            draw.text((cx, oy), val, fill=col, font=f_bold if ri == 0 else f_small)
        oy += 44
    draw.text((74, 425), "[+] 同期支持：describe / corr / normality /", fill=MUTED, font=f_small)
    draw.text((74, 452), "    compare (自动选检验) / baseline (防泄漏 CV)", fill=MUTED, font=f_small)

    # 右侧：论文三线表预览（白底模拟论文）
    draw.rounded_rectangle([585, 128, 1020, 515], radius=10, fill=WHITE, outline=(203, 213, 225), width=2)
    draw.text((612, 148), "导出论文 LaTeX 三线表效果预览 (booktabs)", fill=(15, 23, 42), font=f_bold)
    # 顶线
    draw.line([612, 196, 998, 196], fill=(15, 23, 42), width=3)
    for val, cx in zip(["变量", "系数", "标准误", "p值", "VIF"], [616, 728, 796, 868, 958]):
        draw.text((cx, 206), val, fill=(15, 23, 42), font=f_bold)
    # 栏目线
    draw.line([612, 238, 998, 238], fill=(15, 23, 42), width=1)
    tex_rows = [
        ("常数项", "35.46", "4.88", "<0.001***", "-"),
        ("负荷峰值", "0.446", "0.060", "<0.001***", "1.16"),
        ("温度指数", "0.482", "0.156", "0.0024**", "1.16"),
    ]
    ty = 252
    for rv in tex_rows:
        for val, cx in zip(rv, [616, 728, 796, 868, 958]):
            draw.text((cx, ty), val, fill=(30, 41, 59), font=f_small)
        ty += 38
    # 底线
    draw.line([612, 376, 998, 376], fill=(15, 23, 42), width=3)
    draw.text((612, 398), r"\begin{tabular}{lrrrr} \toprule ... \bottomrule", fill=(71, 85, 105), font=f_small)
    draw.text((612, 434), "可直接粘贴到国赛 / 美赛 / 期刊 LaTeX 模板", fill=(2, 132, 199), font=f_bold)

    frames.append(img)
    durations.append(2700)

    # --- Scene 4: plot + img grid ---
    cmd4 = "paperkit plot line ... --style science && paperkit img grid fig*.png --cols 2 --labels auto"
    add_typing_frames(frames, durations, 3, "S7/S8 科研高清绘图与多图自动拼接", cmd4)

    img, draw = base_frame(3, "S7/S8 科研高清绘图与多图自动拼接")
    draw_cmd(draw, cmd4)

    # 嵌入真实生成的 2x2 组合图！
    with Image.open(grid_img_path) as raw_grid:
        g_rgb = raw_grid.convert("RGB")
        target_h = 376
        target_w = round(g_rgb.width * target_h / g_rgb.height)
        g_thumb = g_rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)

    gx = (W - target_w) // 2
    gy = 122
    draw.rounded_rectangle([gx - 10, gy - 8, gx + target_w + 10, gy + target_h + 8], radius=10, fill=WHITE)
    img.paste(g_thumb, (gx, gy))

    badge = "[OK] 真实 paperkit 输出  ·  300 DPI 高清  ·  SciencePlots / Nature 风格  ·  自动裁白边 + (a)(b)(c)(d) 标注"
    bbox = draw.textbbox((0, 0), badge, font=f_small)
    bw = bbox[2] - bbox[0]
    draw.text(((W - bw) // 2, 514), badge, fill=GREEN, font=f_small)

    frames.append(img)
    durations.append(3400)

    # 量化为 256 色自适应调色板，保证清晰度与 GitHub 快速加载
    pal_frames = [f.convert("P", palette=Image.Palette.ADAPTIVE, colors=256) for f in frames]
    pal_frames[0].save(
        out_gif,
        save_all=True,
        append_images=pal_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"[demo] 已生成全流程演示动图: {out_gif} ({out_gif.stat().st_size / 1024:.1f} KB, {len(frames)} 帧)")
    return out_gif


if __name__ == "__main__":
    build_demo_gif(Path(__file__).resolve().parents[2])
