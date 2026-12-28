#!/usr/bin/env python3
"""One web page and one link-preview card per published trip.

Writes, inside this site folder:
  t/<first 8 characters of the trip id>/index.html   the trip page
  t/<same>/card.png                                   the picture chat apps show for the link (1200 x 630)
  t/trips.json                                        what was written last time, so a trip that ends or is
                                                      withdrawn keeps a page that says so
  t/sitemap.xml                                       open trips only
And refreshes the trip lists already in the site's pages, so the raw HTML that search engines and AI crawlers read
never shows ended trips and always has the newest ones, with direct links to /t/<id>/:
  trips/index.html, hiking/*/, mountains/*/, organizers/**   every <div data-trips> list (same rows as trips.js)
  index.html                                               the home page's "Upcoming hikes" (#hike-box)

Only public data is read, with the same public key the website already uses (config.js). Nothing is invented:
every fact on a page comes from a field the organizer filled in. A file is rewritten only when its content
changed, so a run with no trip changes leaves the folder untouched.

Run from the site folder:
  python3 scripts/build_trip_pages.py                 build into this folder
  python3 scripts/build_trip_pages.py --out /tmp/x    build somewhere else (to look before copying)
  python3 scripts/build_trip_pages.py --fonts DIR     folder with Satoshi-Black.ttf, -Bold.ttf, -Medium.ttf

The card needs Pillow (pip install pillow); the QR code for computers needs segno (pip install segno). Without
Pillow the page uses the site's general share picture; without segno it leaves the QR code out.
"""
import argparse
import datetime
import glob
import hashlib
import html
import io
import json
import os
import random
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_profiles import social_block  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://treklytrail.com'
APP_ID = '6841294982'
NAME_LINE = 'Trekly, the hiking app for the Philippines'

# Owner decision, 2026-12-23: trip lists on the website show slots, not prices ("the price is on the trip page in
# the app, next to what it covers"). The trip page follows that until the owner decides otherwise. The Event markup
# gets "offers" only when the page shows a price. If this is turned on, add price_on_request to TRIP_COLUMNS: a trip
# with Price on request shows no price and gets no offers.
SHOW_PRICE = False

# Bump when the page or card design changes, so every page is rewritten on the next run.
DESIGN = 4

PH_NOW = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)
TODAY = PH_NOW.date().isoformat()   # today in the Philippines
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

TRIP_COLUMNS = ('id,guide_id,mountain_id,extra_mountain_ids,mountain_name,destination_name,province,municipality,title,'
                'description,photos,difficulty,hike_date,return_date,start_time,assembly_time,is_overnight,'
                'meeting_location,jumpoff_point,trail_name,distance_km,duration_hours,permit_required,guide_required,'
                'min_age,max_group_size,booked_count,fitness_requirement,equipment_required,special_notes,expenses,'
                'perks,itinerary,price_per_person,cancellation_policy,status,updated_at')


# --------------------------------------------------------------------------------------------------- data

def config():
    """The public project address and key, from the site's own config.js."""
    with open(os.path.join(HERE, 'config.js'), encoding='utf-8') as f:
        text = f.read()
    url = re.search(r'url:\s*"([^"]+)"', text)
    key = re.search(r'anonKey:\s*"([^"]+)"', text)
    if not url or not key:
        sys.exit('config.js has no url or anonKey')
    return url.group(1), key.group(1)


