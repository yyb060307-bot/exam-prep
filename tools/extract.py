import os, re, json, sys
import pymupdf

SRC = r"C:\PNU\2학년 2학기\이상심리학"

def line_from_chars(chars, size):
    out = []
    prev = None
    for ch in chars:
        c = ch["c"]
        x0 = ch["bbox"][0]
        if prev is not None and out:
            gap = x0 - prev
            if gap > max(1.2, size * 0.16) and out[-1] != " " and c != " ":
                out.append(" ")
        out.append(c)
        prev = ch["bbox"][2]
    s = "".join(out)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def get_lines(page):
    d = page.get_text("rawdict")
    lines = []
    for block in d["blocks"]:
        if block["type"] != 0:
            continue
        for ln in block["lines"]:
            chars = []
            sizes = []
            for sp in ln["spans"]:
                chars.extend(sp["chars"])
                sizes.append(sp["size"])
            if not chars:
                continue
            size = max(sizes) if sizes else 0
            text = line_from_chars(chars, size)
            if not text:
                continue
            x0, y0, x1, y1 = ln["bbox"]
            lines.append({"text": text, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "size": size})
    # merge same-row lines that are fragments? keep
    lines.sort(key=lambda l: (round(l["y0"], 1), l["x0"]))
    return lines

if __name__ == "__main__":
    name = sys.argv[1]
    pages = [int(x) for x in sys.argv[2:]]
    doc = pymupdf.open(os.path.join(SRC, name))
    for pno in pages:
        print("=" * 70)
        print("PAGE", pno)
        for l in get_lines(doc[pno - 1]):
            print(f"y={l['y0']:6.1f} x={l['x0']:6.1f} s={l['size']:4.1f} | {l['text']}")
    doc.close()
