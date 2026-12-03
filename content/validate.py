"""Validate module JSON files produced for the course site.

Usage:  python validate.py path/to/module-5.json [more.json ...]
Exit code 1 on the first file with errors (all errors are printed).
"""
import json
import sys

BLOCKS = {
    "p": {"text"},
    "ul": {"items"},
    "cards": {"items"},
    "compare": {"left", "right"},
    "callout": {"tone", "title", "text"},
    "steps": {"items"},
    "table": {"head", "rows"},
    "code": {"lang", "caption", "text"},
    "checklist": {"items"},
    "flow": {"items"},
    "metrics": {"items"},
    "quote": {"text"},
}
TONES = {"key", "warn", "tip", "note"}


def err(errors, path, msg):
    errors.append(f"{path}: {msg}")


def check_str(errors, obj, key, path, minlen=1):
    v = obj.get(key)
    if not isinstance(v, str) or len(v.strip()) < minlen:
        err(errors, path, f"'{key}' must be a non-empty string")


def check_strlist(errors, obj, key, path, count=None):
    v = obj.get(key)
    if not isinstance(v, list) or not v:
        err(errors, path, f"'{key}' must be a non-empty list")
        return
    for i, item in enumerate(v):
        if not isinstance(item, str) or not item.strip():
            err(errors, path, f"'{key}[{i}]' must be a non-empty string")
    if count and len(v) < count:
        err(errors, path, f"'{key}' should have at least {count} items, got {len(v)}")


def check_blocks(errors, blocks, path):
    if not isinstance(blocks, list) or not blocks:
        err(errors, path, "'blocks' must be a non-empty list")
        return
    for i, b in enumerate(blocks):
        bp = f"{path}.blocks[{i}]"
        if not isinstance(b, dict):
            err(errors, bp, "block must be an object")
            continue
        kind = b.get("kind")
        if kind not in BLOCKS:
            err(errors, bp, f"unknown kind {kind!r}")
            continue
        missing = BLOCKS[kind] - set(b)
        if missing:
            err(errors, bp, f"missing fields {sorted(missing)}")
        if kind in ("ul", "checklist", "cards", "steps", "flow", "metrics"):
            items = b.get("items")
            if not isinstance(items, list) or not items:
                err(errors, bp, "'items' must be a non-empty list")
                continue
            for j, it in enumerate(items):
                if kind == "ul" or kind == "checklist":
                    if not isinstance(it, str) or not it.strip():
                        err(errors, bp, f"items[{j}] must be a non-empty string")
                else:
                    if not isinstance(it, dict):
                        err(errors, bp, f"items[{j}] must be an object")
                        continue
                    need = {"cards": ("num", "title", "text"), "steps": ("title", "text"),
                            "flow": ("title", "text"), "metrics": ("value", "label")}[kind]
                    for k in need:
                        if not isinstance(it.get(k), str) or not it[k].strip():
                            err(errors, bp, f"items[{j}].{k} must be a non-empty string")
        elif kind == "compare":
            for side in ("left", "right"):
                s = b.get(side)
                if not isinstance(s, dict):
                    err(errors, bp, f"'{side}' must be an object")
                    continue
                if not isinstance(s.get("title"), str) or not s["title"].strip():
                    err(errors, bp, f"'{side}.title' must be a non-empty string")
                if s.get("tone") not in ("bad", "good", "neutral"):
                    err(errors, bp, f"'{side}.tone' must be bad|good|neutral")
                items = s.get("items")
                if not isinstance(items, list) or not items:
                    err(errors, bp, f"'{side}.items' must be a non-empty list")
                elif any(not isinstance(x, str) or not x.strip() for x in items):
                    err(errors, bp, f"'{side}.items' entries must be non-empty strings")
        elif kind == "callout":
            if b.get("tone") not in TONES:
                err(errors, bp, "'tone' must be key|warn|tip|note")
            check_str(errors, b, "title", bp)
            check_str(errors, b, "text", bp)
        elif kind == "table":
            head = b.get("head")
            rows = b.get("rows")
            if not isinstance(head, list) or not head:
                err(errors, bp, "'head' must be a non-empty list")
            if not isinstance(rows, list) or not rows:
                err(errors, bp, "'rows' must be a non-empty list")
            elif isinstance(head, list):
                for j, row in enumerate(rows):
                    if not isinstance(row, list) or len(row) != len(head):
                        err(errors, bp, f"rows[{j}] must have {len(head)} cells")
        elif kind == "code":
            for k in ("text",):
                if not isinstance(b.get(k), str) or not b[k].strip():
                    err(errors, bp, f"'{k}' must be a non-empty string")
            for k in ("lang", "caption"):
                if not isinstance(b.get(k), str):
                    err(errors, bp, f"'{k}' must be a string")
        elif kind == "p":
            check_str(errors, b, "text", bp, 3)
        elif kind == "quote":
            check_str(errors, b, "text", bp, 3)


