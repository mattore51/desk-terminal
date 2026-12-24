'use strict';
// Always live data: nothing is cached except the page shown when the computer cannot be reached.
const OFF = 'offline.html';
self.addEventListener('install', e => e.waitUntil(caches.open('desk').then(c => c.add(OFF)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;
  e.respondWith(fetch(e.request).then(r => r.status >= 502 ? caches.match(OFF) : r).catch(() => caches.match(OFF)));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then(l => l.length ? l[0].focus() : self.clients.openWindow('/')));
});
