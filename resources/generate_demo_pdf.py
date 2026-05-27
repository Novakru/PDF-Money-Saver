from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "demo_print_modes.pdf"
FONT_REGULAR = "C:/Windows/Fonts/simhei.ttf"
FONT_BOLD = "C:/Windows/Fonts/simhei.ttf"


PAGE_SPECS = [
    ("black", "示例 A", "第 1 页和第 2 页都是纯黑白页面。", "第 1 页 / 共 8 页", "双面预期：归入黑白 PDF"),
    ("black", "示例 A", "仍然只有灰阶元素，不应出现任何彩色像素。", "第 2 页 / 共 8 页", "双面预期：归入黑白 PDF"),
    ("black", "示例 B", "这一页是黑白页，但第 4 页含有彩色内容。", "第 3 页 / 共 8 页", "双面预期：归入彩色 PDF"),
    ("color", "示例 B", "同一张纸只要有一面彩色，整张都应算作彩色。", "第 4 页 / 共 8 页", "双面预期：归入彩色 PDF"),
    ("color", "示例 C", "第 5 页和第 6 页都是彩色页面。", "第 5 页 / 共 8 页", "双面预期：归入彩色 PDF"),
    ("color", "示例 C", "这也是彩色页，与上一页构成完整彩色双面。", "第 6 页 / 共 8 页", "双面预期：归入彩色 PDF"),
    ("color", "示例 D", "这次是前一页彩色，后一页黑白。", "第 7 页 / 共 8 页", "双面预期：归入彩色 PDF"),
    ("black", "示例 D", "第 8 页虽然是黑白页，但和第 7 页共用一张纸。", "第 8 页 / 共 8 页", "双面预期：归入彩色 PDF"),
]


def register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("DemoSans", FONT_REGULAR))
    pdfmetrics.registerFont(TTFont("DemoSansBold", FONT_BOLD))


def draw_card(c: canvas.Canvas, kind: str) -> None:
    width, height = A4
    if kind == "black":
        c.setFillColor(HexColor("#161616"))
        c.rect(0, 0, width, height, fill=1, stroke=0)
        c.setStrokeColor(HexColor("#454545"))
        c.setFillColor(HexColor("#f7f7f7"))
        c.rect(30, 30, width - 60, height - 60, fill=1, stroke=1)
        c.setStrokeColor(HexColor("#222222"))
        c.rect(60, 90, width - 120, height - 210, fill=1, stroke=1)
    else:
        c.setFillColor(HexColor("#fff4e4"))
        c.rect(0, 0, width, height, fill=1, stroke=0)
        c.setStrokeColor(HexColor("#f0a500"))
        c.setFillColor(HexColor("#fffdf9"))
        c.rect(30, 30, width - 60, height - 60, fill=1, stroke=1)
        c.setStrokeColor(HexColor("#f3c36e"))
        c.rect(60, 90, width - 120, height - 210, fill=1, stroke=1)


def add_text(c: canvas.Canvas, text: str, x: float, y: float, size: int, color: str, bold: bool = False) -> None:
    c.setFillColor(HexColor(color))
    c.setFont("DemoSansBold" if bold else "DemoSans", size)
    c.drawString(x, y, text)


def add_center_text(
    c: canvas.Canvas, text: str, x1: float, x2: float, y: float, size: int, color: str, bold: bool = False
) -> None:
    c.setFillColor(HexColor(color))
    c.setFont("DemoSansBold" if bold else "DemoSans", size)
    c.drawCentredString((x1 + x2) / 2, y, text)


def add_multiline(c: canvas.Canvas, text: str, x: float, y: float, width: float, size: int, color: str) -> None:
    c.setFillColor(HexColor(color))
    c.setFont("DemoSans", size)
    words = list(text)
    line = ""
    lines = []
    for ch in words:
        trial = line + ch
        if c.stringWidth(trial, "DemoSans", size) <= width:
            line = trial
        else:
            lines.append(line)
            line = ch
    if line:
        lines.append(line)
    for idx, line_text in enumerate(lines):
        c.drawString(x, y - idx * (size + 6), line_text)


def build_demo_pdf(output_path: Path) -> Path:
    register_fonts()
    width, height = A4
    c = canvas.Canvas(str(output_path), pagesize=A4)

    for idx, (kind, title, subtitle, page_note, pair_note) in enumerate(PAGE_SPECS, start=1):
        draw_card(c, kind)
        if kind == "black":
            accent = "#191919"
            soft = "#666666"
            chip_fill = "#e8e8e8"
            chip_ink = "#1e1e1e"
        else:
            accent = "#009876"
            soft = "#65777e"
            chip_fill = "#ffe9a7"
            chip_ink = "#9a6400"

        add_text(c, title, 85, height - 145, 28, accent, True)
        add_multiline(c, subtitle, 85, height - 180, 460, 13, soft)
        add_text(c, pair_note, 85, height - 250, 12, accent)
        add_text(c, page_note, width - 180, height - 145, 11, soft)

        c.setFillColor(HexColor(chip_fill))
        c.setStrokeColor(HexColor(chip_fill))
        c.rect(85, height - 320, 130, 30, fill=1, stroke=0)
        add_center_text(c, "单页判定观察区", 85, 215, height - 312, 10, chip_ink, True)

        if kind == "black":
            blocks = [
                (85, height - 500, 130, 170, "#1b1b1b", "#fafafa", "纯黑块"),
                (235, height - 500, 130, 170, "#6d6d6d", "#fafafa", "中灰块"),
                (385, height - 500, 130, 170, "#ececec", "#262626", "浅灰块"),
            ]
            footer = "这一页只使用了等值 RGB，也就是纯黑、灰、白，因此应当被归入黑白 PDF。"
            footer_color = "#3c3c3c"
        else:
            blocks = [
                (85, height - 500, 130, 50, "#009d7a", "#ffffff", "青绿色"),
                (85, height - 560, 130, 50, "#ff6f59", "#ffffff", "珊瑚橙"),
                (85, height - 620, 130, 50, "#ffc22e", "#785500", "暖金色"),
            ]
            footer = "双面模式下，只要一张纸的任意一面出现彩色内容，这两页都应该进入彩色 PDF。"
            footer_color = "#43515a"

        for x, y, bw, bh, fill, ink, label in blocks:
            c.setFillColor(HexColor(fill))
            c.setStrokeColor(HexColor(fill))
            c.rect(x, y, bw, bh, fill=1, stroke=1)
            add_center_text(c, label, x, x + bw, y + bh / 2 - 5, 14, ink, True)

        add_multiline(c, footer, 85, 190, 430, 13, footer_color)
        c.showPage()

    c.save()
    return output_path


def main() -> int:
    ROOT.mkdir(parents=True, exist_ok=True)
    output = build_demo_pdf(OUTPUT)
    print(f"演示 PDF 已生成：{output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
