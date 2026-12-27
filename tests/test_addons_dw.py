"""A built feature is tagged from the desk's feature list, including for a signed-out visitor."""

import json
import subprocess
from pathlib import Path

from server import DEFAULT_RULES, built_features
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]


def test_signed_out_addons_follow_the_feature_list(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    page = client.get("/addons")
    assert page.status_code == 200
    assert "Add-ons you can build" in page.text
    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    features = cfg.json()["features"]
    assert features == built_features()
    ids = {row["id"] for row in features}
    assert {"alerts", "companies"} <= ids
    assert all(DEFAULT_RULES[rule]["on"] for rule in ("duplicate", "amount_off"))
    script = r"""
import { ADDONS, ADDON_TAG, BUILT_TAG, addonHtml, appAddress, fillAddons, headingId } from "./static/js/addons.js";
const features = JSON.parse(process.argv[1]);
const html = addonHtml({ features });
function chunk(title) {
  const id = "addon-card-" + headingId(title);
  const start = html.indexOf(id);
  const end = html.indexOf("</article>", start);
  return html.slice(start, end);
}
for (const card of ADDONS) {
  const body = chunk(card.title);
  const listed = features.some((row) => row.id === card.feature);
  if (body.includes(ADDON_TAG) && listed) throw new Error("unbuilt card names a built feature");
  if (listed) {
    const row = features.find((item) => item.id === card.feature);
    if (!body.includes(BUILT_TAG)) throw new Error("built card missing the built tag");
    if (!body.includes(row.href)) throw new Error("built card missing its link");
    if (body.includes(ADDON_TAG)) throw new Error("built card still says not built");
  }
}
const sample = [{ group: "books", title: "Harbor notes", feature: "alerts", does: "A note.", hook: "A hook.", limits: "A limit." }];
const shown = addonHtml({ features, cards: sample });
if (!shown.includes(BUILT_TAG) || !shown.includes("#/alerts")) throw new Error("sample feature was not linked");
// A bare #/alerts link stays on the add-ons page and does nothing. The full address still contains #/alerts.
if (appAddress("#/alerts") !== "/#/alerts") throw new Error("alerts address");
if (appAddress("/") !== "/") throw new Error("root address");
if (!shown.includes('href="/#/alerts"')) throw new Error("alerts needs a full address");
if (!shown.includes("<summary>For developers</summary>") || shown.includes("<details open")) throw new Error("developer notes");
if (html.includes("aren't built or supported")) throw new Error("foot still says nothing is built");
const hidden = addonHtml({ features: [], cards: sample });
if (!hidden.includes(ADDON_TAG) || hidden.includes(BUILT_TAG)) throw new Error("empty list still said built");
const root = { innerHTML: "" };
await fillAddons(root, async () => ({ features }));
if (!root.innerHTML.includes("Open Alerts")) throw new Error("signed-out render missed the link");
if (!root.innerHTML.includes("Open Companies")) throw new Error("signed-out render missed companies");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script, json.dumps(features)],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