def api(path, body=None):
    url, key = config()
    req = urllib.request.Request(url + '/rest/v1/' + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={'apikey': key, 'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


PROFILES, TRUST = {}, {}   # public organizer profile fields and organizer_trust() answers, filled by load()


def load():
    """Published and finished trips, their organizers' public names and ID checks, and closed mountains."""
    trips = api('hike_listings?select=%s&status=in.(published,full,completed)&order=hike_date.asc' % TRIP_COLUMNS)
    gids = sorted({t['guide_id'] for t in trips if t.get('guide_id')})
    names, checked, kinds = {}, {}, {}
    if gids:
        for g in api('guide_profiles?select=id,display_name,organization_name,bio,trip_types,hiking_since,facebook_url&id=in.(%s)' % ','.join(gids)):
            PROFILES[g['id']] = g
            names[g['id']] = (g.get('organization_name') or g.get('display_name') or '').strip()
            # An organizer with a business or club name is an Organization; one who posts under their own name is a Person.
            kinds[g['id']] = 'Organization' if (g.get('organization_name') or '').strip() else 'Person'
        for gid in gids:
            try:
                trust = api('rpc/organizer_trust', {'p_guide': gid}) or {}
                checked[gid] = trust.get('verified') is True
                TRUST[gid] = trust
            except (urllib.error.URLError, ValueError):
                checked[gid] = False     # unknown is shown as not checked
    mids = sorted({m for t in trips for m in [t.get('mountain_id')] + list(t.get('extra_mountain_ids') or []) if m})
    closed, places = {}, {}
    if mids:
        for m in api('mountains?select=id,name,is_restricted,restriction_reason,latitude,longitude&id=in.(%s)' % ','.join(mids)):
            if m.get('is_restricted'):
                closed[m['id']] = (m.get('restriction_reason') or '').strip()
            places[m['id']] = m
    # Test accounts never get a page (same rule as the mountain pages).
    trips = [t for t in trips if not re.search(r'\btest\b', names.get(t.get('guide_id'), ''), re.I)]
    return trips, names, checked, closed, kinds, places


# ------------------------------------------------------------------------------------------------- wording

def e(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def clean(s):
    return re.sub(r'\s+', ' ', str(s or '')).strip()


def slugify(name):
    s = name.lower().replace('ñ', 'n').replace('’', '').replace("'", '')
    s = re.sub(r'^mount\s+', 'mt-', s)
    s = re.sub(r'^mt\.?\s+', 'mt-', s)
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def place_name(t):
    return clean(t.get('mountain_name') or t.get('destination_name') or t.get('title')) or 'Hiking trip'


def date_of(iso):
    return datetime.date.fromisoformat(iso[:10])


def nice_date(iso, year=True, weekday=True):
    d = date_of(iso)
    s = '%d %s' % (d.day, MONTHS[d.month - 1])
    if year:
        s += ' %d' % d.year
    return ('%s %s' % (DAYS[d.weekday()], s)) if weekday else s


def trip_length(t):
    if t.get('return_date') and t['return_date'] > t['hike_date']:
        days = (date_of(t['return_date']) - date_of(t['hike_date'])).days + 1
        return '%d days, %d %s' % (days, days - 1, 'night' if days == 2 else 'nights')
    return 'Overnight' if t.get('is_overnight') else 'Day hike'


def clock(hhmm):
    m = re.match(r'^(\d{1,2}):(\d{2})', str(hhmm or ''))
    if not m:
        return ''
    h, mi = int(m.group(1)), m.group(2)
    return '%d:%s %s' % (h % 12 or 12, mi, 'AM' if h < 12 else 'PM')


def slots_left(t):
    if not t.get('max_group_size'):
        return None
    return max(0, int(t['max_group_size']) - int(t.get('booked_count') or 0))


def slots_text(t):
    left = slots_left(t)
    if t.get('status') == 'full' or left == 0:
        return 'Full'
    if left is None:
        return 'Open'
    return '%d %s left' % (left, 'slot' if left == 1 else 'slots')


def state_of(t):
    """open, full, started (day 1 has passed on a trip that is not over: joining is closed) or ended."""
    last = t.get('return_date') or t['hike_date']
    if t.get('status') == 'completed' or last < TODAY:
        return 'ended'
    if t['hike_date'] < TODAY:
        return 'started'
    return 'full' if (t.get('status') == 'full' or slots_left(t) == 0) else 'open'


def id8(t):
    return t['id'][:8].lower()


def peso(n):
    return '₱{:,.0f}'.format(float(n))


# --------------------------------------------------------------------------------------------------- pages

NAV = """<a class="skip" href="#main">Skip to content</a>
<header class="nav">
  <div class="wrap">
    <a href="/" aria-label="Trekly home"><img src="/logo-white.png" alt="Trekly" width="82" height="28"></a>
    <nav aria-label="Main"><ul>
      <li><a href="/mountains/">Mountains</a></li>
      <li><a href="/hiking/beginner-friendly/">Beginner hikes</a></li>
      <li><a href="/trips/">Trips</a></li>
      <li><a href="/guides/">Guides</a></li>
      <li><a href="/organizers/">For organizers</a></li>
    </ul></nav>
    <a class="btn btn-light" href="/app/?src=trip_nav">Download</a>
  </div>
</header>"""

# Same links as the footer in scripts/seo/generate_pages.py. The social links come from profiles.json.
FOOTER = """<footer><div class="wrap">
  <span>© %d Trekly, made in the Philippines</span>
  <nav aria-label="Footer"><a href="/mountains/">Mountains</a><a href="/trips/">Trips</a><a href="/guides/">Guides</a><a href="/hiking/beginner-friendly/">Beginner hikes</a><a href="/organizers/">For organizers</a><a href="/about/">About</a><a href="/support">Support</a><a href="/privacy">Privacy</a><a href="/privacy#terms">Terms</a></nav>
  <!-- social:start -->%s<!-- social:end -->
</div></footer>""" % (PH_NOW.year, social_block())

TRIP_CSS = """
.sub{font-size:20px;color:rgba(255,255,255,.86);margin:16px 0 0;max-width:62ch}
.by{font-size:17px;color:rgba(255,255,255,.72);margin:8px 0 0}.by b{color:#fff}
.ok{display:inline-block;font-size:13px;font-weight:700;border:1px solid rgba(255,255,255,.34);border-radius:999px;padding:2px 10px;margin-left:8px;white-space:nowrap}
.act{display:flex;flex-wrap:wrap;gap:12px;margin:30px 0 0}.act .btn{justify-content:center}
.btn-go{background:#1E6B3A;color:#fff}.btn-go:hover{background:#19592F}
.btn-ghost{border:1.5px solid rgba(255,255,255,.5);color:#fff}
.fine{font-size:15px;color:rgba(255,255,255,.66);margin:14px 0 0;max-width:62ch}
.photo{display:block;width:100%;max-width:760px;height:auto;aspect-ratio:16/10;object-fit:cover;border-radius:10px;margin:0 0 22px;background:var(--paper-2)}
.plan{list-style:none;margin:0;padding:0;border-top:1px solid var(--line);max-width:760px}
.plan li{display:grid;grid-template-columns:96px 1fr;gap:14px;border-bottom:1px solid var(--line);padding:12px 0}
.plan time{font-weight:700;color:var(--ink-2);font-size:16px}.plan .day{grid-template-columns:1fr;font-weight:900;padding-top:20px}
.ticks{margin:0;padding:0 0 0 20px;max-width:70ch}.ticks li{margin:0 0 6px}
.qr{display:none;align-items:center;gap:18px;margin:26px 0 0}.qr svg{width:132px;height:132px;background:#fff;border-radius:8px;padding:8px}
.qr p{margin:0;color:rgba(255,255,255,.8);font-size:16px;max-width:30ch}
.gone{display:none}
[data-os=ios] [data-for]:not([data-for~=ios]),[data-os=android] [data-for]:not([data-for~=android]),[data-os=desktop] [data-for]:not([data-for~=desktop]){display:none}
[data-os=desktop] .qr{display:flex}
@media (max-width:640px){.act .btn{flex:1 1 100%}.plan li{grid-template-columns:78px 1fr}}
"""

_BASE_CSS = None


# The same policy as the generated pages (Trekly-seo-gen generate_pages.py): GitHub Pages cannot send headers.
CSP_META = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\' \'unsafe-inline\' https://www.googletagmanager.com; style-src \'self\' \'unsafe-inline\' https://api.fontshare.com; font-src \'self\' data: https://api.fontshare.com https://cdn.fontshare.com; img-src \'self\' data: https://*.supabase.co https://www.googletagmanager.com https://*.google-analytics.com; connect-src \'self\' https://*.supabase.co https://www.googletagmanager.com https://*.google-analytics.com https://*.analytics.google.com; object-src \'none\'; base-uri \'self\'; form-action \'self\'; upgrade-insecure-requests">'


def base_css():
    """The site's shared styles, taken from the trips page so trip pages always match the rest of the site."""
    global _BASE_CSS
    if _BASE_CSS is None:
        with open(os.path.join(HERE, 'trips', 'index.html'), encoding='utf-8') as f:
            m = re.search(r'<style>(.*?)</style>', f.read(), re.S)
        if not m:
            sys.exit('trips/index.html has no <style> block to copy the site styles from')
        _BASE_CSS = m.group(1).strip()
    return _BASE_CSS


def shell(path, title, desc, image, body, schema, index, app_argument=None):
    url = SITE + path
    head = [
        '<!doctype html>', '<html lang="en-PH">', '<head>', '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        CSP_META,
        '<title>%s</title>' % e(title),
        '<meta name="description" content="%s">' % e(desc),
        '<link rel="canonical" href="%s">' % e(url),
        '' if index else '<meta name="robots" content="noindex">',
        '<meta property="og:type" content="website">', '<meta property="og:site_name" content="Trekly">',
        '<meta property="og:locale" content="en_PH">',
        '<meta property="og:url" content="%s">' % e(url),
        '<meta property="og:title" content="%s">' % e(title),
        '<meta property="og:description" content="%s">' % e(desc),
        '<meta property="og:image" content="%s">' % e(image),
        '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="%s">' % e(title),
        '<meta name="twitter:description" content="%s">' % e(desc),
        '<meta name="twitter:image" content="%s">' % e(image),
        '<meta name="theme-color" content="#121512">',
        # Safari's banner: "Open" goes straight to this trip in the app.
        '<meta name="apple-itunes-app" content="app-id=%s%s">' % (APP_ID, ', app-argument=' + e(app_argument) if app_argument else ''),
        '<link rel="icon" href="/favicon.ico" sizes="32x32">', '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        '<link rel="preconnect" href="https://api.fontshare.com">', '<link rel="preconnect" href="https://cdn.fontshare.com" crossorigin>',
        '<link rel="stylesheet" href="https://api.fontshare.com/v2/css?f[]=satoshi@400,500,700,800,900&display=swap" media="print" onload="this.media=\'all\'">',
        '<noscript><link rel="stylesheet" href="https://api.fontshare.com/v2/css?f[]=satoshi@400,500,700,800,900&display=swap"></noscript>',
        '<style>%s%s</style>' % (base_css(), TRIP_CSS.strip().replace('\n', '')),
        '<script type="application/ld+json">%s</script>' % json.dumps(schema, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') if schema else '',
        '</head>', '<body>', NAV, '<main id="main">', body, '</main>', FOOTER,
        '<script src="/config.js" defer></script>', '<script src="/t/trip.js" defer></script>', '<script src="/analytics.js" defer></script>',
        '</body>', '</html>', '',
    ]
    return '\n'.join(x for x in head if x != '')


_SLUGS = None
_AREAS = None
BIG_AREAS = ('luzon', 'visayas', 'mindanao')


def mountain_ids(t):
    return [m for m in [t.get('mountain_id')] + list(t.get('extra_mountain_ids') or []) if m]


def mountain_links(t):
    """[(path, name)] for the trip's mountains that have a page on this site. mountains/index.json (written by the
    SEO generator) maps mountain ids to pages; the place name is the fallback."""
    global _SLUGS
    if _SLUGS is None:
        try:
            with open(os.path.join(HERE, 'mountains', 'index.json'), encoding='utf-8') as f:
                _SLUGS = json.load(f)
        except (OSError, ValueError):
            _SLUGS = {}
    out = []
    for mid in mountain_ids(t):
        slug = _SLUGS.get(mid)
        if slug and os.path.isfile(os.path.join(HERE, 'mountains', slug, 'index.html')) and ('/mountains/%s/' % slug) not in [p for p, _ in out]:
            out.append(('/mountains/%s/' % slug, None))
    if not out:
        slug = slugify(place_name(t))
        if slug and os.path.isfile(os.path.join(HERE, 'mountains', slug, 'index.html')):
            out.append(('/mountains/%s/' % slug, None))
    return out


def areas():
    """{slug: (label, set of mountain ids)} from the area pages' own trip lists (data-trips holds the area's mountains)."""
    global _AREAS
    if _AREAS is None:
        _AREAS = {}
        for path in sorted(glob.glob(os.path.join(HERE, 'hiking', '*', 'index.html'))):
            slug = os.path.basename(os.path.dirname(path))
            with open(path, encoding='utf-8') as f:
                s = f.read()
            h1 = re.search(r'<h1>(.*?)</h1>', s)
            ids = re.search(r'<div data-trips="([^"]*)"', s)
            if h1 and ids and ids.group(1):
                _AREAS[slug] = (html.unescape(h1.group(1)), set(ids.group(1).split(',')))
    return _AREAS


def area_links(t):
    """[(path, label)]: the specific area first (Negros, Rizal), then the island group. Falls back to the province name."""
    mids = set(mountain_ids(t))
    hit = [(s, a[0]) for s, a in areas().items() if mids & a[1]]
    if not hit:
        prov = clean(t.get('province')).lower()
        hit = [(s, a[0]) for s, a in areas().items() if prov and s not in BIG_AREAS and s.replace('-', ' ') in prov]
    hit.sort(key=lambda x: x[0] in BIG_AREAS)
    return [('/hiking/%s/' % s, label) for s, label in hit]


def qr_svg(url):
    try:
        import segno
    except ImportError:
        return ''
    buf = io.BytesIO()
    segno.make(url, error='m').save(buf, kind='svg', xmldecl=False, svgns=True, border=0, dark='#121512', light=None, omitsize=True)
    return buf.getvalue().decode('utf-8').strip()


def section(heading, inner):
    return '<section><div class="wrap"><h2>%s</h2>%s</div></section>' % (e(heading), inner) if inner else ''


def shouting(text):
    """Mostly capital letters, like many inclusions lists."""
    letters = [c for c in text if c.isalpha()]
    return len(letters) > 20 and sum(c.isupper() for c in letters) / len(letters) > 0.6


def summary(t, organizer):
    """One plain sentence about the trip, for the Event markup."""
    place, where, length = place_name(t), clean(t.get('province')), trip_length(t)
    if length == 'Day hike':
        kind = 'A day hike'
    elif length == 'Overnight':
        kind = 'An overnight hike'
    else:
        kind = 'A %s hike' % re.sub(r'(\d+) days?, (\d+) nights?', r'\1-day, \2-night', length)
    out = '%s to %s%s on %s%s.' % (kind, place, ' in ' + where if where else '', nice_date(t['hike_date'], weekday=False),
                                    ', organized by ' + organizer if organizer else '')
    meet = ', '.join(x for x in [clean(t.get('meeting_location')), clock(t.get('assembly_time'))] if x)
    if meet:
        out += ' Meet-up: %s.' % meet.rstrip('.')
    text = clean(t.get('description'))
    if text and not shouting(text):
        out += ' ' + text
    if len(out) > 300:
        out = out[:297].rsplit(' ', 1)[0] + '...'
    return out


def meta_description(t, organizer):
    """"Mt X hike on DATE with ORG: length, meet-up TOWN, N slots left. Join on Trekly." Parts drop off to fit 160."""
    place, length = place_name(t), trip_length(t)
    meet = clean(t.get('meeting_location'))
    if len(meet) > 40:
        meet = meet.split(',')[0].strip()
    slots = slots_text(t)
    head = '%s hike on %s%s' % (place, nice_date(t['hike_date']), ' with ' + organizer if organizer else '')
    parts = [length.lower() if length != 'Day hike' else 'day hike', 'meet-up ' + meet if meet and len(meet) <= 40 else '',
             slots.lower() if slots != 'Open' else '']
    parts = [x for x in parts if x]
    while True:
        d = '%s: %s. Join on Trekly.' % (head, ', '.join(parts)) if parts else '%s. Join on Trekly.' % head
        if len(d) <= 160 or not parts:
            return d[:160]
        parts.pop()


def trip_page(t, organizer, checked, closed_reason, has_card, kind='Organization', mountain=None):
    p8, place, state = id8(t), place_name(t), state_of(t)
    path = '/t/%s/' % p8
    where = clean(t.get('province'))
    when = nice_date(t['hike_date'])
    length = trip_length(t)
    with_org = ' · with %s' % organizer if organizer else ''
    title = '%s · %s%s' % (place, nice_date(t['hike_date'], year=False), with_org)
    desc = meta_description(t, organizer)
    image = SITE + path + 'card.png' if has_card else SITE + '/share.png'

    facts = [('Date', when if not (t.get('return_date') and t['return_date'] > t['hike_date'])
              else '%s to %s' % (nice_date(t['hike_date'], year=False), nice_date(t['return_date']))),
             ('Length', length),
             ('Difficulty', clean(t.get('difficulty')) or None),
             ('Slots', '<span data-slots>%s</span>' % e(slots_text(t))),
             ('Meet-up', ', '.join(x for x in [clean(t.get('meeting_location')), clock(t.get('assembly_time'))] if x) or None)]
    if SHOW_PRICE and t.get('price_per_person'):
        facts.append(('Price', '%s per person' % peso(t['price_per_person'])))
    facts_html = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (e(k), v if k == 'Slots' else e(v)) for k, v in facts if v)

    by = ''
    if organizer:
        oslug = ORG_SLUGS.get(t.get('guide_id'))
        by = '<p class="by">Organized by <b>%s</b>%s</p>' % (
            '<a href="/o/%s/" style="color:inherit">%s</a>' % (e(oslug), e(organizer)) if oslug else e(organizer),
            '<span class="ok">ID checked by Trekly</span>' if checked else '')

    qr = qr_svg(SITE + path + '?src=trip_qr')
    actions = (
        '<div class="act" data-actions>'
        '<a class="btn btn-go" data-for="ios" data-open href="trekly://trip/%s">Open this trip in Trekly</a>'
        '<a class="btn btn-light" data-for="ios desktop" data-app href="/app/?src=trip_page">Get Trekly on the App Store</a>'
        '<a class="btn btn-light" data-for="android" data-android href="/?src=trip_page#android">Tell me when Trekly is on Android</a>'
        '<a class="btn btn-ghost" href="/trips/">See all trips</a>'
        '</div>'
        '%s'
        '<p class="fine" data-for="ios desktop">You tap “Request to join” in the Trekly app, free on iPhone. The organizer then contacts you in the trip chat.</p>'
        '<p class="fine" data-for="android">Trekly is on iPhone for now. You can read the whole trip here, and leave your email to hear when the Android app is ready.</p>'
    ) % (e(t['id']), '<div class="qr">%s<p>On a computer? Scan this with your phone to open the trip there.</p></div>' % qr if qr else '')

    hero = ('<div class="hero"><div class="wrap">'
            '<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Trekly</a></li><li><a href="/trips/">Hiking trips</a></li>'
            '<li><span aria-current="page">%s</span></li></ol></nav>'
            '<h1>%s</h1><p class="sub">%s</p>%s'
            '<dl class="facts">%s</dl>'
            '<div data-live>%s</div>'
            '<div class="gone" data-gone><p class="sub">This trip is no longer open. The organizer may have changed or withdrawn it.</p>'
            '<div class="act"><a class="btn btn-light" href="/trips/">See trips you can join</a></div></div>'
            '</div></div>') % (e(place), e(place), e(' · '.join(x for x in [when, length, where] if x)), by, facts_html, actions)

    parts = [hero]
    if closed_reason is not None:
        parts.append('<section><div class="wrap"><div class="alert"><b>Trail closure reported for this mountain.</b>%s '
                     'Ask the organizer before you join.</div></div></section>' % e(closed_reason))

    about = ''
    photos = [p for p in (t.get('photos') or []) if isinstance(p, str) and p.startswith('https://')]
    if photos:
        about += '<img class="photo" src="%s" alt="%s" loading="lazy" width="760" height="475">' % (e(photos[0]), e('Photo from the organizer for ' + place))
    if clean(t.get('description')):
        about += '<p>%s</p>' % e(clean(t['description']))
    route = [('Trail', clean(t.get('trail_name'))), ('Jump-off', clean(t.get('jumpoff_point'))),
             ('Distance', '%g km' % t['distance_km'] if t.get('distance_km') else ''),
             ('Start', clock(t.get('start_time')))]
    route = [(k, v) for k, v in route if v]
    if route:
        about += '<div class="trail" style="border:0;padding:0"><dl>%s</dl></div>' % ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (e(k), e(v)) for k, v in route)
    links = ['<li><a href="%s">About %s: trails, permits and how to get there</a></li>' % (e(p), e(place)) for p, _ in mountain_links(t)[:1]]
    links += ['<li><a href="%s">%s: mountains, closures and trips</a></li>' % (e(p), e(label)) for p, label in area_links(t)]
    if links:
        about += '<ul style="margin-top:18px">%s</ul>' % ''.join(links)
    parts.append(section('About this trip', about))

    steps = [s for s in (t.get('itinerary') or []) if isinstance(s, dict) and clean(s.get('title'))]
    if steps:
        many = len({s.get('day') for s in steps if s.get('day') is not None}) > 1
        lis, last = [], object()
        for s in steps:
            if many and s.get('day') != last and s.get('day') is not None:
                last = s.get('day')
                lis.append('<li class="day">Day %s</li>' % e(s['day']))
            lis.append('<li><time>%s</time><span>%s</span></li>' % (e(clock(s.get('time'))), e(clean(s['title']))))
        parts.append(section('The plan', '<ol class="plan">%s</ol><p class="muted" style="margin-top:14px">Set by the organizer. Times can change with weather and trail conditions.</p>' % ''.join(lis)))

    included = [clean(x.get('label')) for x in (t.get('expenses') or [])
                if isinstance(x, dict) and x.get('kind') == 'included' and not x.get('total') and clean(x.get('label'))]
    included += [clean(x) for x in (t.get('perks') or []) if isinstance(x, str) and clean(x)]
    if included:
        parts.append(section('What is included', '<ul class="ticks">%s</ul>' % ''.join('<li>%s</li>' % e(x) for x in included)))

    need = []
    if clean(t.get('fitness_requirement')):
        need.append('Fitness: %s.' % clean(t['fitness_requirement']).rstrip('.'))
    if t.get('min_age'):
        need.append('Minimum age: %s.' % t['min_age'])
    if t.get('permit_required') is True:
        need.append('This hike needs a permit.')
    if t.get('guide_required') is True:
        need.append('This hike needs a guide.')
    if clean(t.get('equipment_required')):
        need.append('Bring: %s.' % clean(t['equipment_required']).rstrip('.'))
    if clean(t.get('special_notes')):
        need.append(clean(t['special_notes']))
    if need:
        parts.append(section('Before you join', '<ul class="ticks">%s</ul>' % ''.join('<li>%s</li>' % e(x) for x in need)))

    if clean(t.get('cancellation_policy')):
        parts.append(section('Cancellation', '<p>%s</p><p class="muted">Set by the organizer.</p>' % e(clean(t['cancellation_policy']))))

    parts.append(section('How joining works',
                         '<ol><li>Read the date, meeting place, requirements and cancellation terms on this page.</li>'
                         '<li>Tap “Request to join” in the Trekly app.</li>'
                         '<li>The organizer contacts you in the trip chat and you pay them directly. Trekly doesn’t take or hold your payment.</li></ol>'
                         '<p>Organizers are independent. “ID checked” means Trekly checked the organizer’s ID. It is not a guarantee of safety. '
                         'New to joining? Read <a href="/guides/find-hiking-groups/">how to find a hiking group or organizer</a>.</p>'))
    parts.append('<section class="cta"><div class="wrap"><h2>Find your trail. Find your people.</h2>'
                 '<p>%s: mountain details, upcoming trips from organizers and GPS hike recording on iPhone.</p>'
                 '<div class="row"><a class="btn btn-light" data-app href="/app/?src=trip_page">Download on the App Store</a>'
                 '<a class="btn" style="color:var(--paper)" href="/trips/">More trips</a></div></div></section>' % e(NAME_LINE))

    address = {'@type': 'PostalAddress', 'addressLocality': clean(t.get('municipality')), 'addressRegion': where, 'addressCountry': 'PH'}
    address = {k: v for k, v in address.items() if v}
    schema = {
        '@context': 'https://schema.org', '@type': 'Event', '@id': SITE + path, 'url': SITE + path,
        'name': '%s hike, %s' % (place, nice_date(t['hike_date'], weekday=False)),
        'startDate': t['hike_date'],   # date only: organizers' times are often the night before or overnight
        'endDate': t.get('return_date') or t['hike_date'],
        'eventStatus': 'https://schema.org/EventScheduled', 'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
        'location': {'@type': 'Place', 'name': place, 'address': {k: v for k, v in address.items() if v}},
        'image': [image], 'description': summary(t, organizer),
    }
    if mountain and mountain.get('latitude') and mountain.get('longitude'):
        schema['location']['geo'] = {'@type': 'GeoCoordinates', 'latitude': mountain['latitude'], 'longitude': mountain['longitude']}
        # Organizers often type the town they leave from as the municipality; with the mountain's own coordinates the
        # province is enough, so the markup never puts the mountain in the wrong town.
        schema['location']['address'].pop('addressLocality', None)
    if organizer:
        schema['organizer'] = {'@type': kind, 'name': organizer}
        if ORG_SLUGS.get(t.get('guide_id')):
            schema['organizer']['url'] = SITE + '/o/%s/' % ORG_SLUGS[t['guide_id']]
    # Offers only when this page shows a price. "Price on request" and hidden prices get none, never an invented one.
    if SHOW_PRICE and t.get('price_per_person') and not t.get('price_on_request'):
        schema['offers'] = {'@type': 'Offer', 'price': '%g' % float(t['price_per_person']), 'priceCurrency': 'PHP', 'url': SITE + path,
                            'availability': 'https://schema.org/SoldOut' if state == 'full' else 'https://schema.org/InStock'}

    crumbs = {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + u}
        for i, (n, u) in enumerate([('Trekly', '/'), ('Hiking trips', '/trips/'), (schema['name'], path)])]}
    del schema['@context']
    graph = {'@context': 'https://schema.org', '@graph': [schema, crumbs]}
    body = '<div data-trip="%s" data-state="%s">%s</div>' % (e(t['id']), state, '\n'.join(p for p in parts if p))
    return shell(path, title + ' | Trekly', desc, image, body, graph, index=(state != 'ended'), app_argument='trekly://trip/%s' % t['id'])


