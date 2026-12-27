/** One-shot motions. Loops stay in CSS: Betty's float, bubbles, and the job spinner. */

const COLORS = ["#5B4BFF", "#DD00AC", "#EE11FB", "#E0284F", "#CCCEEF"];

function reduced() {
  return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function readSet(key) {
  try { return new Set(JSON.parse(sessionStorage.getItem(key) || "[]")); }
  catch { return new Set(); }
}

function writeSet(key, values) {
  try { sessionStorage.setItem(key, JSON.stringify([...values].slice(-80))); }
  catch { /* the motion still plays this once */ }
}

function dollars(cents) {
  const value = Math.max(0, Math.trunc(Number(cents) || 0));
  const whole = String(Math.trunc(value / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `$${whole}.${String(value % 100).padStart(2, "0")}`;
}

function countUp(root) {
  const tiles = [...root.querySelectorAll("[data-count]")];
  if (!tiles.length) return;
  if (reduced() || sessionStorage.getItem("ab.countDone") === "1") return;
  sessionStorage.setItem("ab.countDone", "1");
  const started = performance.now();
  const targets = tiles.map((el) => Number(el.dataset.count) || 0);
  const tick = (now) => {
    const t = Math.min(1, (now - started) / 700);
    tiles.forEach((el, index) => {
      if (!el.isConnected) return;
      el.textContent = dollars(Math.round(targets[index] * t));
    });
    if (t < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function stamps(root) {
  const seen = readSet("ab.paidSeen");
  const ready = sessionStorage.getItem("ab.paidReady") === "1";
  root.querySelectorAll("a.paid-badge").forEach((el) => {
    const id = el.getAttribute("href") || "";
    if (ready && id && !seen.has(id) && !reduced()) el.classList.add("motion-stamp");
    if (id) seen.add(id);
  });
  sessionStorage.setItem("ab.paidReady", "1");
  writeSet("ab.paidSeen", seen);
}

function confetti(root) {
  const line = root.querySelector(".motion-paid");
  if (!line) return;
  const id = line.dataset.run || "";
  const seen = readSet("ab.confetti");
  if (!id || seen.has(id) || reduced()) return;
  seen.add(id);
  writeSet("ab.confetti", seen);
  line.classList.add("go");
  const box = document.createElement("div");
  box.className = "confetti";
  for (let i = 0; i < 12; i += 1) {
    const bit = document.createElement("i");
    bit.style.setProperty("--x", `${(i - 6) * 18}px`);
    bit.style.setProperty("--y", `${-40 - (i % 4) * 16}px`);
    bit.style.setProperty("--r", `${i * 30}deg`);
    bit.style.background = COLORS[i % COLORS.length];
    bit.style.left = "50%";
    box.appendChild(bit);
  }
  line.after(box);
}

function toasts(root) {
  const seen = readSet("ab.toastSeen");
  const ready = sessionStorage.getItem("ab.toastReady") === "1";
  root.querySelectorAll(".toast").forEach((el) => {
    const id = el.dataset.id || "";
    if (ready && id && !seen.has(id) && !reduced()) el.classList.add("motion-in");
    if (id) seen.add(id);
  });
  sessionStorage.setItem("ab.toastReady", "1");
  writeSet("ab.toastSeen", seen);
}

export function decorateMotion(root) {
  if (!root) return;
  countUp(root);
  stamps(root);
  confetti(root);
  toasts(root);
}
