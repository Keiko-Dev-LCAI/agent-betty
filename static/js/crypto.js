const SALT = new TextEncoder().encode("AgentBetty.hkdf.v1");
const subtle = globalThis.crypto.subtle;

export function bytesToB64(bytes) {
  const view = bytes instanceof ArrayBuffer ? new Uint8Array(bytes) : bytes;
  let text = "";
  for (let i = 0; i < view.length; i += 1) text += String.fromCharCode(view[i]);
  return btoa(text);
}

export function b64ToBytes(text) {
  const raw = atob(text);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) out[i] = raw.charCodeAt(i);
  return out;
}

export function hexToBytes(hex) {
  const clean = String(hex || "").replace(/^0x/i, "");
  const out = new Uint8Array(clean.length / 2);
  for (let i = 0; i < out.length; i += 1) out[i] = Number.parseInt(clean.slice(i * 2, i * 2 + 2), 16);
  return out;
}

async function hkdfKey(rawBytes, info, usages, extractable = false) {
  const material = await subtle.importKey("raw", rawBytes, "HKDF", false, ["deriveKey"]);
  return subtle.deriveKey(
    { name: "HKDF", hash: "SHA-256", salt: SALT, info: new TextEncoder().encode(info) },
    material,
    { name: "AES-GCM", length: 256 },
    extractable,
    usages,
  );
}

export function legacyVaultMessage(wallet) {
  return `AgentBetty vault key v1 | ${wallet}`;
}

export function vaultMessage(domain, wallet, salt) {
  const host = String(domain || "").trim().toLowerCase().replace(/\.+$/, "");
  const account = String(wallet || "").trim();
  const nonce = String(salt || "").trim().toLowerCase();
  if (!host || !account || !/^[0-9a-f]{64}$/.test(nonce)) {
    throw new Error("This site has not issued a vault salt yet.");
  }
  return [
    `${host} wants you to unlock an Agent Betty vault:`,
    account,
    "",
    "This signature unlocks only this site's vault.",
    `URI: https://${host}`,
    "Version: 1",
    `Salt: ${nonce}`,
  ].join("\n");
}

export async function deriveKek(signatureHex) {
  return hkdfKey(hexToBytes(signatureHex), "member-kek", ["encrypt", "decrypt", "wrapKey", "unwrapKey"], true);
}

export async function generateMemberKeys() {
  return subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
}

export async function exportPublic(key) {
  return bytesToB64(await subtle.exportKey("spki", key));
}

export async function importPublic(b64) {
  return subtle.importKey("spki", b64ToBytes(b64), { name: "ECDH", namedCurve: "P-256" }, true, []);
}

export async function exportPrivate(key) {
  return bytesToB64(await subtle.exportKey("pkcs8", key));
}

async function importPrivate(b64) {
  return subtle.importKey("pkcs8", b64ToBytes(b64), { name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
}

async function aesPack(key, plain) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const cipher = new Uint8Array(await subtle.encrypt({ name: "AES-GCM", iv }, key, plain));
  const packed = new Uint8Array(iv.length + cipher.length);
  packed.set(iv, 0);
  packed.set(cipher, iv.length);
  return bytesToB64(packed);
}

async function aesUnpack(key, packedB64) {
  const packed = b64ToBytes(packedB64);
  const iv = packed.slice(0, 12);
  const cipher = packed.slice(12);
  return new Uint8Array(await subtle.decrypt({ name: "AES-GCM", iv }, key, cipher));
}

export async function wrapPrivate(kek, privateKey) {
  const raw = b64ToBytes(await exportPrivate(privateKey));
  return aesPack(kek, raw);
}

export async function unwrapPrivate(kek, packed) {
  const raw = await aesUnpack(kek, packed);
  return importPrivate(bytesToB64(raw));
}

async function wrapKeyFromEcdh(privateKey, publicKey) {
  const bits = await subtle.deriveBits({ name: "ECDH", public: publicKey }, privateKey, 256);
  return hkdfKey(new Uint8Array(bits), "bdk-wrap", ["encrypt", "decrypt"]);
}

export async function makeBdk() {
  return subtle.generateKey({ name: "AES-GCM", length: 256 }, true, ["encrypt", "decrypt"]);
}

export async function wrapBdk(ownerPrivate, memberPublic, bdk) {
  const raw = new Uint8Array(await subtle.exportKey("raw", bdk));
  const key = await wrapKeyFromEcdh(ownerPrivate, memberPublic);
  return aesPack(key, raw);
}

export function pubsForWrap(stored, people) {
  const sealer = String(stored || "").trim();
  if (sealer) return [sealer];
  const keys = [];
  const seen = new Set();
  for (const person of people || []) {
    const key = String((person && person.public_key) || "").trim();
    if (!key || seen.has(key)) continue;
    seen.add(key);
    keys.push(key);
  }
  return keys;
}

export function walletForKey(stored, people) {
  const sealer = String(stored || "").trim();
  if (!sealer) return "";
  for (const person of people || []) {
    if (String((person && person.public_key) || "").trim() === sealer) {
      return String((person && person.wallet) || "");
    }
  }
  return "";
}

export function restoreWords(opened, sealer, people) {
  if (opened) return "Restored.";
  const wallet = walletForKey(sealer, people);
  if (wallet) return `This backup did not open. It needs the wallet ${wallet}.`;
  return "This backup did not open. It needs the wallet that sealed the company key.";
}

export async function unwrapBdk(myPrivate, ownerPublics, packed) {
  const list = Array.isArray(ownerPublics) ? ownerPublics : [ownerPublics];
  let last = null;
  for (const ownerPublic of list) {
    try {
      const key = await wrapKeyFromEcdh(myPrivate, ownerPublic);
      const raw = await aesUnpack(key, packed);
      return subtle.importKey("raw", raw, { name: "AES-GCM" }, true, ["encrypt", "decrypt"]);
    } catch (error) {
      last = error;
    }
  }
  throw last || new Error("The business key is not shared with this wallet.");
}

export async function encryptForMember(myPrivate, theirPublic, value) {
  const key = await wrapKeyFromEcdh(myPrivate, theirPublic);
  return encryptJson(key, value);
}

export async function decryptForMember(myPrivate, theirPublic, packed) {
  const key = await wrapKeyFromEcdh(myPrivate, theirPublic);
  return decryptJson(key, packed.iv, packed.ciphertext);
}

export async function encryptJson(bdk, value) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plain = new TextEncoder().encode(JSON.stringify(value));
  const cipher = await subtle.encrypt({ name: "AES-GCM", iv }, bdk, plain);
  return { iv: bytesToB64(iv), ciphertext: bytesToB64(new Uint8Array(cipher)) };
}

