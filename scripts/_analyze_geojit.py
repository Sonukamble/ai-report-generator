import pymupdf
from pathlib import Path

doc = pymupdf.open(Path(r"E:\Workarea\Bull AI assessment\Eternal-Geojit.pdf"))
page = doc[0]
print("=== drawings sample ===")
fills = {}
for d in page.get_drawings():
    fill = d.get("fill")
    rect = d.get("rect")
    if fill and rect:
        key = tuple(round(c, 3) for c in fill)
        fills.setdefault(key, []).append(rect)

for fill, rects in sorted(fills.items(), key=lambda x: -len(x[1]))[:15]:
    print("fill", fill, "count", len(rects), "sample", rects[0])

print("\n=== key labels ===")
keywords = [
    "Retail Equity", "Eternal Ltd", "Target", "CMP", "Return", "HOLD",
    "Key Changes", "Company Data", "Shareholding", "Price Performance",
    "Outlook", "Quarterly", "Y.E March", "Bloomberg", "Stock Type",
    "Q1FY26 Result", "Sector", "Blinkit propels", "Data as of",
]
seen = set()
for b in page.get_text("dict")["blocks"]:
    if b.get("type") != 0:
        continue
    for line in b.get("lines", []):
        text = "".join(s["text"] for s in line["spans"]).strip()
        if not text:
            continue
        for kw in keywords:
            if kw.lower() in text.lower() and text not in seen:
                seen.add(text)
                s0 = line["spans"][0]
                x0, y0, x1, y1 = b["bbox"]
                print(
                    f"x={x0:6.1f} y={y0:6.1f} x1={x1:6.1f} size={s0['size']:4.1f} "
                    f"font={s0['font'][:28]:28s} | {text[:75]}"
                )
                break

pix = page.get_pixmap(matrix=pymupdf.Matrix(1.6, 1.6))
out = Path("examples/_geojit_p1.png")
pix.save(out)
print("saved", out)
