const params = new URLSearchParams(location.search);
const origin = oneSite(params.get("origin") || "");
const host = params.get("host") || "this site";
const why = params.get("why") === "desk" ? "desk" : "pay";
document.getElementById("ask").textContent = "Betty needs to open " + host + ".";
document.getElementById("why").textContent = why === "desk"
  ? "She needs it to read this desk while she pays."
  : "She needs it to pay this bill on that site.";
document.getElementById("box").textContent = "Chrome will show its own box next. That box says Agent Betty wants to read and change your data on " + host + ".";

let asked = false;

function oneSite(value) {
  try {
    const parsed = new URL(value);
    if (parsed.protocol !== "https:" || parsed.origin !== value) return "";
    return parsed.origin;
  } catch {
    return "";
  }
}

async function finish(ok) {
  if (asked) return;
  asked = true;
  document.getElementById("yes").disabled = true;
  document.getElementById("no").disabled = true;
  if (ok && origin) {
    const granted = await chrome.permissions.request({ origins: [origin + "/*"] });
    chrome.runtime.sendMessage({ type: "perm", ok: granted === true });
    return;
  }
  chrome.runtime.sendMessage({ type: "perm", ok: false });
}

document.getElementById("yes").addEventListener("click", () => finish(true));
document.getElementById("no").addEventListener("click", () => finish(false));
