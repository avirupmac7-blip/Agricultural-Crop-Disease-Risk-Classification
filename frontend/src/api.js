const j = async (r) => {
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  return r.json();
};
export const getCrops = () => fetch("/api/crops").then(j);
export const predict = (form) => fetch("/api/predict", { method: "POST", body: form }).then(j);
export const getHistory = (field) => fetch("/api/history" + (field ? `?field=${encodeURIComponent(field)}` : "")).then(j);
export const getOutbreaks = () => fetch("/api/outbreaks").then(j);
export const seedOutbreaks = () => fetch("/api/outbreaks/seed", { method: "POST" }).then(j);
export const chat = (message, lang, context) =>
  fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, lang, context }) }).then(j);
export const getGuide = () => fetch("/api/guide").then(j);
