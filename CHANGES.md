# Website changes for review (2026-12-28, part 3 on 2026-12-29)

Branch `claude/seo-30day` in `~/trekly-site-seo`. Based on d1701b3; live main d9d9277 was merged in on 2026-12-29 (commit 0212758), so it merges into main without conflicts today. Not pushed, not published.
Generator branch `claude/seo-30day-gen` in `~/Trekly-seo-gen`, from claude/organic-discovery 91c58a3 (part 3 is commit 3cb214c).
Every page is made by the generator or the trip builder, so it survives the next rebuild.

# Part 3: full audit implementation (2026-12-29)

## Counts

215 pages checked (88 noindex), 130 sitemap URLs (was 206 and 121). New: /trails/, /hiking/, /hiking/near-bacolod/, /o/ and 5 organizer pages. 2 province hubs became indexed because they now carry 5+ trails (24 hubs noindex, was 26).

## New pages

- `/o/` and `/o/<name>/`, built hourly by `scripts/build_trip_pages.py`: one page per organizer with a trip on Trekly (open, full or finished). Shows only what the organizer published on their Trekly profile (name or organization name, bio, trip types, experience, Facebook link if they gave one) plus their open trips, Trekly ID check and counts from `organizer_trust()`. Phone numbers, emails and links typed into a bio are removed. Never an ID, phone, document or anything private. Indexed only when the ID check is done and a trip is open to join; listed in `/o/sitemap.xml`. ProfilePage + Person/Organization + BreadcrumbList markup. Pages of organizers who no longer have a trip are deleted on the next run. Today: Sanie, Maw, Stephanie Candido (indexed), Harmony Escape, Jorel Dizon (noindex, no open trip).
- `/trails/`: all 79 trails that have a distance and jump-off point, by island group, with gain, typical time and jump-off.
- `/hiking/`: the index of every area, city, region and province page plus trails, trips, organizers and guides. Hub breadcrumbs now go Trekly / Hiking / ..., matching the URL.
- `/hiking/near-bacolod/`: every difficulty within 150 km of Bacolod City Hall, Negros first, then Panay and Guimaras "across the strait", with closures, trails, trips and organizers.

## Changed

- Answer to "What is Trekly?": one text (`site_pages.WHAT_IS`) used word for word on the home page FAQ, /about/ and llms.txt. check_pages fails if a copy drifts. Same for the fee line.
- Home hero lede says it in one line: "The hiking platform for the Philippines. Find trails on 130+ mountains, join upcoming hikes and hiking groups, and record your climbs. Organizers publish their trips here for free." Second link "See upcoming hikes", and a new "Organizers: publish your trips" link. Hero numbers are counted from data on each generate (16 regions, 60 rated 1 to 3; the old "18 regions" and "45" were not what the data says).
- "Reserve a slot" wording replaced with the app's "Request to join" on every page, guide, FAQ and trip page.
- Area, province and region pages: a trail table and "Organizers who post trips in X" links. Mountain pages: organizer links when an organizer has posted a trip there. Negros title now says "mountains, trails and upcoming trips".
- Trip builder: a multi-day trip whose first day has passed is "started" (closed to joining, noindex, not listed, no Event), like "ended". Trip pages link the organizer page; Event organizer has a url. The address in trip markup no longer uses the town the organizer typed when the mountain has coordinates (Mount Daat was marked "Bacolod City").
- Share tags (og:title, og:description, og:image, twitter:card), description and canonical added to support, privacy, delete-account, 404 and /app/. `index.html` links in privacy and open.html now go to `/`; home links to `/privacy` and `/support` without `.html`.
- Security: a meta Content-Security-Policy on every built page and the hand-made pages (self, Supabase, Fontshare fonts, Google Analytics only; object-src none, base-uri self, form-action self). Tested: Supabase calls work, other hosts are blocked, no console errors. GitHub Pages cannot send real headers; HSTS, X-Frame-Options/frame-ancestors, X-Content-Type-Options and Permissions-Policy need a proxy such as Cloudflare in front of the site.
- robots.txt explains why private pages use noindex, not Disallow, and lists /o/sitemap.xml via the index.
- Analytics (`analytics.js`): new `join_intent_click` ("Open this trip in Trekly"), `trip_view` (with state), `organizer_page_view`; trip_id on every trip-page event. `outbound_click` removed because GA4 enhanced measurement already counts outbound clicks (no double counting). Advertising features off; nothing loads when the browser sends Global Privacy Control or Do Not Track.
- check_pages: share tags on every page, heading order, fee line wording, the What-is answer, organizer pages and their sitemap.
- Workflow commits `o/` too.

