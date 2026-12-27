import { esc } from "./format.js?v=20261225-13";

const CHANNEL = "ab-x-connect";

export function connectForm(s) {
  const note = esc((s && s.xNote) || "X's price may change.");
  const media = s && s.xMediaNote ? `<p>${esc(s.xMediaNote)}</p>` : "";
  const read = s && s.xUserNote ? `<p>${esc(s.xUserNote)}</p>` : "";
  return `<h3>X</h3><p>New. Not yet tried on a real X account.</p><p>${note}</p>${read}${media}<p>Make an X app for this business and buy its credits. Add this callback: this desk's address plus /connect/x.</p><form class="stack" data-x-connect="1"><label>Client id<input name="x_client" maxlength="200" autocomplete="off"></label><label>Client secret<input name="x_secret" type="password" maxlength="200" autocomplete="new-password"></label><p class="row"><button type="button" class="btn" data-action="helper-x-connect">Connect X</button></p></form>`;
}

export function connectedLine(account, attached) {
  const picture = attached ? "<p>A picture is attached. Betty does not describe this picture.</p>" : "";
  const who = account ? `Account: @${esc(account)}` : "The account name was not read.";
  return `<p>New. Not yet tried on a real X account.</p><p>${who}</p><label>Picture<input type="file" accept="image/jpeg,image/png,image/webp" data-action="helper-x-picture"></label>${picture}<p class="row"><button type="button" class="btn ghost" data-action="helper-x-disconnect">Disconnect</button></p>`;
}

export function handoff(search) {
  const params = new URLSearchParams(String(search || ""));
  return {
    path: "/connect/x",
    sentence: params.get("error") ? "X did not connect. You can close this window." : "You can close this window.",
    message: {
      code: params.get("code") || "",
      state: params.get("state") || "",
      problem: params.get("error") || "",
    },
  };
}

function b64url(bytes) {
  let text = "";
  for (const byte of bytes) text += String.fromCharCode(byte);
  return btoa(text).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export async function pkce() {
  const random = new Uint8Array(32);
  crypto.getRandomValues(random);
  const verifier = b64url(random);
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  const stateBytes = new Uint8Array(16);
  crypto.getRandomValues(stateBytes);
  return { verifier, challenge: b64url(new Uint8Array(digest)), state: b64url(stateBytes) };
}

export function openSignIn(url) {
  if (!window.open) return false;
  const child = window.open(url, "ab-x-connect", "popup,width=480,height=720");
  return !!child;
}

export function waitForCode(state, ms) {
  return new Promise((resolve) => {
    const channel = new BroadcastChannel(CHANNEL);
    const timer = setTimeout(() => {
      channel.close();
      resolve(null);
    }, ms);
    channel.onmessage = (event) => {
      const data = event.data || {};
      if (data.state !== state) return;
      clearTimeout(timer);
      channel.close();
      resolve({ code: String(data.code || ""), problem: String(data.problem || "") });
    };
  });
}

export async function redrawPicture(file) {
  if (!file || typeof document === "undefined" || !document.createElement) {
    return { error: "That picture could not be read." };
  }
  try {
    const bitmap = await createImageBitmap(file);
    const limit = 1280;
    const scale = Math.min(1, limit / Math.max(bitmap.width, bitmap.height));
    const width = Math.max(1, Math.round(bitmap.width * scale));
    const height = Math.max(1, Math.round(bitmap.height * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const pen = canvas.getContext("2d");
    pen.drawImage(bitmap, 0, 0, width, height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.8));
    if (!blob || blob.size > 30000) return { error: "That picture is too big." };
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let binary = "";
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return { data: btoa(binary) };
  } catch {
    return { error: "That picture could not be read." };
  }
}
