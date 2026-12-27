const NAMES = {
  bill: "bill",
  vendor: "vendor",
  contact: "contact",
  policy: "policy",
  event: "event",
  profile: "profile",
  login: "login",
  note: "note",
  receipt: "receipt",
  file: "file",
  form: "form",
  site: "website",
  alert: "alert",
  history: "history",
  report: "report",
  calendar_link: "calendar link",
  po_draft: "purchase order",
  helper: "helper",
  connection: "connection",
  helper_job: "job",
  meeting: "meeting",
  office: "office file",
  customize: "settings",
  reconcile: "reconciliation",
  message: "message",
};

export function kindName(kind) {
  return NAMES[String(kind || "")] || "record";
}

export function conflictText(kind, writer, showing) {
  const who = String(writer || "").trim();
  const saved = who ? ` ${who} saved it.` : "";
  const tail = showing === "yours"
    ? " This page still shows what you typed."
    : " Here's the latest version.";
  return `Someone else changed this ${kindName(kind)}.${saved}${tail}`;
}
