// Pillowcase Layout Composer v1 — zero-dep vanilla JS
const state = {
  canvas: { width: 800, height: 600, bg_color: "0xFFFFFFFF" },
  layers: [], // bottom first
  selectedId: null,
  counters: { img: 0, txt: 0 }
};

const svg = document.getElementById("canvas");
const layerList = document.getElementById("layerList");
const fields = document.getElementById("fields");
const NS = "http://www.w3.org/2000/svg";

function uid(prefix) { return prefix + "_" + (++state.counters[prefix] || 0); }

// --- render ---
function render() {
  const c = state.canvas;
  svg.setAttribute("width", c.width);
  svg.setAttribute("height", c.height);
  svg.innerHTML = "";
  const bg = document.createElementNS(NS, "rect");
  bg.setAttribute("width", c.width); bg.setAttribute("height", c.height);
  bg.setAttribute("fill", hexToCss(c.bg_color));
  svg.appendChild(bg);
  for (const layer of state.layers) {
    if (layer.type === "image") {
      const img = document.createElementNS(NS, "image");
      img.setAttribute("href", layer.src);
      img.setAttribute("x", layer.x); img.setAttribute("y", layer.y);
      img.setAttribute("width", layer.w); img.setAttribute("height", layer.h);
      img.style.cursor = "move";
      img.dataset.id = layer.id;
      svg.appendChild(img);
    } else {
      const t = document.createElementNS(NS, "text");
      t.setAttribute("x", layer.x); t.setAttribute("y", layer.y);
      t.setAttribute("font-size", layer.size_pt);
      t.setAttribute("fill", hexToCss(layer.color));
      t.setAttribute("font-family", "sans-serif");
      t.textContent = layer.text;
      t.style.cursor = "move";
      t.dataset.id = layer.id;
      svg.appendChild(t);
    }
  }
  renderList(); renderFields();
}

function hexToCss(hex) {
  // 0xRRGGBBAA -> #RRGGBB
  const m = /^0x([0-9a-fA-F]{8})$/.exec(hex);
  if (!m) return "#000000";
  const h = m[1];
  return "#" + h.slice(0, 6);
}

function renderList() {
  layerList.innerHTML = "";
  // show top layer first in list
  [...state.layers].reverse().forEach((layer, ri) => {
    const i = state.layers.length - 1 - ri;
    const div = document.createElement("div");
    div.className = "layer" + (layer.id === state.selectedId ? " selected" : "");
    div.innerHTML = `<div class="row">
      <span>${layer.type === "image" ? "🖼" : "T"}</span>
      <strong>${layer.id}</strong>
      <span>${layer.type === "image" ? layer.w + "x" + layer.h : JSON.stringify(layer.text).slice(0, 24)}</span>
    </div>
    <div class="row">
      <button data-a="up" data-i="${i}">↑</button>
      <button data-a="down" data-i="${i}">↓</button>
    </div>`;
    div.addEventListener("click", (e) => {
      if (e.target.dataset.a) return;
      state.selectedId = layer.id; render();
    });
    div.querySelector('[data-a="up"]').addEventListener("click", () => moveLayer(i, 1));
    div.querySelector('[data-a="down"]').addEventListener("click", () => moveLayer(i, -1));
    layerList.appendChild(div);
  });
}

function moveLayer(i, dir) {
  // dir=+1 = move up (later in array = on top)
  const j = i + dir;
  if (j < 0 || j >= state.layers.length) return;
  [state.layers[i], state.layers[j]] = [state.layers[j], state.layers[i]];
  render();
}

function renderFields() {
  const layer = state.layers.find(l => l.id === state.selectedId);
  fields.innerHTML = "";
  if (!layer) { fields.innerHTML = "<em>none</em>"; return; }
  if (layer.type === "image") {
    fields.innerHTML = fieldsHtml(["x","y","w","h"]);
  } else {
    fields.innerHTML = `
      <div class="field"><label>text</label><input type="text" id="f_text" value="${escapeHtml(layer.text)}" style="width:120px"></div>
      <div class="field"><label>x</label><input type="number" id="f_x" value="${layer.x}"></div>
      <div class="field"><label>y</label><input type="number" id="f_y" value="${layer.y}"></div>
      <div class="field"><label>size</label><input type="number" id="f_size_pt" step="0.5" value="${layer.size_pt}"></div>
      <div class="field"><label>color</label><input type="text" id="f_color" value="${layer.color}" style="width:90px"></div>`;
    fields.querySelector("#f_text").addEventListener("input", e => { layer.text = e.target.value; render(); });
    fields.querySelector("#f_x").addEventListener("input", e => { layer.x = parseInt(e.target.value) || 0; render(); });
    fields.querySelector("#f_y").addEventListener("input", e => { layer.y = parseInt(e.target.value) || 0; render(); });
    fields.querySelector("#f_size_pt").addEventListener("input", e => { layer.size_pt = parseFloat(e.target.value) || 0; render(); });
    fields.querySelector("#f_color").addEventListener("input", e => { layer.color = e.target.value; render(); });
    return;
  }
  function fieldsHtml(keys) {
    return keys.map(k => `<div class="field"><label>${k}</label><input type="number" id="f_${k}" value="${layer[k]}"></div>`).join("");
  }
  ["x","y","w","h"].forEach(k => {
    fields.querySelector("#f_" + k).addEventListener("input", e => {
      layer[k] = parseInt(e.target.value) || 0;
      if (k === "w" && layer.h === 0) {} // no-op
      render();
    });
  });
}

