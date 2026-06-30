// MediDose Service Worker
// Version: 1.0.1
const CACHE_NAME = 'medidose-v1.0.1';
const STATIC_CACHE = 'medidose-static-v1';
const DYNAMIC_CACHE = 'medidose-dynamic-v1';
const OFFLINE_URL = '/offline';

// Assets to cache on install
const STATIC_ASSETS = [
  '/',
  '/dashboard',
  '/login',
  '/signup',
  '/medicines/add',
  '/medicines/view',
  '/medicines/search',
  '/profile',
  '/static/style.css',
  '/static/manifest.json',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap'
];

// API routes that should be cached with network-first strategy
const API_ROUTES = [
  '/api/medicines/autocomplete'
];

// Install event - cache static assets
self.addEventListener('install', event => {
  console.log('[SW] Installing service worker...');
  
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then(cache => {
        console.log('[SW] Caching static assets');
        return cache.addAll(
          STATIC_ASSETS.map(url => {
            return new Request(url, { credentials: 'same-origin' });
          })
        ).catch(err => {
          console.error('[SW] Failed to cache some assets:', err);
          // Cache what we can
          return STATIC_ASSETS.reduce((promise, url) => {
            return promise.then(() => {
              return cache.add(new Request(url, { credentials: 'same-origin' })).catch(() => {
                console.warn('[SW] Failed to cache:', url);
              });
            });
          }, Promise.resolve());
        });
      })
      .then(() => self.skipWaiting())
  );
});

// Activate event - clean up old caches
self.addEventListener('activate', event => {
  console.log('[SW] Activating service worker...');
  
  event.waitUntil(
    caches.keys()
      .then(cacheNames => {
        return Promise.all(
          cacheNames
            .filter(name => name !== STATIC_CACHE && name !== DYNAMIC_CACHE)
            .map(name => {
              console.log('[SW] Deleting old cache:', name);
              return caches.delete(name);
            })
        );
      })
      .then(() => self.clients.claim())
  );
});

// Single fetch event handler - handles all request types
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);
  
  // Skip non-GET requests
  if (request.method !== 'GET') {
    // Handle POST for offline medicine additions
    if (request.method === 'POST' && url.pathname.includes('/medicines/add')) {
      event.respondWith(handleOfflinePost(request));
    }
    return;
  }
  
  // Skip chrome-extension and other non-http(s) requests
  if (!url.protocol.startsWith('http')) {
    return;
  }
  
  // API routes - Network First with fallback to cache
  if (API_ROUTES.some(route => url.pathname.startsWith(route))) {
    event.respondWith(networkFirstStrategy(request, DYNAMIC_CACHE));
    return;
  }
  
  // Navigation requests - Network First with offline fallback
  if (request.mode === 'navigate') {
    event.respondWith(
      networkFirstStrategy(request, DYNAMIC_CACHE)
        .catch(() => caches.match(OFFLINE_URL))
    );
    return;
  }
  
  // Static assets - Cache First
  if (isStaticAsset(url)) {
    event.respondWith(cacheFirstStrategy(request, STATIC_CACHE));
    return;
  }
  
  // Fonts - Cache First
  if (url.origin === 'https://fonts.gstatic.com' || url.origin === 'https://fonts.googleapis.com') {
    event.respondWith(cacheFirstStrategy(request, STATIC_CACHE));
    return;
  }
  
  // Default - Network First with cache fallback
  event.respondWith(networkFirstStrategy(request, DYNAMIC_CACHE));
});

// Handle offline POST requests (medicine additions)
async function handleOfflinePost(request) {
  try {
    const response = await fetch(request.clone());
    return response;
  } catch (error) {
    console.log('[SW] Offline POST, storing for later sync');
    return storeOfflineRequest(request);
  }
}

// Cache First Strategy
async function cacheFirstStrategy(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cachedResponse = await cache.match(request);
  
  if (cachedResponse) {
    // Update cache in background (stale-while-revalidate)
    fetch(request).then(networkResponse => {
      if (networkResponse.ok) {
        cache.put(request, networkResponse.clone());
      }
    }).catch(() => {});
    
    return cachedResponse;
  }
  
  try {
    const networkResponse = await fetch(request);
    if (networkResponse.ok) {
      cache.put(request, networkResponse.clone());
    }
    return networkResponse;
  } catch (error) {
    console.error('[SW] Cache first failed:', error);
    throw error;
  }
}

// Network First Strategy
async function networkFirstStrategy(request, cacheName) {
  const cache = await caches.open(cacheName);
  
  try {
    const networkResponse = await fetch(request);
    if (networkResponse.ok) {
      cache.put(request, networkResponse.clone());
    }
    return networkResponse;
  } catch (error) {
    console.log('[SW] Network failed, trying cache:', request.url);
    const cachedResponse = await cache.match(request);
    if (cachedResponse) {
      return cachedResponse;
    }
    throw error;
  }
}

// Check if URL is a static asset
function isStaticAsset(url) {
  return url.pathname.startsWith('/static/') ||
         url.pathname.endsWith('.css') ||
         url.pathname.endsWith('.js') ||
         url.pathname.endsWith('.png') ||
         url.pathname.endsWith('.jpg') ||
         url.pathname.endsWith('.svg') ||
         url.pathname.endsWith('.ico') ||
         url.pathname.endsWith('.woff') ||
         url.pathname.endsWith('.woff2');
}

