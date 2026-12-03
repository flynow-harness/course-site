"""Editorial lint for module JSON files."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
issues = []

for path in sorted(glob.glob(os.path.join(ROOT, "content", "module-*.json"))):
    name = os.path.basename(path)
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)

    texts = []  # (where, text)

    def walk(obj, where):
        if isinstance(obj, str):
            texts.append((where, obj))
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, f"{where}[{i}]")
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k in ("kind", "tone", "lang", "code"):
                    continue
                walk(v, f"{where}.{k}")

    for i, s in enumerate(d["sections"], 1):
        walk(s, f"S{i}")
    walk(d["case"], "case")
    walk(d["lab"], "lab")
    walk(d["takeaways"], "takeaways")
    walk(d["cheatsheet"], "cheatsheet")

    seen = {}
    for where, t in texts:
        if not t.strip():
            issues.append(f"{name} {where}: empty string")
        if t.strip() == "…" or t.strip().endswith("：…"):
            issues.append(f"{name} {where}: placeholder ellipsis :: {t[:40]}")
        if len(t) > 220:
            issues.append(f"{name} {where}: long text ({len(t)} chars) :: {t[:40]}")
        if re.search(r"\bTODO\b|\bTBD\b|lorem", t, re.I):
            issues.append(f"{name} {where}: placeholder marker")
        if t.count("（") != t.count("）"):
            issues.append(f"{name} {where}: unbalanced full-width parens :: {t[:40]}")
        key = t.strip()
        if len(key) > 12 and key in seen:
            issues.append(f"{name} {where}: duplicate of {seen[key]} :: {key[:36]}")
        else:
            seen.setdefault(key, where)

    # section rhythm: no two consecutive sections start with the same block kind
    kinds = [s["blocks"][0]["kind"] for s in d["sections"]]
    for i in range(1, len(kinds)):
        if kinds[i] == kinds[i - 1]:
            issues.append(f"{name}: sections {i} and {i+1} both start with '{kinds[i]}'")

    callouts = sum(1 for s in d["sections"] for b in s["blocks"] if b["kind"] == "callout")
    print(f"{name}: {len(d['sections'])} sections, {callouts} callouts, "
          f"kinds={len(set(b['kind'] for s in d['sections'] for b in s['blocks']))}")

print()
if issues:
    print(f"{len(issues)} issue(s):")
    for i in issues[:40]:
        print("  -", i)
else:
    print("no editorial issues found")
