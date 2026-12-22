"""论文配图信息检查、白边裁剪、DPI/格式转换与多图网格拼接（基于 Pillow）。"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pandas as pd
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

from .utils import PaperkitError, dataframe_to_markdown, ensure_parent, write_json

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"}


def _collect_images(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            raise PaperkitError(f"找不到图片路径: {p}")
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if child.is_file() and child.suffix.lower() in IMAGE_EXTS:
                    found.append(child)
        else:
            found.append(p)
    if not found:
        raise PaperkitError("未找到可处理的图片文件。")
    return found


def _flatten_rgb(img: Image.Image, bg_color: str = "white") -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, ImageColor.getrgb(bg_color) + (255,))
        return Image.alpha_composite(bg, rgba).convert("RGB")
    return img.convert("RGB")


def _trim_whitespace(img: Image.Image, tolerance: int = 8) -> Image.Image:
    rgb = _flatten_rgb(img, "white")
    bg_pixel = rgb.getpixel((0, 0))
    bg = Image.new("RGB", rgb.size, bg_pixel)
    diff = ImageChops.difference(rgb, bg)
    # 抑制微小压缩噪点
    if tolerance > 0:
        diff = diff.point(lambda p: 255 if p > tolerance else 0)
    bbox = diff.getbbox()
    if not bbox:
        return img
    return img.crop(bbox)


def _add_padding(img: Image.Image, pad: int, bg_color: str = "white") -> Image.Image:
    if pad <= 0:
        return img
    rgb = _flatten_rgb(img, bg_color)
    canvas = Image.new("RGB", (rgb.width + 2 * pad, rgb.height + 2 * pad), bg_color)
    canvas.paste(rgb, (pad, pad))
    return canvas


def _load_label_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "arialbd.ttf",
        "arial.ttf",
        "DejaVuSans-Bold.ttf",
        "DejaVuSans.ttf",
        "msyhbd.ttc",
        "msyh.ttc",
    ]
    # 优先尝试系统字体，其次回退到 Matplotlib 自带的跨平台 DejaVuSans
    try:
        from matplotlib import font_manager

        dejavu = font_manager.findfont("DejaVu Sans:weight=bold")
        if dejavu:
            candidates.append(dejavu)
    except Exception:
        pass

    for name in candidates:
        try:
            return ImageFont.truetype(name, size=font_size)
        except Exception:
            continue
    return ImageFont.load_default()


def _save_image(img: Image.Image, out_path: Path, dpi: int, quality: int = 95, bg_color: str = "white") -> None:
    ext = out_path.suffix.lower()
    save_img = img
    save_kwargs: dict[str, Any] = {"dpi": (dpi, dpi)}

    if ext in {".jpg", ".jpeg"}:
        save_img = _flatten_rgb(img, bg_color)
        save_kwargs["quality"] = quality
        save_kwargs["subsampling"] = 0
    elif ext == ".pdf":
        save_img = _flatten_rgb(img, bg_color)
        save_kwargs = {"resolution": float(dpi)}
    elif ext in {".tif", ".tiff"}:
        save_img = _flatten_rgb(img, bg_color)
        save_kwargs["compression"] = "tiff_lzw"

    save_img.save(out_path, **save_kwargs)


def run_img_info(args: Any) -> int:
    files = _collect_images(args.inputs)
    rows = []
    for f in files:
        with Image.open(f) as im:
            dpi_raw = im.info.get("dpi")
            dpi_x = float(dpi_raw[0]) if isinstance(dpi_raw, tuple) and len(dpi_raw) >= 1 else 72.0
            dpi_y = float(dpi_raw[1]) if isinstance(dpi_raw, tuple) and len(dpi_raw) >= 2 else dpi_x
            w_cm = im.width / dpi_x * 2.54 if dpi_x > 0 else 0.0
            h_cm = im.height / dpi_y * 2.54 if dpi_y > 0 else 0.0
            rows.append(
                {
                    "文件": f.name,
                    "格式": im.format or f.suffix.lstrip(".").upper(),
                    "色彩模式": im.mode,
                    "像素尺寸": f"{im.width}×{im.height}",
                    "DPI": f"{dpi_x:.0f}×{dpi_y:.0f}" if dpi_raw else "未标注(按72计)",
                    "印刷尺寸(cm)": f"{w_cm:.1f}×{h_cm:.1f}",
                    "体积(KB)": round(f.stat().st_size / 1024, 1),
                }
            )
    df = pd.DataFrame(rows)
    md = "\n".join(["# 论文配图检查表", "", dataframe_to_markdown(df, float_fmt=".1f"), ""]) + "\n"
    print(md)
    if args.json_out:
        p = write_json(args.json_out, {"images": rows})
        print(f"[paperkit] 已保存图片信息 JSON: {p}")
    return 0


def run_img_convert(args: Any) -> int:
    src = Path(args.input)
    if not src.exists():
        raise PaperkitError(f"找不到输入图片: {src}")

    with Image.open(src) as im:
        work = im.copy()

    if args.trim:
        work = _trim_whitespace(work)
    if args.width or args.height:
        orig_w, orig_h = work.size
        if args.width and args.height:
            new_size = (args.width, args.height)
        elif args.width:
            new_size = (args.width, max(1, round(orig_h * args.width / orig_w)))
        else:
            new_size = (max(1, round(orig_w * args.height / orig_h)), args.height)
        work = work.resize(new_size, Image.Resampling.LANCZOS)
    if args.pad > 0:
        work = _add_padding(work, args.pad, bg_color=args.bg)

    out_path = ensure_parent(args.out)
    _save_image(work, out_path, dpi=args.dpi, quality=args.quality, bg_color=args.bg)
    print(f"[paperkit] 图片处理完成: {out_path} ({work.width}×{work.height}, DPI={args.dpi})")
    return 0


def run_img_grid(args: Any) -> int:
    files = _collect_images(args.inputs)
    cols = max(1, args.cols)
    rows = math.ceil(len(files) / cols)

    loaded: list[Image.Image] = []
    for f in files:
        with Image.open(f) as im:
            img = _flatten_rgb(im, args.bg)
            if args.trim:
                img = _trim_whitespace(img)
            loaded.append(img)

    # 统一每个子图的宽度（若未指定则取最大宽度）
    target_w = args.cell_width or max(im.width for im in loaded)
    resized: list[Image.Image] = []
    for im in loaded:
        if im.width != target_w:
            new_h = max(1, round(im.height * target_w / im.width))
            im = im.resize((target_w, new_h), Image.Resampling.LANCZOS)
        resized.append(im)

    # 按行计算高度，避免高图所在行拉大其他行的上下留白
    row_heights: list[int] = []
    for r in range(rows):
        row_imgs = resized[r * cols : (r + 1) * cols]
        row_heights.append(max(im.height for im in row_imgs))

    # 解析子图标签
    labels: list[str] = []
    if args.labels == "auto":
        labels = [f"({chr(ord('a') + i)})" for i in range(len(resized))]
    elif args.labels == "none":
        labels = [""] * len(resized)
    else:
        custom = [x.strip() for x in args.labels.split(",")]
        labels = [custom[i] if i < len(custom) else "" for i in range(len(resized))]

    font_size = max(18, round(target_w * 0.040))
    font = _load_label_font(font_size)
    label_band = (font_size + 14) if any(labels) and args.label_pos == "bottom-center" else 0

    pad = args.pad
    gap = args.gap
    canvas_w = pad * 2 + cols * target_w + (cols - 1) * gap
    canvas_h = pad * 2 + sum(h + label_band for h in row_heights) + (rows - 1) * gap

    canvas = Image.new("RGB", (canvas_w, canvas_h), args.bg)
    draw = ImageDraw.Draw(canvas)

    row_y_offsets: list[int] = []
    cur_y = pad
    for r in range(rows):
        row_y_offsets.append(cur_y)
        cur_y += row_heights[r] + label_band + gap

    for idx, im in enumerate(resized):
        r = idx // cols
        c = idx % cols
        cell_h = row_heights[r]
        x0 = pad + c * (target_w + gap)
        y0 = row_y_offsets[r]
        # 垂直居中放置
        y_img = y0 + (cell_h - im.height) // 2
        canvas.paste(im, (x0, y_img))

        lbl = labels[idx]
        if lbl:
            if args.label_pos == "bottom-center":
                bbox = draw.textbbox((0, 0), lbl, font=font)
                tw = bbox[2] - bbox[0]
                tx = x0 + (target_w - tw) // 2
                ty = y0 + cell_h + 6
                draw.text((tx, ty), lbl, fill="black", font=font)
            else:
                # top-left 带轻量白底，防止遮挡图内曲线
                bbox = draw.textbbox((0, 0), lbl, font=font)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                tx, ty = x0 + 10, y0 + 8
                draw.rectangle([tx - 4, ty - 2, tx + tw + 6, ty + th + 6], fill="white")
                draw.text((tx, ty), lbl, fill="black", font=font)

    out_path = ensure_parent(args.out)
    _save_image(canvas, out_path, dpi=args.dpi, bg_color=args.bg)
    print(f"[paperkit] 已生成 {rows}×{cols} 组合图: {out_path} ({canvas.width}×{canvas.height}, DPI={args.dpi})")
    return 0
