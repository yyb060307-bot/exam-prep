import os, re, sys, json, collections
import pymupdf
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import get_lines

SRC = r"C:\PNU\2학년 2학기\이상심리학"
ROOT = r"C:\Users\user\orca\projects\시험준비"
IMG = os.path.join(ROOT, "images")

CHAPTERS = [
    dict(tag="ch04-1", file="이상심리학_4장_외상후 스트레스장애.pdf",
         md="04-1_외상후_스트레스장애.md",
         title="4장. 외상 후 스트레스 장애 (Trauma- and Stressor-Related Disorders)"),
    dict(tag="ch04-2", file="이상심리학_4장_해리장애_26s.pdf",
         md="04-2_해리장애.md",
         title="4장. 해리장애 (Dissociative Disorders)"),
    dict(tag="ch05", file="이상심리학_5장_우울및양극성장애s.pdf",
         md="05_우울장애와_양극성장애.md",
         title="5장. 우울장애와 양극성장애"),
    dict(tag="ch06", file="이상심리학_6장_조현병스펙트럼장애26s.pdf",
         md="06_조현병_스펙트럼_장애.md",
         title="6장. 조현병 스펙트럼 장애"),
    dict(tag="ch07", file="이상심리학_7장_성격장애26s.pdf",
         md="07_성격장애.md",
         title="7장. 성격장애"),
    dict(tag="ch08", file="이상심리학_8장_신체증상관련장애_26s.pdf",
         md="08_신체증상_관련_장애.md",
         title="8장. 신체증상 관련 장애"),
    dict(tag="ch09", file="이상심리학_9장_물질관련및중독장애s.pdf",
         md="09_물질관련_및_중독장애.md",
         title="9장. 물질관련 및 중독장애"),
]

CAPTURES = {
    "ch04-1": {14, 15},
    "ch04-2": {14},
    "ch05": {14, 16, 23, 38, 40},
    "ch06": {4, 16, 18, 25, 30},
    "ch07": {5, 15, 21, 55},
    "ch08": {6, 24, 34},
    "ch09": {8, 19, 36},
}

TABLES = {
    "ch04-1": {9, 18},
    "ch05": {18},
    "ch06": {5},
    "ch07": {47},
    "ch08": {5},
    "ch09": {28},
}

BULLET_CHARS = "•∙·▪◦‣▶■□◆◇→※"
NUM_RE = re.compile(r"^(\(\d+\)|\d{1,2}[.)]|[A-Za-z][.)])\s*")

