#!/usr/bin/env python3
"""Check that every relative link and #anchor fragment in the Markdown files points to an existing target."""
import os, re, sys
SKIP_DIRS = ("results/10-agents/prompts",)  # raw prompts of third-party tools contain their own doc links
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
headings_cache = {}


def slugify(h):
    h = re.sub(r"[`*_~]", "", h.strip().lower())
    h = re.sub(r"[^\w\s-]", "", h)
    return re.sub(r"\s+", "-", h)


def get_headings(path):
    if path not in headings_cache:
        hs, counts = set(), {}
        for line in open(path, encoding="utf-8"):
            m = re.match(r"^#{1,6}\s+(.*)$", line)
            if not m:
                continue
            s = slugify(m.group(1))
            if s in counts:
                counts[s] += 1
                hs.add(f"{s}-{counts[s]}")
            else:
                counts[s] = 0
                hs.add(s)
        headings_cache[path] = hs
    return headings_cache[path]


bad = []
for r, ds, fs in os.walk(ROOT):
    ds[:] = [d for d in ds if d not in (".git", "_workdir", "__pycache__") and os.path.relpath(os.path.join(r, d), ROOT) not in SKIP_DIRS]
    for f in fs:
        if not f.endswith(".md"):
            continue
        p = os.path.join(r, f)
        for m in re.finditer(r"\]\(([^)#\s]*)(#[^)\s]+)?\)", open(p, encoding="utf-8").read()):
            t, frag = m.group(1), m.group(2)
            if not t and not frag:
                continue
            if t.startswith(("http://", "https://", "mailto:")):
                continue
            tp = p if not t else os.path.normpath(os.path.join(r, t))
            if not os.path.exists(tp):
                bad.append(("BROKEN LINK:", os.path.relpath(p, ROOT), t + (frag or "")))
            elif frag and os.path.isfile(tp) and tp.endswith(".md"):
                anchor = frag[1:]
                if anchor not in get_headings(tp):
                    bad.append(("BROKEN ANCHOR:", os.path.relpath(p, ROOT), t + frag))
for kind, src, target in bad:
    print(kind, src, target)
print("links ok" if not bad else f"{len(bad)} broken links")
sys.exit(1 if bad else 0)