def ended_page(rec, reason):
    """A trip that is over, or that can no longer be read: a short page from what was written before."""
    p8, place = rec['id'][:8], rec['place']
    path = '/t/%s/' % p8
    line = {'ended': 'This trip has ended.', 'started': 'This trip has started, so joining is closed.'}.get(
        reason, 'This trip is no longer open. The organizer may have changed or withdrawn it.')
    when = nice_date(rec['date'])
    slug = slugify(place)
    more = ''
    if slug and os.path.isfile(os.path.join(HERE, 'mountains', slug, 'index.html')):
        more = '<a class="btn btn-ghost" href="/mountains/%s/">About %s</a>' % (e(slug), e(place))
    body = ('<div class="hero"><div class="wrap">'
            '<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Trekly</a></li><li><a href="/trips/">Hiking trips</a></li>'
            '<li><span aria-current="page">%s</span></li></ol></nav>'
            '<h1>%s</h1><p class="sub">%s%s</p><p class="sub"><b>%s</b></p>'
            '<div class="act"><a class="btn btn-light" href="/trips/">See trips you can join</a>%s</div>'
            '</div></div>'
            '<section class="cta"><div class="wrap"><h2>Find your trail. Find your people.</h2>'
            '<p>%s: mountain details, upcoming trips from organizers and GPS hike recording on iPhone.</p>'
            '<div class="row"><a class="btn btn-light" href="/app/?src=trip_ended">Download on the App Store</a></div></div></section>'
            ) % (e(place), e(place), e(when), e(' · with ' + rec['organizer'] if rec.get('organizer') else ''), e(line), more, e(NAME_LINE))
    return shell(path, '%s · %s | Trekly' % (place, nice_date(rec['date'], year=False)), '%s On %s.' % (line, NAME_LINE),
                 SITE + '/share.png', body, None, index=False)


