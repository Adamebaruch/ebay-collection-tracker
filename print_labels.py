#!/usr/bin/env python3
"""
SKU Label Printer for Rollo 2x1 inch labels
Usage:
  python3 print_labels.py CB75           # print one label
  python3 print_labels.py CB1 CB10       # print CB1 through CB10 (range)
  python3 print_labels.py CB5 CB7 U3     # print specific SKUs
"""
import sys, re, subprocess
from pathlib import Path

PRINTER = "Rollo"
FONT_SIZE = 30  # pt — optimized for 2x1 Rollo labels

def create_label_pdf(skus: list[str], output: str = "/tmp/sku_labels.pdf") -> str:
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas

    W, H = 2*inch, 1*inch
    c = canvas.Canvas(output, pagesize=(W, H))

    for i, sku in enumerate(skus):
        if i > 0:
            c.showPage()
        font = "Helvetica-Bold"
        c.setFont(font, FONT_SIZE)
        tw = c.stringWidth(sku, font, FONT_SIZE)
        x = (W - tw) / 2
        y = (H - FONT_SIZE * 0.72) / 2
        c.drawString(x, y, sku)

    c.save()
    return output

def print_to_rollo(pdf_path: str) -> bool:
    result = subprocess.run(
        ["lp", "-d", PRINTER, "-o", "media=Custom.2x1in", "-o", "fit-to-page", pdf_path],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"✅ Sent to {PRINTER}: {result.stdout.strip()}")
        return True
    else:
        print(f"❌ Print error: {result.stderr.strip()}")
        return False

def parse_args(args: list[str]) -> list[str]:
    if not args:
        print("Usage: python3 print_labels.py <SKU> [SKU2] [SKU3...]")
        print("       python3 print_labels.py CB1 CB10  (prints range CB1-CB10)")
        sys.exit(1)

    if len(args) == 2:
        # Check if it's a range
        ma = re.match(r'^([A-Za-z!]*)(\d+)$', args[0].upper())
        mb = re.match(r'^([A-Za-z!]*)(\d+)$', args[1].upper())
        if ma and mb:
            prefix = ma.group(1) or mb.group(1)
            start, end = int(ma.group(2)), int(mb.group(2))
            if start <= end and abs(end - start) <= 200:
                return [f"{prefix}{n}" for n in range(start, end + 1)]

    return [s.upper() for s in args]

def main():
    try:
        from reportlab.pdfgen import canvas
    except ImportError:
        print("Installing reportlab...")
        subprocess.run([sys.executable, "-m", "pip", "install", "reportlab"], check=True)

    skus = parse_args(sys.argv[1:])
    print(f"Printing {len(skus)} label(s): {', '.join(skus)}")

    pdf = create_label_pdf(skus)
    print_to_rollo(pdf)

if __name__ == "__main__":
    main()
