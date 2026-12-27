// Trekly site analytics. Does nothing until a GA4 measurement ID is set in config.js:
//   window.TREKLY = { url: "...", anonKey: "...", ga4: "G-XXXXXXXXXX" };
// With an ID it loads Google Analytics 4 and records these events:
//   app_download_click  any link to /app/ (every "Download on the App Store" button); param link_source = the ?src= tag
//   organizer_site_click any link to /organizer/ (organizer sign-up or login)
//   open_in_app_click   any link to /open.html (open a mountain or trip in the app)
//   trip_page_click     any link to a trip's own page (/t/...); param link_target = the trip's short id
//   android_notify_signup the home page's Android email form succeeded; param already_listed = true for a repeat
//   faq_open            a question opened in the home page's FAQ; param question = its text (first 100 characters)
//   outbound_click      a link to another website; param link_domain = its host (mailto and tel links are not counted)
// Event names match marketing/seo/monthly-seo-checklist.md in the app repo. Mark android_notify_signup and
// organizer_site_click as key events in GA4.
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
    if (u.origin !== location.origin) {
      if (/^https?:$/.test(u.protocol)) window.gtag('event', 'outbound_click', { link_domain: u.hostname, page_path: location.pathname, transport_type: 'beacon' });
      return;
    }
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
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.qa button[aria-expanded]');
    if (!b) return;
    setTimeout(function () {   // after the page's own handler has opened or closed it
      if (b.getAttribute('aria-expanded') === 'true') window.gtag('event', 'faq_open', { question: b.textContent.trim().slice(0, 100), page_path: location.pathname });
    }, 0);
  });
  document.addEventListener('trekly:android-signup', function (e) {
    window.gtag('event', 'android_notify_signup', { already_listed: !!(e.detail && e.detail.again), page_path: location.pathname });
  });
})();
