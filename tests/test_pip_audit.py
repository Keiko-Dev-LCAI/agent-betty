"""pip-audit fails a known hole and the push check runs it on both requirement files."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = os.environ.get("PIP_AUDIT_BIN", "/tmp/ab-oss-venv/bin/pip-audit")  # noqa: S108  the binary is the named scratch copy of the pinned tool


def test_the_push_check_audits_both_requirement_files():
    hook = (ROOT / ".githooks" / "pre-push").read_text(encoding="utf-8")
    assert "pip-audit" in hook
    assert 'requirements.txt' in hook
    assert "betty_browser/requirements.txt" in hook
    assert "pypdf==7.4.2" in (ROOT / "requirements.txt").read_text(encoding="utf-8")
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "pip-audit==2.10.1" in dev
    image = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "requirements-dev.txt" not in image


def test_a_pinned_hole_fails_the_audit(tmp_path):
    binary = Path(AUDIT)
    assert binary.is_file()
    pinned = tmp_path / "requirements.txt"
    pinned.write_text("pypdf==6.21.4\n", encoding="utf-8")
    done = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [str(binary), "-r", str(pinned), "--progress-spinner", "off", "--no-deps"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert done.returncode != 0
    assert "CVE-2026-150312" in done.stdout
