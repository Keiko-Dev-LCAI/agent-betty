const PAGE_BUILD = "20261225-13";
const BRIDGE = "https://bridge.lightchain.ai";

export const OUTSIDE_ATTRS = 'target="_blank" rel="noopener"';

function escAttr(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

export function outsideLink(href, label) {
  return `<a href="${escAttr(href)}" ${OUTSIDE_ATTRS}>${escAttr(label)}</a>`;
}

function media(query) {
  try {
    return !!(window.matchMedia && window.matchMedia(query).matches);
  } catch {
    return false;
  }
}

export function installKind(options = {}) {
  if (media("(display-mode: standalone)")) return "installed";
  const nav = typeof navigator === "undefined" ? null : navigator;
  if (nav && typeof nav.standalone === "boolean" && nav.standalone) return "installed";
  if (options.installPrompt) return "prompt";
  if (nav && typeof nav.standalone === "boolean") return "home-share";
  if (media("(pointer: coarse)") && !media("(hover: hover)")) return "home-menu";
  return "none";
}

function installBlock(options) {
  if (options.install === false) return "";
  const kind = installKind(options);
  if (kind === "prompt") {
    return `<button type="button" class="btn ghost" data-action="pwa-install">Install</button>`;
  }
  if (kind === "home-share") {
    return `<p class="install-steps"><b>Add Betty to your home screen</b> Tap Share, then Add to Home Screen.</p>`;
  }
  if (kind === "home-menu") {
    return `<p class="install-steps"><b>Add Betty to your home screen</b> Open the browser menu, then Add to Home Screen.</p>`;
  }
  return "";
}

export function footerHTML(extra = "", options = {}) {
  const build = options.build || PAGE_BUILD;
  const terms = options.terms || `<button type="button" class="btn ghost" data-action="open-notice">Terms</button>`;
  const install = installBlock(options);
  const logo = `/brand/logo.svg?v=${build}`;
  const coins = options.demo
    ? ""
    : outsideLink(BRIDGE, "Get Lightchain coins on the Lightchain bridge");
  return `<footer class="kit">
    ${coins}
    ${terms}
    ${install}
    <span class="built">Built on <img src="${logo}" alt="Lightchain"></span>
    ${extra}
    <span class="build">${build}</span>
  </footer>`;
}
