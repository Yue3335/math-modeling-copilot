"""paperkit 全模块端到端自动化测试。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from paperkit.cli import main


class PaperkitEndToEndTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

        rng = np.random.default_rng(42)
        n = 60
        x1 = rng.normal(10, 2, size=n)
        x2 = rng.normal(5, 1.2, size=n)
        group = np.where(np.arange(n) < 30, "对照组", "实验组")
        y = 2.5 * x1 - 1.3 * x2 + np.where(group == "实验组", 4.0, 0.0) + rng.normal(0, 1.0, size=n)
        cls_label = np.where(y > np.median(y), "高", "低")

        self.df = pd.DataFrame(
            {
                "id": np.arange(1, n + 1),
                "year": np.tile(np.arange(2020, 2026), n // 6),
                "group": group,
                "x1": x1,
                "x2": x2,
                "y": y,
                "label": cls_label,
            }
        )
        # 人为制造 1 个缺失值测试缺失检测与自动清洗
        self.df.loc[3, "x2"] = np.nan

        self.csv_path = self.root / "sample.csv"
        self.xlsx_path = self.root / "sample.xlsx"
        self.df.to_csv(self.csv_path, index=False, encoding="utf-8-sig")
        self.df.to_excel(self.xlsx_path, index=False, engine="openpyxl")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_env_command(self) -> None:
        out_md = self.root / "env.md"
        out_json = self.root / "env.json"
        rc = main(["env", "--out", str(out_md), "--json-out", str(out_json)])
        self.assertEqual(rc, 0)
        self.assertTrue(out_md.exists())
        data = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(data["missing_count"], 0)
        self.assertEqual(len(data["packages"]), 11)

    def test_audit_csv_and_excel(self) -> None:
        out_md = self.root / "audit.md"
        out_json = self.root / "audit.json"
        out_xlsx = self.root / "audit.xlsx"
        rc = main(
            [
                "audit",
                str(self.xlsx_path),
                "--key",
                "id",
                "--out",
                str(out_md),
                "--json-out",
                str(out_json),
                "--excel-out",
                str(out_xlsx),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(out_md.exists() and out_xlsx.exists())
        report = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(report["shape"]["rows"], 60)
        self.assertTrue(report["key_audit"]["is_unique_and_complete"])

    def test_stats_suite(self) -> None:
        # describe + latex
        tex_path = self.root / "desc.tex"
        rc = main(
            [
                "stats",
                "describe",
                str(self.csv_path),
                "--cols",
                "x1,x2,y",
                "--group",
                "group",
                "--latex-out",
                str(tex_path),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertIn(r"\toprule", tex_path.read_text(encoding="utf-8"))

        # corr
        corr_json = self.root / "corr.json"
        rc = main(["stats", "corr", str(self.csv_path), "--cols", "x1,x2,y", "--method", "spearman", "--json-out", str(corr_json)])
        self.assertEqual(rc, 0)
        self.assertTrue(corr_json.exists())

        # normality
        rc = main(["stats", "normality", str(self.csv_path), "--cols", "x1,y"])
        self.assertEqual(rc, 0)

        # compare
        cmp_json = self.root / "compare.json"
        rc = main(["stats", "compare", str(self.csv_path), "--value", "y", "--group", "group", "--test", "auto", "--json-out", str(cmp_json)])
        self.assertEqual(rc, 0)
        cmp_data = json.loads(cmp_json.read_text(encoding="utf-8"))
        self.assertLess(cmp_data["test"]["p_value"], 0.05)

        # ols
        ols_tex = self.root / "ols.tex"
        ols_json = self.root / "ols.json"
        rc = main(
            [
                "stats",
                "ols",
                str(self.csv_path),
                "--target",
                "y",
                "--features",
                "x1,x2",
                "--robust",
                "HC3",
                "--latex-out",
                str(ols_tex),
                "--json-out",
                str(ols_json),
            ]
        )
        self.assertEqual(rc, 0)
        ols_data = json.loads(ols_json.read_text(encoding="utf-8"))
        self.assertGreater(ols_data["fit"]["r_squared"], 0.7)

        # baseline regression & classification
        rc = main(
            [
                "stats",
                "baseline",
                str(self.csv_path),
                "--target",
                "y",
                "--features",
                "x1,x2,group",
                "--task",
                "regression",
                "--cv",
                "3",
                "--seed",
                "42",
            ]
        )
        self.assertEqual(rc, 0)
        rc = main(
            [
                "stats",
                "baseline",
                str(self.csv_path),
                "--target",
                "label",
                "--features",
                "x1,x2,group",
                "--task",
                "classification",
                "--cv",
                "3",
                "--seed",
                "42",
            ]
        )
        self.assertEqual(rc, 0)

    def test_plot_and_img_pipeline(self) -> None:
        fig_line = self.root / "fig_line.png"
        html_line = self.root / "fig_line.html"
        fig_bar = self.root / "fig_bar.png"
        fig_scatter = self.root / "fig_scatter.png"
        fig_corr = self.root / "fig_corr.png"

        # 折线图（SciencePlots 风格 + Plotly 交互 HTML）
        rc = main(
            [
                "plot",
                "line",
                str(self.csv_path),
                "--x",
                "year",
                "--y",
                "y",
                "--hue",
                "group",
                "--style",
                "science",
                "--markers",
                "--title",
                "年度趋势对比",
                "--out",
                str(fig_line),
                "--interactive-out",
                str(html_line),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(fig_line.exists() and fig_line.stat().st_size > 1000)
        self.assertTrue(html_line.exists() and "plotly" in html_line.read_text(encoding="utf-8").lower())

        # 柱状图（IEEE 风格）
        rc = main(["plot", "bar", str(self.csv_path), "--x", "group", "--y", "y", "--style", "ieee", "--out", str(fig_bar)])
        self.assertEqual(rc, 0)

        # 散点拟合图
        rc = main(["plot", "scatter", str(self.csv_path), "--x", "x1", "--y", "y", "--hue", "group", "--reg", "--out", str(fig_scatter)])
        self.assertEqual(rc, 0)

        # 相关性热图
        rc = main(["plot", "corr", str(self.csv_path), "--cols", "x1,x2,y", "--annot", "--mask-upper", "--out", str(fig_corr)])
        self.assertEqual(rc, 0)

        # img info + convert + grid
        info_json = self.root / "img_info.json"
        rc = main(["img", "info", str(fig_line), str(fig_bar), "--json-out", str(info_json)])
        self.assertEqual(rc, 0)
        self.assertEqual(len(json.loads(info_json.read_text(encoding="utf-8"))["images"]), 2)

        conv_pdf = self.root / "fig_line_clean.pdf"
        rc = main(["img", "convert", str(fig_line), "--out", str(conv_pdf), "--trim", "--pad", "12", "--width", "1200", "--dpi", "300"])
        self.assertEqual(rc, 0)
        self.assertTrue(conv_pdf.exists())

        grid_png = self.root / "fig_grid.png"
        rc = main(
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
                "--labels",
                "auto",
                "--dpi",
                "300",
                "--out",
                str(grid_png),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(grid_png.exists() and grid_png.stat().st_size > 2000)


if __name__ == "__main__":
    unittest.main()
