// Trekly site analytics. Does nothing until a GA4 measurement ID is set in config.js:
//   window.TREKLY = { url: "...", anonKey: "...", ga4: "G-XXXXXXXXXX" };
// With an ID it loads Google Analytics 4 and records three events:
//   app_download_click  any link to /app/ (every "Download on the App Store" button); param link_source = the ?src= tag
//   organizer_site_click any link to /organizer/ (organizer sign-up or login)
//   open_in_app_click   any link to /open.html (open a mountain or trip in the app)
//   trip_page_click     any link to a trip's own page (/t/...); param link_target = the trip's short id
// The privacy policy already says the website uses Google Analytics (site commit 0540757).
(function () {
  var id = (window.TREKLY || {}).ga4;
  if (!id || !/^G-[A-Z0-9]+$/.test(id)) return;
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
  document.head.appendChild(s);
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag('js', new Date());
  window.gtag('config', id, { anonymize_ip: true });
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    var u;
    try { u = new URL(a.href, location.href); } catch (err) { return; }
    if (u.origin !== location.origin) return;
    if (u.pathname === '/app/' || u.pathname === '/app') {
      window.gtag('event', 'app_download_click', { link_source: u.searchParams.get('src') || 'site', page_path: location.pathname, transport_type: 'beacon' });
    } else if (u.pathname === '/organizer/' || u.pathname === '/organizer') {
      window.gtag('event', 'organizer_site_click', { page_path: location.pathname, transport_type: 'beacon' });
    } else if (/^\/t\/[0-9a-f]{8}\/?$/.test(u.pathname)) {
      window.gtag('event', 'trip_page_click', { link_target: u.pathname.split('/')[2], page_path: location.pathname, transport_type: 'beacon' });
    } else if (u.pathname === '/open.html') {
      window.gtag('event', 'open_in_app_click', { link_target: (u.searchParams.get('to') || '').split('/')[0], page_path: location.pathname, transport_type: 'beacon' });
    }
  }, true);
})();
