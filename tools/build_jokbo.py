"""족보.txt -> jokbo.html (정적 페이지) 변환기."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "족보.txt")
OUT = os.path.join(ROOT, "jokbo-notes.html")


def inline(s):
    s = s.replace("<", "&lt;").replace(">", "&gt;").replace("&", "&amp;")
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", s)
    return s


def convert(text):
    blocks = []
    lines = text.replace("\r\n", "\n").split("\n")
    i = 0
    title = "족보"
    intro = []
    items = []

    def flush_list():
        nonlocal items
        if items:
            blocks.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            items = []

    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            flush_list()
            i += 1
            continue
        if stripped == "---":
            flush_list()
            blocks.append("<hr>")
            i += 1
            continue
        if stripped.startswith("## "):
            flush_list()
            blocks.append(f"<h2>{inline(stripped[3:].strip())}</h2>")
            i += 1
            continue
        if stripped.startswith("# "):
            flush_list()
            title = stripped[2:].strip()
            i += 1
            continue
        if re.match(r"^[*\-]\s+", stripped):
            items.append(re.sub(r"^[*\-]\s+", "", stripped))
            i += 1
            continue
        flush_list()
        if not any(b.startswith("<h2>") for b in blocks):
            intro.append(stripped)
        else:
            blocks.append(f"<p>{inline(stripped)}</p>")
        i += 1

    flush_list()
    return title, intro, blocks


HTML = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} · 이상심리학</title>
<style>
  :root {{ --bg:#f5f6fa; --card:#fff; --ink:#222; --sub:#666; --line:#dde1ea; --accent:#3b6fd8; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: "Malgun Gothic", "Apple SD Gothic Neo", sans-serif; background:var(--bg); color:var(--ink); line-height:1.7; }}
  .wrap {{ max-width: 760px; margin: 0 auto; padding: 24px 16px 60px; }}
  h1 {{ font-size: 1.5rem; margin: 0 0 4px; }}
  .lead {{ color: var(--sub); margin: 0 0 20px; font-size: .95rem; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 8px 20px 16px; margin-bottom: 16px; }}
  h2 {{ font-size: 1.1rem; margin: 16px 0 6px; padding-bottom: 8px; border-bottom: 1px solid var(--line); }}
  ul {{ margin: 8px 0 12px; padding-left: 22px; }}
  li {{ margin: 4px 0; }}
  hr {{ border:0; border-top:1px dashed var(--line); margin: 18px 0; }}
  .btn {{ display:inline-block; background: var(--accent); color:#fff; text-decoration:none; padding: 9px 16px; border-radius: 8px; font-size: .95rem; }}
  .btn.ghost {{ background:#fff; color: var(--accent); border:1px solid var(--accent); }}
  .nav {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:18px; }}
  footer {{ color: var(--sub); font-size: .8rem; margin-top: 30px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{title}</h1>
  <p class="lead">{intro}</p>
  <div class="nav">
    <a class="btn" href="./">퀴즈 풀기</a>
    <a class="btn ghost" href="jokbo.html">족보 퀴즈</a>
    <a class="btn ghost" href="족보.txt">원본 텍스트</a>
  </div>
  {body}
  <footer>출처: 수강생 족보 정리 (참고용). 시험 범위·출제 방식은 학기마다 다를 수 있습니다.</footer>
</div>
</body>
</html>
"""


def main():
    with open(SRC, encoding="utf-8") as f:
        text = f.read()
    title, intro, blocks = convert(text)
    if intro and intro[0] == title:
        intro.pop(0)
    body = '<div class="card">\n  ' + "\n  ".join(blocks) + "\n  </div>"
    html = HTML.format(title=title, intro=inline(" ".join(intro)), body=body)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"wrote {OUT} ({len(html)} bytes)")


if __name__ == "__main__":
    sys.exit(main())
