// SEO check for the static site. Run: node scripts/seo-check.mjs
import fs from 'node:fs';
import path from 'node:path';
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const SITE = 'https://treklytrail.com';
const files = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    if (e.name.startsWith('.') || e.name === 'node_modules' || e.name === 'scripts') continue;
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p); else if (e.name.endsWith('.html')) files.push(p);
  }
})(root);
const sitemap = fs.readFileSync(path.join(root, 'sitemap.xml'), 'utf8');
const inSitemap = new Set([...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]));
const problems = [];
const titles = new Map(), descs = new Map();
const exists = (rel) => {
  const p = path.join(root, decodeURIComponent(rel));
  if (fs.existsSync(p) && fs.statSync(p).isFile()) return true;
  if (fs.existsSync(path.join(p, 'index.html'))) return true;
  if (fs.existsSync(p + '.html')) return true;
  return false;
};
for (const f of files) {
  const rel = '/' + path.relative(root, f);
  const h = fs.readFileSync(f, 'utf8');
  const p = (m) => problems.push(`${rel}: ${m}`);
  const noindex = /<meta[^>]+name=["']robots["'][^>]+noindex/i.test(h);
  const redirect = /http-equiv=["']refresh/i.test(h);
  if (!/<html[^>]+lang=/i.test(h)) p('no lang');
  const t = h.match(/<title>([^<]*)<\/title>/i)?.[1]?.trim();
  if (!t) p('no title'); else { if (titles.has(t)) p(`duplicate title with ${titles.get(t)}`); titles.set(t, rel); }
  const d = h.match(/<meta[^>]+name=["']description["'][^>]+content=["']([^"']*)/i)?.[1];
  if (!noindex) {
    if (!d) p('no description'); else { if (descs.has(d)) p(`duplicate description with ${descs.get(d)}`); descs.set(d, rel); }
    const canon = h.match(/<link[^>]+rel=["']canonical["'][^>]+href=["']([^"']+)/i)?.[1];
    if (!canon) p('no canonical');
    else if (!inSitemap.has(canon)) p(`canonical ${canon} not in sitemap`);
    for (const tag of ['og:title', 'og:description', 'og:image', 'og:url', 'twitter:card']) {
      if (!new RegExp(`(property|name)=["']${tag}["']`, 'i').test(h)) p(`no ${tag}`);
    }
    const h1 = (h.match(/<h1[\s>]/gi) || []).length;
    if (h1 !== 1 && !redirect) p(`${h1} h1 tags`);
  }
  const ogi = h.match(/property=["']og:image["'][^>]+content=["']([^"']+)/i)?.[1];
  if (ogi && ogi.startsWith(SITE) && !exists(ogi.slice(SITE.length))) p(`og:image missing file ${ogi}`);
  for (const m of h.matchAll(/<script[^>]+type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi)) {
    try { JSON.parse(m[1]); } catch (e) { p('invalid JSON-LD: ' + e.message); }
  }
  for (const m of h.matchAll(/<img\b[^>]*>/gi)) if (!/\salt=/i.test(m[0])) p('img without alt: ' + m[0].slice(0, 80));
  for (const m of h.matchAll(/\shref=["']([^"'#?]+)[^"']*["']/gi)) {
    let u = m[1];
    if (/^(mailto:|tel:|javascript:|data:|sms:|trekly:)/i.test(u)) continue;
    if (/^https?:\/\//i.test(u)) { if (!u.startsWith(SITE)) continue; u = u.slice(SITE.length) || '/'; }
    if (u.includes('${') || u.includes('{{')) continue;
    const target = u.startsWith('/') ? u : path.posix.join(path.posix.dirname(rel), u);
    if (!exists(target)) p('broken link ' + m[1]);
  }
}
for (const loc of inSitemap) if (!exists(loc.slice(SITE.length) || '/')) problems.push(`sitemap: ${loc} has no file`);
console.log(problems.length ? problems.join('\n') : 'OK');
console.log(`${files.length} pages, ${problems.length} problems`);
process.exitCode = problems.length ? 1 : 0;
