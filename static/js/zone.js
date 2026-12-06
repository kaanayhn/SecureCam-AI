import { feedback, jpeg, json } from "./common.js";

const id = (name) => document.getElementById(name);
const canvas = id("zone-canvas");
const ctx = canvas.getContext("2d");
const save = id("save-zone");
let points = [], defaults = [], picture, drag = null, ready = false, saving = false, photoLoading = false;

function cross(a, b, c) {
  return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
}

function overlaps(a, b, c) {
  return [0, 1].every((i) => c[i] >= Math.min(a[i], b[i]) && c[i] <= Math.max(a[i], b[i]));
}

function intersects(a, b, c, d) {
  const [u, v, w, x] = [cross(a, b, c), cross(a, b, d), cross(c, d, a), cross(c, d, b)];
  return (u * v < 0 && w * x < 0) || (u === 0 && overlaps(a, b, c)) || (v === 0 && overlaps(a, b, d))
    || (w === 0 && overlaps(c, d, a)) || (x === 0 && overlaps(c, d, b));
}

function valid() {
  const count = points.length;
  if (count < 3 || count > 64 || new Set(points.map((p) => p.join(","))).size !== count) return false;
  let area = 0;
  for (const [i, a] of points.entries()) {
    const b = points[(i + 1) % count];
    const c = points[(i + 2) % count];
    area += a[0] * b[1] - b[0] * a[1];
    if (cross(a, b, c) === 0 && (a[0] - b[0]) * (c[0] - b[0]) + (a[1] - b[1]) * (c[1] - b[1]) > 0) return false;
    for (let j = i + 2; j < count; j++) {
      if (i === 0 && j === count - 1) continue;
      if (intersects(a, b, points[j], points[(j + 1) % count])) return false;
    }
  }
  return Math.abs(area) > 1e-8;
}

function draw() {
  const { width, height } = canvas;
  const scale = width / (canvas.clientWidth || width);
  ctx.fillStyle = "#0a1422";
  ctx.fillRect(0, 0, width, height);
  if (picture) ctx.drawImage(picture, 0, 0, width, height);
  const suitable = valid();
  ctx.beginPath();
  for (const [index, [x, y]] of points.entries()) {
    ctx[index ? "lineTo" : "moveTo"](x * width, y * height);
  }
  if (points.length >= 3) {
    ctx.closePath();
    ctx.fillStyle = suitable ? "#4c97ff40" : "#f57d7d40";
    ctx.fill();
  }
  ctx.lineWidth = 2 * scale;
  ctx.strokeStyle = suitable ? "#7db2ff" : "#ff9c9c";
  ctx.stroke();
  for (const [x, y] of points) {
    ctx.beginPath();
    ctx.arc(x * width, y * height, 5 * scale, 0, 2 * Math.PI);
    ctx.fillStyle = "#e4efff";
    ctx.fill();
    ctx.stroke();
  }
  save.disabled = !ready || !suitable || saving;
  id("undo-point").disabled = !ready || !points.length || saving;
  id("clear-points").disabled = !ready || !points.length || saving;
  id("reset-zone").disabled = !ready || saving;
  id("load-photo").disabled = !ready || photoLoading;
}

function coordinates(event) {
  const rect = canvas.getBoundingClientRect();
  const clamp = (number) => Math.max(0, Math.min(1, number));
  return [
    clamp((event.clientX - rect.left - canvas.clientLeft) / canvas.clientWidth),
    clamp((event.clientY - rect.top - canvas.clientTop) / canvas.clientHeight),
  ];
}

function edited() {
  draw();
  feedback(id("zone-note"), valid() ? "Kaydedilmemiş değişiklikler." : "En az üç noktayla kesişmeyen, alanı olan bir bölge çizin.", valid() ? "" : "warning");
}

canvas.addEventListener("pointerdown", (event) => {
  if (!ready || saving || drag !== null || event.button !== 0) return;
  const at = coordinates(event);
  const near = points.findIndex(([x, y]) => Math.hypot((x - at[0]) * canvas.clientWidth, (y - at[1]) * canvas.clientHeight) < 14);
  if (near < 0) {
    if (points.length >= 64) return;
    points.push(at);
  }
  drag = { index: near < 0 ? points.length - 1 : near, pointer: event.pointerId };
  canvas.setPointerCapture(event.pointerId);
  edited();
});
canvas.addEventListener("pointermove", (event) => {
  if (!drag || drag.pointer !== event.pointerId) return;
  points[drag.index] = coordinates(event);
  edited();
});
canvas.addEventListener("lostpointercapture", () => { drag = null; });
id("undo-point").addEventListener("click", () => { points.pop(); edited(); });
id("clear-points").addEventListener("click", () => { points = []; edited(); });
id("reset-zone").addEventListener("click", () => { points = defaults.map((point) => [...point]); edited(); });
id("load-photo").addEventListener("click", async () => {
  photoLoading = true;
  draw();
  try {
    const next = await createImageBitmap(await jpeg("/api/device/snapshot"));
    picture?.close();
    picture = next;
    canvas.width = next.width;
    canvas.height = next.height;
    draw();
    feedback(id("zone-note"), "Kamera fotoğrafı alındı.", "success");
  } catch (error) {
    feedback(id("zone-note"), error.message + (picture ? " Önceki fotoğraf gösteriliyor." : ""), "error");
  } finally {
    photoLoading = false;
    draw();
  }
});
save.addEventListener("click", async () => {
  if (!valid() || saving) return;
  saving = true;
  draw();
  try {
    const saved = await json("/api/zone", { method: "PUT", body: { points } });
    points = saved.points;
    feedback(id("zone-note"), "Güvenlik bölgesi kaydedildi.", "success");
  } catch (error) {
    feedback(id("zone-note"), error.message, "error");
  } finally {
    saving = false;
    draw();
  }
});
new ResizeObserver(draw).observe(canvas);
window.addEventListener("pagehide", () => picture?.close());
try {
  const zone = await json("/api/zone");
  points = zone.points;
  defaults = zone.default_points;
  ready = true;
  feedback(id("zone-note"), "");
} catch (error) {
  feedback(id("zone-note"), error.message, "error");
}
draw();
