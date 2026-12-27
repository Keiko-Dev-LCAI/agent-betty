/** Whether a marked PIN button stays off. Confirm buttons are decided in the caller. */

export function pinSendHeld(marked, typed, optional) {
  if (!marked) return false;
  typed = String(typed ?? "");
  const hold = optional ? typed.length > 0 && typed.length < 4 : typed.length < 4;
  return hold;
}