# ---------------------------------------------------------------------------------------------- organizers

ORG_SLUGS = {}   # guide id -> /o/<slug>/, for organizers who have posted a trip on Trekly
CONTACT = re.compile(r'(\+?63|0)9\d{2}[\s.-]?\d{3}[\s.-]?\d{4}|[\w.+-]+@[\w-]+\.[\w.]+|https?://\S+|www\.\S+', re.I)


def public_bio(text):
    """The organizer's own bio, without phone numbers, emails or links typed into it: contact goes through the app."""
    parts = re.split(r'(?<=[.!?])\s+', clean(text))
    return ' '.join(p for p in parts if p and not CONTACT.search(p))


def since_text(code):
    code = clean(code).replace('_', ' ')
    return ('Hiking for ' + code.replace('over ', 'over ').replace(' to ', ' to ')) if code else ''


def org_month(iso):
    try:
        d = datetime.date.fromisoformat((iso or '')[:10])
    except ValueError:
        return ''
    return '%s %d' % (['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
                       'November', 'December'][d.month - 1], d.year)


def assign_org_slugs(trips, names):
    """An address for every organizer with a trip on Trekly (open, full or finished): /o/<name>/."""
    ORG_SLUGS.clear()
    used = set()
    for gid in sorted({t['guide_id'] for t in trips if t.get('guide_id')}):
        base = slugify(names.get(gid, '')) or 'organizer'
        slug = base if base not in used else '%s-%s' % (base, gid[:4])
        used.add(slug)
        ORG_SLUGS[gid] = slug


