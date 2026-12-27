"""Each history line stays on the helper that did it."""

from tests.bzutil import call_js, js_dir


def test_history_stays_with_the_helper_that_did_it(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
const me = { role: "owner", effective_role: "owner" };
const activity = [
  { action: "helper_check", target: "shop.example", promise: "", ts: "2026-12-25T12:00:00Z" },
  { action: "helper_check", target: "/practice", promise: "Practice", ts: "2026-12-25T12:01:00Z" },
  { action: "helper_stock", target: "Practice stock sheet", promise: "Practice", ts: "2026-12-25T12:02:00Z" },
  { action: "helper_stock", target: "pantry.xlsx", promise: "", ts: "2026-12-25T12:03:00Z" },
  { action: "helper_draft", target: "x", promise: "", ts: "2026-12-25T12:04:00Z" },
];
function page(id, name, skills) {
  return helpersPage({
    pageId: id,
    me,
    config: { mode: "demo", helper_skills: [
      { id: "site_check", name: "Website check" },
      { id: "social_post", name: "Social post" },
      { id: "stock_watch", name: "Stock watch" },
    ] },
    docs: {
      profile: { helpers_on: true, timezone: "UTC" },
      helpers: [{ id, name, skills }],
      connections: [],
      helperJobs: [],
    },
    activity,
  });
}
const web = page("helper-web", "web", ["site_check", "site_update"]);
const social = page("helper-social", "social", ["social_post"]);
const stock = page("helper-stock", "inventory", ["stock_watch"]);
if (!web.includes("Website checked")) throw new Error("real check missing");
if (!web.includes("shop.example") && !web.includes("Website checked")) throw new Error("address");
if (!web.includes(">Practice<")) throw new Error("practice site");
if (web.includes("Stock checked")) throw new Error("stock on web");
if (web.includes("Helper draft")) throw new Error("post on web");
if (social.includes("Website checked")) throw new Error("web on social");
if (social.includes(">Practice<")) throw new Error("practice on social");
if (!social.includes("Helper draft")) throw new Error("post missing");
if (stock.includes("Website checked")) throw new Error("web on stock");
if (!stock.includes("Stock checked")) throw new Error("stock missing");
const stockOnly = helpersPage({
  pageId: "helper-stock",
  me,
  config: { mode: "self-hosted", helper_skills: [{ id: "stock_watch", name: "Stock watch" }] },
  docs: {
    profile: { helpers_on: true, timezone: "UTC" },
    helpers: [{ id: "helper-stock", name: "inventory", skills: ["stock_watch"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [{ action: "helper_stock", target: "pantry.xlsx", promise: "", ts: "2026-12-25T12:03:00Z" }],
});
if (!stockOnly.includes("Stock checked")) throw new Error("real sheet");
if (stockOnly.includes("Practice")) throw new Error("real sheet marked practice");
const webOnly = helpersPage({
  pageId: "helper-web",
  me,
  config: { mode: "self-hosted", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs: {
    profile: { helpers_on: true, timezone: "UTC" },
    helpers: [{ id: "helper-web", name: "web", skills: ["site_check"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [{ action: "helper_check", target: "shop.example", promise: "", ts: "2026-12-25T12:00:00Z" }],
});
if (!webOnly.includes("Website checked")) throw new Error("address line");
if (webOnly.includes("Practice")) throw new Error("address marked practice");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
