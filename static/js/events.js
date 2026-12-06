import { feedback, jpeg, json, timeLabel } from "./common.js";

const id = (name) => document.getElementById(name);
const filters = id("filters");
const rows = id("event-rows");
const dialog = id("photo-dialog");
const statuses = { APPLIED: "Uygulandı", SENT: "Gönderildi", FAILED: "Başarısız", PENDING: "Bekliyor", SKIPPED: "Atlandı", UNKNOWN: "Belirsiz" };
const pageSize = 20;
let offset = 0, loading = false, photoUrl, photoRequest;

function entry(text) {
  const cell = document.createElement("td");
  cell.textContent = text;
  return cell;
}

function render(items) {
  rows.replaceChildren();
  for (const event of items) {
    const row = rows.insertRow();
    row.append(
      entry(timeLabel.format(new Date(event.created_at))), entry(event.type === "zone_violation" ? "Bölge ihlali" : event.type),
      entry(event.mode), entry(event.person_count), entry(event.confidence == null ? "—" : `%${Math.round(event.confidence * 100)}`),
      entry(statuses[event.alarm_status] || "—"), entry(statuses[event.notification_status] || "—"),
    );
    const photo = row.insertCell();
    if (event.has_image) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = "Görüntüle";
      button.addEventListener("click", () => openPhoto(event.id));
      photo.append(button);
    } else photo.textContent = "Fotoğraf yok";
  }
}

async function load() {
  if (loading) return;
  loading = true;
  id("previous").disabled = true;
  id("next").disabled = true;
  filters.querySelector("button").disabled = true;
  feedback(id("event-note"), "Olaylar yükleniyor…");
  try {
    const params = new URLSearchParams({ limit: pageSize, offset });
    for (const [name, value] of new FormData(filters)) if (value) params.set(name, value);
    const data = await json(`/api/events?${params}`);
    render(data.items);
    id("page-number").textContent = `Sayfa ${Math.floor(offset / pageSize) + 1}`;
    id("previous").disabled = offset === 0;
    id("next").disabled = !data.has_more;
    feedback(id("event-note"), data.items.length ? "" : "Bu filtrelerle eşleşen olay kaydı yok.");
  } catch (error) {
    rows.replaceChildren();
    feedback(id("event-note"), error.message, "error");
    id("previous").disabled = offset === 0;
  } finally {
    loading = false;
    filters.querySelector("button").disabled = false;
  }
}

function resetPhoto() {
  photoRequest?.abort();
  photoRequest = null;
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = null;
  id("event-photo").removeAttribute("src");
  id("event-photo").hidden = true;
}

async function openPhoto(eventId) {
  resetPhoto();
  const controller = new AbortController();
  photoRequest = controller;
  feedback(id("photo-note"), "Olay fotoğrafı yükleniyor…");
  if (!dialog.open) dialog.showModal();
  try {
    const image = await jpeg(`/api/events/${encodeURIComponent(eventId)}/image`, { signal: controller.signal });
    if (controller.signal.aborted) return;
    photoUrl = URL.createObjectURL(image);
    id("event-photo").src = photoUrl;
    id("event-photo").hidden = false;
    feedback(id("photo-note"), "");
  } catch (error) {
    if (!controller.signal.aborted) feedback(id("photo-note"), error.message, "error");
  }
}

filters.addEventListener("submit", (event) => { event.preventDefault(); offset = 0; load(); });
id("previous").addEventListener("click", () => { if (!loading) { offset -= pageSize; load(); } });
id("next").addEventListener("click", () => { if (!loading) { offset += pageSize; load(); } });
id("close-photo").addEventListener("click", () => dialog.close());
dialog.addEventListener("close", resetPhoto);
window.addEventListener("pagehide", resetPhoto);
await load();
