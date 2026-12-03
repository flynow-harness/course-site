"""Check internal links and anchors across the generated site."""
import glob
import os
import re
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = [p for p in glob.glob(os.path.join(ROOT, "*.html")) if not os.path.basename(p).startswith("_")]


class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.scripts = []
        self.css = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.add(d["id"])
        if tag == "a" and "href" in d:
            self.links.append(d["href"])
        if tag == "script" and d.get("src"):
            self.scripts.append(d["src"])
        if tag == "link" and d.get("href"):
            self.css.append(d["href"])


parsed = {}
for page in PAGES:
    c = Collector()
    with open(page, encoding="utf-8") as fh:
        c.feed(fh.read())
    parsed[os.path.basename(page)] = c

errors = []
for name, c in parsed.items():
    for href in c.links:
        if href.startswith(("http://", "https://", "mailto:", "data:")):
            continue
        path, _, anchor = href.partition("#")
        path = path.split("?")[0]
        target = name if not path else path
        if target not in parsed:
            errors.append(f"{name}: missing page -> {href}")
            continue
        if anchor and anchor not in parsed[target].ids:
            errors.append(f"{name}: missing anchor -> {href}")
    for asset in c.scripts + c.css:
        if asset.startswith("data:"):
            continue
        if not os.path.exists(os.path.join(ROOT, asset)):
            errors.append(f"{name}: missing asset -> {asset}")

print(f"checked {len(PAGES)} pages, {sum(len(c.links) for c in parsed.values())} links")
if errors:
    for e in errors[:40]:
        print("  !!", e)
    print(f"{len(errors)} problem(s)")
else:
    print("all internal links and anchors resolve")

# anchor coverage: every side-toc target exists
for name in ("module-1.html", "module-5.html", "module-8.html"):
    c = parsed[name]
    missing = [l for l in c.links if l.startswith("#") and l[1:] not in c.ids]
    print(f"{name}: {len(c.links)} links, {len(c.ids)} ids, missing anchors: {len(missing)}")