## For the owner

- Tell organizers that each one with a trip now gets a public page on treklytrail.com built from their public profile. There is no opt-out switch yet; adding one is a database change (a column on guide_profiles and a check in the builder), not done here.
- Data: Mt. Pulag's description says 2,926 m, its elevation field says 2,928 m. Pick one in the admin.
- The five wrong-province descriptions and the 62 thin records below still stand.
- Search Console: verify the domain with a DNS TXT record (Domain property), then submit `https://treklytrail.com/sitemap.xml`. Needs the domain registrar login.
- GA4: paste the measurement ID into `config.js` (`ga4: "G-..."`). The organizer website (/organizer/, organizer-web repo) has no analytics of its own, so finished organizer sign-ups are counted in the admin.

## Checks run (part 3)

- Generator check_pages: 205 pages (86 noindex), 122 sitemap URLs, no problems. Site check_pages: 215 pages (88 noindex), 130 sitemap URLs, no problems.
- Trip builder run twice after the copy and after merging main: 0 files rewritten on the second run.
- Local server: all 130 sitemap URLs plus 12 extra pages returned 200 (extensionless /support, /privacy, /delete-account only work on GitHub Pages).
- Browser, desktop and 375 px mobile: home, a trip page, an organizer page, near-Bacolod, /trails/; no console errors, no sideways scroll, trips load on the home page. Home LCP 324 ms, CLS 0; Mt. Pulag page CLS 0.013, 24 KB HTML.
- validator.schema.org: trip page (Event, BreadcrumbList), organizer page (ProfilePage), mountain page (TouristAttraction/Mountain, WebPage, FAQPage), home (Organization, WebSite, MobileApplication): 0 errors, 0 warnings.
- Google Rich Results Test (code): trip Event eligible, 1 valid item; optional "offers" (prices hidden on purpose) and "performer" missing.

# Part 2: days 31 to 90

## Counts

| | Before | Now |
|---|---|---|
| Mountain pages | 28 | 131 (every approved mountain): 69 indexed, 62 noindex |
| Area pages | 9 | 11 curated + 39 province and region hubs (13 indexed, 26 noindex) + 4 "beginner mountains near" city pages |
| Guides | 5 | 8 |
| Organizer pages | 1 | 3 |
| URLs in the sitemaps | 55 | 121 (117 generated + 4 open trips) |
| Pages checked by `check_pages.py` | 52 | 206, no problems |

## New pages

| Path | What it is |
|---|---|
| `/mountains/<slug>/` x 103 new | A page for every approved mountain. Thin records (short description and no full trail) or records that contradict themselves get a useful page with `noindex`, kept out of the sitemap. Each page now has: the closest mountains by distance (with km), more in the same province, similar difficulty in the same island group, best season with an FAQ, and links to its province, region and area pages. Very short descriptions (under 60 characters) are replaced by a plain sentence from the data, because too many were wrong. |
| `/hiking/<province>/`, `/hiking/<region>/` x 39 | Province hubs (2 or more mountains) and region hubs (3 or more). Indexed only when 3 or more of their mountains are indexed. Regions use one spelling ("Western Visayas", not "Region VI (Western Visayas)"). Curated areas link down to them, and hubs link up. |
| `/hiking/beginner-mountains-near-manila/`, `-cebu/`, `-bacolod/`, `-davao/` | Mountains rated 1 to 3 of 9 within 150 km of city hall, closest first, from the data. Straight-line km, says so, and marks mountains "on another island". Manila 31, Bacolod 13, Cebu 5, Davao 3. Also a "difficulty 4" step up and trips to those mountains. |
| `/guides/join-a-hiking-trip/` | How to join a hiking trip: where to find one (including other sites such as Sama), what to check, how Request to join works (48 hours), paying the organizer directly, the fee line. |
| `/guides/best-time-to-hike-philippines/` | PAGASA seasons (rainy June to November, dry December to May, cool and hot dry) and typhoon numbers (about 20 a year, peak July to October), plus counts from Trekly's best-season data. Sources: two PAGASA pages. |
| `/guides/hiking-permits-philippines/` | Who sets the rules (NIPAS law RA 7586 and E-NIPAS RA 11038, management boards, towns), what you may be asked for, counts and examples from Trekly's permit data. Sources: the two laws on Lawphil. |
| `/organizers/list-your-trips/` | "List your hiking trips for free": four steps, review and the 3-trip rule, join requests, Price on request, 3 live trip pages as samples. |
| `/organizers/verification/` | "How Trekly verifies organizers": what organizers send, who sees the ID, yearly renewal, what the tick does and does not mean, what hikers should still check. |
| `sitemap-pages.xml`, `sitemap-mountains.xml`, `sitemap-areas.xml`, `sitemap-guides.xml` | One sitemap per kind of page, each with lastmod. `sitemap.xml` is now an index of these plus `/t/sitemap.xml`. |
| `scripts/build_cards.py` | Share pictures for mountain pages (`/cards/m/<slug>.png`, 1200 x 630, same design as the trip cards). Drawn by the hourly workflow, which has Pillow and the Satoshi font; until the first run, pages keep the general share picture. Tested in a scratch copy. |

