import { requireWalletMoney } from "./walletmoney.js?v=20261225-13";

function storedToken() {
  if (localStorage.getItem("ab.stay") === "1") return localStorage.getItem("ab.token") || "";
  return sessionStorage.getItem("ab.token") || "";
}

let token = storedToken();
let stopped = false;
let onLost = () => {};
let onCatching = () => {};
let onReach = () => {};
let refreshFailed = false;
let refreshGoodStamp = "";

export function setRefreshGood(stamp) {
  refreshFailed = false;
  if (stamp) refreshGoodStamp = String(stamp);
}

export function refreshBannerStamp() {
  return refreshGoodStamp;
}

export function refreshIsFailed() {
  return refreshFailed;
}

function refreshRead(path, method) {
  const verb = method || "GET";
  if (verb !== "GET" && verb !== "HEAD") return false;
  const bare = String(path || "").split("?")[0];
  return bare === "/api/records" || bare.startsWith("/api/desk");
}

function watchRefresh(path, method, status, ok) {
  if (!refreshRead(path, method)) return;
  if (ok) {
    refreshFailed = false;
    return;
  }
  const code = Number(status);
  if (code === 0 || code >= 500) refreshFailed = true;
}

export function bindAuthLost(fn) {
  onLost = fn;
}

export function bindNet(hooks) {
  onCatching = (hooks && hooks.catching) || onCatching;
  onReach = (hooks && hooks.reach) || onReach;
}

function retrySeconds(response, data) {
  const header = Number(response.headers.get("retry-after"));
  if (Number.isFinite(header) && header > 0) return Math.min(30, header);
  const detail = data && data.detail;
  const match = typeof detail === "string" ? detail.match(/(\d+)\s+second/) : null;
  if (match) return Math.min(30, Number(match[1]));
  return 1;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function setToken(value, stay = false) {
  token = value || "";
  stopped = false;
  sessionStorage.removeItem("ab.token");
  localStorage.removeItem("ab.token");
  localStorage.removeItem("ab.stay");
  localStorage.removeItem("ab.exp");
  if (!token) return;
  if (stay) {
    localStorage.setItem("ab.token", token);
    localStorage.setItem("ab.stay", "1");
  } else {
    sessionStorage.setItem("ab.token", token);
  }
}

export function getToken() {
  return token;
}

function clearStoredToken() {
  token = "";
  sessionStorage.removeItem("ab.token");
  localStorage.removeItem("ab.token");
  localStorage.removeItem("ab.stay");
  localStorage.removeItem("ab.exp");
}

export async function api(path, options = {}) {
  if (stopped && !path.startsWith("/api/auth/")) {
    return { ok: false, status: 401, data: { detail: "Sign in again" } };
  }
  const headers = new Headers(options.headers || {});
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", "Bearer " + token);
  const method = options.method || "GET";
  const read = method === "GET" || method === "HEAD";
  let attempt = 0;
  while (attempt < 4) {
    attempt += 1;
    let response;
    try {
      response = await fetch(path, {
        method,
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
      });
    } catch {
      onReach(false);
      watchRefresh(path, method, 0, false);
      return { ok: false, status: 0, data: { detail: "The app couldn't reach its server." } };
    }
    let data = {};
    const text = await response.text();
    if (text) {
      try { data = JSON.parse(text); } catch { data = { detail: text.slice(0, 180) }; }
    }
    if (response.status === 429 && read && attempt < 4) {
      onCatching(true);
      await sleep(retrySeconds(response, data) * 1000);
      continue;
    }
    onCatching(false);
    if (response.ok) onReach(true);
    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      const sent = headers.get("Authorization") || "";
      if (sent && sent === ("Bearer " + token) && !stopped) {
        stopped = true;
        clearStoredToken();
        onLost();
      }
    }
    watchRefresh(path, method, response.status, response.ok);
    return { ok: response.ok, status: response.status, data };
  }
  return { ok: false, status: 429, data: { detail: "Too many requests. Wait a moment." } };
}

export const WALLET_NEED = "To sign in you need a wallet.";
export const WALLET_IS = "A wallet is a free app or browser add-on that proves it is you, like a key.";
export const DEMO_NO_COINS = "This demo needs no coins in it.";
export const SIGNIN_NO_COINS = "Signing in does not spend coins.";

export function missingWallet() {
  const error = new Error(`${WALLET_NEED} ${WALLET_IS}`);
  error.code = "need-wallet";
  return error;
}

