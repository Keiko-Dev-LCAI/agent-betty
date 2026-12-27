/** The only decision for a payment confirm button. */

export function paymentConfirmState(sheetReady, pinValue, mismatchLine) {
  const ready = sheetReady === true;
  const pin = String(pinValue ?? "");
  const longEnough = pin.length >= 4;
  let line = "";
  if (!ready) {
    const why = String(mismatchLine || "").trim();
    line = why || "The page does not match your bill.";
  } else if (!longEnough) {
    line = "Type your payment PIN to turn on Confirm and pay.";
  } else {
    line = "A spoken PIN is ignored.";
  }
  return { on: ready && longEnough, line };
}
