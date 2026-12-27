import {
  exportPublic, generateMemberKeys, importPublic, makeBdk, pubsForWrap, restoreWords, unwrapBdk, wrapBdk,
} from "../static/js/crypto.js";

const first = await generateMemberKeys();
const second = await generateMemberKeys();
const firstPub = await exportPublic(first.publicKey);
const secondPub = await exportPublic(second.publicKey);
const ownerKey = await makeBdk();
const packed = await wrapBdk(first.privateKey, second.publicKey, ownerKey);

let openedAlone = false;
try {
  await unwrapBdk(second.privateKey, [second.publicKey], packed);
  openedAlone = true;
} catch {
  openedAlone = false;
}
if (openedAlone) throw new Error("opened with only today's owner");

const opened = await unwrapBdk(second.privateKey, [await importPublic(firstPub)], packed);
if (!opened) throw new Error("sealer did not open");

const people = [
  { public_key: firstPub, role: "approver", wallet: "0xaaa", status: "Removed" },
  { public_key: secondPub, role: "owner", wallet: "0xbbb" },
];
const oldList = pubsForWrap("", people);
if (!oldList.includes(firstPub) || !oldList.includes(secondPub)) {
  throw new Error("an old company did not try every person");
}
const stored = pubsForWrap(firstPub, people);
if (stored.length !== 1 || stored[0] !== firstPub) throw new Error("stored sealer was not used alone");

const missing = restoreWords(false, firstPub, people);
if (!missing.includes("0xaaa")) throw new Error(missing);
if (restoreWords(true, firstPub, people) !== "Restored.") throw new Error("restored");
if (!restoreWords(false, "", people).includes("wallet that sealed")) throw new Error("unnamed");

console.log("PASS");
