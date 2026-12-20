#!/usr/bin/env python3
"""Build index.html = template.html + data.json + img/*.jpg (base64) + original notes.

Originals are only READ:
  ~/hero/notes/여행/발리/*.md, source/orca-bali-indigo-guide.html
Usage: python3 build.py
"""
import base64, html, json, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NOTES = Path.home() / "hero/notes/여행/발리"
PLAN_MD = NOTES / "발리 여행 계획 2026-12-24~28.md"
PREP_MD = NOTES / "발리 여행 실전 총정리 2026-12.md"
ORCA = ROOT / "source/orca-bali-indigo-guide.html"


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\[\[(.+?)\]\]", r"<i>\1</i>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def md2html(md):
    out, lst, tbl = [], None, []

    def close():
        nonlocal lst, tbl
        if lst:
            out.append(f"</{lst}>"); lst = None
        if tbl:
            rows = [r for r in tbl if not re.match(r"^\|[-:| ]+\|$", r)]
            h = "<table>"
            for i, r in enumerate(rows):
                cells = [c.strip() for c in r.strip("|").split("|")]
                tag = "th" if i == 0 else "td"
                h += "<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in cells) + "</tr>"
            out.append(h + "</table>"); tbl = []

    for line in md.splitlines():
        if line.startswith("|"):
            if lst: out.append(f"</{lst}>"); lst = None
            tbl.append(line); continue
        elif tbl:
            close()
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            close(); n = len(m.group(1)) + 1
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>"); continue
        m = re.match(r"^\s*[-*]\s+(?:\[ \]\s+)?(.*)", line)
        m2 = re.match(r"^\s*\d+\.\s+(.*)", line)
        if m or m2:
            kind = "ul" if m else "ol"
            if lst != kind:
                close(); out.append(f"<{kind}>"); lst = kind
            out.append(f"<li>{inline((m or m2).group(1))}</li>"); continue
        if line.startswith(">"):
            close(); out.append(f"<blockquote>{inline(line.lstrip('> '))}</blockquote>"); continue
        if not line.strip():
            close(); continue
        close(); out.append(f"<p>{inline(line)}</p>")
    close()
    return "\n".join(out)


def pack_items(md):
    sec = md.split("## 짐 체크리스트", 1)[1].split("\n## ", 1)[0]
    items, group = [], ""
    for line in sec.splitlines():
        if line.startswith("### "):
            group = line[4:].strip()
        m = re.match(r"^- \[ \] (.*)", line)
        if m:
            items.append(f"[{group}] {m.group(1)}" if group else m.group(1))
    return items


def orca_sections(src):
    parts = []
    for sid in ("experience", "shop", "tips", "checklist"):
        m = re.search(rf'<section id="{sid}">(.*?)</section>', src, re.S)
        if not m:
            raise SystemExit(f"orca section missing: {sid}")
        s = m.group(1)
        s = re.sub(r'<div class="kicker">.*?</div>', "", s, flags=re.S)  # numbered eyebrow labels → dropped (headings carry themselves)
        s = re.sub(r'<img[^>]*>', "", s)  # hotlinked external photos → dropped (embedded photos used instead)
        s = re.sub(r'<div class="caption">.*?</div>', "", s, flags=re.S)
        s = re.sub(r"<h2>", "<h3>", s).replace("</h2>", "</h3>")
        parts.append(f'<div class="orca-sec">{s}</div>')
    return "\n".join(parts)


def main():
    data = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    prep_md = PREP_MD.read_text(encoding="utf-8")
    plan_md = PLAN_MD.read_text(encoding="utf-8")
    data["pack"] = pack_items(prep_md)
    imgs = {}
    for f in sorted((ROOT / "img").glob("*.jpg")):
        imgs[f.stem] = "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode()
    used = {k for p in data["places"] for k in p.get("photos", [])}
    used |= set(data["hotel"]["photos"]) | set(data["option"]["photos"]) | set(data["option"]["photos2"]) | {"beach-1"}
    missing = used - set(imgs)
    if missing:
        raise SystemExit(f"missing images: {missing}")
    imgs = {k: v for k, v in imgs.items() if k in used}
    safe = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    t = (ROOT / "template.html").read_text(encoding="utf-8")
    t = (t.replace("__DATA__", safe(data)).replace("__IMGS__", safe(imgs))
          .replace("__PREP__", md2html(prep_md)).replace("__PLAN__", md2html(plan_md))
          .replace("__ORCA__", orca_sections(ORCA.read_text(encoding="utf-8"))))
    (ROOT / "index.html").write_text(t, encoding="utf-8")
    import ics
    print("bali.ics events", ics.build())
    print(f"index.html {len(t)/1e6:.2f} MB · images {len(imgs)} · places {len(data['places'])} · pack {len(data['pack'])}")


if __name__ == "__main__":
    main()
