// One step of the key work a browser does, driven by tests/test_takeover_keys.py.
import { readFileSync } from "node:fs";
import {
  decryptJson, deriveKek, encryptJson, exportPublic, generateMemberKeys, importPublic, makeBdk,
  unwrapBdk, unwrapPrivate, vaultMessage, wrapBdk, wrapPrivate,
} from "../static/js/crypto.js";

const ask = JSON.parse(readFileSync(0, "utf8"));
const steps = {
  message: async () => ({ message: vaultMessage(ask.domain, ask.wallet, ask.salt) }),
  accept: async () => {
    const kek = await deriveKek(ask.signature);
    const pair = await generateMemberKeys();
    return {
      public_key: await exportPublic(pair.publicKey),
      wrapped_private: await wrapPrivate(kek, pair.privateKey),
    };
  },
  seal: async () => {
    const owner = await generateMemberKeys();
    const company = await makeBdk();
    const ownerOnly = await makeBdk();
    const next = await importPublic(ask.public_key);
    const sealer = await exportPublic(owner.publicKey);
    return {
      copy: {
        wrapped_bdk: await wrapBdk(owner.privateKey, next, company),
        wrapped_odk: await wrapBdk(owner.privateKey, next, ownerOnly),
        bdk_sealer: sealer,
        odk_sealer: sealer,
      },
      bill: await encryptJson(company, { vendor: "Harbor Ice" }),
      note: await encryptJson(ownerOnly, { text: "safe code" }),
    };
  },
  open: async () => {
    const mine = await unwrapPrivate(await deriveKek(ask.signature), ask.me.wrapped_private);
    const company = await unwrapBdk(mine, [await importPublic(ask.me.bdk_sealer)], ask.me.wrapped_bdk);
    const ownerOnly = await unwrapBdk(mine, [await importPublic(ask.me.odk_sealer)], ask.me.wrapped_odk);
    return {
      bill: await decryptJson(company, ask.bill.iv, ask.bill.ciphertext),
      note: await decryptJson(ownerOnly, ask.note.iv, ask.note.ciphertext),
    };
  },
};
console.log(JSON.stringify(await steps[ask.step]()));
