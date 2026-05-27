from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

import fitz
from pypdf import PdfReader, PdfWriter

PrintMode = Literal["single", "duplex"]


@dataclass
class PageDecision:
    page_number: int
    is_color: bool
    colored_pixels: int
    total_pixels: int


@dataclass
class SplitResult:
    input_pdf: Path
    color_pdf: Path
    black_pdf: Path
    mode: PrintMode
    color_units: int
    black_units: int
    all_color_cost: float
    actual_cost: float
    savings: float
    decisions: list[PageDecision]
    color_pages: list[int]
    black_pages: list[int]


ProgressCallback = Callable[[int, int, int, bool], None]


def build_output_paths(
    input_pdf: Path, output_dir: Path | None, prefix: str | None
) -> tuple[Path, Path]:
    base_dir = output_dir if output_dir else input_pdf.parent
    base_dir.mkdir(parents=True, exist_ok=True)
    stem = prefix if prefix else input_pdf.stem
    return base_dir / f"{stem}_color.pdf", base_dir / f"{stem}_black.pdf"


def classify_page(
    page: fitz.Page, dpi: int, tolerance: int, min_colored_pixels: int
) -> PageDecision:
    scale = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    samples = pix.samples
    total_pixels = pix.width * pix.height
    colored_pixels = 0

    for idx in range(0, len(samples), 3):
        r = samples[idx]
        g = samples[idx + 1]
        b = samples[idx + 2]
        if max(r, g, b) - min(r, g, b) > tolerance:
            colored_pixels += 1
            if colored_pixels >= min_colored_pixels:
                return PageDecision(0, True, colored_pixels, total_pixels)

    return PageDecision(0, False, colored_pixels, total_pixels)


def _write_pdf(reader: PdfReader, page_numbers: list[int], output_path: Path) -> None:
    writer = PdfWriter()
    for page_num in page_numbers:
        writer.add_page(reader.pages[page_num - 1])
    with output_path.open("wb") as f:
        writer.write(f)


def split_pdf(
    input_pdf: str | Path,
    output_dir: str | Path | None = None,
    prefix: str | None = None,
    mode: PrintMode = "single",
    dpi: int = 72,
    tolerance: int = 12,
    min_colored_pixels: int = 8,
    progress_callback: ProgressCallback | None = None,
) -> SplitResult:
    input_path = Path(input_pdf)
    if not input_path.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_path}")

    output_path_arg = Path(output_dir) if output_dir else None
    color_pdf, black_pdf = build_output_paths(input_path, output_path_arg, prefix)

    reader = PdfReader(str(input_path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise RuntimeError(f"Unable to open encrypted PDF: {exc}") from exc

    color_pages: list[int] = []
    black_pages: list[int] = []
    decisions: list[PageDecision] = []

    total_pages = len(reader.pages)
    with fitz.open(str(input_path)) as doc:
        if len(doc) != total_pages:
            total_pages = len(doc)
        for page_index in range(total_pages):
            page_number = page_index + 1
            decision = classify_page(doc[page_index], dpi, tolerance, min_colored_pixels)
            decision.page_number = page_number
            decisions.append(decision)
            if progress_callback:
                progress_callback(page_number, total_pages, page_number, decision.is_color)

    if mode == "single":
        for decision in decisions:
            if decision.is_color:
                color_pages.append(decision.page_number)
            else:
                black_pages.append(decision.page_number)
        color_units = len(color_pages)
        black_units = len(black_pages)
    else:
        page_number = 1
        while page_number <= total_pages:
            next_page = page_number + 1
            first = decisions[page_number - 1]
            second = decisions[next_page - 1] if next_page <= total_pages else None
            if first.is_color or (second is not None and second.is_color):
                color_pages.append(page_number)
                if second is not None:
                    color_pages.append(next_page)
            else:
                black_pages.append(page_number)
                if second is not None:
                    black_pages.append(next_page)
            page_number += 2
        color_units = (len(color_pages) + 1) // 2
        black_units = (len(black_pages) + 1) // 2

    _write_pdf(reader, color_pages, color_pdf)
    _write_pdf(reader, black_pages, black_pdf)

    all_color_cost = float(total_pages if mode == "single" else (total_pages + 1) // 2)
    actual_cost = float(color_units) + float(black_units) * 0.1
    savings = all_color_cost - actual_cost

    return SplitResult(
        input_pdf=input_path,
        color_pdf=color_pdf,
        black_pdf=black_pdf,
        mode=mode,
        color_units=color_units,
        black_units=black_units,
        all_color_cost=all_color_cost,
        actual_cost=actual_cost,
        savings=savings,
        decisions=decisions,
        color_pages=color_pages,
        black_pages=black_pages,
    )
