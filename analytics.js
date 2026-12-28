// Trekly site analytics. Does nothing until a GA4 measurement ID is set in config.js:
//   window.TREKLY = { url: "...", anonKey: "...", ga4: "G-XXXXXXXXXX" };
// With an ID it loads Google Analytics 4 and records these events:
//   app_download_click  any link to /app/ (every "Download on the App Store" button); param link_source = the ?src= tag
//   organizer_site_click any link to /organizer/ (organizer sign-up or login)
//   open_in_app_click   any link to /open.html (open a mountain or trip in the app)
//   trip_page_click     any link to a trip's own page (/t/...); param link_target = the trip's short id
//   android_notify_signup the home page's Android email form succeeded; param already_listed = true for a repeat
//   join_intent_click   "Open this trip in Trekly" on a trip page (the step before "Request to join" in the app); param trip_id
//   trip_view           a trip page was opened; params trip_id, trip_state (open, full, started, ended, gone)
//   organizer_page_view an organizer's page (/o/<name>/) was opened; param organizer = the page's address
//   faq_open            a question opened in the home page's FAQ; param question = its text (first 100 characters)
// Every event on a trip page also carries trip_id. Links to other websites are not tracked here: GA4's enhanced
// measurement already records them as "click" events (outbound=true), and tracking them twice would double count.
// Event names match marketing/seo/monthly-seo-checklist.md in the app repo. Mark android_notify_signup,
// organizer_site_click, app_download_click and join_intent_click as key events in GA4.
// Privacy: no advertising features (Google signals and ad personalization off, ad consent denied), and nothing loads
// when the browser sends Global Privacy Control or Do Not Track. The privacy policy says the website uses Google
// Analytics (site commit 0540757).
(function () {
  var id = (window.TREKLY || {}).ga4;
  if (!id || !/^G-[A-Z0-9]+$/.test(id)) return;
  if (navigator.globalPrivacyControl === true || navigator.doNotTrack === '1' || window.doNotTrack === '1') return;
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
  document.head.appendChild(s);
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag('consent', 'default', { analytics_storage: 'granted', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' });
  window.gtag('js', new Date());
  window.gtag('config', id, { allow_google_signals: false, allow_ad_personalization_signals: false });
  var trip = (location.pathname.match(/^\/t\/([0-9a-f]{8})\/?$/) || [])[1];
  var extra = function (o) { if (trip) o.trip_id = trip; o.page_path = location.pathname; return o; };
  if (trip) {
    var st = document.querySelector('[data-trip]');
    window.gtag('event', 'trip_view', extra({ trip_state: st ? st.getAttribute('data-state') : 'ended' }));
  } else if (/^\/o\/[^/]+\/$/.test(location.pathname)) {
    window.gtag('event', 'organizer_page_view', { organizer: location.pathname.split('/')[2], page_path: location.pathname });
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    var u;
    try { u = new URL(a.href, location.href); } catch (err) { return; }
    if (u.protocol === 'trekly:') {
      if (trip) window.gtag('event', 'join_intent_click', extra({ transport_type: 'beacon' }));
      return;
    }
    if (u.origin !== location.origin) return;
    if (u.pathname === '/app/' || u.pathname === '/app') {
      window.gtag('event', 'app_download_click', extra({ link_source: u.searchParams.get('src') || 'site', transport_type: 'beacon' }));
    } else if (u.pathname === '/organizer/' || u.pathname === '/organizer') {
      window.gtag('event', 'organizer_site_click', extra({ transport_type: 'beacon' }));
    } else if (/^\/t\/[0-9a-f]{8}\/?$/.test(u.pathname)) {
      window.gtag('event', 'trip_page_click', { link_target: u.pathname.split('/')[2], page_path: location.pathname, transport_type: 'beacon' });
    } else if (u.pathname === '/open.html') {
      window.gtag('event', 'open_in_app_click', extra({ link_target: (u.searchParams.get('to') || '').split('/')[0], transport_type: 'beacon' }));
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
