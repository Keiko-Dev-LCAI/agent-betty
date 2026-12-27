const SHIPPED = "https://agentbetty.win";
const ASK_WAIT_MS = 100000;

function money(cents) {
  return "$" + (Number(cents || 0) / 100).toFixed(2);
}

async function ask(type, body) {
  return chrome.runtime.sendMessage({ type: "panel", ask: type, body: body || {} });
}

function panelPin() {
  const field = document.getElementById("panel-pin");
  return field ? String(field.value || "") : "";
}

function panelText(result, okLine) {
  const body = result && result.body;
  if (body && body.message) return body.message;
  if (body && body.text) return body.text;
  if (result && result.ok) return okLine;
  return "Open Agent Betty in a tab.";
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function links(origin) {
  const base = origin || SHIPPED;
  document.getElementById("link-settings").href = base + "/#/settings";
  document.getElementById("link-logins").href = base + "/#/logins";
  document.getElementById("link-team").href = base + "/#/team";
  document.getElementById("link-limits").href = base + "/#/settings/security";
}

function render(summary) {
  const bills = document.getElementById("bills");
  bills.replaceChildren();
  for (const bill of (summary && summary.bills) || []) {
    const item = document.createElement("li");
    item.textContent = `${bill.payee || "Vendor"} · ${money(bill.amount_cents)} · ${bill.due || ""}`;
    const pay = document.createElement("button");
    pay.type = "button";
    pay.textContent = "Pay";
    pay.addEventListener("click", async () => {
      const result = await ask("panel-pay", { bill_id: bill.id });
      document.getElementById("status").textContent = panelText(result, "Pay started in the open tab.");
    });
    item.append(pay);
    bills.append(item);
  }
  if (!bills.childElementCount) bills.textContent = "No bills due in the open tab.";
  document.getElementById("briefing").textContent = (summary && summary.briefing) || "No briefing yet.";
  const waiting = document.getElementById("waiting");
  waiting.replaceChildren();
  for (const bill of (summary && summary.waiting) || []) {
    const item = document.createElement("li");
    item.textContent = `${bill.payee || "Vendor"} · ${money(bill.amount_cents)}`;
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Approve";
    button.addEventListener("click", async () => {
      const pin = panelPin();
      if (!pin) return;
      const result = await ask("panel-approve", { bill_id: bill.id, pin });
      document.getElementById("status").textContent = panelText(result, "Approved in the open tab.");
      refresh();
    });
    item.append(button);
    waiting.append(item);
  }
}

async function refresh() {
  const stored = await chrome.storage.local.get(["token", "origin"]);
  links(stored.origin || SHIPPED);
  document.getElementById("status").textContent = stored.token ? "Connected. Preview." : "Not connected. Use Settings › Betty & AI.";
  const result = await ask("summary-request", {});
  if (!result || !result.ok) {
    document.getElementById("briefing").textContent = "Open Agent Betty in a tab to see bills. The panel cannot unlock the vault.";
    return;
  }
  render(result.body || {});
}

document.getElementById("ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = new FormData(event.target).get("question");
  const result = await ask("panel-ask", { question });
  const answer = document.getElementById("answer");
  const body = result && result.body;
  if (body && body.started && body.id) {
    answer.textContent = "Betty is answering.";
    const began = Date.now();
    while (Date.now() - began < ASK_WAIT_MS) {
      await sleep(1000);
      const polled = await ask("panel-ask-poll", { id: body.id });
      const row = polled && polled.body;
      if (row && row.pending) continue;
      answer.textContent = panelText(polled, "");
      return;
    }
    answer.textContent = "Betty is still answering. Ask again in a moment.";
    return;
  }
  answer.textContent = panelText(result, "");
});

refresh();
