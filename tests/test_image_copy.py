"""Start each image from the files its Dockerfile copies, and nothing else.

The copy list is the Dockerfile. There is no inventory of file names here.
Taking the currency-list line out of the app Dockerfile must stop /api/health.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ("Dockerfile", "betty_browser/Dockerfile", "sample_biller/Dockerfile")


def _lines(text: str) -> list[str]:
    joined: list[str] = []
    buf = ""
    for raw in text.splitlines():
        stripped = raw.strip()
        if not buf and (not stripped or stripped.startswith("#")):
            continue
        piece = raw.rstrip()
        if piece.endswith("\\"):
            buf += piece[:-1] + " "
            continue
        buf += piece
        joined.append(buf.strip())
        buf = ""
    if buf.strip():
        joined.append(buf.strip())
    return joined


def _rules(context: Path) -> list[str]:
    path = context / ".dockerignore"
    if not path.is_file():
        return []
    rules = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            rules.append(line)
    return rules


def _match(rel: str, pattern: str) -> bool:
    pat = pattern.rstrip("/")
    name = rel.strip("/")
    if fnmatch.fnmatch(name, pat):
        return True
    if "/" not in pat and any(fnmatch.fnmatch(part, pat) for part in name.split("/")):
        return True
    return False


def _ignored(rel: str, rules: list[str]) -> bool:
    ignored = False
    parts = rel.strip("/").split("/")
    candidates = ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]
    for rule in rules:
        negate = rule.startswith("!")
        pat = rule[1:] if negate else rule
        if any(_match(cand, pat) for cand in candidates):
            ignored = not negate
    return ignored


def _copy_ops(text: str) -> list[tuple[list[str], str]]:
    ops = []
    for line in _lines(text):
        if not line.startswith("COPY "):
            continue
        rest = line[5:].strip()
        if rest.startswith("["):
            items = json.loads(rest)
            ops.append(([str(item) for item in items[:-1]], str(items[-1])))
            continue
        tokens = [tok for tok in rest.split() if not tok.startswith("--")]
        ops.append((tokens[:-1], tokens[-1]))
    return ops


def _expand(source: str, context: Path, rules: list[str]) -> list[Path]:
    if any(mark in source for mark in "*?["):
        found = []
        for path in sorted(context.glob(source)):
            rel = path.relative_to(context).as_posix()
            if not _ignored(rel, rules):
                found.append(path)
        return found
    path = context / source
    if not path.exists() or _ignored(source.strip("/"), rules):
        return []
    return [path]


def _sources_exist(text: str, context: Path, rules: list[str]) -> bool:
    for sources, _dest in _copy_ops(text):
        for source in sources:
            if not _expand(source, context, rules):
                return False
    return bool(_copy_ops(text))


def _context(dockerfile: Path, text: str) -> tuple[Path, list[str]]:
    candidate = dockerfile.parent
    while True:
        rules = _rules(candidate)
        if _sources_exist(text, candidate, rules):
            return candidate, rules
        if candidate == ROOT:
            break
        candidate = candidate.parent
    raise AssertionError("a COPY source is not in the build context")


def _workdir(text: str) -> str:
    for line in _lines(text):
        if line.startswith("WORKDIR "):
            return line.split(None, 1)[1].strip()
    return "/"


def _rel_dest(dest: str, workdir: str) -> str:
    work = workdir.rstrip("/")
    raw = dest.rstrip("/")
    if raw == work:
        return ""
    prefix = work + "/"
    if dest.startswith(prefix):
        return dest[len(prefix):].rstrip("/")
    return dest.removeprefix("./").rstrip("/")


def _place(src: Path, target: Path, context: Path, rules: list[str]) -> None:
    if src.is_file():
        rel = src.relative_to(context).as_posix()
        if _ignored(rel, rules):
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_dir():
            shutil.copy2(src, target / src.name)
        else:
            shutil.copy2(src, target)
        return
    for path in src.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(context).as_posix()
        if _ignored(rel, rules):
            continue
        out = target / path.relative_to(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out)


def _materialize(text: str, context: Path, rules: list[str], dest: Path) -> None:
    dest.mkdir(parents=True)
    workdir = _workdir(text)
    for sources, target in _copy_ops(text):
        expanded = []
        for source in sources:
            expanded.extend(_expand(source, context, rules))
        directory = target.endswith("/") or len(expanded) > 1
        rel = _rel_dest(target, workdir)
        base = dest / rel if rel else dest
        for src in expanded:
            if directory:
                if src.is_dir():
                    _place(src, base, context, rules)
                else:
                    base.mkdir(parents=True, exist_ok=True)
                    _place(src, base / src.name, context, rules)
            elif src.is_dir():
                _place(src, base, context, rules)
            else:
                _place(src, base, context, rules)


def _module_and_health(text: str) -> tuple[str, str]:
    module = ""
    for line in _lines(text):
        found = re.search(r"uvicorn[^\w.]+([\w.]+:[\w.]+)", line)
        if found:
            module = found.group(1)
    if not module:
        raise AssertionError("the Dockerfile names no app to start")
    if "/api/health" in text:
        health = "/api/health"
    elif "/health" in text:
        health = "/health"
    else:
        health = "/health"
    return module, health


def _stop(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=5)


def _serve(text: str, dockerfile: Path, dest: Path, timeout: float) -> tuple[bool, str]:
    context, rules = _context(dockerfile, text)
    _materialize(text, context, rules, dest)
    module, health = _module_and_health(text)
    log_path = dest / "run.log"
    log = log_path.open("w", encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(dest),
        "TMPDIR": str(dest),
        "LANG": "C.UTF-8",
        "PYTHONPATH": str(dest),
        "PLAYWRIGHT_BROWSERS_PATH": os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        or str(Path.home() / ".cache" / "ms-playwright"),
        "PYTHONUNBUFFERED": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", module, "--host", "127.0.0.1", "--port", str(port)],
        cwd=dest,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{port}{health}"
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with opener.open(url, timeout=2) as response:
                    body = response.read(2000)
                    if response.status != 200:
                        continue
                    data = json.loads(body)
                    if isinstance(data, dict) and data.get("ok") is True:
                        return True, ""
            except Exception:
                time.sleep(0.25)
        log.flush()
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-240:]
        if any(word in tail for word in ("KEY", "TOKEN", "wallet", "SECRET")):
            tail = "log withheld"
        return False, f"exit={proc.poll()} {tail}"
    finally:
        log.close()
        _stop(proc)


def _free_port() -> int:
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_each_dockerfile_copy_starts_and_dropping_the_currency_line_stops_the_app(tmp_path):
    for rel in IMAGES:
        dockerfile = ROOT / rel
        text = dockerfile.read_text(encoding="utf-8")
        ok, detail = _serve(text, dockerfile, tmp_path / rel.replace("/", "_"), 90)
        assert ok, detail
    app = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    cut = "\n".join(line for line in app.splitlines() if "iso4217.txt" not in line) + "\n"
    assert cut != app
    ok, _detail = _serve(cut, ROOT / "Dockerfile", tmp_path / "currency-line-removed", 25)
    assert ok is False


IMAGE = "ab-vol-app"
_RUNNING = ("ab-vol-rootdb", "ab-vol-missing")


def _disk_free_mb() -> int:
    info = os.statvfs("/")
    return int(info.f_bavail * info.f_frsize / (1024 * 1024))


def _docker(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], check=False, capture_output=True, text=True)


def _port(name: str) -> int:
    done = _docker(["port", name, "8080/tcp"])
    assert done.returncode == 0, done.stderr[-400:]
    host = done.stdout.strip().rsplit(":", 1)[-1]
    return int(host)


def _health(port: int, seconds: float = 90) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{port}/api/health"
    deadline = time.time() + seconds
    last = "down"
    while time.time() < deadline:
        try:
            with opener.open(url, timeout=2) as response:
                body = response.read(2000)
                if response.status == 200:
                    data = json.loads(body)
                    if isinstance(data, dict) and data.get("ok") is True:
                        return data
        except Exception as exc:
            last = type(exc).__name__
        time.sleep(0.4)
    raise AssertionError(last)


def _uid(name: str) -> str:
    done = _docker([
        "exec", name, "python", "-c",
        "lines=[line for line in open('/proc/1/status') if line.startswith('Uid:')]; print(lines[0].split()[1])",
    ])
    assert done.returncode == 0, done.stderr[-400:]
    return done.stdout.strip()


def _file_uid(name: str, path: str) -> str:
    done = _docker([
        "exec", name, "python", "-c",
        "import os,sys; print(os.stat(sys.argv[1]).st_uid)", path,
    ])
    assert done.returncode == 0, done.stderr[-400:]
    return done.stdout.strip()


def test_the_real_image_starts_on_a_root_owned_database_and_a_missing_folder(tmp_path):
    """The volume the old image left behind, and a folder that is not there yet."""
    free = _disk_free_mb()
    assert free >= 6000, f"disk {free}"
    work = tmp_path / "vol"
    owned = work / "owned"
    secret = work / "secret"
    for name in _RUNNING:
        _docker(["rm", "-f", "-v", name])
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    owned.mkdir(parents=True)
    secret.mkdir()
    built = False
    try:
        build = _docker(["build", "-t", IMAGE, "-f", str(ROOT / "Dockerfile"), str(ROOT)])
        assert build.returncode == 0, build.stderr[-1500:]
        built = True
        absent = _docker([
            "run", "--rm", "--entrypoint", "python", IMAGE, "-c",
            "import os; raise SystemExit(0 if not any(os.path.lexists(p) for p in ('/data','/token','/app/data')) else 1)",
        ])
        assert absent.returncode == 0, absent.stderr[-400:]
        bits = _docker([
            "run", "--rm", "--entrypoint", "sh", IMAGE, "-c",
            "find / -xdev -perm -4000 -print",
        ])
        assert bits.returncode == 0, bits.stderr[-400:]
        assert bits.stdout.strip() == "", bits.stdout
        made = _docker([
            "run", "--rm", "--user", "0", "--entrypoint", "python",
            "-v", f"{owned}:/data", "-e", "DATA_DIR=/data", IMAGE, "-c",
            "from pathlib import Path; from db import DB; DB(Path('/data/agentbetty.db'))",
        ])
        assert made.returncode == 0, made.stderr[-800:]
        tool = _docker(["run", "--rm", "--entrypoint", "sh", IMAGE, "-c", "command -v setpriv"])
        assert tool.returncode == 0, tool.stderr[-200:] or "setpriv missing"
        planted = _docker([
            "run", "--rm", "--user", "0", "--entrypoint", "python",
            "-v", f"{owned}:/data", "-v", f"{secret}:/secret", IMAGE, "-c",
            "import os; open('/secret/keep','w').write('stay'); os.symlink('/secret/keep','/data/escape');"
            "assert os.stat('/data/agentbetty.db').st_uid == 0",
        ])
        assert planted.returncode == 0, planted.stderr[-400:]
        started = _docker([
            "run", "-d", "--name", "ab-vol-rootdb",
            "-p", "127.0.0.1::8080",
            "-v", f"{owned}:/data", "-v", f"{secret}:/secret",
            "-e", "DATA_DIR=/data", IMAGE,
        ])
        assert started.returncode == 0, started.stderr[-400:]
        health = _health(_port("ab-vol-rootdb"))
        assert health.get("ok") is True
        assert _uid("ab-vol-rootdb") == "10001"
        assert _file_uid("ab-vol-rootdb", "/data/agentbetty.db") == "10001"
        stayed = _docker([
            "exec", "ab-vol-rootdb", "python", "-c",
            "import os; assert os.lstat('/secret/keep').st_uid == 0; assert os.path.islink('/data/escape')",
        ])
        assert stayed.returncode == 0, stayed.stderr[-400:]
        missing = _docker([
            "run", "-d", "--name", "ab-vol-missing",
            "-p", "127.0.0.1::8080", "-e", "DATA_DIR=/data", IMAGE,
        ])
        assert missing.returncode == 0, missing.stderr[-400:]
        health = _health(_port("ab-vol-missing"))
        assert health.get("ok") is True
        assert _uid("ab-vol-missing") == "10001"
        assert _file_uid("ab-vol-missing", "/data/agentbetty.db") == "10001"
    finally:
        for name in _RUNNING:
            _docker(["rm", "-f", "-v", name])
        if built:
            _docker([
                "run", "--rm", "--entrypoint", "sh",
                "-v", f"{work}:/work", IMAGE, "-c", "rm -rf /work/owned /work/secret",
            ])
            _docker(["rmi", "-f", IMAGE])
        shutil.rmtree(work, ignore_errors=True)
