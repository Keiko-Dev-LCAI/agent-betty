(() => {
  const root = document.documentElement;
  const vendor = root.dataset.abVendor || "this vendor";
  const reason = root.dataset.abStopReason || "";
  const stopped = root.dataset.abStop === "1";
  const text = stopped
    ? "Betty stopped: " + (reason || "this step isn't allowed")
    : "Betty is paying " + vendor + ". Stop";
  let bar = document.getElementById("ab-banner");
  if (!bar) {
    bar = document.createElement("div");
    bar.id = "ab-banner";
    bar.setAttribute("role", "status");
    bar.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:2147483647;background:#24185f;color:#fff;font:16px/1.4 sans-serif;padding:10px 16px;display:flex;gap:12px;align-items:center;";
    const label = document.createElement("span");
    label.id = "ab-banner-text";
    const stop = document.createElement("button");
    stop.id = "ab-stop";
    stop.type = "button";
    stop.textContent = "Stop";
    stop.style.cssText = "margin-left:auto;background:#fff;color:#24185f;border:0;border-radius:6px;padding:6px 12px;font-weight:700;cursor:pointer;";
    stop.addEventListener("click", () => {
      root.dataset.abStop = "1";
      chrome.runtime.sendMessage({ type: "stop" });
    });
    bar.append(label, stop);
    document.documentElement.append(bar);
  }
  const label = document.getElementById("ab-banner-text");
  if (label) label.textContent = text;
  const stop = document.getElementById("ab-stop");
  if (stop) stop.hidden = stopped;
})();
