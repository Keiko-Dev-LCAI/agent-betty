import { keep } from "./program.js?v=20261225-13";
import { featureById } from "./features.js?v=20261225-13";

export const ADDON_FOOT = "Ideas on this page are not built yet. A card marked Built is already in Agent Betty. Build an idea in your own copy. Agent Betty is MIT open source. Pull requests welcome.";

export const ADDON_TAG = "Not built: build it yourself";
export const ADDON_HEADING = "Add-ons you can build";
export const BUILT_TAG = "Built.";

export const ADDON_GROUPS = keep([
  ["social", "Social"],
  ["store", "Store and devices"],
  ["money", "Money"],
  ["books", "Books and tax"],
  ["access", "Access"],
]);

export const ADDONS = keep([
  {
    group: "social",
    title: "Post on the company X account",
    feature: "helper-post",
    does: "Betty drafts a post. On your own copy, Connect X sends a reviewed post with the business's own app and credits. In the demo it can go on the practice feed. New. Not yet tried on a real X account.",
    hook: "The draft is on the Helpers page. Tokens stay in the encrypted connection, not on the page and not in the log.",
    limits: "Nothing posts by itself. Never auto-post. Betty cannot order or spend from a post.",
  },
  {
    group: "social",
    title: "Post on the company Facebook page",
    does: "You get the text to paste on Facebook or Instagram. You tap I posted it after you post it yourself.",
    hook: "The same draft as the post helper. Betty does not send it. The token stays out of static/.",
    limits: "Betty does not post to Facebook or Instagram and does not read an inbox.",
  },
  {
    group: "social",
    title: "Sync the calendar with Google or Outlook",
    does: "Two-way sync with Google or Outlook. The calendar inside Agent Betty is already built.",
    hook: "A provider API with that business's own credentials. The in-app calendar, pay-by dates, and the .ics download stay as they are.",
    limits: "Each calendar provider needs its own setup. The sign-in for that provider stays on your copy.",
  },
  {
    group: "store",
    title: "Control store devices",
    does: "Thermostat and music through the device's own web dashboard, or the maker's API with the owner's key. A helper page can open on an in-store tablet.",
    hook: "A betty-browser run type with its own guards allowlist, or a tablet page. The server cannot reach Bluetooth.",
    limits: "Each brand needs its own recipe. The tablet must stay in range, and that helper is Chrome or Android only.",
  },
  {
    group: "store",
    title: "Read the register and count stock",
    does: "The register and a barcode count are still an idea. They are not in Agent Betty.",
    hook: "A spreadsheet check is a different page. This card is the register idea, and it is not built.",
    limits: "No live link. A barcode scanner is not connected. One recipe per scanner or POS is still an idea.",
  },
  {
    group: "money",
    title: "Download the bank file",
    does: "The browser agent signs in to the bank read-only and downloads the file. Reconcile by upload is already built.",
    hook: "A read-only betty-browser run under the bank guards. The login stays in the vault. Matched rows are encrypted records.",
    limits: "It can only read the bank until the Owner allows paying from that login. It does not connect to a bank feed.",
  },
  {
    group: "money",
    title: "Draft company email",
    does: "Betty drafts replies in the business's own mailbox. A person approves every send.",
    hook: "A vault login for webmail, or a server send with that copy's own mail credentials. Drafts are encrypted records.",
    limits: "No background inbox watch. The login unlocks on a tap. Emailed bills still use the new-vendor alerts.",
  },
  {
    group: "money",
    title: "Answer questions on the company site",
    does: "A chat bubble on the business's own site. It answers only from an FAQ the Owner approved.",
    hook: "A separate public route with no vault, bills, or Ask Betty excerpts. A lead is encrypted in the visitor's browser to the owner. This is a public attack surface. It needs a per-visitor cap and a daily job cap.",
    limits: "Anyone on the internet can ask a question, so each visitor and each day have a limit.",
  },
  {
    group: "books",
    title: "Send invoices and late reminders",
    does: "Recurring invoices, late reminders, and an aging list. A person approves each reminder before it is sent.",
    hook: "New encrypted invoice records, alerts, and scheduled reports. A reminder reuses draft-then-approve. An LCAI pay-to-wallet link would fit.",
    limits: "It cannot take a card payment.",
  },
  {
    group: "books",
    title: "Scan a bill into a draft",
    does: "Reads a PDF or a photo in the browser and fills a draft bill. The user confirms every field.",
    hook: "The browser reads the file. The draft is a bill record. Nothing is paid from the scan.",
    limits: "A crooked or dark photo needs the confirm screen. The server does not keep the image in the clear.",
  },
  {
    group: "books",
    title: "Download books for other software",
    does: "Downloads QuickBooks Online CSV, QuickBooks Desktop IIF, Xero CSV, or OFX. Excel and CSV of bills, vendors, and the log are already built.",
    hook: "The same browser export as the spreadsheet, using billColumns and vendorColumns. The file is built on the device.",
    limits: "It only downloads a file. It does not sign in to those products.",
  },
  {
    group: "books",
    title: "See profit and the cash ahead",
    does: "A profit and loss view and a 30, 60, and 90 day cash forecast from bills due and invoices owed.",
    hook: "Reports already add up bills in the browser. This would add report types and the scheduled report push.",
    limits: "Not financial or tax advice. The numbers are only as good as the bills on the desk.",
  },
  {
    group: "books",
    title: "Track 1099 vendors and sales tax",
    does: "Tracks 1099 vendors and sales tax by state, and prepares lists. It does not file.",
    hook: "Custom fields and categories that already exist, plus a report. An alert can flag a missing receipt.",
    limits: "Tracking only, not tax advice, and not a filing.",
  },
  {
    group: "books",
    title: "Pay a batch of approved bills",
    does: "A batch of approved bills, with a note when an early-pay discount is on the bill. A manager approves the batch.",
    hook: "The approvals page, the spending limit, and the betty-browser pay run. Each bill still uses Pay now and the payment PIN.",
    limits: "Does not raise the spending limit or skip the PIN.",
  },
  {
    group: "books",
    title: "Flag duplicate bills and price jumps",
    feature: "alerts",
    does: "Flags a bill that matches an older one, or a price that jumped from the last bill for that vendor.",
    hook: "Alerts already run in the browser from bills the person can see. A new rule would only flag. It cannot pay or delete.",
    limits: "The person still decides. A flag is not a block unless an Owner turns that rule on.",
  },
  {
    group: "access",
    title: "Add approved devices",
    does: "A list of devices the Owner allows to sign in.",
    hook: "The team page and the session check. Hiding a menu must not weaken the server role check.",
    limits: "A Bookkeeper cannot approve or open logins. A new device still needs the Owner.",
  },
  {
    group: "access",
    title: "Talk to Betty on this device",
    does: "Talk to Betty and hear answers on this device, using the browser's own speech.",
    hook: "Settings already has a Voice switch. A fuller desk would send the question through Ask Betty and speak the plain-text answer.",
    limits: "If speech cannot stay on the device, the app says so and the user can type. No paid voice service.",
  },
  {
    group: "access",
    title: "Show totals on another site",
    does: "A documented read-only panel another site can embed, for totals the Owner allows.",
    hook: "Today's /api routes stay behind the session. An embed would be a new public route with its own cap, walled off from logins and Pay now.",
    limits: "No pay, approve, or delete through the embed.",
  },
  {
    group: "access",
    title: "Enter hours on the payroll site",
    does: "Betty opens the payroll provider's site, enters hours, and shows the totals. A manager taps to approve. The provider still calculates and files.",
    hook: "A betty-browser run, a vault login, and the guards allowlist. Confirm uses the payment PIN. The summary can be an encrypted note.",
    limits: "Agent Betty does not calculate or file payroll.",
  },
  {
    group: "access",
    title: "Open more than one company",
    feature: "companies",
    does: "One person opens more than one company. Each company keeps its own encrypted books.",
    hook: "The business record and the vault are already per company. This would add a switcher. It would not merge the books. Each company keeps its own wallet wrap.",
    limits: "Each company keeps its own sign-in, PIN, and backup.",
  },
]);