export async function connectWallet() {
  if (!window.ethereum) throw missingWallet();
  let accounts;
  try {
    accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  } catch (error) {
    if (error && error.code === 4001) throw new Error("The wallet request was dismissed.");
    throw error;
  }
  if (!accounts || !accounts[0]) throw new Error("The wallet did not share an account.");
  return accounts[0];
}

export async function sendValueTransaction({ to, valueWei, data }) {
  await requireWalletMoney();
  if (!window.ethereum) throw missingWallet();
  const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  const from = accounts && accounts[0];
  if (!from) throw new Error("The wallet did not share an account.");
  const chain = await window.ethereum.request({ method: "eth_chainId" });
  if (chain !== "0x23f0") throw new Error("Switch the wallet to Lightchain mainnet.");
  const value = "0x" + BigInt(String(valueWei)).toString(16);
  try {
    return await window.ethereum.request({
      method: "eth_sendTransaction",
      params: [{ from, to, value, data: data || "0x" }],
    });
  } catch (error) {
    if (error && error.code === 4001) throw new Error("The wallet request was dismissed.");
    throw error;
  }
}

export async function signBaseUsdc(accept) {
  await requireWalletMoney();
  if (!window.ethereum) throw missingWallet();
  if (!accept || String(accept.scheme || "").toLowerCase() !== "exact") {
    throw new Error("Betty only signs an exact USDC payment.");
  }
  if (accept.network !== "eip155:8453") throw new Error("This price is not on Base.");
  const extra = accept.extra || {};
  if (!extra.name || String(extra.version || "") === "") {
    throw new Error("This price is missing the name and version needed to sign.");
  }
  const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  const from = accounts && accounts[0];
  if (!from) throw new Error("The wallet did not share an account.");
  const chain = await window.ethereum.request({ method: "eth_chainId" });
  if (chain !== "0x2105") throw new Error("Switch the wallet to Base.");
  const domain = {
    name: extra.name,
    version: String(extra.version),
    chainId: 8453,
    verifyingContract: accept.asset,
  };
  const nonceBytes = crypto.getRandomValues(new Uint8Array(32));
  const nonce = "0x" + [...nonceBytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  const now = Math.floor(Date.now() / 1000);
  const authorization = {
    from,
    to: accept.payTo,
    value: String(accept.maxAmountRequired || accept.amount),
    validAfter: "0",
    validBefore: String(now + Number(accept.maxTimeoutSeconds || 60)),
    nonce,
  };
  const types = {
    EIP712Domain: [
      { name: "name", type: "string" },
      { name: "version", type: "string" },
      { name: "chainId", type: "uint256" },
      { name: "verifyingContract", type: "address" },
    ],
    TransferWithAuthorization: [
      { name: "from", type: "address" },
      { name: "to", type: "address" },
      { name: "value", type: "uint256" },
      { name: "validAfter", type: "uint256" },
      { name: "validBefore", type: "uint256" },
      { name: "nonce", type: "bytes32" },
    ],
  };
  let signature = "";
  try {
    signature = await window.ethereum.request({
      method: "eth_signTypedData_v4",
      params: [from, JSON.stringify({ types, domain, primaryType: "TransferWithAuthorization", message: authorization })],
    });
  } catch (error) {
    if (error && error.code === 4001) throw new Error("The wallet request was dismissed.");
    throw error;
  }
  const payload = {
    x402Version: Number(accept.x402Version || 1),
    scheme: accept.scheme || "exact",
    network: accept.network,
    payload: { signature, authorization },
  };
  return btoa(JSON.stringify(payload));
}

export async function sendSelfTransaction(dataHex) {
  await requireWalletMoney();
  if (!window.ethereum) throw missingWallet();
  const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  const from = accounts && accounts[0];
  if (!from) throw new Error("The wallet did not share an account.");
  const chain = await window.ethereum.request({ method: "eth_chainId" });
  if (chain !== "0x23f0") throw new Error("Switch the wallet to Lightchain mainnet.");
  try {
    return await window.ethereum.request({
      method: "eth_sendTransaction",
      params: [{ from, to: from, value: "0x0", data: dataHex }],
    });
  } catch (error) {
    if (error && error.code === 4001) throw new Error("The wallet request was dismissed.");
    throw error;
  }
}

export async function personalSign(message, address) {
  const hex = "0x" + Array.from(new TextEncoder().encode(message)).map((byte) => byte.toString(16).padStart(2, "0")).join("");
  try {
    return await window.ethereum.request({ method: "personal_sign", params: [hex, address] });
  } catch (error) {
    if (error && error.code === 4001) throw new Error("The wallet request was dismissed.");
    return window.ethereum.request({ method: "personal_sign", params: [message, address] });
  }
}
