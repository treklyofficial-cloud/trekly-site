#!/usr/bin/env python3
"""Share pictures for the mountain pages: cards/m/<slug>.png (1200 x 630), and the og:image and twitter:image of each
mountain page pointed at its card.

The card is drawn from what the page itself shows (name, place, elevation, difficulty), in the same design as the
trip cards in build_trip_pages.py: no photo, so no photo rights. A card is redrawn only when its text or the design
changes (cards/m/manifest.json keeps a fingerprint of each).

Run:  python3 scripts/build_cards.py --fonts DIR    draws missing or changed cards (needs Pillow), then patches pages
      python3 scripts/build_cards.py                without Pillow it only patches pages whose card already exists

The hourly "Trip pages" workflow runs it with Pillow and the Satoshi font. After copying new search pages into this
repo (scripts/seo/copy_to_site.sh in the app repo), run it once so the pages point at the cards again.
"""
import argparse
import hashlib
import html
import io
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trip_pages as tp  # noqa: E402

HERE = tp.HERE
SITE = 'https://treklytrail.com'
DESIGN = 'm1'   # bump to redraw every card
CARDS = os.path.join(HERE, 'cards', 'm')
MANIFEST = os.path.join(CARDS, 'manifest.json')


def facts(page_html):
    """Name, place line and the elevation and difficulty facts, as the page shows them."""
    h1 = re.search(r'<h1>(.*?)</h1>', page_html)
    where = re.search(r'<p class="local">(.*?)</p>', page_html)
    dl = dict(re.findall(r'<div><dt>(.*?)</dt><dd>(.*?)</dd></div>', page_html.split('<dl class="facts">', 1)[-1].split('</dl>', 1)[0]))
    clean = lambda x: html.unescape(re.sub(r'<[^>]+>', '', x or '')).strip()
    place = clean(where.group(1)) if where else ''
    place = re.sub(r'^In ', '', place).split(', also called')[0]
    return {'name': clean(h1.group(1)) if h1 else '', 'place': place,
            'elevation': clean(dl.get('Elevation')), 'difficulty': clean(dl.get('Difficulty')).split(',')[0].replace(' / ', '/')}


def card_png(f, slug, fonts):
    from PIL import Image, ImageDraw
    W, H, PAD = 1200, 630, 72
    im = Image.new('RGB', (W, H), tp.GROUND)
    d = ImageDraw.Draw(im)
    logo_path = os.path.join(HERE, 'logo-white.png')
    if os.path.isfile(logo_path):
        logo = Image.open(logo_path).convert('RGBA')
        h = 40
        logo = logo.resize((round(logo.width * h / logo.height), h), Image.LANCZOS)
        im.paste(logo, (PAD, 60), logo)
    f_name, lines = tp._fit(d, f['name'], fonts, 'black', 112, 64, W - 2 * PAD, lines=2)
    y = 150
    for line in lines:
        d.text((PAD, y), line, font=f_name, fill=(255, 255, 255))
        y += round(f_name.size * 1.04)
    y += 16
    meta = ' · '.join(x for x in [f['elevation'], 'difficulty ' + f['difficulty'] if f['difficulty'] else ''] if x)
    d.text((PAD, y), meta, font=tp._font(fonts, 'bold', 40), fill=(255, 255, 255))
    y += 56
    if f['place']:
        f_sub, sl = tp._fit(d, f['place'], fonts, 'medium', 34, 26, W - 2 * PAD, lines=1)
        d.text((PAD, y), sl[0], font=f_sub, fill=(200, 208, 202))
        y += 44
    # The same ridge line as the trip cards, its shape fixed by the mountain's slug.
    top, base = max(y + 30, 410), H - 104
    if base - top < 24:
        top = base - 24
    rnd = random.Random(int(hashlib.sha256(slug.encode()).hexdigest()[:12], 16))
    rough = (base - top) * 0.12
    pts, x, ly = [], -20, base - (base - top) * 0.25
    peak_at = rnd.uniform(0.52, 0.8) * W
    while x < W + 40:
        pull = 1 - min(1.0, abs(x - peak_at) / (W * 0.42))
        target = base - (base - top) * pull
        ly += (target - ly) * 0.35 + rnd.uniform(-rough, rough)
        pts.append((x, min(base + 6, max(top, ly))))
        x += rnd.uniform(34, 62)
    d.line(pts, fill=tp.GREEN, width=7, joint='curve')
    d.text((PAD, H - 62), tp.NAME_LINE, font=tp._font(fonts, 'medium', 26), fill=(200, 208, 202))
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fonts', default=os.environ.get('TREKLY_FONTS', ''))
    args = ap.parse_args()
    try:
        import PIL  # noqa: F401
        can_draw = True
    except ImportError:
        can_draw = False
    try:
        with open(MANIFEST) as fh:
            manifest = json.load(fh)
    except (FileNotFoundError, ValueError):
        manifest = {}
    os.makedirs(CARDS, exist_ok=True)
    drawn = patched = 0
    keep = {}
    mdir = os.path.join(HERE, 'mountains')
    for slug in sorted(os.listdir(mdir)):
        path = os.path.join(mdir, slug, 'index.html')
        if not os.path.isfile(path):
            continue
        with open(path) as fh:
            page = fh.read()
        f = facts(page)
        if not f['name']:
            continue
        key = hashlib.sha256(json.dumps([DESIGN, f, bool(args.fonts)], sort_keys=True).encode()).hexdigest()[:16]
        png = os.path.join(CARDS, slug + '.png')
        if can_draw and (manifest.get(slug) != key or not os.path.isfile(png)):
            with open(png, 'wb') as fh:
                fh.write(card_png(f, slug, args.fonts))
            manifest[slug] = key
            drawn += 1
        if os.path.isfile(png):
            keep[slug] = manifest.get(slug, key)
            url = '%s/cards/m/%s.png' % (SITE, slug)
            new = re.sub(r'(<meta (?:property="og:image"|name="twitter:image") content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), page)
            if new != page:
                with open(path, 'w') as fh:
                    fh.write(new)
                patched += 1
    # Cards of mountains that no longer have a page are removed.
    for name in os.listdir(CARDS):
        if name.endswith('.png') and name[:-4] not in keep:
            os.remove(os.path.join(CARDS, name))
    with open(MANIFEST, 'w') as fh:
        json.dump(keep, fh, indent=1, sort_keys=True)
        fh.write('\n')
    print('Mountain cards: %d drawn, %d pages pointed at their card%s.' % (drawn, patched, '' if can_draw else ' (Pillow not installed: nothing drawn)'))


if __name__ == '__main__':
    sys.exit(main())
