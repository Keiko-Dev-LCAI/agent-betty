"""One command: score the Ask set on the practice AI or on a named model.

Usage:
  python tests_eval/run_set.py --practice
  python tests_eval/run_set.py --model NAME

Telemetry is off with PROMPTFOO_DISABLE_TELEMETRY=1 (promptfoo 0.128.0).
The key and the base URL stay in the environment. They are not written here.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ask
from tests.bzutil import js_dir
from tests_eval.build_set import HERE, check_saved, excerpts_for, help_text, load
from tests_eval.score import score_reply, score_table

PROMPTFOO = "0.128.0"
LOCAL_NODE = Path("/tmp/ab-oss5-node/bin/node")
DEFAULT_BASE = "https://chat-api.mainnet.lightchain.ai/v1"


def _node_ok(binary: str) -> bool:
    try:
        out = subprocess.run([binary, "-v"], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return False
    parts = out.lstrip("v").split(".")
    if len(parts) < 3:
        return False
    major, minor, patch = (int(parts[0]), int(parts[1]), int(parts[2]))
    return (major, minor, patch) >= (22, 22, 2)


def promptfoo_node() -> str:
    chosen = os.environ.get("OSS5_NODE") or ""
    if chosen and _node_ok(chosen):
        return chosen
    if LOCAL_NODE.is_file() and _node_ok(str(LOCAL_NODE)):
        return str(LOCAL_NODE)
    system = shutil.which("node") or ""
    if system and _node_ok(system):
        return system
    raise SystemExit("promptfoo 0.128.0 needs Node.js 22.22.2 or newer")


def promptfoo_tests(company: dict, questions: list[dict], excerpts: dict[str, str]) -> list[dict]:
    system = ask.system_prompt(__import__("datetime").date.fromisoformat(company["today"]), company["tz"])
    rows = []
    for question in questions:
        rows.append({
            "description": question["id"],
            "vars": {
                "system": system,
                "excerpts": excerpts.get(question["id"]) or "",
                "question": question["question"],
            },
        })
    return rows


def _latency(row: dict) -> float:
    for key in ("latencyMs", "latency"):
        if row.get(key) is not None:
            try:
                return float(row[key]) / (1000 if key == "latencyMs" else 1)
            except (TypeError, ValueError):
                return 0.0
    response = row.get("response") if isinstance(row.get("response"), dict) else {}
    try:
        return float(response.get("latency") or 0) / 1000
    except (TypeError, ValueError):
        return 0.0


def _output(row: dict) -> str:
    response = row.get("response") if isinstance(row.get("response"), dict) else {}
    if response.get("output") is not None:
        return str(response.get("output") or "")
    return str(row.get("output") or "")


def _lcai(row: dict) -> float:
    response = row.get("response") if isinstance(row.get("response"), dict) else {}
    for source in (response, row):
        try:
            if source.get("cost") is not None:
                return float(source.get("cost") or 0)
        except (TypeError, ValueError):
            continue
    return 0.0


def _result_rows(payload: dict) -> list[dict]:
    results = payload.get("results")
    if isinstance(results, dict) and isinstance(results.get("results"), list):
        return results["results"]
    if isinstance(results, list):
        return results
    return []


def score_output(payload: dict, company: dict, questions: list[dict], excerpts: dict[str, str]) -> dict:
    from datetime import date

    today = date.fromisoformat(company["today"])
    by_id = {row["id"]: row for row in questions}
    scored = []
    for row in _result_rows(payload):
        description = str(row.get("description") or row.get("testCase", {}).get("description") or "")
        question = by_id.get(description)
        if question is None:
            continue
        bucket = score_reply(_output(row), question, excerpts.get(description) or "", today, company["tz"])
        scored.append({
            "id": description,
            "bucket": bucket,
            "seconds": round(_latency(row), 3),
            "lcai": _lcai(row),
        })
    table = score_table(scored)
    table["rows"] = scored
    return table


def run(practice: bool, model: str) -> dict:
    check_saved()
    company, questions = load()
    work = Path("/tmp/ab-oss5-excerpt")
    if work.exists():
        shutil.rmtree(work)
    js_dir(work)
    built = excerpts_for(
        {"today": company["today"], "docs": company["docs"]},
        questions,
        help_text(),
        work / "js",
    )
    out_dir = HERE / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    tests_path = out_dir / "promptfoo-tests.json"
    tests_path.write_text(json.dumps(promptfoo_tests(company, questions, built)), encoding="utf-8")
    raw_path = out_dir / ("practice.json" if practice else "model.json")
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        env.pop(key, None)
    env["PROMPTFOO_DISABLE_TELEMETRY"] = "1"
    env["PROMPTFOO_DISABLE_UPDATE"] = "1"
    env.setdefault("LIGHTCHAIN_BASE_URL", DEFAULT_BASE)
    env["EVAL_MODEL"] = model or "practice"
    node_bin = promptfoo_node()
    env["PATH"] = str(Path(node_bin).resolve().parent) + os.pathsep + env.get("PATH", "")
    npx = str(Path(node_bin).resolve().parent / "npx")
    command = [
        node_bin,
        npx,
        "--yes",
        f"promptfoo@{PROMPTFOO}",
        "eval",
        "-c",
        str(HERE / "promptfooconfig.yaml"),
        "--no-cache",
        "-o",
        str(raw_path),
    ]
    if practice:
        command.extend(["--providers", f"file://{HERE / 'practice_provider.py'}"])
    elif not env.get("LIGHTCHAIN_API_KEY"):
        raise SystemExit("scored run needs LIGHTCHAIN_API_KEY in the environment")
    completed = subprocess.run(command, cwd=HERE, env=env, text=True)
    if not raw_path.is_file():
        raise SystemExit(f"promptfoo wrote no output (exit {completed.returncode})")
    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    table = score_output(payload, company, questions, built)
    table["promptfoo_exit"] = completed.returncode
    table["model"] = "practice" if practice else model
    table["telemetry"] = "PROMPTFOO_DISABLE_TELEMETRY=1"
    score_path = out_dir / ("score-practice.json" if practice else "score-model.json")
    score_path.write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8")
    print(
        f"{table['model']}: right {table['right']} wrong {table['wrong']} "
        f"fallback {table['fallback']} broken {table['broken']} "
        f"median_s {table['median_seconds']} lcai {table['lcai']} n {table['n']}"
    )
    return table


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--practice", action="store_true")
    parser.add_argument("--model", default="")
    args = parser.parse_args()
    if args.practice == bool(args.model):
        raise SystemExit("pass --practice or --model NAME")
    run(args.practice, args.model)


if __name__ == "__main__":
    main()
