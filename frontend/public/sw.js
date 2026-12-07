self.addEventListener("install", (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  if (event.request.mode === "navigate" && new URL(event.request.url).origin === self.location.origin) {
    event.respondWith(fetch(event.request).catch(() => new Response(
      '<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>BastiMedia offline</title><body style="background:#0c1420;color:#e5edf8;font:1rem system-ui;padding:3rem"><h1>BastiMedia</h1><p>Verbinde dich mit deinem Medienserver und lade die Seite erneut.</p><a style="color:#a7c2e0" href="/">Erneut versuchen</a></body></html>',
      { headers: { "Content-Type": "text/html;charset=UTF-8", "Cache-Control": "no-store" } },
    )));
  }
});
