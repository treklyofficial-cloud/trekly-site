// Refreshes the upcoming-trip lists on /trips/, mountain and area pages. The list is already in the HTML (from the last
// time the pages were generated); this removes trips that have left, then swaps in today's published trips from Trekly.
// If Trekly can't be reached, the HTML list stays. Same design as trip_items() in scripts/seo/generate_pages.py.
(function () {
  // Keep the visitor's source tag: arriving at /trips/?src=tt_bio makes the download links tt_bio_trips, and so on.
  var from = (new URLSearchParams(location.search).get('src') || '').replace(/[^a-z0-9_]/gi, '').slice(0, 18);
  if (from) [].forEach.call(document.querySelectorAll('a[href^="/app/?src=web_"]'), function (a) {
    a.setAttribute('href', a.getAttribute('href').replace('src=web_', 'src=' + from + '_'));
  });

  var box = document.querySelector('[data-trips]');
  if (!box) return;
  var list = box.querySelector('.trips'), empty = box.querySelector('[data-trips-empty]'), note = box.querySelector('[data-trips-asof]');
  if (empty && empty.tagName === 'TEMPLATE') { // the message is only a template while there are trips
    var p = empty.content.firstElementChild.cloneNode(true); p.hidden = true; empty.replaceWith(p); empty = p;
  }
  var today = new Date(Date.now() + 288e5).toISOString().slice(0, 10); // today in the Philippines
  var M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function showEmpty() { var none = !list.children.length; list.hidden = none; if (note) note.hidden = none; if (empty) empty.hidden = !none; }
  [].slice.call(list.children).forEach(function (li) { if (li.getAttribute('data-trip-date') < today) li.remove(); });
  showEmpty();

  var cfg = window.TREKLY || {}, ids = (box.getAttribute('data-trips') || '').split(',').filter(Boolean), closed = {};
  var limit = parseInt(box.getAttribute('data-limit'), 10) || 60; // the organizers page shows only a few
  if (!cfg.url || !cfg.anonKey || !window.fetch) return;
  try { closed = JSON.parse(box.getAttribute('data-closed') || '{}'); } catch (e) { /* no notices */ }
  function length(t) {
    if (t.return_date && t.return_date > t.hike_date) {
      var d = Math.round((Date.parse(t.return_date) - Date.parse(t.hike_date)) / 864e5) + 1;
      return d + ' days, ' + (d - 1) + (d === 2 ? ' night' : ' nights');
    }
    return t.is_overnight ? 'Overnight' : 'Day hike';
  }
  var q = '/rest/v1/hike_listings?select=id,title,mountain_id,extra_mountain_ids,mountain_name,province,hike_date,return_date,is_overnight,max_group_size,booked_count' +
    '&status=eq.published&hike_date=gte.' + today + '&order=hike_date.asc&limit=' + limit +
    (ids.length ? '&or=(mountain_id.in.(' + ids.join(',') + '),extra_mountain_ids.ov.{' + ids.join(',') + '})' : '');
  fetch(cfg.url + q, { headers: { apikey: cfg.anonKey, Authorization: 'Bearer ' + cfg.anonKey } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (trips) {
    if (!Array.isArray(trips)) return;
    list.innerHTML = trips.map(function (t) {
      var d = t.hike_date.split('-'), left = t.max_group_size ? Math.max(0, t.max_group_size - (t.booked_count || 0)) : null;
      var warn = [t.mountain_id].concat(t.extra_mountain_ids || []).some(function (id) { return closed[id]; });
      return '<li data-trip-date="' + esc(t.hike_date) + '"><a href="/t/' + esc(String(t.id).slice(0, 8).toLowerCase()) + '/"><div class="d"><b>' + (+d[2]) + '</b><span>' + M[d[1] - 1] + ' ' + d[0] + '</span></div>' +
        '<div class="t"><b>' + esc(t.mountain_name || t.title) + '</b><span>' + esc([t.province, length(t)].filter(Boolean).join(', ')) + '</span>' +
        (warn ? '<span class="tag">Trail closure reported. Ask the organizer first.</span>' : '') + '</div>' +
        // No prices in trip lists (owner, 2026-12-23): the price is on the trip page in the app, next to what it covers.
        '<div class="p"><span>' + (left === null ? 'Open for details' : left === 0 ? 'Full' : left + (left === 1 ? ' slot left' : ' slots left')) + '</span></div></a></li>';
    }).join('');
    showEmpty();
    if (note) note.textContent = 'Live from Trekly. Open a trip for its full details.';
  }).catch(function () { /* keep the list that is in the page */ });
})();
