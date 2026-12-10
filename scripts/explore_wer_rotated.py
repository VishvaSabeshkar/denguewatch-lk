import sys

import pdfplumber


def find_table1_page(pdf):
    """Find the page with the notified-diseases table (not other articles' Table 1)."""
    for page in pdf.pages:
        if "Distribution of Notified Diseases" in (page.extract_text() or ""):
            return page
    raise SystemExit("Notified Diseases table not found")


def group_by_x(chars, tolerance=1.5):
    """Letters with (almost) the same x position belong to the same table row."""
    columns = []
    for ch in sorted(chars, key=lambda c: c["x0"]):
        if columns and abs(ch["x0"] - columns[-1][-1]["x0"]) <= tolerance:
            columns[-1].append(ch)
        else:
            columns.append([ch])
    return columns


def build_line(chars, upward):
    """Join the letters of one row in reading order, adding spaces at gaps."""
    if upward:   # text reads bottom -> top
        chars = sorted(chars, key=lambda c: -c["bottom"])
    else:        # text reads top -> bottom
        chars = sorted(chars, key=lambda c: c["top"])
    out = chars[0]["text"]
    for prev, cur in zip(chars, chars[1:]):
        gap = (prev["top"] - cur["bottom"]
               ) if upward else (cur["top"] - prev["bottom"])
        out += (" " if gap > 1.0 else "") + cur["text"]
    return out


path = sys.argv[1]
with pdfplumber.open(path) as pdf:
    page = find_table1_page(pdf)
    print(f"Table 1 is on page {page.page_number}\n")
    columns = group_by_x(page.chars)

    for name, upward, order in [
        ("TURNED LEFT (read bottom -> top)", True, columns),
        ("TURNED RIGHT (read top -> bottom)", False, list(reversed(columns))),
    ]:
        print(f"################ {name} ################")
        for col in order:
            line = build_line(col, upward)
            if len(line.strip()) > 2:
                print(line)
        print()
