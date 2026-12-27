# Website changes for review: 30-day discoverability fixes (2026-12-28)

Branch `claude/seo-30day` in `~/trekly-site-seo`, from main d1701b3. Not pushed, not published.
Generator branch `claude/seo-30day-gen` in `~/Trekly-seo-gen` (commit 8026be8), from claude/organic-discovery 91c58a3.
Every page fix is made in the generator or the trip builder first, so it survives the next rebuild.

## New pages and files

| Path | What it is |
|---|---|
| `/organizers/` | "For hiking organizers in the Philippines": what Trekly gives organizers, verification (ID, live selfie, text code, free), quick trip and full form, review, the 3-trip rule, the first-timer rule, Price on request, the fee line, 3 live trip pages, FAQ. Every claim checked against the organizer Help (7060fce). |
| `/about/` | What Trekly is, who it is for, made in Bacolod City, contact support@treklytrail.com. No personal address or phone. |
| `/llms.txt` | Short description and links for AI tools. |
| `profiles.json` | The ONE place for social profile links. All empty now, so nothing shows. |
| `scripts/apply_profiles.py` | Puts the filled-in profiles into every footer and into `sameAs` on the home page. Refuses an address that is not https on that network's own domain. |
| `shots/*.webp` | Home screenshots in WebP, same pictures. 867 KB of JPEG becomes 292 KB of WebP. The JPEGs stay as the fallback. |

## Changed pages

| Page | Change |
|---|---|
| `/` (home) | Trips written into the raw HTML (was "Organizers are setting up their first trips" for crawlers). Trip links go to `/t/<id>/`. "Hiking by area" link row. "100+ mountains" is now the real count from the database, rounded down ("130+", in the app), and "See all 28 mountain guides". Organization markup: logo as ImageObject, foundingDate 2026, address Bacolod City PH, sameAs (App Store now, socials later). App markup: name "Trekly: Hiking Philippines", TravelApplication, installUrl. Nav "For organizers" goes to `/organizers/`; footer adds For organizers and About. Screenshots use `<picture>` with WebP. |
| `/trips/` | Direct trip links; ended trip gone, newest trip (Laiban Trilogy) in; description no longer promises prices. FAQ markup. |
| `/mountains/` | Description no longer cut off at "Mindan". FAQ markup where there are questions. |
| 28 mountain pages, 9 area pages, 5 guides, `/guides/` | FAQ markup from the visible questions; nav and footer links; "What is Trekly?" goes to `/about/`. Trip lists on area pages and Mt. Talinis use direct links. |
| 4 open trip pages `/t/…/` | Event markup fixed: Person for individual organizers, no offers (prices are not shown), addressLocality and geo, plain-sentence description instead of the capitals inclusions text. Specific meta description ("Mt. Talinis hike on Fri 26 Feb 2027 with Sanie: 3 days, 2 nights, meet-up Bacolod Lagoon, 70 slots left. Join on Trekly."). Smart banner with `app-argument=trekly://trip/<id>`. Links to the mountain page and area pages. |
| `/t/3020c51f/` (ended) | Nav and footer links only. Still noindex. |
| `sitemap.xml` | Adds `/organizers/` and `/about/`. |
| `config.js` | `ga4: ""` placeholder with a note. Analytics stay off until the owner pastes a real ID. |
| `analytics.js` | Also counts clicks to trip pages (`trip_page_click`), once GA4 is on. |
| `trips.js` | Supports a short list (`data-limit`, used on `/organizers/`); lower-case trip ids. |

## Scripts

- `scripts/build_trip_pages.py`: the trip fixes above, plus it now refreshes the trip lists in `/trips/`, area pages, mountain pages, `/organizers/` and the home page every hour. A page is only rewritten when its list changed.
- `.github/workflows/trip-pages.yml`: commits those list pages as well as `t/`.
- Generator (`~/Trekly-seo-gen/scripts/seo/`): `generate_pages.py`, new `site_pages.py`, `check_pages.py` (markup policy: Event on trip pages only, FAQPage only when it matches the page word for word; now also checks trip pages), `copy_to_site.sh` (copies the new pages, llms.txt and WebP files, then runs `apply_profiles.py`).

## Not changed, for the owner

- The Terms in `privacy.html` still say a 5% booking fee will apply once in-app payments start (no month given). That is legal text, so I left it. Say if you want it reworded to the new fee line.
- The `claude/seo-aeo-pass` branch's social tags on support, privacy and delete-account were not ported (they are hand-made pages, not generator pages).
- Three home mountain cards (Guiting-Guiting, Hibok-Hibok, Maculot) still open the app, because those mountains have no page yet.

## Checks run

- `check_pages.py` on the generator output and on this folder: 52 pages, 55 sitemap URLs, no problems. All JSON-LD parses.
- Local server: all 55 sitemap URLs (main and trip sitemaps), `/llms.txt` and a WebP file return 200.
- Browser: home list refreshes live with `/t/` links, WebP loads, no console errors.
- `build_trip_pages.py` run twice: the second run writes nothing.