def organizer_page(gid, name, kind, checked, upcoming, closed_ids):
    """A public organizer page: only what the organizer published on their Trekly profile and their published trips.
    Never an ID, phone number, email or document. Indexed only when the ID check is done and a trip is open to join."""
    slug = ORG_SLUGS[gid]
    path = '/o/%s/' % slug
    prof, trust = PROFILES.get(gid, {}), TRUST.get(gid, {})
    bio = public_bio(prof.get('bio'))
    types = [clean(x) for x in (prof.get('trip_types') or []) if clean(x)]
    done = int(trust.get('completed_trips') or 0)
    index = bool(checked and upcoming)
    facts = [('Trekly ID check', 'Done' if checked else 'Not yet'),
             ('Organizer on Trekly since', org_month(trust.get('organizer_since'))),
             ('Experience', since_text(prof.get('hiking_since'))),
             ('Trips finished on Trekly', str(done)),
             ('Open trips', str(len(upcoming)))]
    fb = clean(prof.get('facebook_url'))
    fb = fb if re.match(r'^https://(www\.|m\.)?facebook\.com/\S+$', fb) else ''
    where = sorted({clean(t.get('province')) for t in upcoming if clean(t.get('province'))})
    desc = ('%s organizes hiking trips on Trekly%s. %s' % (
        name, ' in ' + ', '.join(where[:3]) if where else '',
        ('%d open trip%s to join, ID checked by Trekly.' % (len(upcoming), '' if len(upcoming) == 1 else 's')) if index
        else 'See their trips and how joining works.'))[:158]
    if len(desc) < 70:
        desc = (desc + ' Request to join in the Trekly app.')[:158]
    title = '%s, hiking organizer | Trekly' % name
    body = ['<div class="hero"><div class="wrap">'
            '<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Trekly</a></li><li><a href="/o/">Organizers</a></li>'
            '<li><span aria-current="page">%s</span></li></ol></nav>'
            '<h1>%s</h1><p class="sub">Hiking organizer on Trekly%s</p>%s'
            '<dl class="facts">%s</dl></div></div>' % (
                e(name), e(name), '<span class="ok">ID checked by Trekly</span>' if checked else '',
                '<p class="sub">%s</p>' % e(', '.join(types)) if types else '',
                ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (e(k), e(v)) for k, v in facts if v))]
    if bio:
        body.append('<section><div class="wrap"><h2>About %s</h2><p>%s</p><p class="fine" style="color:inherit;opacity:.7">In the organizer’s own words, from their Trekly profile.</p>%s</div></section>' % (
            e(name), e(bio), '<p><a href="%s" rel="nofollow noopener">%s on Facebook</a></p>' % (e(fb), e(name)) if fb else ''))
    elif fb:
        body.append('<section><div class="wrap"><p><a href="%s" rel="nofollow noopener">%s on Facebook</a></p></div></section>' % (e(fb), e(name)))
    rows = list_rows(upcoming, closed_ids)
    body.append('<section id="trips"><div class="wrap"><h2>Trips you can join</h2>%s</div></section>' % (
        '<ul class="trips">%s</ul>' % rows if rows else
        '<p>%s has no open trips right now. <a href="/trips/">See all upcoming trips</a>.</p>' % e(name)))
    body.append('<section><div class="wrap"><h2>How joining works</h2><p>Open a trip, read its plan and terms, and tap “Request to join” in the Trekly app. '
                'The organizer reaches out in the trip chat to arrange payment, and you pay them directly. Organizers are independent: the ID check means '
                'Trekly checked who they are, not that Trekly runs the trip. <a href="/organizers/verification/">How Trekly verifies organizers</a>.</p></div></section>')
    body.append('<section class="cta"><div class="wrap"><h2>Find your trail. Find your people.</h2>'
                '<p>%s: mountain details, upcoming trips from organizers and GPS hike recording on iPhone.</p>'
                '<div class="row"><a class="btn btn-light" data-app href="/app/?src=organizer_page">Download on the App Store</a>'
                '<a class="btn" style="color:var(--paper)" href="/o/">All organizers</a></div></div></section>' % e(NAME_LINE))
    who = {'@type': kind, '@id': SITE + path + '#organizer', 'name': name, 'url': SITE + path}
    if bio:
        who['description'] = bio
    if fb:
        who['sameAs'] = [fb]
    graph = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'ProfilePage', '@id': SITE + path, 'url': SITE + path, 'name': title, 'inLanguage': 'en-PH', 'mainEntity': {'@id': who['@id']}},
        who,
        {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + u}
                                                         for i, (n, u) in enumerate([('Trekly', '/'), ('Organizers', '/o/'), (name, path)])]}]}
    return shell(path, title, desc, SITE + '/share.png', '\n'.join(body), graph, index=index), index


