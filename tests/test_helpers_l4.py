"""Social lists use the bill number, the vendor name, and the amount."""

from tests.bzutil import call_js, js_dir


def test_a_social_list_shows_the_vendor_the_number_and_the_amount(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
const page = helpersPage({
  pageId: "helper-social",
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "demo", helper_skills: [{ id: "social_post", name: "Social post" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-social", name: "social", skills: ["social_post"] }],
    connections: [],
    helperJobs: [],
    bills: [
      { id: "bill-1", vendor_id: "vendor-1", invoice_number: "ND-1042", amount_cents: 1200 },
      { id: "bill-2", vendor_id: "vendor-2", invoice_number: "HG-8841", amount_cents: 500 },
      { id: "bill-3" },
    ],
    vendors: [
      { id: "vendor-1", legal_name: "Harborline Flour Mills", dba: "Harborline" },
      { id: "vendor-2", legal_name: "Cold Cove Refrigeration" },
      { id: "vendor-3" },
    ],
  },
  activity: [],
});
if (!page.includes("Harborline ND-1042 $12.00")) throw new Error("bill");
if (!page.includes("Cold Cove Refrigeration HG-8841 $5.00")) throw new Error("legal");
if (!page.includes(">Bill<")) throw new Error("blank bill");
if (!page.includes("Harborline</option>")) throw new Error("dba");
if (!page.includes("Cold Cove Refrigeration</option>")) throw new Error("vendor legal");
if (!page.includes(">Vendor<")) throw new Error("blank vendor");
if (page.includes("invoice_number") || page.includes("amount_cents")) throw new Error("raw field");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
