export function originAllowed(origin) {
  const text = String(origin || "").trim().replace(/\/$/, "");
  if (!text) return true;
  let url;
  try { url = new URL(text); } catch { return false; }
  if (url.username || url.password || url.search || url.hash) return false;
  if (url.pathname !== "/" && url.pathname !== "") return false;
  if (url.protocol === "https:") return true;
  if (url.protocol === "http:") return url.hostname === "localhost" || url.hostname === "127.0.0.1";
  return false;
}

const form = typeof document === "undefined" ? null : document.querySelector("form");
if (form && typeof chrome !== "undefined") {
  const input = form.elements.origin;
  const saved = document.getElementById("saved");
  const stored = await chrome.storage.local.get(["origin"]);
  if (stored.origin) input.value = stored.origin;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const origin = String(input.value || "").trim().replace(/\/$/, "");
    if (origin && !originAllowed(origin)) {
      saved.textContent = "Enter an origin like https://betty.example";
      return;
    }
    await chrome.storage.local.set({ origin: origin || "https://agentbetty.win" });
    saved.textContent = "Saved. Edit externally_connectable in manifest.json to match before you reload the extension.";
  });
}