def validate(path):
    errors = []
    with open(path, encoding="utf-8") as fh:
        try:
            d = json.load(fh)
        except json.JSONDecodeError as exc:
            return [f"{path}: invalid JSON: {exc}"]
    if not isinstance(d, dict):
        return [f"{path}: root must be an object"]
    for k in ("id", "day"):
        if not isinstance(d.get(k), int):
            err(errors, "root", f"'{k}' must be an integer")
    for k in ("no", "title", "subtitle", "time", "duration", "goal"):
        check_str(errors, d, k, "root")
    check_strlist(errors, d, "outcomes", "root", 3)
    check_strlist(errors, d, "takeaways", "root", 4)

    mp = d.get("map")
    if not isinstance(mp, list) or not mp:
        err(errors, "root", "'map' must be a non-empty list")
    else:
        for i, m in enumerate(mp):
            for k in ("code", "title", "desc"):
                if not isinstance(m.get(k), str) or not m[k].strip():
                    err(errors, "root", f"map[{i}].{k} must be a non-empty string")

    secs = d.get("sections")
    if not isinstance(secs, list) or len(secs) < 6:
        err(errors, "root", "'sections' must be a list of at least 6 sections")
    else:
        for i, s in enumerate(secs):
            sp = f"sections[{i}]"
            for k in ("kicker", "title", "lead"):
                if not isinstance(s.get(k), str) or not s[k].strip():
                    err(errors, sp, f"'{k}' must be a non-empty string")
            check_blocks(errors, s.get("blocks"), sp)

    for key in ("case", "lab"):
        c = d.get(key)
        if not isinstance(c, dict):
            err(errors, "root", f"'{key}' must be an object")
            continue
        for k in ("kicker", "title"):
            check_str(errors, c, k, key)
        if key == "case":
            check_strlist(errors, c, "background", key)
            check_strlist(errors, c, "approach", key, 3)
            check_strlist(errors, c, "lessons", key, 2)
            res = c.get("results")
            if not isinstance(res, list) or not res:
                err(errors, key, "'results' must be a non-empty list")
            else:
                for i, r in enumerate(res):
                    for k in ("value", "label"):
                        if not isinstance(r.get(k), str) or not r[k].strip():
                            err(errors, key, f"results[{i}].{k} must be a string")
        else:
            check_str(errors, c, "duration", key)
            check_str(errors, c, "goal", key)
            steps = c.get("steps")
            if not isinstance(steps, list) or len(steps) < 3:
                err(errors, key, "'steps' needs at least 3 entries")
            else:
                for i, s in enumerate(steps):
                    for k in ("title", "text"):
                        if not isinstance(s.get(k), str) or not s[k].strip():
                            err(errors, key, f"steps[{i}].{k} must be a string")
            check_strlist(errors, c, "deliverables", key, 1)
            check_strlist(errors, c, "criteria", key, 1)

    cs = d.get("cheatsheet")
    if not isinstance(cs, list) or not cs:
        err(errors, "root", "'cheatsheet' must be a non-empty list")
    else:
        for i, c in enumerate(cs):
            check_str(errors, c, "title", f"cheatsheet[{i}]")
            check_strlist(errors, c, "items", f"cheatsheet[{i}]", 2)
    return errors


def main():
    failures = 0
    for path in sys.argv[1:]:
        errors = validate(path)
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        if errors:
            failures += 1
            print(f"[FAIL] {name}: {len(errors)} problem(s)")
            for e in errors[:40]:
                print("   -", e)
        else:
            print(f"[OK]   {name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