export function headingId(title) {
  const slug = String(title || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return slug || "section";
}

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

export function appAddress(href) {
  const raw = String(href || "/");
  if (raw.startsWith("#")) return "/" + raw;
  if (raw.startsWith("/")) return raw;
  return "/" + raw;
}

export function landingAddonsFrom(groups, addons, tag, features) {
  const list = Array.isArray(addons) ? addons : [];
  const ideas = Array.isArray(features)
    ? list.filter((card) => !featureById(features, card && card.feature))
    : list;
  const cards = (Array.isArray(groups) ? groups : []).map((group) => {
    const id = group && group[0];
    const label = group && group[1];
    const first = ideas.find((card) => card && card.group === id);
    if (!first) return "";
    return `<a class="idea-card" href="/addons#addon-${esc(id)}"><b>${esc(label)}</b><span class="idea-title">${esc(first.title)}</span><span class="idea-does">${esc(first.does)}</span><span class="tag-amber">${esc(tag)}</span></a>`;
  }).join("");
  return `<section class="ideas"><h2>${esc(ADDON_HEADING)}</h2><div class="idea-row">${cards}</div><a class="btn" href="/addons">See all ${ideas.length} ideas</a></section>`;
}

export function landingAddons(features) {
  return landingAddonsFrom(ADDON_GROUPS, ADDONS, ADDON_TAG, features);
}

function cardHtml(card, features) {
  const anchor = headingId(card.title);
  const built = featureById(features, card.feature);
  const tag = built ? BUILT_TAG : ADDON_TAG;
  const link = built
    ? `<a href="${esc(appAddress(built.href))}">Open ${esc(built.name)}</a>`
    : `<a href="/README.md#${esc(anchor)}">Developer guide</a>`;
  return `<article class="addon-card" id="addon-card-${anchor}">
    <h3>${esc(card.title)}</h3>
    <p class="${built ? "fine" : "tag-amber"}">${esc(tag)}</p>
    <p><b>What it does.</b> ${esc(card.does)}</p>
    <p><b>What it cannot do.</b> ${esc(card.limits)}</p>
    <p>${link}</p>
    <details>
      <summary>For developers</summary>
      <p><b>How it hooks in.</b> ${esc(card.hook)}</p>
    </details>
  </article>`;
}

function cardsFor(id, cards, features) {
  return cards.filter((card) => card.group === id).map((card) => cardHtml(card, features)).join("");
}

export function addonHtml(options = {}) {
  const spa = !!options.spa;
  const cards = options.cards || ADDONS;
  const features = options.features || [];
  const jumps = ADDON_GROUPS.map(([id, label]) => {
    if (spa) {
      return `<button type="button" class="btn ghost" role="tab" data-action="jump" data-id="addon-${id}">${esc(label)}</button>`;
    }
    return `<a class="btn ghost" role="tab" href="#addon-${id}">${esc(label)}</a>`;
  }).join("");
  const blocks = ADDON_GROUPS.map(([id, label]) => {
    return `<h2 class="addon-span" id="addon-${id}">${esc(label)}</h2>${cardsFor(id, cards, features)}`;
  }).join("");
  const title = spa ? "" : `<h1>${esc(ADDON_HEADING)}</h1>`;
  return `<div class="addons-page">
    ${title}
    <div class="section-tabs" role="tablist" aria-label="Add-on groups">${jumps}</div>
    <div class="addon-grid">${blocks}</div>
    <p class="addon-foot">${esc(ADDON_FOOT)}</p>
  </div>`;
}

export async function fillAddons(root, load) {
  const mounts = root.querySelectorAll ? [...root.querySelectorAll("[data-addon-group]")] : [];
  const paint = (features) => {
    if (!mounts.length) {
      root.innerHTML = addonHtml({ spa: false, features });
      return;
    }
    for (const mount of mounts) {
      mount.innerHTML = cardsFor(mount.getAttribute("data-addon-group"), ADDONS, features);
    }
  };
  paint([]);
  let features = [];
  try {
    const cfg = await load();
    features = (cfg && cfg.features) || [];
  } catch {
    features = [];
  }
  if (features.length) paint(features);
}