def organizers_index(entries):
    """/o/: every organizer with a trip on Trekly, those with open trips first."""
    path = '/o/'
    title = 'Hiking organizers in the Philippines on Trekly | Trekly'
    desc = ('Independent hiking organizers and groups who post trips on Trekly, with their open trips and whether Trekly checked their ID. '
            'Join a climb in the app.')[:158]
    lis = ''.join('<li><a href="/o/%s/"><b>%s</b><span>%s</span></a></li>' % (
        e(x['slug']), e(x['name']), e(', '.join(b for b in [
            '%d open trip%s' % (x['open'], '' if x['open'] == 1 else 's') if x['open'] else 'No open trips right now',
            'ID checked by Trekly' if x['checked'] else '', ', '.join(x['where'][:2])] if b))) for x in entries)
    body = ('<div class="hero"><div class="wrap"><nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Trekly</a></li>'
            '<li><span aria-current="page">Organizers</span></li></ol></nav><h1>Hiking organizers on Trekly</h1>'
            '<p class="sub">Independent organizers and groups who post their trips on Trekly. Open one to see their trips and profile. '
            'Run trips yourself? <a href="/organizers/" style="color:inherit">List them for free</a>.</p></div></div>'
            '<section><div class="wrap"><ul class="list">%s</ul></div></section>'
            '<section><div class="wrap"><h2>How organizers get listed</h2><p>An organizer appears here once they post a trip on Trekly. To post, they sign up on '
            'the organizer website or in the app and verify with a government ID and a live selfie, and Trekly approves them before their first trip goes live. '
            'Each page shows only what the organizer published on their Trekly profile and their trips: never a phone number, an ID or a document. '
            '<a href="/organizers/verification/">How verification works</a>.</p></div></section>'
            '<section><div class="wrap"><h2>Before you join</h2><p>The ID check means Trekly checked who an organizer is. It is not a safety guarantee. '
            'Read each trip’s plan and terms, and see <a href="/guides/find-hiking-groups/">how to find hiking groups and organizers</a>.</p></div></section>') % lis
    graph = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'CollectionPage', '@id': SITE + path, 'url': SITE + path, 'name': title, 'description': desc, 'inLanguage': 'en-PH',
         'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(entries), 'itemListElement': [
             {'@type': 'ListItem', 'position': i + 1, 'url': SITE + '/o/%s/' % x['slug'], 'name': x['name']} for i, x in enumerate(entries)]}},
        {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': 'Trekly', 'item': SITE + '/'},
                                                         {'@type': 'ListItem', 'position': 2, 'name': 'Organizers', 'item': SITE + path}]}]}
    return shell(path, title, desc, SITE + '/share.png', body, graph, index=any(x['index'] for x in entries))


# ---------------------------------------------------------------------------------------------------- card

GREEN = (30, 107, 58)       # #1E6B3A, the one brand green
GROUND = (14, 23, 18)       # near-black forest


def _font(fonts, weight, size):
    from PIL import ImageFont
    names = {'black': ['Satoshi-Black.ttf', 'Satoshi-Black.otf'], 'bold': ['Satoshi-Bold.ttf', 'Satoshi-Bold.otf'],
             'medium': ['Satoshi-Medium.ttf', 'Satoshi-Medium.otf']}[weight]
    for folder in [fonts] if fonts else []:
        for n in names:
            p = os.path.join(folder, n)
            if os.path.isfile(p):
                return ImageFont.truetype(p, size)
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/System/Library/Fonts/Supplemental/Arial Bold.ttf']:
        if os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _fit(draw, text, fonts, weight, size, min_size, width, lines=2):
    """The largest size at which the text fits the width in at most `lines` lines. Returns (font, [lines])."""
    while True:
        f = _font(fonts, weight, size)
        out, cur = [], ''
        for word in text.split():
            trial = (cur + ' ' + word).strip()
            if draw.textlength(trial, font=f) <= width or not cur:
                cur = trial
            else:
                out.append(cur)
                cur = word
        out.append(cur)
        if (len(out) <= lines and all(draw.textlength(l, font=f) <= width for l in out)) or size <= min_size:
            if len(out) > lines:   # still too long at the smallest size: cut with an ellipsis
                out = out[:lines]
                while draw.textlength(out[-1] + '…', font=f) > width and len(out[-1]) > 1:
                    out[-1] = out[-1][:-1]
                out[-1] = out[-1].rstrip() + '…'
            return f, out
        size -= 4


