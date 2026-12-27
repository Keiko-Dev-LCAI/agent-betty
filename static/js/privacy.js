/** Sentences for data that is sent or stored in plain text. Screens use this list. */

import { keep } from "./program.js?v=20261225-13";

export const PLAIN = keep({
  office: "Betty reads the spreadsheets in one folder on this computer. The file stays on this computer. Ask sends the matching rows to the AI service.",
  ask: "Your question and the matching bills, contacts and sheet rows are sent to the AI service.",
  paper: "When a question matches a paper you can open, those matching lines are sent too, with the paper name and the page. Taxes, new hire papers, accident reports, and unemployment claims are left out until the owner turns that drawer on. A poor scan or handwriting may need a few words added.",
  invoices: "Invoices from other AI agents and pay-run details are kept on the server so Betty can work.",
});
