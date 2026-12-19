/*
 * 便當盒自由拖曳與縮放（F3 篩選便當菜色）。
 *
 * - 按住菜色本體拖曳：在便當盒畫布（.bento-canvas）內自由移動位置，放開時寫入 dcc.Store(id="bento-move")。
 * - 點一下菜色（無拖動）：選取該菜色，顯示右下角縮放圓點與工具列（bento-selected）。
 * - 拖曳右下角圓點（.piece-handle）：依面積比例即時放大縮小並換算克數／熱量（主食滿格約 250 g），
 *   放開時寫入 dcc.Store(id="bento-resize")。
 * 份數範圍 0.25–1.5，以 0.05 為一級。滑鼠與觸控共用 Pointer Events。
 */
(function () {
  var MIN = 0.25, MAX = 1.5, STEP = 0.05;
  var active = null;   // { mode: "resize" | "move", ... }
  var suppressClick = false;

  function setProps(id, data) {
    if (window.dash_clientside && window.dash_clientside.set_props) {
      window.dash_clientside.set_props(id, { data: data });
    }
  }

  function trim(number) {
    return String(Math.round(number * 100) / 100);
  }

  function clamp(val, lo, hi) {
    return Math.min(hi, Math.max(lo, val));
  }

  function showPortion(piece, portion) {
    var grams = portion * parseFloat(piece.dataset.unitG || "0");
    var kcal = portion * parseFloat(piece.dataset.kcal || "0");
    var label = piece.querySelector(".piece-grams");
    if (label) { label.textContent = Math.round(grams) + " g"; }
    var live = document.getElementById("piece-live");
    if (live && live.dataset.key === piece.dataset.key) {
      live.textContent = trim(portion) + " " + (piece.dataset.unit || "") + "・" + Math.round(grams) + " g・" +
        Math.round(kcal) + " kcal";
    }
  }

  document.addEventListener("pointerdown", function (event) {
    if (event.button && event.button !== 0) { return; }

    // 1. 拖曳右下角圓點 → 放大縮小
    var handle = event.target.closest(".piece-handle");
    if (handle) {
      var piece = handle.closest(".food-piece");
      var container = piece.closest(".bento-canvas") || piece.closest(".soup-bowl");
      if (!piece || !container) { return; }
      var rect = piece.getBoundingClientRect();
      var cRect = container.getBoundingClientRect();
      var fullPortion = parseFloat(piece.dataset.fullPortion || "1");
      var baseW = parseFloat(piece.dataset.baseW || "40") * cRect.width / 100;
      var baseH = parseFloat(piece.dataset.baseH || "40") * cRect.height / 100;
      active = {
        mode: "resize",
        piece: piece,
        cx: rect.left + rect.width / 2,
        cy: rect.top + rect.height / 2,
        baseW: Math.max(baseW, 20),
        baseH: Math.max(baseH, 20),
        fullPortion: fullPortion,
        portion: parseFloat(piece.dataset.portion || "1")
      };
      piece.classList.add("is-resizing");
      if (handle.setPointerCapture) { handle.setPointerCapture(event.pointerId); }
      event.preventDefault();
      return;
    }

    // 2. 按住菜色本體 → 自由拖曳移動（便當盒內的菜色）
    var movable = event.target.closest(".food-piece.is-movable");
    if (movable) {
      var canvas = movable.closest(".bento-canvas");
      if (!canvas) { return; }
      var box = canvas.getBoundingClientRect();
      var curX = parseFloat(movable.style.left || "50");
      var curY = parseFloat(movable.style.top || "50");
      active = {
        mode: "move",
        piece: movable,
        canvas: canvas,
        box: box,
        startX: event.clientX,
        startY: event.clientY,
        origX: curX,
        origY: curY,
        x: curX,
        y: curY,
        moved: false
      };
      if (movable.setPointerCapture) { movable.setPointerCapture(event.pointerId); }
      event.preventDefault();
    }
  });

  document.addEventListener("pointermove", function (event) {
    if (!active) { return; }

    if (active.mode === "resize") {
      var sx = (2 * Math.abs(event.clientX - active.cx)) / active.baseW;
      var sy = (2 * Math.abs(event.clientY - active.cy)) / active.baseH;
      var scale = Math.max(sx, sy);
      var portion = clamp(active.fullPortion * scale * scale, MIN, MAX);
      portion = Math.round(portion / STEP) * STEP;
      active.portion = portion;
      var clampedScale = Math.sqrt(portion / active.fullPortion);
      active.piece.style.setProperty("--scale", clampedScale.toFixed(3));
      showPortion(active.piece, portion);
      event.preventDefault();
      return;
    }

    if (active.mode === "move") {
      var dx = event.clientX - active.startX;
      var dy = event.clientY - active.startY;
      if (!active.moved && Math.hypot(dx, dy) > 4) {
        active.moved = true;
        active.piece.classList.add("is-dragging");
      }
      if (active.moved) {
        var nx = clamp(active.origX + (dx / active.box.width) * 100, 6, 94);
        var ny = clamp(active.origY + (dy / active.box.height) * 100, 8, 92);
        active.x = nx;
        active.y = ny;
        active.piece.style.left = nx.toFixed(1) + "%";
        active.piece.style.top = ny.toFixed(1) + "%";
        event.preventDefault();
      }
    }
  });

  function finish() {
    if (!active) { return; }
    var done = active;
    active = null;

    if (done.mode === "resize") {
      done.piece.classList.remove("is-resizing");
      suppressClick = true;
      setProps("bento-resize", {
        key: done.piece.dataset.key,
        portion: Math.round(done.portion * 100) / 100,
        t: Date.now()
      });
      return;
    }

    if (done.mode === "move") {
      done.piece.classList.remove("is-dragging");
      if (done.moved) {
        suppressClick = true;
        setProps("bento-selected", done.piece.dataset.key);
        setProps("bento-move", {
          key: done.piece.dataset.key,
          x: Math.round(done.x * 10) / 10,
          y: Math.round(done.y * 10) / 10,
          t: Date.now()
        });
      } else {
        setProps("bento-selected", done.piece.dataset.key);
      }
    }
  }
  document.addEventListener("pointerup", finish);
  document.addEventListener("pointercancel", finish);

  // 點選湯碗內的湯品（不可移動但可選取縮放）
  document.addEventListener("click", function (event) {
    if (suppressClick) { suppressClick = false; return; }
    if (event.target.closest(".piece-handle")) { return; }
    var piece = event.target.closest(".food-piece.is-interactive");
    if (piece && !piece.classList.contains("is-movable")) {
      setProps("bento-selected", piece.dataset.key);
    }
  });
})();
