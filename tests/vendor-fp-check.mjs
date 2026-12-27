import { paymentFingerprint, paymentText } from "../static/js/vendorpay.js";

const vendor = JSON.parse(process.argv[2] || "{}");
const text = paymentText(vendor);
const hash = await paymentFingerprint(vendor);
process.stdout.write(JSON.stringify({ text, hash }));