## Changed

| Page or file | Change |
|---|---|
| `/guides/hiking-apps-philippines/` | Adds Strava, Wikiloc and Sama. Says plainly that Sama listed 71 open trips on 27 December against Trekly's 4, and that Trekly is not the right pick if you want many trips or to pay online. New FAQ: where to book a trip online. |
| `/guides/what-to-bring-hiking/` | Title says "day and overnight checklist" (it already covered both). |
| `/organizers/` | Verification and posting sections shortened, with links to the two new pages. Prices moved to list-your-trips. |
| `/mountains/` | Lists all 131 by region, highest first, with links to every region and province hub. ItemList markup holds only indexed pages. |
| `/hiking/beginner-friendly/` | All beginner-rated mountains (indexed first), plus links to the four city pages. |
| `/` (home) | The 8 mountain cards open the mountain's page here instead of the app. "See all 131 mountain guides". Preloads the first screenshot (faster first paint). Android sign-up sends an event for analytics. |
| Trip pages `/t/…/` | BreadcrumbList markup. Fixed `endDate`, which a code comment had swallowed in part 1. |
| `support`, `privacy`, `delete-account` | BreadcrumbList markup. |
| `404.html` | Adds "Find a mountain" and links to trips, beginner hikes, guides and organizers. Font no longer blocks the first paint. |
| `robots.txt` | Points only at the sitemap index (which includes the trip sitemap). |
| `analytics.js` | Seven events once a GA4 ID is set: adds `android_notify_signup`, `faq_open`, `outbound_click`. Still off until the ID is filled in. |
| `scripts/build_trip_pages.py` | Refreshes trip lists in `/organizers/` sub pages too. |
| `.github/workflows/trip-pages.yml` | Runs `build_cards.py` and commits `cards/`. |
| Trip lists | The generator now writes the same "N slots left" text as the hourly builder, so publishing doesn't churn files. |

## For the owner: data to fix in the admin

- Five mountain descriptions name the wrong province. Their pages leave the description out and stay noindex until fixed: Mount Atok ("Misamis Oriental", record says Benguet), Mount Piapayungan ("Bukidnon", record Lanao del Sur), Mount Sinaka ("North Cotabato", record Davao City), Mount Nacolod ("Cebu", record Southern Leyte), Mount Anacuao ("Cagayan", record Aurora). List in `scripts/seo/areas.py` (DESC_PLACE); remove a name once fixed.
- 62 mountains are noindex because the record is thin. Each one needs a description of 120+ characters or one trail with distance and jump-off point. The list with reasons is in `~/Trekly-seo-gen/scripts/seo/last-run.txt` after each run. Pages turn indexed by themselves on the next generate.

# Part 1: 30-day fixes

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
- (Fixed in part 2: all eight home mountain cards now open the mountain's page on this site.)

## Checks run (part 2)

- `check_pages.py` on the generator output (202 pages, 117 sitemap URLs) and on this folder (206 pages, 121 sitemap URLs): no problems. Every JSON-LD block parses, every FAQPage matches the visible questions, every noindex page is out of the sitemap and every other page is in it.
- Local server: all 126 sitemap entries (the index, 4 child sitemaps, `/t/sitemap.xml` and every URL in them) return 200, plus `/llms.txt`, `/robots.txt`, `/404.html` and two noindex pages.
- Browser: thin mountain page, Bacolod city page, 404 page and home look right; home cards link to mountain pages; no console errors; layout shift 0.001.
- `build_trip_pages.py` right after copying: writes nothing.

## Checks run (part 1)

- `check_pages.py` on the generator output and on this folder: 52 pages, 55 sitemap URLs, no problems. All JSON-LD parses.
- Local server: all 55 sitemap URLs (main and trip sitemaps), `/llms.txt` and a WebP file return 200.
- Browser: home list refreshes live with `/t/` links, WebP loads, no console errors.
- `build_trip_pages.py` run twice: the second run writes nothing.
