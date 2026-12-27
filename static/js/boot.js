import { start } from "./app.js?v=20261225-13";

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js?v=20261225-13").catch(() => {});
}

start();
