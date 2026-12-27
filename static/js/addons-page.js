import { fillAddons } from "./addons.js?v=20261225-13";

const root = document.getElementById("addons");
if (root) {
  fillAddons(root, () => fetch("/api/config").then((response) => response.json()));
}

window.addEventListener("keydown", (event) => {
  const tab = event.target && event.target.closest && event.target.closest("[role=tab]");
  if (!tab) return;
  const list = tab.closest("[role=tablist]");
  if (!list) return;
  const tabs = [...list.querySelectorAll("[role=tab]")];
  const index = tabs.indexOf(tab);
  let next = -1;
  if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % tabs.length;
  if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + tabs.length) % tabs.length;
  if (event.key === "Home") next = 0;
  if (event.key === "End") next = tabs.length - 1;
  if (next < 0) return;
  event.preventDefault();
  tabs[next].focus();
  if (tabs[next].hash) location.hash = tabs[next].hash;
});
