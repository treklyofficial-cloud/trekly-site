// Adds a FAQPage node to each page's JSON-LD @graph, built only from the questions the page
// visibly shows in <dl class="faq"> (<dt> question, <dd> answer). Idempotent: an existing
// FAQPage node is replaced. Rerun after regenerating mountain, area or guide pages.
// Run: node scripts/add-faq-schema.mjs
import fs from 'node:fs';
import path from 'node:path';
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const files = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    if (e.name.startsWith('.') || e.name === 'scripts' || e.name === 'node_modules') continue;
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p); else if (e.name.endsWith('.html')) files.push(p);
  }
})(root);
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', rsquo: '’', lsquo: '‘', ldquo: '“', rdquo: '”', mdash: '—', ndash: '–', hellip: '…' };
const text = (h) => h.replace(/<[^>]+>/g, '')
  .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n))
  .replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
  .replace(/&([a-z]+);/gi, (m, n) => ENT[n.toLowerCase()] ?? m)
  .replace(/\s+/g, ' ').trim();
let changed = 0;
for (const f of files) {
  let h = fs.readFileSync(f, 'utf8');
  if (/name=["']robots["'][^>]+noindex/i.test(h)) continue;
  const qa = [];
  for (const dl of h.matchAll(/<dl class="faq">([\s\S]*?)<\/dl>/g)) {
    for (const m of dl[1].matchAll(/<dt>([\s\S]*?)<\/dt>\s*<dd>([\s\S]*?)<\/dd>/g)) {
      qa.push({ '@type': 'Question', name: text(m[1]), acceptedAnswer: { '@type': 'Answer', text: text(m[2]) } });
    }
  }
  if (!qa.length) continue;
  const re = /(<script type="application\/ld\+json">)([\s\S]*?)(<\/script>)/;
  const m = h.match(re);
  if (!m) { console.warn('no JSON-LD block, skipped', f); continue; }
  const data = JSON.parse(m[2]);
  if (!Array.isArray(data['@graph'])) { console.warn('JSON-LD has no @graph, skipped', f); continue; }
  const pageNode = data['@graph'].find((n) => n.url || n.mainEntityOfPage) || {};
  const url = pageNode.url || pageNode.mainEntityOfPage || pageNode['@id'];
  data['@graph'] = data['@graph'].filter((n) => n['@type'] !== 'FAQPage');
  data['@graph'].push({ '@type': 'FAQPage', '@id': String(url).replace(/#.*$/, '') + '#faq', mainEntity: qa });
  const json = JSON.stringify(data, null, 0).replace(/</g, '\\u003c');
  h = h.replace(re, (_, a, __, c) => a + json + c);
  fs.writeFileSync(f, h);
  changed++;
  console.log(path.relative(root, f), qa.length, 'questions');
}
console.log(changed, 'pages updated');
