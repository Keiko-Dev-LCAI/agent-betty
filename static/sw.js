const CACHE = "ab-20261225-13";
const SHELL = ["/css/app.css?v=20261225-13", "/css/motion.css?v=20261225-13", "/brand/lightchain-symbol.svg?v=20261225-13", "/js/boot-watch.js?v=20261225-13", "/js/boot.js?v=20261225-13", "/js/app.js?v=20261225-13", "/js/tour.js?v=20261225-13", "/js/payhold.js?v=20261225-13", "/js/actions.js?v=20261225-13", "/js/anchor.js?v=20261225-13", "/js/briefing.js?v=20261225-13", "/js/contacts.js?v=20261225-13", "/js/policies.js?v=20261225-13", "/js/messages.js?v=20261225-13", "/js/ask.js?v=20261225-13", "/js/calendar.js?v=20261225-13", "/js/calendar-math.js?v=20261225-13", "/js/clock.js?v=20261225-13", "/js/dates.js?v=20261225-13", "/js/addons.js?v=20261225-13", "/js/addons-page.js?v=20261225-13", "/js/settings-tabs.js?v=20261225-13", "/js/easy.js?v=20261225-13", "/js/letters.js?v=20261225-13", "/js/signin-hosts.js?v=20261225-13", "/js/autopay-queue.js?v=20261225-13", "/js/watchers.js?v=20261225-13", "/js/customize.js?v=20261225-13", "/js/reports.js?v=20261225-13", "/js/office.js?v=20261225-13", "/manifest.json?v=20261225-13", "/brand/betty-full.png?v=20261225-13", "/brand/betty-face.png?v=20261225-13", "/brand/logo.svg?v=20261225-13", "/icons/icon-192.png?v=20261225-13", "/icons/icon-maskable-512.png?v=20261225-13"];

self.addEventListener("install", (event) => {
  const requests = SHELL.map((url) => new Request(url, { cache: "reload" }));
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(requests)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))).then(() => self.clients.claim()));
});

function shellRequest(url) {
  return SHELL.includes(url.pathname + url.search);
}

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.origin !== location.origin) return;
  if (event.request.method !== "GET" || !shellRequest(url)) {
    event.respondWith(fetch(event.request));
    return;
  }
  const request = new Request(event.request, { cache: "no-cache" });
  event.respondWith((async () => {
    try {
      const response = await fetch(request);
      if (response.ok) {
        const copy = response.clone();
        await caches.open(CACHE).then((cache) => cache.put(event.request, copy)).catch(() => {});
      }
      return response;
    } catch {
      const cached = await caches.match(event.request);
      if (cached) return cached;
      throw new TypeError("offline");
    }
  })());
});

self.addEventListener("push", (event) => {
  let body = "Agent Betty: you have bills to check";
  try {
    const data = event.data ? event.data.json() : null;
    if (data && data.body && (data.kind === "security" || data.kind === "briefing" || data.kind === "reminder")) body = data.body;
  } catch { /* keep the generic line */ }
  event.waitUntil(self.registration.showNotification("Agent Betty", {
    body,
    icon: "/icons/icon-192.png?v=20261225-13",
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
    if (list[0]) return list[0].focus();
    return clients.openWindow("/");
  }));
});
