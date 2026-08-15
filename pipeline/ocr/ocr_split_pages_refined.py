import argparse
import json
import shutil
import subprocess
from pathlib import Path
import fitz


def _detect_column_split(page, rect, width, fallback_gutter_percent):
    """
    Detects the inter-column gap by rendering at low resolution and finding
    the brightest vertical strip in the middle 30-70% x-band.

    Works for scanned image PDFs where text extraction returns no coordinates.
    The column gutter appears as a near-white vertical band; summing pixel
    brightness per column identifies it reliably regardless of odd/even page
    binding shift.
    """
    pix = page.get_pixmap(matrix=fitz.Matrix(1.0, 1.0), alpha=False, colorspace=fitz.csGRAY)
    pw, ph = pix.width, pix.height
    data = pix.samples  # 1 byte per pixel, row-major

    lo_col = int(pw * 0.30)
    hi_col = int(pw * 0.70)

    # Sum brightness for each x-column in the band; data[x::pw] is column x.
    brightness = [sum(data[x::pw]) for x in range(lo_col, hi_col)]

    if not brightness:
        return width / 2.0, width * fallback_gutter_percent

    peak_rel = brightness.index(max(brightness))
    peak_x_px = lo_col + peak_rel
    mid_x = (peak_x_px / pw) * width

    # Estimate gutter width: expand from peak while brightness ≥ 90% of peak.
    peak_val = brightness[peak_rel]
    threshold = peak_val * 0.90
    l, r = peak_rel, peak_rel
    while l > 0 and brightness[l - 1] >= threshold:
        l -= 1
    while r < len(brightness) - 1 and brightness[r + 1] >= threshold:
        r += 1

    gutter_px = max(r - l, 1)
    gutter_width = max((gutter_px / pw) * width, width * fallback_gutter_percent * 0.5)

    return mid_x, gutter_width


def render_split_images(pdf_path, output_dir, start_page, end_page, dpi, gutter_percent=0.05):
    """
    Splits pages by auto-detecting the inter-column gap to avoid cutting text.
    Falls back to a fixed centre + gutter_percent if detection finds no clear gap.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    manifest = []
    doc = fitz.open(pdf_path)
    try:
        for page_idx in range(start_page, end_page + 1):
            page = doc[page_idx]
            rect = page.rect
            width = rect.width

            mid_x, gutter_width = _detect_column_split(page, rect, width, gutter_percent)

            left_rect = fitz.Rect(rect.x0, rect.y0, mid_x - (gutter_width / 2.0), rect.y1)
            right_rect = fitz.Rect(mid_x + (gutter_width / 2.0), rect.y0, rect.x1, rect.y1)

            for col_name, clip_rect in (("left", left_rect), ("right", right_rect)):
                pix = page.get_pixmap(matrix=matrix, clip=clip_rect, alpha=False)
                img_name = f"page_{page_idx + 1:03d}_{col_name}.png"
                img_path = output_dir / img_name
                pix.save(str(img_path))
                manifest.append({
                    "page_index": page_idx,
                    "page_number": page_idx + 1,
                    "column": col_name,
                    "image": img_name,
                })
    finally:
        doc.close()
    return manifest

def parse_args():
    parser = argparse.ArgumentParser(description="Refined PDF splitter with gutter removal.")
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--start-page", type=int, required=True)
    parser.add_argument("--end-page", type=int, required=True)
    parser.add_argument("--gutter", type=float, default=0.04) # 4% gutter
    return parser.parse_args()

def main():
    args = parse_args()
    render_split_images(args.pdf, Path(args.output_dir), args.start_page, args.end_page, 300, args.gutter)
    print("Refined split complete.")

if __name__ == "__main__":
    main()
