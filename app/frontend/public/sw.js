// Service Worker – Web Push placeholder
// Full push notification setup requires HTTPS + VAPID keys (e.g. via Tailscale).
// This file registers the SW so the browser accepts the manifest and icon.

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (e) => {
  if (!e.data) return;
  const data = e.data.json();
  e.waitUntil(
    self.registration.showNotification(data.title ?? "Trading Copilot", {
      body: data.body ?? "",
      icon: "/icon-192.png",
    }),
  );
});
