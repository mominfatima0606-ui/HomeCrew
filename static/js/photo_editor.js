(() => {
  const FILTERS = {
    original: { label: "Original", css: "none" },
    bright: { label: "Bright", css: "brightness(1.12) contrast(1.06) saturate(1.08)" },
    warm: { label: "Warm", css: "brightness(1.06) sepia(0.18) saturate(1.14)" },
    bw: { label: "B&W", css: "grayscale(1) contrast(1.12)" },
  };

  function createDialog() {
    let dlg = document.getElementById("hc-photo-editor-dialog");
    if (dlg) return dlg;

    dlg = document.createElement("dialog");
    dlg.id = "hc-photo-editor-dialog";
    dlg.className = "hc-photo-editor-dialog";
    dlg.setAttribute("closedby", "any");
    dlg.setAttribute("aria-labelledby", "hc-pe-title");
    dlg.innerHTML = `
      <div class="hc-pe-header">
        <div>
          <h2 id="hc-pe-title">Edit &amp; Crop Profile Photo</h2>
          <p class="hint" style="margin:0; font-size:0.82rem;">Drag to reposition inside the circle, zoom, rotate, or apply a look.</p>
        </div>
        <button type="button" class="hc-pe-close" id="hc-pe-cancel" aria-label="Close photo editor">&times;</button>
      </div>

      <div class="hc-pe-stage-wrap">
        <div class="hc-pe-canvas-box">
          <canvas id="hc-pe-canvas" width="300" height="300" aria-label="Interactive photo crop canvas"></canvas>
          <div class="hc-pe-crop-ring" aria-hidden="true"></div>
        </div>
      </div>

      <div class="hc-pe-controls">
        <div class="hc-pe-zoom-row">
          <span class="hc-pe-label">Zoom</span>
          <button type="button" class="btn btn-outline btn-sm" id="hc-pe-zoom-out" aria-label="Zoom out">&minus;</button>
          <input type="range" id="hc-pe-zoom" min="1" max="3" step="0.02" value="1" aria-label="Zoom level">
          <button type="button" class="btn btn-outline btn-sm" id="hc-pe-zoom-in" aria-label="Zoom in">+</button>
          <span id="hc-pe-zoom-val" class="hc-pe-val">1.0x</span>
        </div>

        <div class="hc-pe-btn-row">
          <button type="button" class="btn btn-outline btn-sm" id="hc-pe-rot-left">&#8634; Rotate Left</button>
          <button type="button" class="btn btn-outline btn-sm" id="hc-pe-rot-right">&#8635; Rotate Right</button>
          <button type="button" class="btn btn-outline btn-sm" id="hc-pe-flip">&#8644; Flip</button>
          <button type="button" class="btn btn-outline btn-sm" id="hc-pe-reset">Reset</button>
        </div>

        <div class="hc-pe-filter-row" role="group" aria-label="Color presets">
          ${Object.entries(FILTERS)
            .map(([k, v]) => `<button type="button" class="hc-pe-filter-chip ${k === "original" ? "active" : ""}" data-filter="${k}">${v.label}</button>`)
            .join("")}
        </div>
      </div>

      <div class="hc-pe-footer">
        <button type="button" class="btn btn-outline" id="hc-pe-cancel-btn">Cancel</button>
        <button type="button" class="btn btn-hc-gradient" id="hc-pe-apply">Apply &amp; Save Crop</button>
      </div>
    `;
    document.body.appendChild(dlg);
    return dlg;
  }

  function initPhotoEditorForInput(input) {
    if (!input || input.dataset.photoEditorReady === "1") return;
    input.dataset.photoEditorReady = "1";

    const previewRow = document.createElement("div");
    previewRow.className = "hc-pe-preview-row";
    previewRow.hidden = true;
    previewRow.innerHTML = `
      <img class="hc-pe-thumb" alt="Selected profile photo preview" width="54" height="54">
      <div class="hc-pe-preview-meta">
        <strong class="hc-pe-filename"></strong>
        <span class="hint" style="font-size:0.78rem; display:block;">Ready to upload</span>
      </div>
      <div class="hc-pe-preview-actions">
        <button type="button" class="btn btn-outline btn-sm hc-pe-edit-trigger">Edit / Crop</button>
        <button type="button" class="btn btn-outline btn-sm hc-pe-clear-trigger">Remove</button>
      </div>
    `;
    input.insertAdjacentElement("afterend", previewRow);

    const thumbEl = previewRow.querySelector(".hc-pe-thumb");
    const nameEl = previewRow.querySelector(".hc-pe-filename");
    const editBtn = previewRow.querySelector(".hc-pe-edit-trigger");
    const clearBtn = previewRow.querySelector(".hc-pe-clear-trigger");

    let originalDataUrl = "";
    let originalName = "profile-photo.jpg";
    let internalSwap = false;

    const dlg = createDialog();
    const canvas = dlg.querySelector("#hc-pe-canvas");
    const ctx = canvas.getContext("2d");
    const zoomInput = dlg.querySelector("#hc-pe-zoom");
    const zoomVal = dlg.querySelector("#hc-pe-zoom-val");
    const filterBtns = dlg.querySelectorAll(".hc-pe-filter-chip");

    const state = {
      img: null,
      zoom: 1,
      rotation: 0,
      flipX: false,
      offsetX: 0,
      offsetY: 0,
      filter: "original",
      dragging: false,
      lastX: 0,
      lastY: 0,
      activeInput: null,
      onApply: null,
    };

    const drawToCanvas = (targetCanvas, targetCtx) => {
      if (!state.img) return;
      const w = targetCanvas.width;
      const h = targetCanvas.height;
      targetCtx.save();
      targetCtx.clearRect(0, 0, w, h);
      targetCtx.fillStyle = "#f0fdfa";
      targetCtx.fillRect(0, 0, w, h);

      targetCtx.filter = FILTERS[state.filter]?.css || "none";
      const rad = (state.rotation * Math.PI) / 180;
      const swapped = state.rotation % 180 !== 0;
      const iw = swapped ? state.img.height : state.img.width;
      const ih = swapped ? state.img.width : state.img.height;
      const coverScale = Math.max(w / iw, h / ih);
      const scale = coverScale * state.zoom;

      const scaleFactor = w / 300;
      targetCtx.translate(w / 2 + state.offsetX * scaleFactor, h / 2 + state.offsetY * scaleFactor);
      targetCtx.rotate(rad);
      targetCtx.scale(state.flipX ? -scale : scale, scale);
      targetCtx.drawImage(state.img, -state.img.width / 2, -state.img.height / 2);
      targetCtx.restore();
    };

    const redraw = () => {
      if (!dlg._peState || dlg._peState !== state) return;
      drawToCanvas(canvas, ctx);
    };

    const resetTransform = () => {
      state.zoom = 1;
      state.rotation = 0;
      state.flipX = false;
      state.offsetX = 0;
      state.offsetY = 0;
      state.filter = "original";
      zoomInput.value = "1";
      zoomVal.textContent = "1.0x";
      filterBtns.forEach((b) => b.classList.toggle("active", b.dataset.filter === "original"));
      redraw();
    };

    const openEditor = () => {
      if (!originalDataUrl) return;
      dlg._peState = state;
      const im = new Image();
      im.onload = () => {
        state.img = im;
        resetTransform();
        if (typeof dlg.showModal === "function") dlg.showModal();
        else dlg.setAttribute("open", "");
      };
      im.src = originalDataUrl;
    };

    if (!dlg.dataset.wired) {
      dlg.dataset.wired = "1";

      const getActive = () => dlg._peState;
      const closeDlg = () => {
        if (typeof dlg.close === "function") dlg.close();
        else dlg.removeAttribute("open");
      };

      dlg.querySelector("#hc-pe-cancel").addEventListener("click", closeDlg);
      dlg.querySelector("#hc-pe-cancel-btn").addEventListener("click", closeDlg);

      zoomInput.addEventListener("input", () => {
        const st = getActive();
        if (!st) return;
        st.zoom = parseFloat(zoomInput.value) || 1;
        zoomVal.textContent = `${st.zoom.toFixed(1)}x`;
        drawToCanvas(canvas, ctx);
      });

      dlg.querySelector("#hc-pe-zoom-out").addEventListener("click", () => {
        const st = getActive();
        if (!st) return;
        st.zoom = Math.max(1, Number((st.zoom - 0.15).toFixed(2)));
        zoomInput.value = String(st.zoom);
        zoomVal.textContent = `${st.zoom.toFixed(1)}x`;
        drawToCanvas(canvas, ctx);
      });

      dlg.querySelector("#hc-pe-zoom-in").addEventListener("click", () => {
        const st = getActive();
        if (!st) return;
        st.zoom = Math.min(3, Number((st.zoom + 0.15).toFixed(2)));
        zoomInput.value = String(st.zoom);
        zoomVal.textContent = `${st.zoom.toFixed(1)}x`;
        drawToCanvas(canvas, ctx);
      });

      dlg.querySelector("#hc-pe-rot-left").addEventListener("click", () => {
        const st = getActive();
        if (!st) return;
        st.rotation = (st.rotation - 90 + 360) % 360;
        drawToCanvas(canvas, ctx);
      });

      dlg.querySelector("#hc-pe-rot-right").addEventListener("click", () => {
        const st = getActive();
        if (!st) return;
        st.rotation = (st.rotation + 90) % 360;
        drawToCanvas(canvas, ctx);
      });

      dlg.querySelector("#hc-pe-flip").addEventListener("click", () => {
        const st = getActive();
        if (!st) return;
        st.flipX = !st.flipX;
        drawToCanvas(canvas, ctx);
      });

      dlg.querySelector("#hc-pe-reset").addEventListener("click", () => {
        const st = getActive();
        if (!st) return;
        st.zoom = 1;
        st.rotation = 0;
        st.flipX = false;
        st.offsetX = 0;
        st.offsetY = 0;
        st.filter = "original";
        zoomInput.value = "1";
        zoomVal.textContent = "1.0x";
        filterBtns.forEach((b) => b.classList.toggle("active", b.dataset.filter === "original"));
        drawToCanvas(canvas, ctx);
      });

      filterBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
          const st = getActive();
          if (!st) return;
          st.filter = btn.dataset.filter || "original";
          filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
          drawToCanvas(canvas, ctx);
        });
      });

      canvas.addEventListener("pointerdown", (e) => {
        const st = getActive();
        if (!st) return;
        st.dragging = true;
        st.lastX = e.clientX;
        st.lastY = e.clientY;
        canvas.setPointerCapture?.(e.pointerId);
      });

      canvas.addEventListener("pointermove", (e) => {
        const st = getActive();
        if (!st || !st.dragging) return;
        st.offsetX += e.clientX - st.lastX;
        st.offsetY += e.clientY - st.lastY;
        st.lastX = e.clientX;
        st.lastY = e.clientY;
        drawToCanvas(canvas, ctx);
      });

      const stopDrag = () => {
        const st = getActive();
        if (st) st.dragging = false;
      };
      canvas.addEventListener("pointerup", stopDrag);
      canvas.addEventListener("pointercancel", stopDrag);

      dlg.querySelector("#hc-pe-apply").addEventListener("click", () => {
        const st = getActive();
        if (!st || !st.img || !st.onApply) {
          closeDlg();
          return;
        }
        const outCanvas = document.createElement("canvas");
        outCanvas.width = 420;
        outCanvas.height = 420;
        const outCtx = outCanvas.getContext("2d");
        st.drawTo(outCanvas, outCtx);
        outCanvas.toBlob(
          (blob) => {
            if (blob) st.onApply(blob);
            closeDlg();
          },
          "image/jpeg",
          0.92
        );
      });
    }

    state.drawTo = drawToCanvas;
    state.onApply = (blob) => {
      const baseName = originalName.replace(/\.[^.]+$/, "") || "profile";
      const file = new File([blob], `${baseName}-edited.jpg`, { type: "image/jpeg" });
      try {
        const dt = new DataTransfer();
        dt.items.add(file);
        internalSwap = true;
        input.files = dt.files;
        internalSwap = false;
      } catch (err) {
        console.warn("DataTransfer update failed:", err);
      }
      const url = URL.createObjectURL(blob);
      thumbEl.src = url;
      nameEl.textContent = `${file.name} (Edited)`;
      previewRow.hidden = false;
    };

    input.addEventListener("change", () => {
      if (internalSwap) return;
      const f = input.files?.[0];
      if (!f) {
        previewRow.hidden = true;
        originalDataUrl = "";
        return;
      }
      originalName = f.name || "profile.jpg";
      const reader = new FileReader();
      reader.onload = () => {
        originalDataUrl = String(reader.result || "");
        thumbEl.src = originalDataUrl;
        nameEl.textContent = originalName;
        previewRow.hidden = false;
        openEditor();
      };
      reader.readAsDataURL(f);
    });

    editBtn.addEventListener("click", openEditor);
    clearBtn.addEventListener("click", () => {
      input.value = "";
      originalDataUrl = "";
      previewRow.hidden = true;
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll('input[type="file"][data-photo-editor="true"], #cust-pic, #h-pic, #prof-pic, #hp-pic').forEach(initPhotoEditorForInput);
  });
})();
