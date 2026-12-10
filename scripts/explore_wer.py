import sys

import pdfplumber

path = sys.argv[1]
with pdfplumber.open(path) as pdf:
    print(f"{path}: {len(pdf.pages)} pages\n")
    for number, page in enumerate(pdf.pages, start=1):
        chars = page.chars
        sideways = sum(1 for c in chars if not c.get("upright", True))
        text = page.extract_text() or ""
        print(f"===== Page {number} =====")
        print(
            f"rotation={page.rotation}  size={page.width:.0f}x{page.height:.0f}")
        print(
            f"letters={len(chars)}  sideways_letters={sideways}  images={len(page.images)}")
        print(
            f"mentions dengue: {'dengue' in text.lower()}   mentions table: {'table' in text.lower()}")
        print("--- text sample ---")
        print(text[:600])
        print()