function escapeHtml(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

// --- drag ---
let drag = null;
svg.addEventListener("pointerdown", e => {
  const t = e.target;
  if (!t.dataset || !t.dataset.id) return;
  const layer = state.layers.find(l => l.id === t.dataset.id);
  if (!layer) return;
  state.selectedId = layer.id; renderFields(); renderList();
  const pt = svgPoint(e);
  drag = { id: layer.id, startX: pt.x, startY: pt.y, origX: layer.x, origY: layer.y };
  svg.setPointerCapture(e.pointerId);
});
svg.addEventListener("pointermove", e => {
  if (!drag) return;
  const pt = svgPoint(e);
  const layer = state.layers.find(l => l.id === drag.id);
  if (!layer) return;
  layer.x = Math.round(drag.origX + (pt.x - drag.startX));
  layer.y = Math.round(drag.origY + (pt.y - drag.startY));
  render();
});
svg.addEventListener("pointerup", () => { drag = null; });

function svgPoint(e) {
  const r = svg.getBoundingClientRect();
  return { x: (e.clientX - r.left) * (state.canvas.width / r.width), y: (e.clientY - r.top) * (state.canvas.height / r.height) };
}

// --- actions ---
document.getElementById("fileInput").addEventListener("change", e => {
  const f = e.target.files[0];
  if (!f) return;
  const r = new FileReader();
  r.onload = () => {
    const img = new Image();
    img.onload = () => {
      state.counters.img++;
      const layer = { type: "image", id: "img_" + state.counters.img, src: r.result,
                      x: 20, y: 20, w: img.naturalWidth, h: img.naturalHeight };
      layer.path = f.name;
      state.layers.push(layer);
      state.selectedId = layer.id;
      render();
    };
    img.src = r.result;
  };
  r.readAsDataURL(f);
  e.target.value = "";
});

document.getElementById("btnText").addEventListener("click", () => {
  state.counters.txt++;
  const layer = { type: "text", id: "txt_" + state.counters.txt, text: "Hello",
                  x: 20, y: 40, font: "sans", size_pt: 24.0, color: "0xFF0000FF" };
  state.layers.push(layer);
  state.selectedId = layer.id;
  render();
});

document.getElementById("canvasW").addEventListener("input", e => { state.canvas.width = parseInt(e.target.value) || 800; render(); });
document.getElementById("canvasH").addEventListener("input", e => { state.canvas.height = parseInt(e.target.value) || 600; render(); });
document.getElementById("bgColor").addEventListener("input", e => { state.canvas.bg_color = e.target.value; render(); });

function u32(hex) { // 0xRRGGBBAA -> u32
  const m = /^0x([0-9a-fA-F]{8})$/.exec(hex);
  return m ? parseInt(m[1], 16) : 0;
}

document.getElementById("btnExportJson").addEventListener("click", () => {
  const c = state.canvas;
  const out = {
    canvas: { width: c.width, height: c.height, bg_color: u32(c.bg_color) },
    layers: state.layers.map(l => l.type === "image"
      ? { type: "image", path: l.path || l.src, x: l.x, y: l.y, w: l.w, h: l.h }
      : { type: "text", text: l.text, font: "sans", x: l.x, y: l.y, size_pt: l.size_pt, color: u32(l.color) })
  };
  const blob = new Blob([JSON.stringify(out, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "layout.json";
  a.click();
  URL.revokeObjectURL(a.href);
});

document.getElementById("btnExport").addEventListener("click", () => {
  const c = state.canvas;
  let out = `// Pillowcase Layout Composer — generated main.blood\n`;
  out += `// canvas.blood:23 - new_image(w, h) -> image.Image\n`;
  out += `let canvas = pillowcase.new_image(${c.width}, ${c.height})\n`;
  out += `let px = canvas.pixels.slice_mut(0, canvas.pixels.len())\n`;
  out += `// canvas.blood:75 - fill for background\n`;
  out += `pillowcase.fill(mut px, ${c.width}, ${c.height}, 0, 0, ${c.width}, ${c.height}, ${c.bg_color})\n`;
  for (const layer of state.layers) {
    if (layer.type === "image") {
      out += `// canvas.blood:153 - paste(mut dst_px, dst_w, dst_h, src, dx, dy)\n`;
      out += `pillowcase.paste(mut px, ${c.width}, ${c.height}, ${layer.id}, ${layer.x}, ${layer.y})\n`;
    } else {
      out += `// text.blood:30 - draw_text(px, w, h, cache, fs, slot, x, y_baseline, text, size_pt, color)\n`;
      out += `pillowcase.draw_text(mut px, ${c.width}, ${c.height}, mut cache, fs, 0, ${layer.x}, ${layer.y}, ${JSON.stringify(layer.text)}, ${layer.size_pt}, ${layer.color})\n`;
    }
  }
  const blob = new Blob([out], { type: "text/plain" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "main.blood";
  a.click();
  URL.revokeObjectURL(a.href);
});

render();
