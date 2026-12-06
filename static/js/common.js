const csrf = document.querySelector('meta[name="csrf-token"]')?.content;

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : detail?.message || "İstek tamamlanamadı.");
    this.status = status;
    this.detail = detail;
  }
}

export async function request(path, { method = "GET", body, signal } = {}) {
  const headers = {};
  if (method !== "GET") headers["X-CSRF-Token"] = csrf;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    signal, cache: "no-store", credentials: "same-origin",
  });
  if (!response.ok) {
    if (response.status === 401) location.assign("/login");
    const payload = await response.json().catch(() => ({}));
    throw new ApiError(response.status, payload.detail);
  }
  return response;
}

export async function json(path, options) {
  return (await request(path, options)).json();
}

export async function jpeg(path, options) {
  const response = await request(path, options);
  if (!response.headers.get("Content-Type")?.startsWith("image/jpeg")) {
    throw new Error("Geçerli bir JPEG alınamadı.");
  }
  return response.blob();
}

export function feedback(element, message, tone = "") {
  element.textContent = message;
  element.classList.remove("success", "warning", "error");
  if (tone) element.classList.add(tone);
}

export const timeLabel = new Intl.DateTimeFormat("tr-TR", {
  timeZone: "Europe/Istanbul", dateStyle: "short", timeStyle: "medium",
});
