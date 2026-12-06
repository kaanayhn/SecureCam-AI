import { feedback, json } from "./common.js";

const id = (name) => document.getElementById(name);
const form = id("settings-form");
const fields = ["confidence", "required_frames", "cooldown_seconds", "capture_fps", "retention_days", "max_events"];
const button = id("save-settings");

function render(settings) {
  for (const name of fields) form.elements[name].value = settings[name];
  id("ai-enabled").textContent = settings.ai_enabled ? "Etkin" : "Kapalı";
  id("ai-device").textContent = settings.ai_device;
  id("camera-source").textContent = ({ esp32: "ESP32", fixture: "Test karesi", webcam: "Webcam" })[settings.camera_source] || "—";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = Object.fromEntries(fields.map((field) => [field, form.elements[field].valueAsNumber]));
  button.disabled = true;
  feedback(id("settings-note"), "Ayarlar kaydediliyor…");
  try {
    const saved = await json("/api/settings", { method: "PUT", body });
    render(saved);
    feedback(id("settings-note"), "Ayarlar kaydedildi." + (saved.ai_enabled ? " AI ayarları sonraki kareden itibaren uygulanır." : ""), "success");
  } catch (error) {
    feedback(id("settings-note"), error.message, "error");
  } finally {
    button.disabled = false;
  }
});

try {
  render(await json("/api/settings"));
  button.disabled = false;
  feedback(id("settings-note"), "");
} catch (error) {
  feedback(id("settings-note"), error.message, "error");
}
