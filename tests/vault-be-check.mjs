import {
  decryptJson, deriveKek, encryptJson, exportPublic, generateMemberKeys, importPublic,
  legacyVaultMessage, makeBdk, unwrapBdk, unwrapPrivate, vaultMessage, wrapBdk, wrapPrivate,
} from "../static/js/crypto.js";

const mode = process.argv[2];
if (mode === "messages") {
  const [domain, other, wallet, salt] = process.argv.slice(3);
  process.stdout.write([
    legacyVaultMessage(wallet),
    vaultMessage(domain, wallet, salt),
    vaultMessage(other, wallet, salt),
  ].join("\n---\n"));
  process.exit(0);
}

const input = JSON.parse(await new Promise((resolve, reject) => {
  let body = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => { body += chunk; });
  process.stdin.on("end", () => resolve(body));
  process.stdin.on("error", reject);
}));

async function mustFail(work) {
  try {
    await work();
  } catch {
    return;
  }
  throw new Error("expected a failure");
}

const home = await deriveKek(input.home);
const other = await deriveKek(input.other);
const legacy = await deriveKek(input.legacy);
if (vaultMessage(input.domain, input.wallet, input.salt) === legacyVaultMessage(input.wallet)) {
  throw new Error("the site sentence matches the old sentence");
}
if (vaultMessage(input.domain, input.wallet, input.salt) === vaultMessage(input.otherDomain, input.wallet, input.salt)) {
  throw new Error("two sites produced the same sentence");
}

const pair = await generateMemberKeys();
const homeWrap = await wrapPrivate(home, pair.privateKey);
await unwrapPrivate(home, homeWrap);
await mustFail(() => unwrapPrivate(legacy, homeWrap));
await mustFail(() => unwrapPrivate(other, homeWrap));

const oldWrap = await wrapPrivate(legacy, pair.privateKey);
const opened = await unwrapPrivate(legacy, oldWrap);
const moved = await wrapPrivate(home, opened);
await mustFail(() => unwrapPrivate(legacy, moved));
const again = await unwrapPrivate(home, moved);

const bdk = await makeBdk();
const sealedRecord = await encryptJson(bdk, { shelf: input.record });
const pub = await importPublic(await exportPublic(pair.publicKey));
const packed = await wrapBdk(again, pub, bdk);
const openedBdk = await unwrapBdk(again, [pub], packed);
const back = await decryptJson(openedBdk, sealedRecord.iv, sealedRecord.ciphertext);
if (back.shelf !== input.record) throw new Error("the moved vault lost a record");

const odk = await makeBdk();
const note = await encryptJson(odk, { title: input.note });
const event = await encryptJson(odk, { title: input.event, shared: false });
await mustFail(() => decryptJson(openedBdk, note.iv, note.ciphertext));
await mustFail(() => decryptJson(openedBdk, event.iv, event.ciphertext));
const readNote = await decryptJson(odk, note.iv, note.ciphertext);
const readEvent = await decryptJson(odk, event.iv, event.ciphertext);
if (readNote.title !== input.note || readEvent.title !== input.event) {
  throw new Error("the owner key could not read its own rows");
}
process.stdout.write("PASS vault\n");
