"""content/ の Markdown から docs/ にホームページを組み立てる．

使い方:  python -X utf8 build.py
書き方:  「## 見出し」「- 箇条書き」「  - 一段下げ」「[文字](<URL>)」「*斜体*」だけを使う．
        見出しの後ろに {pub} を付けると，左に年が並ぶ業績リストになる．
        「![書名 | 説明](<URL>) 画像名.jpg」を続けて書くと，表紙が横に並ぶ（画像は images/ に置く）．
        {{名前}} と書くと content/shared/名前.md が入る（日英で同じ業績を使い回すため）．
"""
import datetime, hashlib, html, re, shutil
from pathlib import Path

ROOT = Path(__file__).parent
SRC, OUT = ROOT / "content", ROOT / "docs"
PAGES = {
    "ja": [("index", "プロフィール"), ("research", "研究業績"), ("media", "メディア"), ("links", "データリンク集")],
    "en": [("index", "Profile"), ("research", "Research")],
}
NAME = {"ja": "松田琢磨", "en": "Takuma Matsuda"}
# 見た目を変えたとき，閲覧者の端末に古い style.css が残らないようにする目印
CSS_VER = hashlib.md5((ROOT / "style.css").read_bytes()).hexdigest()[:8]
DESC = {"ja": "神奈川大学経済学部", "en": "Kanagawa University"}


def url_of(lang, page):
    return f"{page}.html" if lang == "ja" else f"en/{page}.html"


def inline(text, pub=False):
    links = []

    def keep(m):
        links.append((m[1].strip(), m[2].strip()))
        return f"\x00{len(links) - 1}\x00"

    text = html.escape(re.sub(r"\[([^\]]*)\]\(<([^>]*)>\)", keep, text), quote=False)
    text = re.sub(r"\*([A-Za-z][^*]*)\*", r"<em>\1</em>", text)
    if pub:
        text = re.sub(r"松田琢磨|Takuma Matsuda", r"<b>\g<0></b>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: '<a href="{}">{}</a>'.format(
        html.escape(links[int(m[1])][1]), html.escape(links[int(m[1])][0], quote=False)), text)


def year_of(text):
    """文の最後に出てくる西暦を，その業績の年とみなす．"""
    plain = re.sub(r"\(<[^>]*>\)", "", text)
    found = re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)", plain)
    return found[-1] if found else ""


def render(body, up=""):
    out, toc, mode, last, pub = [], [], None, None, False

    def close():
        nonlocal mode
        if mode:
            out.append("</div>" if mode == "books" else "</ul>")
        mode = None

    for line in body.split("\n"):
        if not line.strip():
            continue
        book = re.match(r"!\[(.+?) \| (.+?)\]\(<([^>]*)>\) (\S+)", line)
        if book:
            if mode != "books":
                close()
                out.append('<div class="books">')
                mode = "books"
            t, note, url, img = (html.escape(x) for x in book.groups())
            out.append(f'<a href="{url}"><img src="{up}images/{img}" alt="{t}"><span>{note}</span></a>')
        elif line.startswith("## "):
            close()
            pub, last = "{pub}" in line, None
            title = line[3:].replace("{pub}", "").strip()
            toc.append(title)
            out.append(f'<h2 id="s{len(toc)}">{inline(title)}</h2>')
        elif line.startswith("### "):
            close()
            out.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.lstrip().startswith("- "):
            item, sub = line.lstrip()[2:], line.startswith("  ")
            news = re.match(r"(.+?) \| (.+)", item)
            kind = "pub" if pub else "news" if news else "plain"
            if mode != kind:
                close()
                out.append(f'<ul class="{kind}">')
                mode = kind
            if pub:
                y = year_of(item)
                mark = f'<span class="y">{y}</span>' if y and y != last else '<span class="y"></span>'
                last = y or last
                out.append(f"<li>{mark}<span>{inline(item, True)}</span></li>")
            elif news:
                out.append(f'<li><span class="y">{html.escape(news[1])}</span><span>{inline(news[2])}</span></li>')
            else:
                out.append(f'<li{" class=sub" if sub else ""}>{inline(item)}</li>')
        else:
            close()
            out.append(f"<p>{inline(line)}</p>")
    close()
    return "\n".join(out), toc


def page(lang, name):
    raw = (SRC / lang / f"{name}.md").read_text(encoding="utf-8")
    head, body = raw.split("\n---\n", 1)
    meta = dict(x.split(": ", 1) for x in head.split("\n"))
    body = re.sub(r"\{\{(\w+)\}\}", lambda m: (SRC / "shared" / f"{m[1]}.md").read_text(encoding="utf-8"), body)
    up = "" if lang == "ja" else "../"
    content, toc = render(body, up)
    nav = "".join(
        f'<a href="{p}.html"{" aria-current=page" if p == name else ""}>{label}</a>' for p, label in PAGES[lang])
    other = "en" if lang == "ja" else "ja"
    target = name if name in dict(PAGES[other]) else "index"
    switch = f'<a class="lang" lang="{other}" href="{up}{url_of(other, target)}">{"English" if other == "en" else "日本語"}</a>'
    tocs = "".join(f'<li><a href="#s{i}">{inline(t)}</a></li>' for i, t in enumerate(toc, 1))
    title = NAME[lang] if name == "index" else f'{meta["title"]} | {NAME[lang]}'
    today = datetime.date.today()
    updated = f"最終更新：{today.year}年{today.month}月{today.day}日" if lang == "ja" else f"Last updated: {today:%B} {today.day}, {today.year}"
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(meta['lead'])}">
<link rel="stylesheet" href="{up}style.css?v={CSS_VER}">
</head>
<body>
<header><div class="bar">
<a class="name" href="index.html">{NAME[lang]}<small>{DESC[lang]}</small></a>
<nav>{nav}{switch}</nav>
</div></header>
<div class="wrap">
<aside><p>{"このページの内容" if lang == "ja" else "On this page"}</p><ol>{tocs}</ol></aside>
<main>
<h1>{html.escape(meta['title'])}</h1>
<p class="lead">{html.escape(meta['lead'])}</p>
{content}
<footer>{updated}</footer>
</main>
</div>
</body>
</html>
"""


if __name__ == "__main__":
    (OUT / "en").mkdir(parents=True, exist_ok=True)
    for lang, pages in PAGES.items():
        for name, _ in pages:
            (OUT / url_of(lang, name)).write_text(page(lang, name), encoding="utf-8", newline="\n")
            print("OK", url_of(lang, name))
    shutil.copy(ROOT / "style.css", OUT / "style.css")
    shutil.copytree(ROOT / "images", OUT / "images", dirs_exist_ok=True)
    (OUT / ".nojekyll").write_text("")
