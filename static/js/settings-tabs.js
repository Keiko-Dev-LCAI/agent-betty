import { keep } from "./program.js?v=20261225-13";

export const SETTINGS_TABS = keep([
  { id: "business", label: "Business", ownerOnly: false, sections: ["sec-profile", "sec-setup"] },
  { id: "security", label: "Security", ownerOnly: false, sections: ["sec-lock", "sec-browser", "sec-alerts", "sec-reminders", "sec-limit", "sec-address", "sec-notifications"] },
  { id: "approvals", label: "Approvals", ownerOnly: true, sections: ["sec-auto", "sec-approval-limits", "sec-menu", "sec-contacts-role"] },
  { id: "betty", label: "Betty & AI", ownerOnly: true, sections: ["sec-chrome", "sec-models", "sec-key", "sec-take", "sec-verify", "sec-form-needs", "sec-form-review"] },
  { id: "agents", label: "Other AI agents", ownerOnly: true, sections: ["sec-agents"] },
  { id: "bills", label: "Bills setup", ownerOnly: true, sections: ["sec-payby", "sec-categories", "sec-fields", "sec-template"] },
  { id: "briefing", label: "Briefing & reports", ownerOnly: true, sections: ["sec-briefing", "sec-report-roles", "sec-schedules"] },
  { id: "receipts", label: "Receipts", ownerOnly: true, sections: ["sec-anchor"] },
  { id: "backup", label: "Backup & demo", ownerOnly: true, sections: ["sec-backup", "sec-demo"] },
  { id: "office", label: "Office spreadsheets", ownerOnly: true, sections: ["sec-office"] },
]);

export function allowedTabs(owner) {
  return SETTINGS_TABS.filter((tab) => owner || !tab.ownerOnly);
}

export function pickSettingsTab(id, owner, remembered = "") {
  const allowed = allowedTabs(owner);
  const want = String(id || remembered || "");
  const found = allowed.find((tab) => tab.id === want);
  return (found || allowed[0]).id;
}

export function settingsTabSentence() {
  const labels = SETTINGS_TABS.map((tab) => tab.label);
  const tail = labels[labels.length - 1];
  const head = labels.slice(0, -1).join(", ");
  return `Settings is split into tabs: ${head}, and ${tail}. The address looks like #/settings/security.`;
}

export function sectionTab(sectionId) {
  const hits = SETTINGS_TABS.filter((tab) => tab.sections.includes(sectionId));
  if (hits.length !== 1) return "";
  return hits[0].id;
}
