import { footerHTML } from "./footer.js?v=20261225-13";
import { installWordHelp, openWordHelp } from "./words.js?v=20261225-13";

const foot = document.getElementById("site-footer");
if (foot) {
  foot.outerHTML = footerHTML("", {
    terms: `<a href="/notice">Terms</a>`,
    install: false,
    demo: document.body.dataset.demo === "1",
  });
}

installWordHelp();
document.body.addEventListener("click", (event) => {
  const button = event.target.closest && event.target.closest("[data-action=word-help]");
  if (!button) return;
  openWordHelp(button);
});
