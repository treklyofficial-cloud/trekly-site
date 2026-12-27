#!/usr/bin/env python3
"""Puts Trekly's social profiles on the site from ONE place: profiles.json in the site folder.

  - the footer links between <!-- social:start --> and <!-- social:end --> on every page that has the markers
  - "sameAs" in the Organization markup on the home page (the App Store listing plus the profiles)

A profile with an empty url is left out, so nothing appears until the owner fills in a real address. An address is
refused (and nothing is written) unless it is https and on that network's own domain.

Run from anywhere:  python3 scripts/apply_profiles.py
scripts/build_trip_pages.py uses social_block() for the trip pages it writes.
"""
import glob
import json
import os
import re
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAINS = {'Facebook': ('facebook.com',), 'Instagram': ('instagram.com',), 'TikTok': ('tiktok.com',),
           'YouTube': ('youtube.com',), 'Threads': ('threads.net', 'threads.com'), 'X': ('x.com', 'twitter.com')}
SLOT = re.compile(r'(<!-- social:start -->).*?(<!-- social:end -->)', re.S)


def profiles():
    """(app store url, [(name, url)]) for the profiles that are filled in. Exits on an address that looks wrong."""
    with open(os.path.join(HERE, 'profiles.json'), encoding='utf-8') as f:
        data = json.load(f)
    out = []
    for p in data.get('profiles', []):
        url = (p.get('url') or '').strip()
        if not url:
            continue
        u = urlparse(url)
        host = (u.hostname or '').lower()
        ok = DOMAINS.get(p.get('name'))
        if u.scheme != 'https' or not ok or not any(host == d or host.endswith('.' + d) for d in ok) or re.search(r'[<>"\s]', url):
            sys.exit('profiles.json: %s address does not look right: %s' % (p.get('name'), url))
        out.append((p['name'], url))
    return data.get('app_store', ''), out


def social_block():
    """The footer links, or an empty string while no profile is filled in."""
    _, ps = profiles()
    if not ps:
        return ''
    return '<nav class="social" aria-label="Trekly on social media">%s</nav>' % ''.join(
        '<a href="%s" rel="me noopener">%s</a>' % (url, name) for name, url in ps)


def set_same_as(home, app_store, ps):
    """Rewrites the sameAs list of the Organization node in the home page's JSON-LD."""
    m = re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', home, re.S)
    if not m:
        return home
    data = json.loads(m.group(2))
    for node in data.get('@graph', []):
        if node.get('@type') == 'Organization':
            node['sameAs'] = [u for u in [app_store] + [url for _, url in ps] if u]
    # One node per line, as the hand-made page has it.
    body = '\n{"@context":"https://schema.org","@graph":[\n%s\n]}\n' % ',\n'.join(
        ' ' + json.dumps(n, ensure_ascii=False, separators=(',', ':')) for n in data['@graph'])
    return home[:m.start(2)] + body.replace('</', '<\\/') + home[m.end(2):]


def main():
    app_store, ps = profiles()
    block = social_block()
    changed = []
    pages = [os.path.join(HERE, 'index.html')] + sorted(glob.glob(os.path.join(HERE, '*', '**', 'index.html'), recursive=True))
    for path in pages:
        if os.sep + 'organizer' + os.sep in path:
            continue
        with open(path, encoding='utf-8') as f:
            s = f.read()
        new = SLOT.sub(lambda mm: mm.group(1) + block + mm.group(2), s)
        if path == os.path.join(HERE, 'index.html'):
            new = set_same_as(new, app_store, ps)
        if new != s:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
            changed.append(os.path.relpath(path, HERE))
    print('Social profiles filled in: %s. Pages changed: %d.' % (', '.join(n for n, _ in ps) or 'none yet', len(changed)))


if __name__ == '__main__':
    main()
