/*
 * FitDine Service Worker
 *
 * 快取策略：
 *   - /assets/（樣式、圖示、自己寫的 JS）：先走網路，失敗才用快取（network-first）
 *     開發時常改樣式，先回快取會讓瀏覽器拿到舊的 CSS
 *   - Dash 套件 JS（/_dash-component-suites/，網址含版本號、內容不會變）：先回快取、背景更新
 *   - 頁面、/_dash-layout、/_dash-dependencies：先走網路，失敗才用快取（network-first）
 *   - /_dash-update-component（回呼，POST）：不處理，離線時互動功能無法使用
 *
 * 修改快取內容或策略時，請把 CACHE_VERSION 加 1，舊快取會在啟用新版時清除。
 */
const CACHE_VERSION = "v6";
const CACHE_NAME = `fitdine-${CACHE_VERSION}`;

const PRECACHE_URLS = [
  "/",
  "/offline.html",
  "/manifest.webmanifest",
  "/assets/style.css",
  "/assets/icons/icon-192.png",
  "/assets/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => (key.startsWith("fitdine-") || key.startsWith("nutrition-app-")) && key !== CACHE_NAME)
            .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

async function networkFirst(request, fallbackUrl) {
  const cache = await caches.open(CACHE_NAME);
  try {
    const response = await fetch(request);
    if (response.ok) cache.put(request, response.clone());
    return response;
  } catch (error) {
    const cached = await cache.match(request, { ignoreSearch: request.mode === "navigate" });
    if (cached) return cached;
    if (fallbackUrl) {
      // 單頁應用：任何網址都可用首頁外框開啟，再由 Dash 依網址切換內容
      return (await cache.match("/")) || (await cache.match(fallbackUrl));
    }
    throw error;
  }
}

async function staleWhileRevalidate(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  const network = fetch(request)
    .then((response) => {
      if (response.ok) cache.put(request, response.clone());
      return response;
    })
    .catch(() => cached);
  return cached || network;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(networkFirst(request, "/offline.html"));
  } else if (url.pathname.startsWith("/assets/")) {
    event.respondWith(networkFirst(request));
  } else if (url.pathname.startsWith("/_dash-component-suites/")) {
    event.respondWith(staleWhileRevalidate(request));
  } else if (url.pathname === "/_dash-layout" || url.pathname === "/_dash-dependencies") {
    event.respondWith(networkFirst(request));
  }
});
