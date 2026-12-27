"""Every action the server can write needs a plain sentence."""

import ast
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {"tests", "tests_live", ".venv", "venv", "__pycache__"}


def _py_files():
    for path in ROOT.rglob("*.py"):
        if any(part in SKIP for part in path.parts):
            continue
        yield path


def _dict_values(node):
    if isinstance(node, ast.Dict):
        found = []
        for value in node.values:
            found.extend(_const_strings(value))
        return found
    return _const_strings(node)


def _const_strings(node):
    found = []

    class Walk(ast.NodeVisitor):
        def visit_Constant(self, item):
            if isinstance(item.value, str) and item.value:
                found.append(item.value)

        def visit_JoinedStr(self, item):
            return

    Walk().visit(node)
    return found


def _assigned(fn, name):
    values = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id == name and node.value is not None:
                values.append(node.value)
    return values


def _uses(fn, name):
    return any(isinstance(node, ast.Name) and node.id == name for node in ast.walk(fn))


def _param_index(fn, name):
    names = [arg.arg for arg in fn.args.args]
    if name not in names:
        return None
    return names.index(name)


def _called_name(func):
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _call_arg(call, index, name):
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    if len(call.args) > index:
        return call.args[index]
    return None


def _passed_strings(tree, fn_name, param, index):
    """Constant words passed for one parameter. Empty when any call is not a constant."""
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or _called_name(node.func) != fn_name:
            continue
        value = _call_arg(node, index, param)
        texts = _const_strings(value) if value is not None else []
        if not texts:
            return []
        found.extend(texts)
    return found


def _setup_actions():
    tree = ast.parse((ROOT / "setupstate.py").read_text(encoding="utf-8"))
    actions = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "apply":
            continue
        for child in ast.walk(node):
            if not isinstance(child, ast.Return) or not isinstance(child.value, ast.Tuple):
                continue
            if len(child.value.elts) < 2:
                continue
            actions.extend(_const_strings(child.value.elts[1]))
    return actions


