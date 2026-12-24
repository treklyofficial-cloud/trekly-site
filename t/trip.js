// Trip pages (/t/<first 8 characters of the trip id>/). Three jobs:
//  1. Show the buttons that fit the visitor's device (iPhone, Android, computer). Without this script all show.
//  2. Refresh "slots left" from Trekly, and say so if the trip has been withdrawn since the page was built.
//  3. On the site's "not found" page: a trip whose page has not been built yet is looked up and shown here.
// Only public data is read, with the public key in config.js (the same one the trips list uses).
(function () {
  var cfg = window.TREKLY || {};
  var ua = navigator.userAgent || '';
  var os = /Android/i.test(ua) ? 'android' : (/iPhone|iPad|iPod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) ? 'ios' : 'desktop';
  document.documentElement.setAttribute('data-os', os);

  // Keep the visitor's source tag: a link shared as /t/ab12cd34/?src=org_share makes the download link trip_org_share.
  var from = (new URLSearchParams(location.search).get('src') || '').replace(/[^a-z0-9_]/gi, '').slice(0, 24);
  function tagLinks(root) {
    if (!from) return;
    [].forEach.call(root.querySelectorAll('a[data-app]'), function (a) { a.setAttribute('href', '/app/?src=trip_' + from); });
    [].forEach.call(root.querySelectorAll('a[data-android]'), function (a) { a.setAttribute('href', '/?src=trip_' + from + '#android'); });
  }
  function count(name, params) { if (window.gtag) window.gtag('event', name, params || {}); }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[data-open]');
    if (a) count('open_in_app_click', { link_target: 'trip', page_path: location.pathname, transport_type: 'beacon' });
  }, true);

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function get(path) {
    if (!cfg.url || !cfg.anonKey || !window.fetch) return Promise.resolve(null);
    return fetch(cfg.url + '/rest/v1/' + path, { headers: { apikey: cfg.anonKey, Authorization: 'Bearer ' + cfg.anonKey } })
      .then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
  }
  var today = new Date(Date.now() + 288e5).toISOString().slice(0, 10); // today in the Philippines
  var M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], D = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  function niceDate(iso) { var p = iso.split('-'), d = new Date(Date.UTC(+p[0], p[1] - 1, +p[2])); return D[d.getUTCDay()] + ' ' + (+p[2]) + ' ' + M[p[1] - 1] + ' ' + p[0]; }
  function length(t) {
    if (t.return_date && t.return_date > t.hike_date) {
      var d = Math.round((Date.parse(t.return_date) - Date.parse(t.hike_date)) / 864e5) + 1;
      return d + ' days, ' + (d - 1) + (d === 2 ? ' night' : ' nights');
    }
    return t.is_overnight ? 'Overnight' : 'Day hike';
  }
  function slots(t) {
    var left = t.max_group_size ? Math.max(0, t.max_group_size - (t.booked_count || 0)) : null;
    return t.status === 'full' || left === 0 ? 'Full' : left === null ? 'Open' : left + (left === 1 ? ' slot left' : ' slots left');
  }

  // 1 and 2: a built trip page.
  var page = document.querySelector('[data-trip]');
  if (page) {
    tagLinks(page);
    count('trip_page_view', { trip_state: page.getAttribute('data-state') || '', link_source: from || 'direct' });
    var id = page.getAttribute('data-trip');
    if (page.getAttribute('data-state') !== 'ended' && /^[0-9a-f-]{36}$/i.test(id)) {
      get('hike_listings?select=id,status,hike_date,return_date,max_group_size,booked_count&id=eq.' + id).then(function (rows) {
        if (!Array.isArray(rows)) return;                       // Trekly could not be reached: keep the page as built
        var t = rows[0], live = page.querySelector('[data-live]'), gone = page.querySelector('[data-gone]');
        if (!t || (t.status !== 'published' && t.status !== 'full') || (t.return_date || t.hike_date) < today) {
          if (live) live.style.display = 'none';
          if (gone) { gone.style.display = 'block'; if (t) gone.querySelector('p').textContent = 'This trip has ended.'; }
          return;
        }
        var s = page.querySelector('[data-slots]');
        if (s) s.textContent = slots(t);
      });
    }
    return;
  }

  // 3: the "not found" page, for a trip address whose page is not built yet.
  var m = /^\/t\/([0-9a-f]{8})\/?$/i.exec(location.pathname), box = document.querySelector('[data-trip-fallback]');
  if (!m || !box) return;
  var p8 = m[1].toLowerCase();
  get('hike_listings?select=id,guide_id,title,mountain_name,destination_name,province,hike_date,return_date,is_overnight,meeting_location,status,max_group_size,booked_count' +
      '&id=gte.' + p8 + '-0000-0000-0000-000000000000&id=lte.' + p8 + '-ffff-ffff-ffff-ffffffffffff&limit=1').then(function (rows) {
    var t = Array.isArray(rows) ? rows[0] : null;
    if (!t || (t.status !== 'published' && t.status !== 'full') || (t.return_date || t.hike_date) < today) return; // stays "not found"
    return (t.guide_id ? get('guide_profiles?select=display_name,organization_name&id=eq.' + t.guide_id) : Promise.resolve(null)).then(function (g) {
      var org = g && g[0] ? (g[0].organization_name || g[0].display_name || '').trim() : '';
      if (/\btest\b/i.test(org)) return;
      var place = t.mountain_name || t.destination_name || t.title || 'Hiking trip';
      document.title = place + ' · ' + niceDate(t.hike_date) + ' | Trekly';
      box.innerHTML =
        '<h1>' + esc(place) + '</h1>' +
        '<p>' + esc([niceDate(t.hike_date), length(t), t.province].filter(Boolean).join(' · ')) + '</p>' +
        (org ? '<p>Organized by <b>' + esc(org) + '</b></p>' : '') +
        '<p>' + esc(slots(t)) + (t.meeting_location ? ' · Meet-up: ' + esc(t.meeting_location) : '') + '</p>' +
        '<a class="btn main" data-for="ios" data-open href="trekly://trip/' + esc(t.id) + '">Open this trip in Trekly</a>' +
        '<a class="btn" data-for="ios desktop" data-app href="/app/?src=trip_page">Get Trekly on the App Store</a>' +
        '<a class="btn" data-for="android" data-android href="/?src=trip_page#android">Tell me when Trekly is on Android</a>' +
        '<a class="btn" href="/trips/">See all trips</a>';
      tagLinks(box);
      count('trip_page_view', { trip_state: 'not_built', link_source: from || 'direct' });
    });
  });
})();
