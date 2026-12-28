#!/usr/bin/env python3
"""Regenerate the lists of this repository from the public pages of bestmcp.it. Standard library only."""
import html
import re
import sys
import urllib.request
from pathlib import Path

SITE = "https://bestmcp.it"
UTM = "?utm_source=github&utm_medium=list"
TOP, LATEST, MIN_CATEGORIES = 25, 15, 40
LISTING = r"https://bestmcp\.it/[a-z0-9-]+/[a-z0-9-]+/"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.7.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def clean(text, limit=110):
    """Third-party text going into a Markdown table: no markup, no links, no mentions."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"(https?://|www\.)\S+", "", text)
    text = re.sub(r"\s+[\u2013\u2014]\s+|\u2014", ", ", text).replace("\u2013", "-")  # house style: no long dashes
    text = re.sub(r"[|<>\[\]`\\*_#]", " ", text).replace("@", "@\u200b")
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def categories(llms):
    return re.findall(r"^- \[(.+?)\]\(https://bestmcp\.it/categories/([a-z0-9-]+)/\)", llms, re.M)


def latest(llms):
    section = llms.partition("\n## Listings")[2].partition("\n## ")[0]
    rows = re.findall(rf"^- \[(.+?)\]\(({LISTING})\): (.*)$", section, re.M)
    return [(clean(n, 60), u, clean(d)) for n, u, d in rows if "mirror of" not in d.lower()][:LATEST]


def hub(page):
    """(server count or None, ranked rows) of a "best-{category}-mcp-servers" page."""
    count = re.search(r"Best MCP lists ([\d,]+) servers", page)
    rows = []
    table = re.search(r"<table>.*?</table>", page, re.S)
    for tr in re.findall(r"<tr>(.*?)</tr>", table.group(0) if table else "", re.S):
        td = re.findall(r"<td>(.*?)</td>", tr, re.S)
        link = re.match(rf'\s*<a href="({LISTING})">(.*?)</a>', td[1], re.S) if len(td) >= 7 else None  # the site adds columns before Description
        if not link:
            continue
        install = html.unescape(re.sub(r"<[^>]+>", "", td[5])).strip()
        if install == "n/a" or len(install) > 80 or re.search(r"[|`\n]", install):
            install = ""
        rows.append({"url": link.group(1), "name": clean(link.group(2), 60), "stars": int(td[2].strip().replace(",", "") or 0),
                     "transport": clean(td[3], 20), "auth": clean(td[4], 30), "install": install, "desc": clean(td[-1])})
    return (int(count.group(1).replace(",", "")) if count else None), rows


def table(rows):
    out = ["| # | Server | Stars | Install | Description |", "|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        install = f"`{r['install']}`" if r["install"] else f"[see listing]({r['url']}{UTM})"
        out.append(f"| {i} | [{r['name']}]({r['url']}{UTM}) | {r['stars']:,} | {install} | {r['desc']} |")
    return "\n".join(out)


def between(text, name, body):
    pattern = rf"(<!-- {name}:start -->\n).*?(<!-- {name}:end -->)"
    new, n = re.subn(pattern, lambda m: m.group(1) + body + "\n" + m.group(2), text, flags=re.S)
    if n != 1:
        raise SystemExit(f"marker {name} missing or duplicated in README.md")
    return new


def main(root=Path(__file__).resolve().parent.parent):
    llms = fetch(f"{SITE}/llms.txt")
    cats = sorted(categories(llms), key=lambda c: c[0].lower())
    if len(cats) < MIN_CATEGORIES:
        raise SystemExit(f"only {len(cats)} categories in llms.txt: nothing written")
    hubs, best = {}, {}
    for name, slug in cats:
        try:
            count, rows = hub(fetch(f"{SITE}/pages/best-{slug}-mcp-servers/"))
        except OSError as e:
            print(f"skip {slug}: {e}", file=sys.stderr)
            continue
        if rows:
            hubs[slug] = (name, count, rows[:TOP])
            best.update({r["url"]: r for r in rows})
    if len(hubs) < MIN_CATEGORIES:  # a block or a layout change must not wipe the lists
        raise SystemExit(f"only {len(hubs)} category pages parsed: nothing written")

    (root / "categories").mkdir(exist_ok=True)
    for slug, (name, _, rows) in hubs.items():
        (root / "categories" / f"{slug}.md").write_text(
            f"# Best {name} MCP servers\n\nThe top {len(rows)} MCP servers for {name}, ranked by GitHub stars. "
            f"[All {name} servers on bestmcp.it]({SITE}/categories/{slug}/{UTM}) · [All lists](../README.md)\n\n"
            f"{table(rows)}\n", encoding="utf-8")

    cat_rows = ["| Category | Servers | Top list |", "|---|---|---|"]
    for name, slug in cats:
        count = hubs.get(slug, (name, None, []))[1]
        size = f"{count // 100 * 100:,}+" if count and count >= 100 else str(count or "")
        top = f"[Top {len(hubs[slug][2])}](categories/{slug}.md)" if slug in hubs else ""
        cat_rows.append(f"| [{name}]({SITE}/categories/{slug}/{UTM}) | {size} | {top} |")

    readme = (root / "README.md").read_text(encoding="utf-8")
    readme = between(readme, "top", table(sorted(best.values(), key=lambda r: -r["stars"])[:TOP]))
    new = latest(llms)
    readme = between(readme, "latest", "\n".join(f"- [{n}]({u}{UTM}): {d}" for n, u, d in new) or "Nothing new today.")
    readme = between(readme, "categories", "\n".join(cat_rows))
    (root / "README.md").write_text(readme, encoding="utf-8")
    print(f"{len(hubs)} category lists, {len(best)} servers, {len(new)} latest")


if __name__ == "__main__":
    main()
