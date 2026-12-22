/*
 * 便當盒自由拖曳與縮放（F3 篩選便當菜色）。
 *
 * - 按住菜色本體拖曳：在便當盒畫布（.bento-canvas）內自由移動位置，放開時寫入 dcc.Store(id="bento-move")。
 * - 拖出便當盒（湯品拖出湯碗）後放開：移除該菜色，寫入 dcc.Store(id="bento-drop")。
 * - 點一下菜色（無拖動）：選取該菜色，顯示右下角縮放圓點與工具列（bento-selected）。
 * - 拖曳右下角圓點（.piece-handle）：依面積比例即時放大縮小並換算克數／熱量（主食滿格約 250 g），
 *   放開時寫入 dcc.Store(id="bento-resize")。
 * 份數範圍 0.25–3：拖曳圓點可調到 1.5 份（圖片最大尺寸），更多份量用 −／＋ 或拉桿。以 0.05 為一級。滑鼠與觸控共用 Pointer Events。
 */
(function () {
  var MIN = 0.25, MAX = 3, STEP = 0.05;
  var VISUAL_MAX = 1.5;  // 拖曳縮放的上限（圖片最大尺寸）；2～3 份用 −／＋ 或拉桿
  var OUT_MARGIN = 12;   // 拖到便當盒（湯碗）外超過這個距離（px）就算拖出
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
    var text = trim(portion) + " " + (piece.dataset.unit || "");
    var label = piece.querySelector(".piece-grams");
    if (label) { label.textContent = text; }
    var live = document.getElementById("piece-live");
    if (live && live.dataset.key === piece.dataset.key) { live.textContent = text; }
  }

  function outside(rect, x, y) {
    return x < rect.left - OUT_MARGIN || x > rect.right + OUT_MARGIN ||
           y < rect.top - OUT_MARGIN || y > rect.bottom + OUT_MARGIN;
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
        portion: parseFloat(piece.dataset.portion || "1"),
        startPortion: parseFloat(piece.dataset.portion || "1")
      };
      piece.classList.add("is-resizing");
      if (handle.setPointerCapture) { handle.setPointerCapture(event.pointerId); }
      event.preventDefault();
      return;
    }

    // 2. 按住菜色本體 → 自由拖曳移動（便當盒內的菜色）
    var movable = event.target.closest(".food-piece.is-movable");
    if (movable && movable.classList.contains("is-removed")) { return; }
    if (movable) {
      movable.style.translate = "";
      var canvas = movable.closest(".bento-canvas");
      var area = canvas || movable.closest(".soup-bowl");   // 湯品：拖出湯碗即移除，否則放回原位
      if (!area) { return; }
      var box = area.getBoundingClientRect();
      var curX = parseFloat(movable.style.left || "50");
      var curY = parseFloat(movable.style.top || "50");
      active = {
        mode: "move",
        piece: movable,
        canvas: canvas,
        area: area,
        box: box,
        leaving: false,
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
      var portion = clamp(active.fullPortion * scale * scale, MIN, VISUAL_MAX);
      portion = Math.round(portion / STEP) * STEP;
      // 圖片最大只到 VISUAL_MAX 份；原本就超過（用 ＋ 調到 2～3 份）時，拉到最大就維持原份數
      if (portion >= VISUAL_MAX && active.startPortion > VISUAL_MAX) { portion = active.startPortion; }
      active.portion = portion;
      var clampedScale = Math.sqrt(Math.min(portion, VISUAL_MAX) / active.fullPortion);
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
        // 跟著手指移動（可以移到盒外）；放開時盒內的位置再夾回 6–94%
        active.piece.style.translate = dx.toFixed(0) + "px " + dy.toFixed(0) + "px";
        active.x = clamp(active.origX + (dx / active.box.width) * 100, 6, 94);
        active.y = clamp(active.origY + (dy / active.box.height) * 100, 8, 92);
        var leaving = outside(active.box, event.clientX, event.clientY);
        if (leaving !== active.leaving) {
          active.leaving = leaving;
          active.piece.classList.toggle("is-leaving", leaving);
        }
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
      if (done.moved && done.leaving) {
        suppressClick = true;
        var gone = done.piece;
        var goneKey = gone.dataset.key;
        gone.classList.add("is-removed");
        setProps("bento-drop", { key: goneKey, t: Date.now() });
        // Dash 重新畫便當盒時可能沿用這個元素來顯示下一道菜：data-key 一變就清掉拖曳殘留的狀態，
        // 否則下一道菜會被隱藏或偏移。3 秒內沒被移除（例如連線失敗）也放回原位。
        var reset = function () {
          observer.disconnect();
          gone.classList.remove("is-removed", "is-leaving", "is-dragging");
          gone.style.translate = "";
        };
        var observer = new MutationObserver(function () {
          if (gone.dataset.key !== goneKey) { reset(); }
        });
        observer.observe(gone, { attributes: true, attributeFilter: ["data-key"] });
        setTimeout(function () { if (gone.isConnected) { reset(); } else { observer.disconnect(); } }, 3000);
        return;
      }
      done.piece.style.translate = "";
      done.piece.classList.remove("is-leaving");
      if (done.moved && !done.canvas) {      // 湯品沒拖出湯碗：放回原位
        suppressClick = true;
        setProps("bento-selected", done.piece.dataset.key);
        return;
      }
      if (done.moved) {
        done.piece.style.left = done.x.toFixed(1) + "%";
        done.piece.style.top = done.y.toFixed(1) + "%";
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

  document.addEventListener("click", function () {
    if (suppressClick) { suppressClick = false; }
  });
})();
