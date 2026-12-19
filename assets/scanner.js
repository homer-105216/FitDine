/*
 * 店家 QR Code 掃描器（F2）。
 * html5-qrcode（Apache-2.0）放在 assets/vendor/，Dash 不會自動載入，進入掃描頁時才動態載入。
 * 讀到 FitDine 的集點網址（/stamps/claim?r=…&t=…）就直接前往該網址完成集點。
 */
window.fitdineScanner = (function () {
  var scanner = null;
  var loading = null;

  function load() {
    if (window.Html5Qrcode) { return Promise.resolve(); }
    if (loading) { return loading; }
    loading = new Promise(function (resolve, reject) {
      var script = document.createElement("script");
      script.src = "/assets/vendor/html5-qrcode.min.js";
      script.onload = resolve;
      script.onerror = function () { reject(new Error("無法載入掃描元件")); };
      document.head.appendChild(script);
    });
    return loading;
  }

  function setStatus(text) {
    var el = document.getElementById("scan-status");
    if (el) { el.textContent = text; }
  }

  function handle(text) {
    try {
      var url = new URL(text, window.location.origin);
      if (url.pathname === "/stamps/claim" && url.searchParams.get("r")) {
        stop();
        window.location.href = url.pathname + url.search;
        return;
      }
    } catch (e) { /* 不是網址 */ }
    setStatus("這不是 FitDine 的店家 QR Code，請掃描店內的集點 QR Code");
  }

  function start() {
    if (!window.isSecureContext) {
      setStatus("相機只能在 HTTPS 或 localhost 使用，請改用手機相機掃描，或輸入店家代碼");
      return;
    }
    setStatus("開啟相機中…");
    load().then(function () {
      if (scanner) { return; }
      scanner = new window.Html5Qrcode("qr-reader");
      return scanner.start({ facingMode: "environment" }, { fps: 10, qrbox: 220 }, handle, function () {})
        .then(function () { setStatus("請把店家的 QR Code 放進框內"); });
    }).catch(function (error) {
      scanner = null;
      setStatus("無法開啟相機：" + (error && error.message ? error.message : error) + "。可以改用手機相機掃描，或輸入店家代碼");
    });
  }

  function stop() {
    if (scanner) {
      var current = scanner;
      scanner = null;
      current.stop().catch(function () {});
    }
  }

  return { start: start, stop: stop };
})();