def _client_actions():
    tree = ast.parse((ROOT / "server.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "CLIENT_ACTIONS" for target in node.targets):
            return _const_strings(node.value)
    raise AssertionError("CLIENT_ACTIONS was not found")


def _field_keys():
    tree = ast.parse((ROOT / "server.py").read_text(encoding="utf-8"))
    profile = []
    sections = []
    menu = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [target.id for target in node.targets if isinstance(target, ast.Name)]
            if "PROFILE_FIELDS" in names:
                profile = _const_strings(node.value)
            if "CUSTOM_SECTIONS" in names:
                sections = _const_strings(node.value)
        if isinstance(node, ast.Constant) and node.value == "approver_limit,two_approval,menu":
            menu = node.value.split(",")
    singles = []
    for key in [*profile, *sections, *menu]:
        if key not in singles:
            singles.append(key)
    if "legal_name" not in singles or "categories" not in singles or "approver_limit" not in singles:
        raise AssertionError("field keys were not read from the server")
    return singles, [",".join(menu), ",".join(profile)]


def _module_const(tree, name):
    found = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id == name:
                found.extend(_const_strings(value))
    return found


def _third_of(call):
    if len(call.args) >= 3:
        return call.args[2]
    for keyword in call.keywords:
        if keyword.arg == "action":
            return keyword.value
    return None


def _is_activity_call(call):
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == "append_activity":
        return True
    return isinstance(func, ast.Name) and func.id == "append_activity"


def server_actions():
    client = _client_actions()
    setup = _setup_actions()
    found = []
    unresolved = []
    for path in _py_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node
        for call in [node for node in ast.walk(tree) if isinstance(node, ast.Call) and _is_activity_call(node)]:
            third = _third_of(call)
            if third is None:
                unresolved.append(f"{path.name}:{call.lineno}: missing action")
                continue
            fn = call
            while fn is not None and not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn = parents.get(fn)
            texts = _const_strings(third)
            if texts:
                found.extend(texts)
                continue
            if isinstance(third, ast.Name) and third.id == "action" and fn is not None and _uses(fn, "CLIENT_ACTIONS"):
                if not client:
                    unresolved.append(f"{path.name}:{call.lineno}: action")
                found.extend(client)
                continue
            if isinstance(third, ast.Name) and third.id == "log_action":
                if not setup:
                    unresolved.append(f"{path.name}:{call.lineno}: log_action")
                found.extend(setup)
                continue
            if isinstance(third, ast.Name) and third.id == "started" and fn is not None:
                got = []
                for value in _assigned(fn, "started"):
                    got.extend(_const_strings(value))
                if not got:
                    unresolved.append(f"{path.name}:{call.lineno}: started")
                found.extend(got)
                continue
            if isinstance(third, ast.Subscript) and isinstance(third.value, ast.Name) and fn is not None:
                if third.value.id == "names":
                    got = []
                    for value in _assigned(fn, "names"):
                        got.extend(_dict_values(value))
                    if not got:
                        unresolved.append(f"{path.name}:{call.lineno}: names")
                    found.extend(got)
                    continue
                if third.value.id == "tail":
                    got = []
                    for value in _assigned(fn, "tail"):
                        if isinstance(value, ast.Tuple) and value.elts:
                            got.extend(_const_strings(value.elts[0]))
                    if not got:
                        unresolved.append(f"{path.name}:{call.lineno}: tail")
                    found.extend(got)
                    continue
            if isinstance(third, ast.Name) and fn is not None:
                index = _param_index(fn, third.id)
                if index is not None:
                    got = _passed_strings(tree, fn.name, third.id, index)
                    if not got:
                        unresolved.append(f"{path.name}:{call.lineno}: {third.id}")
                    found.extend(got)
                    continue
            if isinstance(third, ast.Name):
                bound = _module_const(tree, third.id)
                if bound:
                    found.extend(bound)
                    continue
            unresolved.append(f"{path.name}:{call.lineno}: {ast.unparse(third)}")
    if not found:
        raise AssertionError("no actions were read from the server")
    return sorted(set(found)), unresolved


def test_server_actions_have_plain_words():
    actions, unresolved = server_actions()
    assert unresolved == [], unresolved
    singles, groups = _field_keys()
    payload = json.dumps({"actions": actions, "singles": singles, "groups": groups})
    script = r"""
import { codeLabel, plainTarget } from "./static/js/words.js";
import { buildBriefing } from "./static/js/briefing.js";
import { morningLineText, shownWhen } from "./static/js/view.js";
const payload = JSON.parse(await new Promise((resolve) => {
  let raw = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => { raw += chunk; });
  process.stdin.on("end", () => resolve(raw));
}));
const missing = [];
for (const action of payload.actions) {
  const named = codeLabel(action);
  if (!named.plain || named.plain.startsWith("Other")) missing.push(action);
}
const badFields = [];
for (const key of payload.singles) {
  const shown = plainTarget(key);
  if (!shown || shown === key) badFields.push(key);
}
for (const group of payload.groups) {
  const parts = group.split(",").map((part) => part.trim()).filter(Boolean);
  const shown = plainTarget(group);
  const expect = parts.map((part) => plainTarget(part)).join(", ");
  if (shown !== expect || shown === group) badFields.push(group);
}
if (plainTarget("legal_name,b-nd5") !== "legal_name,b-nd5") badFields.push("mixed");
if (plainTarget("b-nd5") !== "b-nd5") badFields.push("bill");
const made = buildBriefing({
  role: "owner",
  today: "2026-12-21",
  vendors: [{ id: "v1", legal_name: "Northpier Dairy" }],
  bills: [{ id: "b1", vendor_id: "v1", invoice_number: "ND-1042", amount_cents: 1200, due_date: "2026-12-21", status: "Unpaid" }],
  alerts: [{ severity: "warning", status: "open", kind: "security", rule: "amount_off", message: "Amount is off", vendor_id: "v1", bill_ids: "b1" }],
  runs: [{ status: "needs_you", bill_id: "b1" }],
});
const block = made.sections.find((section) => section.id === "blocks").items[0];
const line = morningLineText(block);
const run = made.sections.find((section) => section.id === "runs").items.find((row) => row.title === "Needs you");
const runLine = morningLineText(run);
const added = shownWhen("2026-12-23", "America/New_York");
const signed = shownWhen("2026-12-23T08:55:00Z", "America/New_York");
const faults = [];
if (block.title !== "Amount is off" || !line.includes("Northpier Dairy") || !line.includes("ND-1042") || !line.includes("Amount is off")) faults.push("alert " + line);
if (!runLine.includes("Northpier Dairy") || !runLine.includes("Needs you") || !runLine.includes("ND-1042")) faults.push("run " + runLine);
if (added !== "Dec 23, 2026") faults.push("added " + added);
if (signed.includes("T") || signed.includes("2026-12-23")) faults.push("signed " + signed);
console.log(JSON.stringify({ missing, badFields, faults, count: payload.actions.length }));
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    body = json.loads(ran.stdout)
    assert body["missing"] == [], body["missing"]
    assert body["badFields"] == [], body["badFields"]
    assert body["faults"] == [], body["faults"]
    assert body["count"] > 40