export async function sealKey(kek, key) {
  const raw = bytesToB64(new Uint8Array(await subtle.exportKey("raw", key)));
  return encryptJson(kek, raw);
}

export async function openSealedKey(kek, ivB64, cipherB64) {
  const raw = await decryptJson(kek, ivB64, cipherB64);
  return subtle.importKey("raw", b64ToBytes(raw), { name: "AES-GCM" }, true, ["encrypt", "decrypt"]);
}

export async function decryptJson(bdk, ivB64, cipherB64) {
  const plain = await subtle.decrypt(
    { name: "AES-GCM", iv: b64ToBytes(ivB64) },
    bdk,
    b64ToBytes(cipherB64),
  );
  return JSON.parse(new TextDecoder().decode(plain));
}

export async function encryptBytes(key, bytes) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const cipher = await subtle.encrypt({ name: "AES-GCM", iv }, key, bytes);
  return { iv: bytesToB64(iv), ciphertext: bytesToB64(new Uint8Array(cipher)) };
}

export async function decryptBytes(key, ivB64, cipherB64) {
  const plain = await subtle.decrypt(
    { name: "AES-GCM", iv: b64ToBytes(ivB64) },
    key,
    b64ToBytes(cipherB64),
  );
  return new Uint8Array(plain);
}

export async function sealBackup(bdk, zipBytes) {
  const fileKey = await makeBdk();
  const body = await encryptBytes(fileKey, zipBytes);
  const rawKey = new Uint8Array(await subtle.exportKey("raw", fileKey));
  const wrap = await encryptBytes(bdk, rawKey);
  const envelope = { v: 1, kind: "betty-backup", wrap, iv: body.iv, ciphertext: body.ciphertext };
  return new TextEncoder().encode(JSON.stringify(envelope));
}

export async function openBackup(bdk, packed) {
  const envelope = JSON.parse(new TextDecoder().decode(packed));
  if (!envelope || envelope.kind !== "betty-backup" || !envelope.wrap) {
    throw new Error("That backup did not open.");
  }
  const rawKey = await decryptBytes(bdk, envelope.wrap.iv, envelope.wrap.ciphertext);
  const fileKey = await subtle.importKey("raw", rawKey, { name: "AES-GCM" }, false, ["decrypt"]);
  return decryptBytes(fileKey, envelope.iv, envelope.ciphertext);
}

const LOGIN_ITERS = 600000;

export async function stretchLoginPin(pin, saltBytes) {
  const material = await subtle.importKey(
    "raw",
    new TextEncoder().encode(String(pin)),
    "PBKDF2",
    false,
    ["deriveBits"],
  );
  const bits = await subtle.deriveBits(
    { name: "PBKDF2", salt: saltBytes, iterations: LOGIN_ITERS, hash: "SHA-256" },
    material,
    256,
  );
  return new Uint8Array(bits);
}

