#!/usr/bin/env bash
# Blocks commits that contain personal info or a hardcoded secret.
# Personal patterns live only in a local file (mode 600). This script has none.
# A missing patterns file blocks the commit. It does not warn and continue.
# Every file is read, including its name. A file that cannot be read blocks the commit.
#
#   tools/pii-guard.sh --staged [--author] [--keys-only]
#   tools/pii-guard.sh --message FILE [--author] [--keys-only]
#   tools/pii-guard.sh --all [--author] [--keys-only]
#   tools/pii-guard.sh --history [--author] [--keys-only]
# --keys-only does not open the patterns file. It checks keys and passwords only.
# Chain addresses (0x + 40 hex), 32-byte ids (0x + 64 hex), and gitleaks'
# default secret rules are blocked unless tools/chain-allowlist.txt names
# that exact public value on the same line as its public source.

set -uo pipefail

PATTERNS_FILE="${PII_GUARD_PATTERNS:-$HOME/.config/pii-guard/patterns}"
SECRET_PATTERNS=(
  '([A-Z0-9_]*(TOKEN|SECRET|MNEMONIC)|PRIVATE_KEY|SEED_PHRASE)[[:space:]]*[=:][[:space:]]*["'\'']?[A-Za-z0-9+/=_-]{20,}'
  '(MNEMONIC|SEED_PHRASE)[[:space:]]*[=:][[:space:]]*([^[:space:]]+[[:space:]]+){11,}[^[:space:]]+'
)

FAIL=0
KEYS_ONLY=0
RED=$'\033[0;31m'
NC=$'\033[0m'
# A hit is the path, the line number, and the kind. The line text stays out.
flag() {
  local where="$1"
  local kind="${2:-}"
  if [[ -n "$kind" ]]; then
    printf '%s[PII-GUARD BLOCKED]%s %s %s\n' "$RED" "$NC" "$where" "$kind"
  else
    printf '%s[PII-GUARD BLOCKED]%s %s\n' "$RED" "$NC" "$where"
  fi
  FAIL=1
}

PERSONAL_PATTERNS=()
load_patterns() {
  if [[ ! -f "$PATTERNS_FILE" ]]; then
    echo "[pii-guard] The patterns file is missing. The commit is blocked." >&2
    exit 1
  fi
  local line
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
    PERSONAL_PATTERNS+=("$line")
  done < "$PATTERNS_FILE"
}

scan_personal() {
  local label="$1"
  local content="$2"
  local pat hits
  [[ -z "$content" ]] && return 0
  for pat in "${PERSONAL_PATTERNS[@]:-}"; do
    [[ -z "$pat" ]] && continue
    hits=$(printf '%s\n' "$content" | grep -nEi "$pat" 2>/dev/null || true)
    [[ -z "$hits" ]] && continue
    while IFS= read -r line; do
      [[ -z "$line" ]] && continue
      flag "${label}:${line%%:*}" "personal info"
    done <<< "$hits"
  done
}

scan_secrets() {
  local label="$1"
  local content="$2"
  local pat hits key_hits
  [[ -z "$content" ]] && return 0
  for pat in "${SECRET_PATTERNS[@]}"; do
    hits=$(printf '%s\n' "$content" | grep -nE "$pat" 2>/dev/null || true)
    [[ -z "$hits" ]] && continue
    while IFS= read -r line; do
      [[ -z "$line" ]] && continue
      flag "${label}:${line%%:*}" "key or password"
    done <<< "$hits"
  done
  [[ -z "$HERE" ]] && return 0
  if ! key_hits=$(printf '%s\n' "$content" | python3 "$HERE/pii_text.py" --keys); then
    flag "${label}:1" "key or password"
    return
  fi
  [[ -z "$key_hits" ]] && return 0
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    flag "${label}:${line}" "key or password"
  done <<< "$key_hits"
}