def card_png(t, organizer, fonts):
    """The link-preview picture: name, date, organizer, one line and the small mark. No photo, so no photo rights."""
    from PIL import Image, ImageDraw
    W, H, PAD = 1200, 630, 72
    im = Image.new('RGB', (W, H), GROUND)
    d = ImageDraw.Draw(im)

    logo_path = os.path.join(HERE, 'logo-white.png')
    if os.path.isfile(logo_path):
        logo = Image.open(logo_path).convert('RGBA')
        h = 40
        logo = logo.resize((round(logo.width * h / logo.height), h), Image.LANCZOS)
        im.paste(logo, (PAD, 60), logo)

    place = place_name(t)
    f_name, lines = _fit(d, place, fonts, 'black', 112, 64, W - 2 * PAD, lines=2)
    y = 150
    for l in lines:
        d.text((PAD, y), l, font=f_name, fill=(255, 255, 255))
        y += round(f_name.size * 1.04)
    y += 16
    f_meta = _font(fonts, 'bold', 40)
    meta = ' · '.join(x for x in [nice_date(t['hike_date']), trip_length(t)] if x)
    d.text((PAD, y), meta, font=f_meta, fill=(255, 255, 255))
    y += 56
    sub = ' · '.join(x for x in [clean(t.get('province')), 'with ' + organizer if organizer else ''] if x)
    if sub:
        f_sub, sl = _fit(d, sub, fonts, 'medium', 34, 26, W - 2 * PAD, lines=1)
        d.text((PAD, y), sl[0], font=f_sub, fill=(200, 208, 202))
        y += 44

    # The line: one ridge across the card, always below the words, the same shape every time for the same trip.
    top, base = max(y + 30, 410), H - 104
    if base - top < 24:
        top = base - 24
    rnd = random.Random(int(hashlib.sha256(t['id'].encode()).hexdigest()[:12], 16))
    rough = (base - top) * 0.12
    pts, x, ly = [], -20, base - (base - top) * 0.25
    peak_at = rnd.uniform(0.52, 0.8) * W
    while x < W + 40:
        pull = 1 - min(1.0, abs(x - peak_at) / (W * 0.42))           # rises toward one summit
        target = base - (base - top) * pull
        ly += (target - ly) * 0.35 + rnd.uniform(-rough, rough)
        pts.append((x, min(base + 6, max(top, ly))))
        x += rnd.uniform(34, 62)
    d.line(pts, fill=GREEN, width=7, joint='curve')

    f_foot = _font(fonts, 'medium', 26)
    d.text((PAD, H - 62), NAME_LINE, font=f_foot, fill=(200, 208, 202))
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------- trip lists

def list_rows(trips, closed_ids):
    """Rows for a <div data-trips> list. Same design as trips.js and trip_items() in scripts/seo/generate_pages.py.
    No prices in trip lists (owner, 2026-12-23)."""
    out = []
    for t in trips:
        d = date_of(t['hike_date'])
        left = slots_left(t)
        warn = any(i in closed_ids for i in mountain_ids(t))
        out.append('<li data-trip-date="%s"><a href="/t/%s/"><div class="d"><b>%d</b><span>%s %d</span></div>'
                   '<div class="t"><b>%s</b><span>%s</span>%s</div><div class="p"><span>%s</span></div></a></li>' % (
                       e(t['hike_date']), id8(t), d.day, MONTHS[d.month - 1], d.year, e(clean(t.get('mountain_name') or t.get('title'))),
                       e(', '.join(x for x in [clean(t.get('province')), trip_length(t)] if x)),
                       '<span class="tag">Trail closure reported. Ask the organizer first.</span>' if warn else '',
                       'Open for details' if left is None else 'Full' if left == 0 else '%d %s left' % (left, 'slot' if left == 1 else 'slots')))
    return ''.join(out)


HOME_EMPTY = ('<div class="empty"><p>Organizers are setting up their first trips. New climbs appear here and in the app as soon as they’re published.</p>'
              '<div class="act"><a class="btn btn-dark" data-dl data-suffix="_hikes" href="/app/">Find your next hike</a></div></div>')


def home_list(trips, closed_ids):
    """The home page's "Upcoming hikes", soonest 6. Same design as the home page script and home_hikes() in the generator."""
    if not trips:
        return HOME_EMPTY
    rows = []
    for t in trips[:6]:
        d = date_of(t['hike_date'])
        left = slots_left(t)
        place = []
        for x in [t.get('municipality'), t.get('province')]:
            x = clean(x)
            if x and x not in place:
                place.append(x)
        diff = clean(t.get('difficulty'))
        rows.append('<li data-trip-date="%s"><a href="/t/%s/"><div class="hike-date"><b>%d</b><span>%s %d</span></div>'
                    '<div class="hike-title"><b>%s</b><span>%s%s</span></div><div class="hike-meta">%s</div><div class="hike-slots">%s</div></a></li>' % (
                        e(t['hike_date']), id8(t), d.day, MONTHS[d.month - 1], d.year, e(clean(t.get('mountain_name') or t.get('title'))),
                        e(', '.join(place)), '. Trail closure reported, ask the organizer first.' if t.get('mountain_id') in closed_ids else '',
                        e(diff[:1].upper() + diff[1:]), '' if left is None else 'Full' if left == 0 else '%d %s left' % (left, 'slot' if left == 1 else 'slots')))
    return ('<ul class="hike-list">%s</ul><div class="cta"><a class="btn btn-dark" data-dl data-suffix="_hikes" href="/app/">Find your next hike</a></div>'
            % ''.join(rows))


BLOCK = re.compile(r'<div data-trips="([^"]*)" data-closed="([^"]*)"(?: data-limit="(\d+)")?>'
                   r'<ul class="trips"(?: hidden)?>(.*?)</ul><p class="muted" data-trips-asof style="margin-top:14px"(?: hidden)?>(.*?)</p>'
                   r'(?:<template data-trips-empty><p>(.*?)</p></template>|<p data-trips-empty>(.*?)</p>)</div>', re.S)


def refresh_lists(out, trips, closed_ids):
    """Rewrites the trip lists in the site's other pages. A page is written only when its list changed."""
    changed = []
    paths = [os.path.join(out, 'trips', 'index.html')] + sorted(glob.glob(os.path.join(out, 'organizers', '**', 'index.html'), recursive=True))
    paths += sorted(glob.glob(os.path.join(out, 'hiking', '*', 'index.html'))) + sorted(glob.glob(os.path.join(out, 'mountains', '*', 'index.html')))
    asof = 'Dates as of %s. Open a trip for its full details.' % nice_date(TODAY, weekday=False)

    def block(m):
        ids, closed_attr, limit, rows_now, note, empty_t, empty_p = m.groups()
        try:
            shown_closed = set(json.loads(html.unescape(closed_attr)))
        except ValueError:
            shown_closed = set()
        want = set(ids.split(',')) - {''}
        mine = [t for t in trips if not want or want & set(mountain_ids(t))][:int(limit) if limit else None]
        rows = list_rows(mine, closed_ids | shown_closed)
        if rows == rows_now:
            return m.group(0)
        empty = empty_t if empty_t is not None else empty_p
        return ('<div data-trips="%s" data-closed="%s"%s><ul class="trips"%s>%s</ul>'
                '<p class="muted" data-trips-asof style="margin-top:14px"%s>%s</p>%s</div>' % (
                    ids, closed_attr, ' data-limit="%s"' % limit if limit else '', '' if mine else ' hidden', rows,
                    '' if mine else ' hidden', asof if mine else '',
                    '<template data-trips-empty><p>%s</p></template>' % empty if mine else '<p data-trips-empty>%s</p>' % empty))

    for path in paths:
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            page = f.read()
        new = BLOCK.sub(block, page)
        if new != page and write(out, os.path.relpath(path, out), new):
            changed.append(os.path.relpath(path, out))

    home_path = os.path.join(out, 'index.html')
    if os.path.isfile(home_path):
        with open(home_path, encoding='utf-8') as f:
            home = f.read()
        cm = re.search(r'var CLOSED = (\{.*?\});', home)
        home_closed = set(json.loads(cm.group(1))) if cm else set()
        new = re.sub(r'(<!-- hikes:start -->).*?(<!-- hikes:end -->)',
                     lambda mm: mm.group(1) + home_list(trips, closed_ids | home_closed) + mm.group(2), home, count=1, flags=re.S)
        if new != home and write(out, 'index.html', new):
            changed.append('index.html')
    return changed


