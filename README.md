# Trekly website

One page (`index.html`) with the "Notify me at launch" sign-up. Sign-ups go to Supabase
(`join_launch_list`) and show in the app under Admin → Growth → Launch list.

- `config.js` holds the public Supabase URL and anon key (safe to publish; it can only call
  `join_launch_list`). It's generated from the app's `.env` and is not committed to git.
- `privacy.html` is a copy of `legal/index.html`.
- Track where people came from with `?src=`, e.g. `https://treklytrail.com/?src=fb` or `?src=ig`.

## Publish (GitHub Pages, same as JSPH)
1. Create a public repo, e.g. `trekly-site`, and upload everything in this folder (including config.js).
2. Settings → Pages → Deploy from branch → main / root.
3. The domain is `treklytrail.com` (the `CNAME` file is already here). In Namecheap → Advanced DNS:
   4 A records `@` → 185.199.108.153 / .109.153 / .110.153 / .111.153, and CNAME `www` →
   `treklyofficial-cloud.github.io.` Then in GitHub Pages set Custom domain = treklytrail.com
   and tick Enforce HTTPS once it's offered.
