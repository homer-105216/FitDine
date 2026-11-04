/*
 * PWA 前端：註冊 Service Worker、處理「安裝 App」按鈕。
 * Dash 會自動載入 assets/ 內的 .js；sw.js 本身放在 pwa/，由 Flask 從網站根目錄提供。
 */
(function () {
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function (error) {
        console.warn("[PWA] Service Worker 註冊失敗", error);
      });
    });
  }

  // Chrome / Edge / Android：攔截安裝提示，改由側欄的「安裝 App」按鈕觸發
  var deferredPrompt = null;
  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    deferredPrompt = event;
    document.documentElement.classList.add("can-install");
  });

  window.addEventListener("appinstalled", function () {
    deferredPrompt = null;
    document.documentElement.classList.remove("can-install");
  });

  // 按鈕由 Dash 動態產生，因此用事件委派
  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("#pwa-install");
    if (!button || !deferredPrompt) return;
    deferredPrompt.prompt();
    deferredPrompt.userChoice.finally(function () {
      deferredPrompt = null;
      document.documentElement.classList.remove("can-install");
    });
  });

  // 已用 App 模式開啟時加上 class，方便 CSS 微調
  if (window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone) {
    document.documentElement.classList.add("is-standalone");
  }
})();
