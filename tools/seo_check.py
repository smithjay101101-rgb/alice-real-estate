"""python3 tools/seo_check.py
Release check for every HTML page in the site. Exits 1 on any failure.
Checks: title present, unique and at most 60 characters; meta description present, unique and
at most 155 characters; every JSON-LD block parses; every local image file exists; the business
and Alice nodes, where present, carry the same name, telephone and url on every page."""
import glob, html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ("blog/blog images./", "node_modules/", "reports/", "research_notes/")
TITLE_MAX, DESC_MAX = 60, 155
ORG, PERSON = "https://alice-rentals.com/#organization", "https://alice-rentals.com/about/#alice"
FACT_KEYS = ("name", "telephone", "url")

pages = sorted(p for p in glob.glob(ROOT + "/**/*.html", recursive=True)
               if not any(s in p.replace(ROOT + "/", "") for s in SKIP)
               and not re.search(r"/google[0-9a-f]+\.html$", p))
fails, titles, descs, facts = [], {}, {}, {}

for p in pages:
    rel = p.replace(ROOT + "/", "")
    s = open(p, encoding="utf-8").read()
    noindex = re.search(r'<meta name="robots" content="[^"]*noindex', s)
    t = re.search(r"<title>(.*?)</title>", s, re.S)
    d = re.search(r'<meta name="description" content="([^"]*)"', s)
    if not t:
        fails.append(f"{rel}: no <title>")
    else:
        tt = html.unescape(t.group(1).strip())
        if len(tt) > TITLE_MAX and not noindex:
            fails.append(f"{rel}: title {len(tt)} chars > {TITLE_MAX}: {tt}")
        titles.setdefault(tt, []).append(rel)
    if not d:
        if not noindex:
            fails.append(f"{rel}: no meta description")
    else:
        dd = html.unescape(d.group(1))
        if len(dd) > DESC_MAX and not noindex:
            fails.append(f"{rel}: description {len(dd)} chars > {DESC_MAX}")
        descs.setdefault(dd, []).append(rel)
    for i, block in enumerate(re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)):
        try:
            data = json.loads(block)
        except ValueError as e:
            fails.append(f"{rel}: JSON-LD block {i + 1} does not parse: {e}")
            continue
        for node in data.get("@graph", [data]) if isinstance(data, dict) else data:
            nid = node.get("@id") if isinstance(node, dict) else None
            if nid in (ORG, PERSON) and len(node) > 2:
                facts.setdefault(nid, {}).setdefault(
                    json.dumps({k: node.get(k) for k in FACT_KEYS}, ensure_ascii=False), []).append(rel)
    for src in re.findall(r'<img[^>]+src="([^"]+)"', s):
        if src.startswith(("http", "data:", "//")) or "{" in src:
            continue
        path = os.path.normpath(os.path.join(ROOT if src.startswith("/") else os.path.dirname(p),
                                             src.lstrip("/").split("?")[0]))
        if not os.path.exists(path):
            fails.append(f"{rel}: missing image {src}")

for label, seen in (("title", titles), ("description", descs)):
    for text, where in seen.items():
        if len(where) > 1:
            fails.append(f"duplicate {label} on {len(where)} pages ({', '.join(where[:3])}): {text[:70]}")
for nid, variants in facts.items():
    if len(variants) > 1:
        fails.append(f"{nid} differs between pages: " + " | ".join(
            f"{v} on {len(w)} pages e.g. {w[0]}" for v, w in variants.items()))

print(f"{len(pages)} pages checked, {len(fails)} problems")
for f in fails:
    print(" -", f)
sys.exit(1 if fails else 0)
