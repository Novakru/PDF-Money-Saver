from __future__ import annotations

import argparse
from pathlib import Path

from pdf_splitter import split_pdf


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Split a PDF into color and black PDFs.")
    parser.add_argument("input_pdf", type=Path, help="Path to the source PDF")
    parser.add_argument("-o", "--output-dir", type=Path, default=None)
    parser.add_argument("--prefix", type=str, default=None)
    parser.add_argument("--mode", choices=["single", "duplex"], default="single")
    parser.add_argument("--dpi", type=int, default=72)
    parser.add_argument("--tolerance", type=int, default=12)
    parser.add_argument("--min-colored-pixels", type=int, default=8)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = split_pdf(
        input_pdf=args.input_pdf,
        output_dir=args.output_dir,
        prefix=args.prefix,
        mode=args.mode,
        dpi=args.dpi,
        tolerance=args.tolerance,
        min_colored_pixels=args.min_colored_pixels,
    )
    print(f"Color pages -> {result.color_pdf}")
    print(f"Black pages -> {result.black_pdf}")
    print(f"Savings: {result.savings:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
