import os, re, glob

ROOT = r"C:\Users\user\orca\projects\시험준비"
mds = sorted(glob.glob(os.path.join(ROOT, "*.md")))
total = 0
missing = []
for md in mds:
    if os.path.basename(md).startswith("00_"):
        continue
    text = open(md, encoding="utf-8").read()
    total += len(text)
    links = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
    for link in links:
        p = os.path.join(ROOT, link.replace("/", os.sep))
        if not os.path.exists(p):
            missing.append((os.path.basename(md), link))
    pages = [int(x) for x in re.findall(r"^## p(\d+)", text, re.M)]
    dup = sorted({p for p in pages if pages.count(p) > 1})
    gaps = []
    if pages:
        for i in range(1, max(pages) + 1):
            if i not in pages:
                gaps.append(i)
    print(f"{os.path.basename(md)}: {len(text):,} chars, {len(pages)} page headings, gaps={gaps}, dup={dup}, imgs={len(links)}")
print(f"TOTAL: {total:,} chars")
print("MISSING:", missing or "none")