def clean(s):
    s = s.replace("\u00a0", " ").replace("\u200b", "").replace("\u00ad", "")
    s = re.sub(r"[\ue000-\uf8ff]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def split_bullet(s):
    s = s.strip()
    if s and s[0] in BULLET_CHARS:
        return s[1:].strip(), True
    if re.match(r"^[-–—]\s*[가-힣A-Za-z(]", s):
        return re.sub(r"^[-–—]\s*", "", s), True
    return s, False

def is_bullet_only(s):
    return s.strip() in BULLET_CHARS or s.strip() in {"-", "–", "—", "*"}

# ---------- normal page row merging ----------
def merge_rows(lines, max_gap=45):
    lines = sorted(lines, key=lambda l: (l["y0"], l["x0"]))
    groups = []
    for l in lines:
        if groups and abs(l["y0"] - groups[-1]["y"]) <= 6:
            groups[-1]["items"].append(l)
            groups[-1]["y"] = min(groups[-1]["y"], l["y0"])
        else:
            groups.append({"y": l["y0"], "items": [l]})
    rows = []
    for g in groups:
        items = sorted(g["items"], key=lambda l: l["x0"])
        cur = dict(items[0])
        cur["text"] = clean(cur["text"])
        for l in items[1:]:
            t = clean(l["text"])
            gap = l["x0"] - cur["x1"]
            mergeable = gap <= max_gap
            if is_bullet_only(t) or is_bullet_only(cur["text"]):
                mergeable = gap <= max(max_gap * 2, 45)
            if mergeable:
                if is_bullet_only(cur["text"]):
                    cur["text"] = cur["text"].strip() + " " + t
                elif is_bullet_only(t):
                    cur["text"] = t.strip() + " " + cur["text"]
                else:
                    cur["text"] = (cur["text"] + " " + t).strip()
                cur["x1"] = max(cur["x1"], l["x1"])
                cur["x0"] = min(cur["x0"], l["x0"])
                cur["y0"] = min(cur["y0"], l["y0"])
                cur["size"] = max(cur["size"], l["size"])
            else:
                rows.append(cur)
                cur = dict(l)
                cur["text"] = t
        rows.append(cur)
    return rows

# ---------- title ----------
def get_title(lines):
    if not lines: return None, []
    top = [l for l in lines if l["y0"] < 150]
    if not top: return None, []
    # first line that is not bullet
    cand = None
    for l in top:
        t, b = split_bullet(clean(l["text"]))
        if b or not t: continue
        cand = l; break
    if cand is None: return None, []
    size = cand["size"]
    used = [cand]
    for l in top:
        if l is cand: continue
        t, b = split_bullet(clean(l["text"]))
        if b or not t: continue
        if l["y0"] <= cand["y0"]: continue
        if abs(l["size"] - size) <= max(1.5, size * 0.12) and (l["y0"] - used[-1]["y1"]) <= size * 1.8:
            used.append(l)
        elif l["y0"] - used[-1]["y1"] > size * 1.8:
            break
    title = clean(" ".join(l["text"] for l in used))
    return title, used

def find_subheading(lines, title_lines):
    if not title_lines: return None
    ymax = max(l["y1"] for l in title_lines)
    ordered = sorted(lines, key=lambda l: l["y0"])
    # first bulleted line after the title
    first_bullet_y = None
    for l in ordered:
        if l["y0"] < ymax - 2: continue
        t, b = split_bullet(clean(l["text"]))
        if b:
            first_bullet_y = l["y0"]
            break
    for l in ordered:
        if l["y0"] < ymax - 2: continue
        if first_bullet_y is not None and l["y0"] >= first_bullet_y - 2:
            break
        t, b = split_bullet(clean(l["text"]))
        if b or not t: continue
        if NUM_RE.match(t): continue
        if len(t) > 45 or t.endswith((".", "다", "요")): continue
        if l["size"] >= 22 and l["y0"] < 175:
            return l
        if l["y0"] > 175:
            break
    return None

# ---------- table ----------
def table_boundaries(page):
    xs, ys = set(), set()
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                p1, p2 = it[1], it[2]
                if abs(p1.y - p2.y) < 1.5 and abs(p1.x - p2.x) > 150:
                    ys.add(round(min(p1.y, p2.y)))
                if abs(p1.x - p2.x) < 1.5 and abs(p1.y - p2.y) > 40:
                    xs.add(round(min(p1.x, p2.x)))
            elif it[0] == "re":
                r = it[1]
                if r.width > 150 and r.height < 3: ys.add(round(r.y0))
                if r.height > 40 and r.width < 3: xs.add(round(r.x0))
    for d in page.get_drawings():
        r = d.get("rect")
        if not d.get("fill") or not r: continue
        if r.width < 50 or r.height < 8: continue
        if r.width > page.rect.width * 0.95 and r.height > page.rect.height * 0.95: continue
        xs.update([round(r.x0), round(r.x1)])
        ys.update([round(r.y0), round(r.y1)])
    def dedup(v, tol=3):
        out = []
        for a in sorted(v):
            if not out or a - out[-1] > tol: out.append(a)
        return out
    return dedup(xs), dedup(ys)

def merge_cell_groups(lines):
    lines = sorted(lines, key=lambda l: (l["y0"], l["x0"]))
    groups = []
    for l in lines:
        if groups and abs(l["y0"] - groups[-1]["y"]) <= 7:
            groups[-1]["items"].append(l)
        else:
            groups.append({"y": l["y0"], "items": [l]})
    out = []
    for g in groups:
        items = sorted(g["items"], key=lambda l: l["x0"])
        txt = ""
        for l in items:
            t = clean(l["text"])
            if not t: continue
            if txt and is_bullet_only(t):
                txt = t + " " + txt
            elif txt:
                txt += " " + t
            else:
                txt = t
        if txt:
            out.append(txt)
    return out

def build_table(page):
    xs, ys = table_boundaries(page)
    if len(xs) < 2 or len(ys) < 2:
        return [], None
    cells = []
    for yi in range(len(ys) - 1):
        for xi in range(len(xs) - 1):
            cells.append(pymupdf.Rect(xs[xi], ys[yi], xs[xi + 1], ys[yi + 1]))
    lines = [l for l in get_lines(page) if l["size"] >= 8]
    per = {i: [] for i in range(len(cells))}
    for l in lines:
        best, bov = None, 0
        for i, r in enumerate(cells):
            w = max(0, min(l["x1"], r.x1) - max(l["x0"], r.x0))
            h = max(0, min(l["y1"], r.y1) - max(l["y0"], r.y0))
            ov = w * h
            if ov > bov:
                bov, best = ov, i
        if best is not None and bov > 30:
            per[best].append(l)
    rows = []
    for yi in range(len(ys) - 1):
        row = []
        for xi in range(len(xs) - 1):
            idx = yi * (len(xs) - 1) + xi
            parts = merge_cell_groups(per[idx])
            row.append("<br>".join(parts).replace("|", "\\|"))
        rows.append(row)
    bbox = pymupdf.Rect(xs[0], ys[0], xs[-1], ys[-1])
    return rows, bbox

def render_table(rows):
    if not rows: return ""
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |",
           "|" + "|".join(["---"] * n) + "|"]
    for r in rows[1:]:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)

