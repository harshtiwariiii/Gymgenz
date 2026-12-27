/* GymFlow service worker.
 * - Never caches the API or any signed-in page: member data stays off the device's cache.
 *   The one exception is the member's own QR card, which the app keeps in localStorage.
 * - Caches hashed build files (/_next/static) and icons, which never change at a URL.
 * - When a page can't load because the network is down, shows /offline.html.
 * Bump VERSION to drop old caches.
 */
const VERSION = "gymflow-v4"; // v4: the member's QR card on the offline page
const PRECACHE = ["/offline.html", "/offline.js", "/icon.svg", "/icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== VERSION).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return; // the API lives on its own origin

  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match("/offline.html")));
    return;
  }
  if (url.pathname === "/offline.js" || url.pathname === "/icon.svg") {
    event.respondWith(fetch(request).catch(() => caches.match(url.pathname))); // the offline page needs both
    return;
  }
  if (url.pathname.startsWith("/_next/static/") || url.pathname.startsWith("/icons/")) {
    event.respondWith(
      caches.match(request).then((hit) => hit || fetch(request).then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(VERSION).then((cache) => cache.put(request, copy));
        }
        return response;
      })),
    );
  }
});
