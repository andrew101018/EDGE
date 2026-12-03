#!/usr/bin/env python3
"""Generate one product page per design in store/p/ from store/_designs.html.

Each page is the store shell (styles, scripts, size chart, shipping, payment,
returns, FAQ) with a single design section, its own title, meta description,
canonical URL and og tags. Deterministic: running it twice changes nothing.
Run from the repo root: python3 scripts/build_product_pages.py
"""
import json
import os
import re

SITE = "https://andrew101018.github.io/EDGE"
SRC = "store/_designs.html"
OUT = "store/p"

SLUG_FIX = {"d23": "edge-minimal", "d24": "edge-logo-tee"}


def slugify(name, sid, used):
    if sid in SLUG_FIX:
        base = SLUG_FIX[sid]
    else:
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if len(base) < 3:
            base = sid
    sl, n = base, 2
    while sl in used:
        sl = f"{base}-{n}"
        n += 1
    used.add(sl)
    return sl


def main():
    with open(SRC, encoding="utf-8") as fh:
        src = fh.read()

    part_a = src[: src.index('<section class="hero"')]
    tail = src[src.index('<section class="how"'):]

    starts = [(m.start(), m.group(1), m.group(2)) for m in
              re.finditer(r'<section class="ds" id="(d\d+)" data-design="([^"]*)"', src)]
    last = starts[-1][0]
    close = src.index("</section>", last) + len("</section>")
    bounds = [s[0] for s in starts] + [close]

    os.makedirs(OUT, exist_ok=True)
    used = set()
    made = 0
    for i, (pos, sid, name) in enumerate(starts):
        block = src[pos:bounds[i + 1]]
        sl = slugify(name, sid, used)
        url = f"{SITE}/store/p/{sl}.html"
        caps = block.count('data-k="cap"')
        tees = block.count('data-k="tee"') + block.count('data-k="hoodie"')
        kind = "كاب" if caps and not tees else "تيشيرت وهودي"
        title = f"{name} — {kind} | Edge Store"
        desc = (f"{name} من EDGE: {kind} بتصميم أصلي. "
                "شوف الألوان والمقاسات والأسعار واطلب على تليجرام.")
        page = part_a
        # روابط القالب من store/all.html تصبح نسبية من store/p/
        page = page.replace('all.html', '../all.html')
        page = page.replace('href="p/', 'href="')
        page = page.replace("<title>Edge Store — تيشيرتات وهوديز</title>",
                            f"<title>{title}</title>", 1)
        page = re.sub(r'<meta name="description" content="[^"]*">',
                      f'<meta name="description" content="{desc}">', page, count=1)
        page = page.replace('<meta property="og:title" content="Edge Store">',
                            f'<meta property="og:title" content="{name} | Edge Store">', 1)
        page = re.sub(r'<meta property="og:description" content="[^"]*">',
                      f'<meta property="og:description" content="{desc}">', page, count=1)
        prices = sorted({int(x) for x in re.findall(r'data-p="(\d+)"', block)})
        ld = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": name,
            "image": [f"{SITE}/store/og/{sl}.jpg"],
            "description": desc,
            "brand": {"@type": "Brand", "name": "EDGE"},
            "url": url,
        }
        if prices:
            ld["offers"] = {
                "@type": "AggregateOffer",
                "priceCurrency": "EGP",
                "lowPrice": prices[0],
                "highPrice": prices[-1],
                "offerCount": max(1, len(re.findall(r'class="card', block))),
                "availability": "https://schema.org/InStock",
                "url": url,
            }
        bc = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Edge Store", "item": f"{SITE}/store/"},
                {"@type": "ListItem", "position": 2, "name": "كل التصميمات", "item": f"{SITE}/store/all.html"},
                {"@type": "ListItem", "position": 3, "name": name, "item": url},
            ],
        }
        ld_tag = ('<script type="application/ld+json">'
                  + json.dumps(ld, ensure_ascii=False, separators=(",", ":"))
                  + "</script>\n"
                  + '<script type="application/ld+json">'
                  + json.dumps(bc, ensure_ascii=False, separators=(",", ":"))
                  + "</script>\n")
        og_img = f"{SITE}/store/og/{sl}.jpg"
        page = page.replace(
            f'<meta property="og:image" content="{SITE}/store/og.jpg">',
            f'<meta property="og:image" content="{og_img}">\n'
            '<meta property="og:image:width" content="1200">\n'
            '<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="{name}">', 1)
        page = page.replace('<meta name="twitter:card" content="summary_large_image">',
                            '<meta name="twitter:card" content="summary_large_image">', 1)
        page = page.replace("</head>", '<style>.ds-head h1{font-size:1.15em;font-weight:900;margin:0;color:inherit}</style>\n</head>', 1)
        page = page.replace("</head>", ld_tag + "</head>", 1)
        page = page.replace("</head>",
                            f'<link rel="canonical" href="{url}">\n'
                            f'<meta property="og:url" content="{url}">\n</head>', 1)
        page = page.replace('href="./"', 'href="../"')
        crumb = ('<div style="padding:16px 18px 0"><a href="../all.html" '
                 'style="color:#FF8A1F;font-weight:700;text-decoration:none">← كل التصميمات</a></div>\n')
        block_p = block.replace('href="p/', 'href="')
        block_p = re.sub(r'(<div class="ds-head">)<h2>(.*?)</h2>', r'\1<h1>\2</h1>', block_p, count=1, flags=re.S)
        page = page + crumb + '<div id="all">' + block_p + "</div>" + tail
        page = page.replace('fetch("c/"', 'fetch("../c/"')
        page = page.replace("viewer/index.html", "../viewer/index.html")
        path = os.path.join(OUT, sl + ".html")
        old = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                old = fh.read()
        if old != page:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(page)
            made += 1
    print(f"{len(starts)} designs, {made} pages written")


if __name__ == "__main__":
    main()