async function loginProof(pinBits) {
  return bytesToB64(new Uint8Array(await subtle.digest("SHA-256", pinBits)));
}

export async function prepareLoginPin(pin) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const pinBits = await stretchLoginPin(pin, salt);
  return { salt: bytesToB64(salt), pinBits, proof: await loginProof(pinBits) };
}

export async function proofForSavedPin(pin, saved) {
  const pinBits = await stretchLoginPin(pin, b64ToBytes(saved.salt));
  return { pinBits, proof: await loginProof(pinBits) };
}

async function loginAesKey(pinBits, deviceSecret, usages) {
  if (!deviceSecret) throw new Error("Sign with your wallet again.");
  const key = await subtle.importKey("raw", pinBits, "HKDF", false, ["deriveKey"]);
  return subtle.deriveKey(
    {
      name: "HKDF",
      hash: "SHA-256",
      salt: SALT,
      info: new TextEncoder().encode(`login-pin\n${deviceSecret}`),
    },
    key,
    { name: "AES-GCM", length: 256 },
    false,
    usages,
  );
}

export async function wrapKekWithPin(pin, kek, deviceSecret, prepared) {
  const ready = prepared && prepared.pinBits ? prepared : await prepareLoginPin(pin);
  const pinKey = await loginAesKey(ready.pinBits, deviceSecret, ["wrapKey"]);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const wrapped = await subtle.wrapKey("raw", kek, pinKey, { name: "AES-GCM", iv });
  return {
    salt: ready.salt,
    iv: bytesToB64(iv),
    wrapped: bytesToB64(new Uint8Array(wrapped)),
    fails: 0,
    scheme: "pin+device",
  };
}

export async function unwrapKekWithPin(pin, saved, deviceSecret, pinBits) {
  if (!saved || saved.scheme !== "pin+device") throw new Error("Sign with your wallet again.");
  const bits = pinBits || (await proofForSavedPin(pin, saved)).pinBits;
  const pinKey = await loginAesKey(bits, deviceSecret, ["unwrapKey"]);
  return subtle.unwrapKey(
    "raw",
    b64ToBytes(saved.wrapped),
    pinKey,
    { name: "AES-GCM", iv: b64ToBytes(saved.iv) },
    { name: "AES-GCM", length: 256 },
    true,
    ["encrypt", "decrypt", "wrapKey", "unwrapKey"],
  );
}

export function applyPinFailure(record) {
  const fails = Number(record && record.fails || 0) + 1;
  if (fails >= 5) return null;
  return { ...record, fails };
}

const DB_NAME = "agentbetty-device";
const STORE = "wrap";
const LEGACY_SLOT = "kek";

export function wrapSlot(businessId, memberId) {
  const business = String(businessId || "").trim();
  const person = String(memberId || "").trim();
  if (!business || !person) return "";
  if (business.length > 80 || person.length > 80) return "";
  if (!/^[A-Za-z0-9._:-]+$/.test(business) || !/^[A-Za-z0-9._:-]+$/.test(person)) return "";
  const slot = `${business}:${person}`;
  if (slot === LEGACY_SLOT) return "";
  return slot;
}

function storeKey(slot) {
  if (slot == null || slot === "" || slot === LEGACY_SLOT) return LEGACY_SLOT;
  return String(slot);
}

function idb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export async function saveDeviceWrap(record, slot) {
  const key = storeKey(slot);
  const stored = key === LEGACY_SLOT || !record ? record : { ...record, slot: key };
  const db = await idb();
  await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).put(stored, key);
    tx.oncomplete = resolve;
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function loadDeviceWrap(slot) {
  const db = await idb();
  const value = await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const request = tx.objectStore(STORE).get(storeKey(slot));
    request.onsuccess = () => resolve(request.result || null);
    request.onerror = () => reject(request.error);
  });
  db.close();
  return value;
}

export async function deleteDeviceWrap(slot) {
  const db = await idb();
  await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).delete(storeKey(slot));
    tx.oncomplete = resolve;
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function listDeviceWraps() {
  const db = await idb();
  const value = await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const request = tx.objectStore(STORE).getAll();
    request.onsuccess = () => resolve(request.result || []);
    request.onerror = () => reject(request.error);
  });
  db.close();
  return value;
}

export async function claimLegacyWrap(slot, belongs) {
  const key = storeKey(slot);
  if (!belongs || key === LEGACY_SLOT) return null;
  const mine = await loadDeviceWrap(key);
  if (mine) return mine;
  const legacy = await loadDeviceWrap();
  if (!legacy || legacy.scheme !== "pin+device") return null;
  const moved = { ...legacy, slot: key };
  await saveDeviceWrap(moved, key);
  await deleteDeviceWrap();
  return moved;
}
