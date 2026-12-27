export function followHash(current, next, screen) {
  return screen === "app" && String(current || "") === String(next || "");
}
