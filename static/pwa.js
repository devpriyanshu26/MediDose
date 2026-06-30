// MediDose PWA JavaScript
// Handles install prompts, push notifications, offline detection, and updates

(function() {
  'use strict';
  
  let deferredPrompt = null;
  let isInstallable = false;
  let notificationPollingInterval = null;
  
  // DOM Elements
  const installBanner = document.getElementById('install-banner');
  const installBtn = document.getElementById('install-btn');
  const dismissInstall = document.getElementById('dismiss-install');
  const updateBanner = document.getElementById('update-banner');
  const updateBtn = document.getElementById('update-btn');
  const offlineIndicator = document.getElementById('offline-indicator');
  
  // ============ Service Worker Registration ============
  async function registerServiceWorker() {
    if (!('serviceWorker' in navigator)) {
      return;
    }
    
    try {
      const registration = await navigator.serviceWorker.register('/sw.js');
      
      console.log('[PWA] Service Worker registered:', registration.scope);
      
      // Handle updates
      registration.addEventListener('updatefound', () => {
        const newWorker = registration.installing;
        newWorker.addEventListener('statechange', () => {
          if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
            showUpdateBanner();
          }
        });
      });
      
      // Check for existing controller
      if (registration.waiting) {
        showUpdateBanner();
      }
      
      // Listen for controller change
      let refreshing = false;
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        if (refreshing) return;
        refreshing = true;
        window.location.reload();
      });
      
      // Periodic sync registration (if supported)
      if ('periodicSync' in registration) {
        try {
          await registration.periodicSync.register('check-reminders', {
            minInterval: 15 * 60 * 1000 // 15 minutes
          });
          console.log('[PWA] Periodic sync registered');
        } catch (e) {
          console.log('[PWA] Periodic sync not available:', e.message);
        }
      }
      
      return registration;
    } catch (error) {
      console.error('[PWA] Service Worker registration failed:', error);
    }
  }
  
  // ============ Install Prompt Handling ============
  function setupInstallPrompt() {
    window.addEventListener('beforeinstallprompt', (e) => {
      console.log('[PWA] beforeinstallprompt fired');
      e.preventDefault();
      deferredPrompt = e;
      isInstallable = true;
      
      // Check if user previously dismissed
      const dismissed = localStorage.getItem('installDismissed');
      const dismissedTime = localStorage.getItem('installDismissedTime');
      
      // Show immediately if not dismissed recently (within 7 days)
      const shouldShow = !dismissed || (dismissedTime && Date.now() - parseInt(dismissedTime) > 7 * 24 * 60 * 60 * 1000);
      
      if (shouldShow) {
        showInstallBanner();
      }
    });
    
    window.addEventListener('appinstalled', () => {
      console.log('[PWA] App installed');
      isInstallable = false;
      deferredPrompt = null;
      hideInstallBanner();
      localStorage.setItem('appInstalled', 'true');
      showToast('MediDose installed successfully!', 'success');
    });
  }
  
  function showInstallBanner() {
    if (installBanner && !localStorage.getItem('appInstalled')) {
      installBanner.hidden = false;
      installBanner.classList.add('show');
    }
  }
  
  function hideInstallBanner() {
    if (installBanner) {
      installBanner.classList.remove('show');
      setTimeout(() => {
        installBanner.hidden = true;
      }, 300);
    }
  }
  
  async function handleInstallClick() {
    if (!deferredPrompt) {
      console.log('[PWA] No deferred prompt available');
      return;
    }
    
    installBtn.disabled = true;
    installBtn.textContent = 'Installing...';
    
    try {
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      
      console.log('[PWA] Install outcome:', outcome);
      
      if (outcome === 'accepted') {
        showToast('Installing MediDose...', 'info');
      } else {
        showToast('Install cancelled', 'info');
      }
      
      deferredPrompt = null;
      isInstallable = false;
      hideInstallBanner();
    } catch (error) {
      console.error('[PWA] Install failed:', error);
      showToast('Install failed. Please try again.', 'error');
    } finally {
      installBtn.disabled = false;
      installBtn.textContent = 'Install';
    }
  }
  
  function handleDismissInstall() {
    hideInstallBanner();
    localStorage.setItem('installDismissed', 'true');
    localStorage.setItem('installDismissedTime', Date.now().toString());
  }
  
  // ============ Update Banner ============
  function showUpdateBanner() {
    if (updateBanner) {
      updateBanner.hidden = false;
      updateBanner.classList.add('show');
    }
  }
  
  function handleUpdateClick() {
    if (updateBtn) {
      updateBtn.disabled = true;
      updateBtn.textContent = 'Refreshing...';
    }
    window.location.reload();
  }
  
  // ============ Offline Detection ============
  function setupOfflineDetection() {
    function updateOnlineStatus() {
      if (navigator.onLine) {
        hideOfflineIndicator();
        // Trigger sync if there are pending actions
        if ('serviceWorker' in navigator && navigator.serviceWorker.ready) {
          navigator.serviceWorker.ready.then(reg => {
            if (reg.sync) {
              reg.sync.register('sync-medicines').catch(() => {});
            }
          });
        }
      } else {
        showOfflineIndicator();
      }
    }
    
    window.addEventListener('online', updateOnlineStatus);
    window.addEventListener('offline', updateOnlineStatus);
    
    // Initial check
    updateOnlineStatus();
  }
  
  function showOfflineIndicator() {
    if (offlineIndicator) {
      offlineIndicator.hidden = false;
      offlineIndicator.classList.add('show');
    }
  }
  
  function hideOfflineIndicator() {
    if (offlineIndicator) {
      offlineIndicator.classList.remove('show');
      setTimeout(() => {
        offlineIndicator.hidden = true;
      }, 300);
    }
  }
  
  // ============ Push Notifications (Web Push) ============
  let pushSubscription = null;
  
  async function initPushNotifications(registration) {
    if (!('PushManager' in window)) {
      console.log('[PWA] Push notifications not supported');
      return;
    }
    
    try {
      // Check existing subscription
      pushSubscription = await registration.pushManager.getSubscription();
      
      if (pushSubscription) {
        console.log('[PWA] Existing push subscription found');
        await sendSubscriptionToServer(pushSubscription);
        return;
      }
      
      // Don't request permission here - only on user interaction (via dashboard banner)
      console.log('[PWA] Push subscription not found, waiting for user to enable');
      
    } catch (error) {
      console.error('[PWA] Push notification setup failed:', error);
    }
  }
  
  async function sendSubscriptionToServer(subscription) {
    try {
      await fetch('/api/push/subscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify(subscription)
      });
      console.log('[PWA] Subscription sent to server');
    } catch (error) {
      console.error('[PWA] Failed to send subscription:', error);
    }
  }
  
  function urlBase64ToUint8Array(base64String) {
    const padding = '='.repeat((4 - base64String.length % 4) % 4);
    const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  }
  
  // ============ Toast Notifications ============
  function showToast(message, type = 'info', duration = 4000) {
    const container = getOrCreateToastContainer();
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'polite');
    toast.innerHTML = `
      <span class="toast-message">${message}</span>
      <button class="toast-close" aria-label="Dismiss">&times;</button>
    `;
    
    container.appendChild(toast);
    
    // Animate in
    requestAnimationFrame(() => {
      toast.classList.add('show');
    });
    
    // Auto remove
    const timeout = setTimeout(() => removeToast(toast), duration);
    
    // Manual close
    toast.querySelector('.toast-close').addEventListener('click', () => {
      clearTimeout(timeout);
      removeToast(toast);
    });
  }
  
  function getOrCreateToastContainer() {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container';
      container.setAttribute('aria-live', 'polite');
      container.setAttribute('aria-atomic', 'true');
      document.body.appendChild(container);
    }
    return container;
  }
  
  function removeToast(toast) {
    toast.classList.remove('show');
    toast.addEventListener('transitionend', () => toast.remove(), { once: true });
  }
  
  // ============ Medicine Reminder Scheduling ============
  async function scheduleMedicineReminder(medicine) {
    if (!('serviceWorker' in navigator)) return;
    
    const registration = await navigator.serviceWorker.ready;
    
    // Send to service worker for scheduling
    registration.active.postMessage({
      type: 'SCHEDULE_REMINDER',
      medicine: medicine
    });
    
    // Also schedule via server for reliability
    try {
      await fetch('/api/medicines/schedule-reminder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify(medicine)
      });
    } catch (error) {
      console.error('[PWA] Failed to schedule reminder on server:', error);
    }
  }
  
  async function cancelMedicineReminder(medicineId) {
    if (!('serviceWorker' in navigator)) return;
    
    const registration = await navigator.serviceWorker.ready;
    registration.active.postMessage({
      type: 'CANCEL_REMINDER',
      medicineId: medicineId
    });
    
    try {
      await fetch('/api/medicines/cancel-reminder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ medicineId })
      });
    } catch (error) {
      console.error('[PWA] Failed to cancel reminder on server:', error);
    }
  }
  
  // ============ Share Target (Web Share Target API) ============
  if ('share' in navigator) {
    document.addEventListener('click', e => {
      const shareBtn = e.target.closest('[data-share]');
      if (shareBtn) {
        e.preventDefault();
        const data = JSON.parse(shareBtn.dataset.share);
        navigator.share(data).catch(err => {
          if (err.name !== 'AbortError') {
            console.error('[PWA] Share failed:', err);
          }
        });
      }
    });
  }
  
  // ============ Notification Polling (Client-side) ============
  async function startNotificationPolling() {
    if (notificationPollingInterval) {
      return; // Already running
    }
    
    console.log('[PWA] Starting notification polling...');
    
    // Poll immediately, then every minute
    await checkPendingDosesAndNotify();
    
    notificationPollingInterval = setInterval(async () => {
      await checkPendingDosesAndNotify();
    }, 60000); // Check every minute
  }
  
  async function checkPendingDosesAndNotify() {
    try {
      const response = await fetch('/api/notifications/pending-doses', {
        credentials: 'same-origin'
      });
      
      if (!response.ok) {
        return;
      }
      
      const data = await response.json();
      
      if (data.pending_doses && data.pending_doses.length > 0) {
        for (const dose of data.pending_doses) {
          await showLocalNotification(dose);
          // Mark as notified on server
          await fetch('/api/notifications/mark-notified', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify({ dose_id: dose.dose_id })
          });
        }
      }
    } catch (error) {
      console.error('[PWA] Notification polling error:', error);
    }
  }
  
  async function showLocalNotification(dose) {
    // Check if we have notification permission
    if (Notification.permission !== 'granted') {
      return;
    }
    
    const registration = await navigator.serviceWorker.ready;
    
    // Show notification via service worker
    await registration.showNotification('Time for Medicine!', {
      body: `Take ${dose.name} (${dose.dosage})`,
      icon: '/static/icons/icon-192.png',
      badge: '/static/icons/badge-72.png',
      vibrate: [200, 100, 200],
      tag: `medicine-${dose.dose_id}`,
      renotify: true,
      requireInteraction: true,
      actions: [
        { action: 'taken', title: 'Taken' },
        { action: 'snooze', title: 'Snooze 2 min' }
      ],
      data: {
        doseId: dose.dose_id,
        medicineId: dose.medicine_id,
        url: '/dashboard'
      }
    });
  }
  
  function stopNotificationPolling() {
    if (notificationPollingInterval) {
      clearInterval(notificationPollingInterval);
      notificationPollingInterval = null;
      console.log('[PWA] Stopped notification polling');
    }
  }
  
  // ============ Initialize ============
  document.addEventListener('DOMContentLoaded', async () => {
    console.log('[PWA] Initializing...');
    
    // Register service worker
    const registration = await registerServiceWorker();
    
    // Setup install prompt
    setupInstallPrompt();
    
    // Setup offline detection
    setupOfflineDetection();
    
    // Setup event listeners
    if (installBtn) installBtn.addEventListener('click', handleInstallClick);
    if (dismissInstall) dismissInstall.addEventListener('click', handleDismissInstall);
    if (updateBtn) updateBtn.addEventListener('click', handleUpdateClick);
    
    // Initialize push notifications for logged-in users
    if (registration && document.body.dataset.userLoggedIn === 'true') {
      await initPushNotifications(registration);
      // Start client-side notification polling ONLY if permission granted
      if (Notification.permission === 'granted') {
        startNotificationPolling();
      }
    }
    
    // Expose functions globally for use in pages
    window.MediDosePWA = {
      showToast,
      scheduleMedicineReminder,
      cancelMedicineReminder,
      showInstallBanner,
      hideInstallBanner,
      registerServiceWorker,
      startNotificationPolling,
      stopNotificationPolling
    };
    
    console.log('[PWA] Initialized');
  });
  
  // ============ CSS for PWA Elements (injected) ============
  const style = document.createElement('style');
  style.textContent = `
    /* Install Banner */
    .install-banner {
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: var(--color-surface);
      border-top: 1px solid var(--color-border);
      box-shadow: var(--shadow-xl);
      padding: var(--spacing-3) var(--spacing-4);
      z-index: 1000;
      transform: translateY(100%);
      opacity: 0;
      transition: transform var(--transition-normal), opacity var(--transition-normal);
    }
    .install-banner.show {
      transform: translateY(0);
      opacity: 1;
    }
    .install-banner-content {
      max-width: 600px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--spacing-3);
      flex-wrap: wrap;
    }
    .install-banner-info {
      display: flex;
      align-items: center;
      gap: var(--spacing-3);
      flex: 1;
      min-width: 200px;
    }
    .install-banner-icon {
      color: var(--color-primary);
      flex-shrink: 0;
    }
    .install-banner-info strong {
      display: block;
      color: var(--color-text);
    }
    .install-banner-info span {
      font-size: var(--font-size-sm);
      color: var(--color-text-secondary);
    }
    .install-banner-actions {
      display: flex;
      gap: var(--spacing-2);
    }
    
    /* Update Banner */
    .update-banner {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      background: var(--color-primary);
      color: white;
      padding: var(--spacing-2) var(--spacing-4);
      z-index: 1001;
      transform: translateY(-100%);
      opacity: 0;
      transition: transform var(--transition-normal), opacity var(--transition-normal);
    }
    .update-banner.show {
      transform: translateY(0);
      opacity: 1;
    }
    .update-banner-content {
      max-width: 600px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--spacing-3);
      flex-wrap: wrap
    }
    .update-banner-icon {
      flex-shrink: 0;
    }
    .update-banner span {
      flex: 1;
      font-size: var(--font-size-sm);
    }
    .update-banner .btn-primary {
      background: white;
      color: var(--color-primary);
    }
    .update-banner .btn-primary:hover {
      background: var(--color-background);
    }
    
    /* Offline Indicator */
    .offline-indicator {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      background: var(--color-error);
      color: white;
      padding: var(--spacing-2) var(--spacing-4);
      z-index: 1001;
      transform: translateY(-100%);
      opacity: 0;
      transition: transform var(--transition-normal), opacity var(--transition-normal);
      display: flex;
      align-items: center;
      justify-content: center;
      gap: var(--spacing-2);
      font-size: var(--font-size-sm);
    }
    .offline-indicator.show {
      transform: translateY(0);
      opacity: 1;
    }
    
    /* Toast Container */
    .toast-container {
      position: fixed;
      bottom: var(--spacing-4);
      right: var(--spacing-4);
      z-index: 2000;
      display: flex;
      flex-direction: column;
      gap: var(--spacing-2);
      max-width: 360px;
    }
    .toast {
      background: var(--color-surface);
      border-radius: var(--radius-md);
      box-shadow: var(--shadow-xl);
      padding: var(--spacing-3) var(--spacing-4);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--spacing-3);
      transform: translateX(120%);
      opacity: 0;
      transition: transform var(--transition-normal), opacity var(--transition-normal);
      border-left: 4px solid var(--color-primary);
    }
    .toast.show {
      transform: translateX(0);
      opacity: 1;
    }
    .toast-success { border-left-color: var(--color-success); }
    .toast-error { border-left-color: var(--color-error); }
    .toast-info { border-left-color: var(--color-primary); }
    .toast-warning { border-left-color: #f59e0b; }
    .toast-message { flex: 1; font-size: var(--font-size-sm); }
    .toast-close {
      background: none;
      border: none;
      color: var(--color-text-muted);
      font-size: var(--font-size-lg);
      cursor: pointer;
      padding: 0;
      line-height: 1;
      flex-shrink: 0;
    }
    .toast-close:hover { color: var(--color-text); }
    
    /* Button variants */
    .btn-sm {
      padding: var(--spacing-2) var(--spacing-4);
      font-size: var(--font-size-sm);
    }
    .btn-ghost {
      background: transparent;
      color: var(--color-text-secondary);
      border: 1px solid transparent;
    }
    .btn-ghost:hover {
      background: var(--color-background);
      color: var(--color-text);
    }
    
    @media (max-width: 480px) {
      .install-banner-content {
        flex-direction: column;
        align-items: stretch;
      }
      .install-banner-actions {
        width: 100%;
        justify-content: space-between;
      }
      .install-banner-actions .btn {
        flex: 1;
      }
    }
  `;
  document.head.appendChild(style);
  
})();