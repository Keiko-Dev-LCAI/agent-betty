// The page is many files. When one doesn't arrive the browser gives up on all of them and draws nothing.
// This stands before the page's own script, so it hears about a loss without changing when the page starts.
(() => {
  const AGAIN = "ab.boot-again";

  function mark(value) {
    try {
      const before = sessionStorage.getItem(AGAIN);
      if (value) sessionStorage.setItem(AGAIN, value);
      else sessionStorage.removeItem(AGAIN);
      return before;
    } catch {
      return "1";
    }
  }

  function isBoot(event) {
    return event.target instanceof HTMLScriptElement && event.target.id === "boot";
  }

  function notLoaded() {
    if (!mark("1")) {
      location.reload();
      return;
    }
    const line = document.createElement("p");
    line.textContent = "Betty didn't load. Check your internet, then try again.";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn";
    button.textContent = "Try again";
    button.addEventListener("click", () => location.reload());
    const box = document.createElement("div");
    box.className = "boot-late";
    box.setAttribute("role", "alert");
    box.append(line, button);
    document.getElementById("app").replaceChildren(box);
  }

  document.addEventListener("error", (event) => {
    if (isBoot(event)) notLoaded();
  }, true);
  // A load never reaches the window, only the document.
  document.addEventListener("load", (event) => {
    if (isBoot(event)) mark("");
  }, true);
})();