# --------------------------------------------------------------------------------------------------- write

def write(out, rel, data):
    """Writes only when the content changed. Returns True if the file was written."""
    path = os.path.join(out, rel)
    mode = 'wb' if isinstance(data, bytes) else 'w'
    if os.path.isfile(path):
        with open(path, 'rb') as f:
            old = f.read()
        if old == (data if isinstance(data, bytes) else data.encode('utf-8')):
            return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, **({} if mode == 'wb' else {'encoding': 'utf-8'})) as f:
        f.write(data)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=HERE, help='folder to write into (default: this site folder)')
    ap.add_argument('--fonts', default=os.environ.get('TREKLY_FONTS', ''), help='folder with the Satoshi font files')
    args = ap.parse_args()
    out = os.path.abspath(args.out)

    try:
        import PIL  # noqa: F401
        can_draw = True
    except ImportError:
        can_draw = False
        print('Pillow is not installed: pages will use the general share picture.')

    brand = bool(args.fonts) and any(os.path.isfile(os.path.join(args.fonts, 'Satoshi-Black' + x)) for x in ('.ttf', '.otf'))
    if can_draw and not brand:
        print('Satoshi was not found in --fonts: new cards are drawn in a system typeface and redrawn once it is there.')

    trips, names, checked, closed, kinds, places = load()
    assign_org_slugs(trips, names)
    manifest_path = os.path.join(out, 't', 'trips.json')
    old = {}
    if os.path.isfile(manifest_path):
        with open(manifest_path, encoding='utf-8') as f:
            old = json.load(f).get('trips', {})

    new, changed, seen = {}, [], set()
    for t in trips:
        p8, state = id8(t), state_of(t)
        if p8 in seen:
            print('SKIPPED %s: another trip already has the address /t/%s/' % (t['id'], p8))
            continue
        if state in ('ended', 'started') and p8 not in old:
            continue                      # a past trip that never had a page does not need one now
        seen.add(p8)
        organizer = names.get(t.get('guide_id'), '')
        rec = {'id': t['id'], 'place': place_name(t), 'date': t['hike_date'], 'organizer': organizer, 'state': state,
               'updated': (t.get('updated_at') or '')[:10]}
        if state in ('ended', 'started'):
            page = ended_page(rec, state)
        else:
            mids = [t.get('mountain_id')] + list(t.get('extra_mountain_ids') or [])
            closed_reason = next((closed[m] for m in mids if m in closed), None)
            card_key = hashlib.sha256(json.dumps([DESIGN, rec['place'], t['hike_date'], t.get('return_date'), t.get('is_overnight'),
                                                  t.get('province'), organizer], ensure_ascii=False).encode()).hexdigest()[:16]
            # The card is redrawn when its words change. Without the brand typeface (a failed download on the
            # hourly run) an existing card is kept as it is, and a new one is marked so the next run redraws it.
            card_file = os.path.join(out, 't', p8, 'card.png')
            had = old.get(p8, {}).get('card') if os.path.isfile(card_file) else None
            has_card = can_draw or had is not None
            if not can_draw:
                rec['card'] = had
            elif brand:
                rec['card'] = card_key
                if had != card_key and write(out, 't/%s/card.png' % p8, card_png(t, organizer, args.fonts)):
                    changed.append('t/%s/card.png' % p8)
            elif had in (card_key, card_key + '-sys'):
                rec['card'] = had
            else:
                rec['card'] = card_key + '-sys'
                if write(out, 't/%s/card.png' % p8, card_png(t, organizer, args.fonts)):
                    changed.append('t/%s/card.png' % p8)
            page = trip_page(t, organizer, checked.get(t.get('guide_id'), False), closed_reason, has_card,
                             kinds.get(t.get('guide_id'), 'Person'), places.get(t.get('mountain_id')))
        if write(out, 't/%s/index.html' % p8, page):
            changed.append('t/%s/index.html' % p8)
        new[p8] = rec

    # Trips that had a page and can no longer be read (withdrawn, unpublished): keep a page that says so.
    for p8, rec in old.items():
        if p8 in new:
            continue
        rec = dict(rec, state='gone')
        rec.pop('card', None)
        if write(out, 't/%s/index.html' % p8, ended_page(rec, 'gone')):
            changed.append('t/%s/index.html' % p8)
        new[p8] = rec

    urls = ['  <url><loc>%s/t/%s/</loc>%s</url>' % (SITE, p8, '<lastmod>%s</lastmod>' % r['updated'] if r.get('updated') else '')
            for p8, r in sorted(new.items(), key=lambda kv: kv[1]['date']) if r['state'] in ('open', 'full')]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n' % '\n'.join(urls)
    if write(out, 't/sitemap.xml', sitemap):
        changed.append('t/sitemap.xml')
    if write(out, 't/trips.json', json.dumps({'trips': new}, ensure_ascii=False, indent=1, sort_keys=True) + '\n'):
        changed.append('t/trips.json')

    # The trip lists in the other pages: ended trips out, new ones in. Only trips that have a page are listed.
    listed = [t for t in trips if t.get('status') == 'published' and t['hike_date'] >= TODAY and id8(t) in new]
    changed += refresh_lists(out, listed, set(closed))

    # Organizer pages (/o/): one per organizer with a trip on Trekly; pages of organizers who no longer have one are removed.
    entries, keep = [], set()
    for gid, slug in ORG_SLUGS.items():
        mine = [t for t in listed if t.get('guide_id') == gid]
        page, indexed = organizer_page(gid, names.get(gid, ''), kinds.get(gid, 'Person'), checked.get(gid, False), mine, set(closed))
        keep.add(slug)
        if write(out, 'o/%s/index.html' % slug, page):
            changed.append('o/%s/index.html' % slug)
        entries.append({'slug': slug, 'name': names.get(gid, ''), 'open': len(mine), 'checked': checked.get(gid, False), 'index': indexed,
                        'where': sorted({clean(t.get('province')) for t in mine if clean(t.get('province'))})})
    entries.sort(key=lambda x: (-x['open'], not x['checked'], x['name'].lower()))
    if write(out, 'o/index.html', organizers_index(entries)):
        changed.append('o/index.html')
    for d in glob.glob(os.path.join(out, 'o', '*', '')):
        if os.path.basename(os.path.dirname(d)) not in keep:
            import shutil
            shutil.rmtree(d)
            changed.append(os.path.relpath(d, out))
    o_urls = ['  <url><loc>%s/o/</loc></url>' % SITE] if any(x['index'] for x in entries) else []
    o_urls += ['  <url><loc>%s/o/%s/</loc></url>' % (SITE, x['slug']) for x in entries if x['index']]
    if write(out, 'o/sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n' % '\n'.join(o_urls)):
        changed.append('o/sitemap.xml')

    counts = {}
    for r in new.values():
        counts[r['state']] = counts.get(r['state'], 0) + 1
    print('Trip pages: %s. Files written this run: %d.' % (', '.join('%d %s' % (n, s) for s, n in sorted(counts.items())) or 'none', len(changed)))
    for c in changed:
        print('  wrote', c)


if __name__ == '__main__':
    main()