# ---------- body ----------
def render_body(lines, base_x, line_mode=False):
    items = []
    for l in lines:
        raw = clean(l["text"])
        if not raw: continue
        text, bullet = split_bullet(raw)
        if not text: continue
        numbered = bool(NUM_RE.match(text))
        if numbered: bullet = True
        new = True
        if items and not bullet:
            last = items[-1]
            gap = l["y0"] - last["last_y"]
            same_x = abs(l["x0"] - last["x0"]) <= 60
            if not line_mode and same_x and gap <= last["size"] * 1.95:
                last["text"] += " " + text
                last["last_y"] = l["y0"]
                new = False
        if new:
            items.append({"text": text, "x0": l["x0"], "size": l["size"],
                          "bullet": bullet, "last_y": l["y0"]})
    if not items:
        return []
    xs = sorted(set(round(i["x0"]) for i in items))
    clusters = []
    for x in xs:
        if clusters and abs(x - clusters[-1][-1]) <= 14:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    def level(x):
        for i, c in enumerate(clusters):
            if abs(x - c[0]) <= 14 or any(abs(x - v) <= 14 for v in c):
                return min(i, 3)
        return 0
    out = []
    for it in items:
        lvl = level(it["x0"]) if not line_mode else 0
        prefix = "  " * lvl
        if line_mode:
            out.append(f"- {it['text']}")
        elif it["bullet"]:
            out.append(f"{prefix}- {it['text']}")
        else:
            if out: out.append("")
            out.append(it["text"])
    return out

