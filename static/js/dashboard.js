import { feedback, json, request, timeLabel } from "./common.js";

const id = (name) => document.getElementById(name);
const buttons = [...document.querySelectorAll("[data-action]")];
const photoButtons = [id("take-photo"), id("take-photo-direct")];
const aiLabels = { off: "Kapalı", starting: "Başlatılıyor", healthy: "Sağlıklı", error: "Hatalı", stale: "Güncelliğini yitirmiş" };
const telegramLabels = { unconfigured: "Yapılandırılmamış", configured: "Yapılandırıldı", test: "Test göndericisi", real: "Gerçek Telegram açık" };
let timer, pending, controlBusy = false, online = false, objectUrl;

function setButtons() {
  for (const button of buttons) button.disabled = controlBusy || !online;
}

function showStatus(data) {
  online = data.online === true;
  const state = data.device;
  feedback(id("connection"), online ? "Çevrimiçi" : "Çevrimdışı", online ? "success" : "warning");
  feedback(id("mode"), state?.mode || "—");
  feedback(id("armed"), state ? state.armed ? "Kurulu" : "Devre dışı" : "—", state?.armed ? "success" : "");
  feedback(id("alarm"), state ? state.alarm_active ? "Aktif" : "Pasif" : "—", state?.alarm_active ? "error" : "");
  feedback(id("camera"), state ? state.camera_ok ? "Sağlıklı" : "Hatalı" : "—", state ? state.camera_ok ? "success" : "warning" : "");
  feedback(id("ai"), aiLabels[data.ai_status] || "—", data.ai_status === "healthy" ? "success" : ["stale", "error"].includes(data.ai_status) ? "warning" : "");
  feedback(id("telegram"), telegramLabels[data.telegram] || "—");
  id("connection-note").hidden = online;
  if (!online) {
    feedback(id("connection-note"), data.message || "ESP32 ile bağlantı kurulamıyor.", "warning");
  }
  if (objectUrl && (!online || state?.camera_ok === false)) {
    feedback(id("snapshot-note"), "Gösterilen fotoğraf önceki çekime ait.", "warning");
  }
  setButtons();
}

function refresh() {
  if (pending) return pending;
  pending = json("/api/device/status").then(showStatus).catch((error) => {
    showStatus(typeof error.detail === "object" && error.detail !== null ? error.detail : { message: error.message });
  }).finally(() => { pending = null; });
  return pending;
}

function schedule() {
  clearTimeout(timer);
  if (!document.hidden && !controlBusy) {
    timer = setTimeout(async () => { await refresh(); schedule(); }, 3000);
  }
}

for (const button of buttons) {
  button.addEventListener("click", async () => {
    if (controlBusy) return;
    controlBusy = true;
    clearTimeout(timer);
    setButtons();
    feedback(id("control-note"), "Komut gönderiliyor…");
    try {
      await pending;
      await json("/api/device/control", { method: "POST", body: { action: button.dataset.action } });
      feedback(id("control-note"), "Cihaz komutu onayladı.", "success");
    } catch (error) {
      feedback(id("control-note"), error.message, "error");
    } finally {
      await refresh();
      controlBusy = false;
      setButtons();
      schedule();
    }
  });
}

async function takePhoto(direct) {
  for (const button of photoButtons) button.disabled = true;
  feedback(id("snapshot-note"), "Fotoğraf alınıyor…");
  let nextUrl;
  try {
    const response = await request(direct ? "/api/device/snapshot?fresh=true" : "/api/device/snapshot");
    if (!response.headers.get("Content-Type")?.startsWith("image/jpeg")) {
      throw new Error("Geçerli bir JPEG alınamadı.");
    }
    const fromAi = response.headers.get("X-Snapshot-Source") === "ai";
    const maxAge = Number(response.headers.get("X-Snapshot-Max-Age-Ms"));
    const receivedAt = new Date();
    nextUrl = URL.createObjectURL(await response.blob());
    const decoded = new Image();
    decoded.src = nextUrl;
    await decoded.decode();
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = nextUrl;
    nextUrl = null;
    id("snapshot").src = objectUrl;
    id("snapshot").hidden = false;
    id("snapshot-empty").hidden = true;
    id("snapshot-time").textContent = `Alındığı saat ${timeLabel.format(receivedAt)}`;
    feedback(id("snapshot-note"), fromAi
      ? `AI karesi. Sunucu yanıt verdiğinde en fazla ${(maxAge / 1000).toFixed(1)} saniye önce çekilmişti.`
      : "Tek kare. Canlı yayın değil.");
  } catch (error) {
    if (nextUrl) URL.revokeObjectURL(nextUrl);
    feedback(id("snapshot-note"), error.message + (objectUrl ? " Önceki fotoğraf gösteriliyor." : ""), "error");
  } finally {
    for (const button of photoButtons) button.disabled = false;
  }
}

photoButtons[0].addEventListener("click", () => takePhoto(false));
photoButtons[1].addEventListener("click", () => takePhoto(true));

document.addEventListener("visibilitychange", async () => {
  clearTimeout(timer);
  if (!document.hidden && !controlBusy) { await refresh(); schedule(); }
});
window.addEventListener("pagehide", () => {
  clearTimeout(timer);
  if (objectUrl) URL.revokeObjectURL(objectUrl);
});
await refresh();
schedule();