read_one() {
  local path="$1"
  local spec="$2"
  local tmp extracted
  if [[ "$KEYS_ONLY" -eq 0 ]]; then
    scan_personal "$path" "$path"
  fi
  tmp=$(mktemp)
  if ! git show "$spec" >"$tmp" 2>/dev/null; then
    rm -f "$tmp"
    flag "${path}: This check cannot read that file."
    return
  fi
  if ! extracted=$(python3 "$HERE/pii_text.py" --name "$path" <"$tmp"); then
    rm -f "$tmp"
    flag "${path}: This check cannot read that file."
    return
  fi
  local digest
  digest=$(sha256sum "$tmp" | cut -d' ' -f1)
  rm -f "$tmp"
  if [[ "$KEYS_ONLY" -eq 0 ]]; then
    scan_personal "$path" "$extracted"
  fi
  # Named pictures carry a signed "made by" label that reads like a key. Path and
  # bytes must both match. The personal-info scan above still reads them.
  if [[ -n "$digest" ]] && grep -qxF "$digest  $path" "$HERE/signed-pictures.txt" 2>/dev/null; then
    return
  fi
  scan_secrets "$path" "$extracted"
}

check_author() {
  local ident=""
  ident="$(git var GIT_AUTHOR_IDENT 2>/dev/null || true)"
  ident+=$'\n'"$(git var GIT_COMMITTER_IDENT 2>/dev/null || true)"
  if [[ -z "${ident//$'\n'/}" ]]; then
    ident="$(git log -1 --format='%an%n%ae%n%cn%n%ce' 2>/dev/null || true)"
  fi
  if [[ "$KEYS_ONLY" -eq 0 ]]; then
    scan_personal "author" "$ident"
  fi
  scan_secrets "author" "$ident"
}

staged_files() { git diff --cached --name-only --diff-filter=ACMR 2>/dev/null; }

MODE=""
MESSAGE_FILE=""
CHECK_AUTHOR=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --staged) MODE="staged" ;;
    --all) MODE="all" ;;
    --history) MODE="history" ;;
    --message) MODE="message"; MESSAGE_FILE="${2:-}"; shift ;;
    --author) CHECK_AUTHOR=1 ;;
    --keys-only) KEYS_ONLY=1 ;;
    *) echo "[pii-guard] Unknown argument." >&2; exit 1 ;;
  esac
  shift
done

git rev-parse --git-dir >/dev/null 2>&1 || { echo "[pii-guard] Not a git repo." >&2; exit 1; }
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
ROOT=$(git rev-parse --show-toplevel)
chain_scan() {
  # Keys-only never opens the patterns file. The chain scan reads that file.
  if [[ "$KEYS_ONLY" -eq 1 ]]; then
    return 0
  fi
  python3 "$ROOT/tools/secret_scan.py" "$@" || FAIL=1
}

if [[ "$KEYS_ONLY" -eq 0 ]]; then
  load_patterns
fi

if [[ "$MODE" == "staged" ]]; then
  files=$(staged_files)
  if [[ -n "$files" ]]; then
    while IFS= read -r path; do
      [[ -z "$path" ]] && continue
      read_one "$path" ":${path}"
    done <<< "$files"
  fi
  chain_scan --staged
elif [[ "$MODE" == "all" ]]; then
  files=$(git ls-files)
  while IFS= read -r path; do
    [[ -z "$path" ]] && continue
    read_one "$path" "HEAD:${path}"
  done <<< "$files"
  chain_scan --head
elif [[ "$MODE" == "history" ]]; then
  chain_scan --history
elif [[ "$MODE" == "message" ]]; then
  if [[ -z "$MESSAGE_FILE" || ! -f "$MESSAGE_FILE" ]]; then
    echo "[pii-guard] The commit message is missing. The commit is blocked." >&2
    exit 1
  fi
  if [[ "$KEYS_ONLY" -eq 0 ]]; then
    scan_personal "commit-message" "$(cat "$MESSAGE_FILE")"
  fi
  scan_secrets "commit-message" "$(cat "$MESSAGE_FILE")"
  chain_scan --message "$MESSAGE_FILE"
else
  echo "[pii-guard] Say --staged, --message, --all, or --history." >&2
  exit 1
fi

if [[ "$CHECK_AUTHOR" -eq 1 ]]; then
  check_author
fi

if [[ $FAIL -ne 0 ]]; then
  echo ""
  echo "  Commit blocked. Remove the flagged content and try again."
  exit 1
fi
exit 0