# ---------- page rendering ----------
def page_markdown(doc, pno, ch, header_titles, last_section):
    page = doc[pno - 1]
    is_table = pno in TABLES.get(ch["tag"], set())
    is_cap = pno in CAPTURES.get(ch["tag"], set())
    gap = 45 if is_table else (18 if is_cap else 40)
    lines = merge_rows(get_lines(page), max_gap=gap)
    title, title_lines = get_title(lines)
    title_lines = list(title_lines)
    norm = re.sub(r"\s+", " ", title or "").strip()
    is_header = norm in header_titles
    section_marker = None
    if is_header:
        if norm != last_section:
            section_marker = f"> **섹션** · {norm}"
            last_section = norm
        sub = find_subheading(lines, title_lines)
        if sub:
            title = clean(sub["text"])
            title_lines.append(sub)
        else:
            title = None
    # remove title lines from body
    tset = set(id(l) for l in title_lines)
    body_lines = [l for l in lines if id(l) not in tset]
    if pno == 1:
        return [], last_section
    out = []
    if section_marker:
        out.append(section_marker)
        out.append("")
    has_table = is_table
    table_md = ""
    if has_table:
        rows, bbox = build_table(page)
        table_md = render_table(rows)
        if bbox:
            body_lines = [l for l in body_lines
                          if not (bbox.x0 <= (l["x0"] + l["x1"]) / 2 <= bbox.x1
                                  and bbox.y0 <= (l["y0"] + l["y1"]) / 2 <= bbox.y1)]
    has_cap = is_cap
    body = render_body(body_lines, None, line_mode=has_cap)
    if not body and not table_md and not has_cap:
        return out, last_section
    head = f"## p{pno}"
    if title:
        head += f" · {title}"
    out.append(head)
    out.append("")
    if body:
        out.extend(body)
        out.append("")
    if table_md:
        out.append(table_md)
        out.append("")
    if has_cap:
        imgrel = f"images/{ch['tag']}/p{pno:02d}.png"
        alt = f"p{pno}" + (f" {title}" if title else "")
        out.append(f"![{alt}]({imgrel})")
        if not body and not table_md:
            out.append("")
            out.append("*(텍스트 없이 이미지로만 된 슬라이드)*")
        out.append("")
    return out, last_section

def main():
    only = sys.argv[1:] or None
    os.makedirs(IMG, exist_ok=True)
    for ch in CHAPTERS:
        if only and ch["tag"] not in only:
            continue
        doc = pymupdf.open(os.path.join(SRC, ch["file"]))
        n = len(doc)
        # pass 1: clean titles and counts
        all_lines = []
        titles = []
        for i, page in enumerate(doc):
            lines = merge_rows(get_lines(page), max_gap=40)
            all_lines.append(lines)
            t, _ = get_title(lines)
            titles.append(re.sub(r"\s+", " ", t or "").strip())
        cnt = collections.Counter(t for t in titles if t)
        header_titles = {t for t, c in cnt.items() if c >= 3 and c >= n * 0.10}
        # write
        outdir = os.path.join(IMG, ch["tag"])
        os.makedirs(outdir, exist_ok=True)
        md = []
        md.append(f"# {ch['title']}")
        md.append("")
        md.append(f"> 원본: `{ch['file']}` · {n}슬라이드  ")
        md.append("> 텍스트는 슬라이드 순서대로 정리했습니다. 도표·그림은 `images/` 폴더의 캡처를 참조하세요.")
        md.append("")
        last_section = None
        for pno in range(1, n + 1):
            block, last_section = page_markdown(doc, pno, ch, header_titles, last_section)
            if block:
                md.extend(block)
        text = "\n".join(md).rstrip() + "\n"
        with open(os.path.join(ROOT, ch["md"]), "w", encoding="utf-8") as f:
            f.write(text)
        # captures
        for pno in sorted(CAPTURES.get(ch["tag"], set())):
            page = doc[pno - 1]
            pix = page.get_pixmap(matrix=pymupdf.Matrix(1280 / page.rect.width, 720 / page.rect.height), alpha=False)
            pix.save(os.path.join(outdir, f"p{pno:02d}.png"))
        print(f"{ch['md']}: {len(text)} chars, headers={sorted(header_titles)}")
        doc.close()

if __name__ == "__main__":
    main()