// Push Notification Event
self.addEventListener('push', event => {
  console.log('[SW] Push received:', event);
  
  let data = {
    title: 'MediDose Reminder',
    body: 'Time to take your medicine!',
    icon: '/static/icons/icon-192.png',
    badge: '/static/icons/badge-72.png',
    vibrate: [200, 100, 200],
    tag: 'medicine-reminder',
    renotify: true,
    requireInteraction: true,
    actions: [
      { action: 'taken', title: 'Taken' },
      { action: 'snooze', title: 'Snooze 2 min' }
    ],
    data: {
      url: '/dashboard'
    }
  };
  
  if (event.data) {
    try {
      const payload = event.data.json();
      data = { ...data, ...payload };
    } catch (e) {
      data.body = event.data.text();
    }
  }
  
  event.waitUntil(
    self.registration.showNotification(data.title, data)
  );
});

// Notification Click Event
self.addEventListener('notificationclick', event => {
  console.log('[SW] Notification clicked:', event);
  
  event.notification.close();
  
  if (event.action === 'taken') {
    // Handle taken action - send to server
    event.waitUntil(
      fetch('/api/medicines/taken', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ notificationTag: event.notification.tag })
      }).catch(() => {})
    );
    return;
  }
  
  if (event.action === 'snooze') {
    // Handle snooze - schedule another notification in 2 minutes
    event.waitUntil(
      self.registration.showNotification('MediDose Reminder', {
        body: 'Snoozed - reminder in 2 minutes',
        icon: '/static/icons/icon-192.png',
        badge: '/static/icons/badge-72.png',
        vibrate: [200, 100, 200],
        tag: 'medicine-reminder-snooze',
        renotify: true,
        requireInteraction: false,
        data: event.notification.data
      })
    );
    return;
  }
  
  // Default action - open app
  const url = event.notification.data?.url || '/dashboard';
  
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then(windowClients => {
        // Check if app is already open
        for (const client of windowClients) {
          if (client.url.includes(url) && 'focus' in client) {
            return client.focus();
          }
        }
        // Open new window
        if (clients.openWindow) {
          return clients.openWindow(url);
        }
      })
  );
});

// Notification Close Event
self.addEventListener('notificationclose', event => {
  console.log('[SW] Notification closed:', event);
  
  // Could track analytics here
  if (event.notification.data?.medicineId) {
    fetch('/api/medicines/notification-dismissed', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ medicineId: event.notification.data.medicineId })
    }).catch(() => {});
  }
});

// Background Sync for offline actions
self.addEventListener('sync', event => {
  console.log('[SW] Background sync:', event.tag);
  
  if (event.tag === 'sync-medicines') {
    event.waitUntil(syncMedicines());
  }
});

// Sync offline medicine changes
async function syncMedicines() {
  // Implementation would sync IndexedDB changes to server
  console.log('[SW] Syncing medicines...');
}

// Periodic Background Sync (if supported)
self.addEventListener('periodicsync', event => {
  if (event.tag === 'check-reminders') {
    event.waitUntil(checkUpcomingReminders());
  }
});

async function checkUpcomingReminders() {
  console.log('[SW] Checking upcoming reminders...');
  // Could fetch upcoming reminders and schedule notifications
}

// Message Event - communication from main thread
self.addEventListener('message', async event => {
  console.log('[SW] Message received:', event.data);
  
  if (event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
  
  if (event.data.type === 'SCHEDULE_REMINDER') {
    scheduleReminder(event.data.medicine);
  }
  
  if (event.data.type === 'CANCEL_REMINDER') {
    cancelReminder(event.data.medicineId);
  }
  
  if (event.data.type === 'GET_SUBSCRIPTION') {
    event.ports[0].postMessage({
      subscription: await getPushSubscription()
    });
  }
});


function scheduleReminder(medicine) {
  
  console.log('[SW] Scheduling reminder for:', medicine.name);
}


function cancelReminder(medicineId) {
  console.log('[SW] Cancelling reminder for:', medicineId);
}

// Get push subscription
async function getPushSubscription() {
  const reg = await self.registration.pushManager.getSubscription();
  return reg;
}

// Store offline request in IndexedDB
async function storeOfflineRequest(request) {
  const db = await openDB();
  const tx = db.transaction('offline-queue', 'readwrite');
  await tx.store.add({
    url: request.url,
    method: request.method,
    headers: [...request.headers.entries()],
    body: await request.clone().text(),
    timestamp: Date.now()
  });
  await tx.done;
  
  // Register for background sync
  self.registration.sync.register('sync-medicines');
  
  return new Response(JSON.stringify({ offline: true, message: 'Saved for later sync' }), {
    headers: { 'Content-Type': 'application/json' }
  });
}

function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('MediDoseDB', 1);
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
    request.onupgradeneeded = event => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains('offline-queue')) {
        db.createObjectStore('offline-queue', { keyPath: 'id', autoIncrement: true });
      }
    };
  });
}

console.log('[SW] Service Worker loaded');