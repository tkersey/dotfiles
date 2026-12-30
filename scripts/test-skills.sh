#!/usr/bin/env bash
# Unified test dispatcher for agents/skills/ and repo wiring.
# Keeps pytest caches and Python bytecode outside the repository.
set -euo pipefail
unset CDPATH

ROOT="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
SKILLS="$ROOT/agents/skills"

FAST_SUITES=(
  integrity
  tune
  consilium
  cas
  cybernating
  elenctic
  grill-me
  land
  learnings
  ledger
  reduce
  review-fold
  seq
  universalist
  zig
  actuating-fast
)

EXTRA_SUITES=(
  actuating-reconciler
  zig-examples
  ledger-upgrade
  elenctic-browser
  elenctic-native-browser
  synesthesia-browser
  extract-taste
  cc
  cas-native
)

usage() {
  cat <<EOF
Usage: scripts/test-skills.sh [--fast | --all] [--strict] [--list] [--suite NAME ...]

Runs skill verification suites without leaving caches or __pycache__ in the repo.
  --fast         Run all fast local suites (default).
  --all          Run fast suites plus slow/browser/live suites.
  --strict       Treat skipped suites (missing optional binaries) as failures.
  --suite NAME   Run only the named suite(s); repeatable.
  --list         Print available fast and extra suite names and exit.
EOF
}

MODE="fast"
STRICT=0
SELECTED=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --fast) MODE="fast"; shift ;;
    --all) MODE="all"; shift ;;
    --strict) STRICT=1; shift ;;
    --list)
      printf 'fast:  %s\n' "${FAST_SUITES[*]}"
      printf 'extra: %s\n' "${EXTRA_SUITES[*]}"
      exit 0
      ;;
    --suite)
      [[ $# -ge 2 ]] || { echo "error: --suite requires an argument" >&2; exit 2; }
      SELECTED+=("$2")
      shift 2
      ;;
    *) echo "error: unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ ${#SELECTED[@]} -eq 0 ]]; then
  if [[ "$MODE" == "all" ]]; then
    SELECTED=("${FAST_SUITES[@]}" "${EXTRA_SUITES[@]}")
  else
    SELECTED=("${FAST_SUITES[@]}")
  fi
fi

CACHE_ROOT="$(mktemp -d)"
trap 'rm -rf "$CACHE_ROOT"' EXIT
export PYTHONDONTWRITEBYTECODE=1

# Isolate fixture Git commands from caller repository-selection vars (e.g. Git hooks).
clear_git_repo_env() {
  local v
  for v in \
    GIT_DIR GIT_WORK_TREE GIT_IMPLICIT_WORK_TREE GIT_INDEX_FILE \
    GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR \
    GIT_GRAFT_FILE GIT_SHALLOW_FILE GIT_NAMESPACE GIT_PREFIX GIT_SUPER_PREFIX \
    GIT_NO_REPLACE_OBJECTS GIT_REPLACE_REF_BASE \
    GIT_CONFIG GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT; do
    unset "$v"
  done
  if command -v git >/dev/null 2>&1; then
    while IFS= read -r v; do
      [[ -n "$v" ]] && unset "$v"
    done < <(git rev-parse --local-env-vars 2>/dev/null || true)
  fi
  export GIT_CONFIG_GLOBAL=/dev/null
  export GIT_CONFIG_SYSTEM=/dev/null
  export GIT_CONFIG_NOSYSTEM=1
}
clear_git_repo_env

canon_exec() {
  local cand=$1
  if [[ -n "$cand" && -f "$cand" && -x "$cand" ]]; then
    local dir
    dir="$(cd -P -- "$(dirname -- "$cand")" && pwd -P)"
    if [[ "$dir" == "/" ]]; then
      printf '/%s\n' "$(basename -- "$cand")"
    else
      printf '%s/%s\n' "$dir" "$(basename -- "$cand")"
    fi
  fi
}

resolve_bin() {
  local spec=$1; shift
  local resolved=""
  if [[ -n "$spec" ]]; then
    if [[ "$spec" == */* ]]; then
      canon_exec "$spec"
    else
      resolved="$(type -P "$spec" 2>/dev/null || true)"
      canon_exec "$resolved"
    fi
    return 0
  fi
  local name
  for name in "$@"; do
    resolved="$(type -P "$name" 2>/dev/null || true)"
    resolved="$(canon_exec "$resolved")"
    if [[ -n "$resolved" ]]; then
      printf '%s\n' "$resolved"
      return 0
    fi
  done
}

LEDGER_BIN="$(resolve_bin "${LEDGER_BIN:-}" ledger)"
SEQ_BIN="$(resolve_bin "${SEQ_BIN:-}" seq)"
if [[ -n "$SEQ_BIN" ]]; then
  if [[ "$("$SEQ_BIN" capabilities --format json 2>/dev/null || true)" != *'"seq-capabilities/v1"'* ]]; then
    SEQ_BIN=""
  fi
fi
ZIG_BIN="$(resolve_bin "${ZIG_BIN:-}" zig)"
JAQ_BIN="$(resolve_bin "${JAQ_BIN:-}" jaq jq)"
CODEX_BIN="$(resolve_bin "${CODEX_BIN:-}" codex)"

PASSED=()
FAILED=()
SKIPPED=()

run_pytest() {
  local name=$1; shift
  uv run --no-project --with pytest --with pyyaml pytest -q \
    -o "cache_dir=$CACHE_ROOT/pytest-$name" "$@"
}

require_bin() {
  local label=$1 path=$2
  if [[ -z "$path" || ! -f "$path" || ! -x "$path" ]]; then
    echo "SKIP: missing executable for $label"
    return 1
  fi
}

probe_playwright_browser() {
  local env_var=$1 channel=${2:-} rc=0
  uv run --no-project --with playwright python -I - "$env_var" "$channel" <<'PY' || rc=$?
import os, sys
from playwright.sync_api import sync_playwright

env_var, channel = sys.argv[1], sys.argv[2] or None
exe = os.environ.get(env_var) or None
if exe and not os.path.exists(exe):
    print(f"SKIP: {env_var} does not exist: {exe}")
    sys.exit(77)
kwargs = {"executable_path": exe, "headless": True}
if channel:
    kwargs["channel"] = channel
else:
    kwargs["args"] = ["--no-sandbox"]
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(**kwargs)
        browser.close()
except Exception as exc:
    msg = str(exc)
    missing_browser = (
        "Executable doesn't exist at " in msg
        or "Please run the following command to download new browsers" in msg
        or (channel is not None and f"Chromium distribution '{channel}' is not found" in msg)
    )
    if exe is None and missing_browser:
        label = f"Chrome channel '{channel}'" if channel else "Chromium"
        print(f"SKIP: {label} browser unavailable for Playwright (set {env_var} or install browser)")
        sys.exit(77)
    print(f"error: Playwright browser probe failed ({env_var}): {msg}", file=sys.stderr)
    sys.exit(1)
PY
  return "$rc"
}

run_integrity() {
  bash -n "$ROOT/install" &&
  uv run --no-project --with pyyaml python -I - "$ROOT" "$LEDGER_BIN" "$SEQ_BIN" <<'PY'
import json, os, re, subprocess, sys, tempfile, tomllib
from pathlib import Path
import yaml

def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"integrity error: {msg}")

root = Path(sys.argv[1]).resolve()
ledger_bin, seq_bin = sys.argv[2], sys.argv[3]
skills_dir = root / "agents" / "skills"

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    checkout = home / "test checkout"
    checkout.mkdir()
    (checkout / "links.conf").touch()  # Isolate the optional link from system destinations.
    source = home / "Library/Application Support/Violet Agent/agent-skills/violet"
    link = checkout / "agents/skills/violet"

    def install_links():
        subprocess.run([root / "install", "--symlink"], cwd=checkout,
                       env=dict(os.environ, HOME=tmp), check=True, stdout=subprocess.DEVNULL)

    install_links()
    check(not os.path.lexists(link), "Violet must be optional")
    source.mkdir(parents=True)
    (source / "SKILL.md").touch()
    install_links()
    check(not os.path.lexists(link), "incomplete Violet package linked")
    (source / "connection.md").touch()
    install_links()
    install_links()
    check(link.is_symlink() and link.samefile(source), "Violet must follow the app's directory")
    link.unlink()
    link.symlink_to("missing")
    install_links()
    check(link.readlink() == Path("missing"), "replaced an existing Violet link")

tracked = subprocess.check_output(
    ["git", "-C", str(root), "ls-files", "-z", "agents/skills", "codex/agents"]
).split(b"\0")
untracked = subprocess.check_output(
    ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard", "-z", "agents/skills", "codex/agents"]
).split(b"\0")
rel_files = sorted({os.fsdecode(p) for p in tracked + untracked if p})
files = [root / r for r in rel_files if (root / r).exists()]

for p in files:
    if p.suffix == ".toml":
        text = p.read_text(encoding="utf-8")
        tdoc = tomllib.loads(text)
        rel_p = p.relative_to(root)
        if len(rel_p.parts) >= 2 and rel_p.parts[0] == "codex" and rel_p.parts[1] == "agents":
            sm = tdoc.get("sandbox_mode")
            check(
                isinstance(sm, str) and bool(sm.strip()),
                f"missing top-level sandbox_mode in {rel_p}",
            )
        for m in re.finditer(r"(?<![~/.])agents/skills/[^\s\"'`,)]+", text):
            raise SystemExit(f"integrity error: bare relative skill path in {p.relative_to(root)}: {m.group(0)}")
        for m in re.finditer(r"~/\.agents/skills/([A-Za-z0-9._/-]+)", text):
            rel = m.group(1).rstrip(".,;:)")
            check((skills_dir / rel).exists(), f"missing skill target in {p.relative_to(root)}: {rel}")
    elif p.suffix == ".json":
        json.loads(p.read_text(encoding="utf-8"))
    elif p.suffix in {".yaml", ".yml"}:
        yaml.safe_load(p.read_text(encoding="utf-8"))

max_body_lines = 550
for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
    if skill_md.relative_to(root).as_posix() not in rel_files:
        continue
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    fm = False
    body_count = 0
    for i, line in enumerate(lines, 1):
        if i == 1 and line == "---":
            fm = True; continue
        if fm and line == "---":
            fm = False; continue
        if not fm:
            body_count += 1
    check(
        body_count <= max_body_lines,
        f"{skill_md.relative_to(root)} exceeds {max_body_lines} body lines ({body_count})",
    )
    oy = skill_md.parent / "agents" / "openai.yaml"
    check(oy.exists(), f"missing {oy.relative_to(root)}")
    doc = yaml.safe_load(oy.read_text(encoding="utf-8")) or {}
    check(
        isinstance(doc.get("policy", {}).get("allow_implicit_invocation"), bool),
        f"missing boolean policy.allow_implicit_invocation in {oy.relative_to(root)}",
    )

manifest_entries: dict[tuple[str, str, Path], str] = {}
seen_manifest_ids: dict[str, Path] = {}
seen_manifest_targets: dict[Path, Path] = {}
for mpath in sorted(skills_dir.glob("*/definitions/manifest.json")):
    owner = mpath.parents[1].name
    mdoc = json.loads(mpath.read_text(encoding="utf-8"))
    check(
        mdoc.get("skill") == owner,
        f"manifest skill mismatch in {mpath.relative_to(root)}: {mdoc.get('skill')!r} != {owner!r}",
    )
    for kind in ("ledger", "seq"):
        kind_root = (mpath.parent / kind).resolve()
        for item in mdoc.get(kind, []):
            item_id = item.get("id")
            item_path = item.get("path")
            check(
                isinstance(item_id, str) and bool(item_id.strip()),
                f"invalid manifest id in {mpath.relative_to(root)} ({kind})",
            )
            check(
                isinstance(item_path, str) and bool(item_path.strip()),
                f"invalid manifest path in {mpath.relative_to(root)} ({kind})",
            )
            target = (mpath.parent / item_path).resolve()
            check(target.is_file(), f"missing manifest target: {mpath.relative_to(root)} -> {item_path}")
            check(
                target.parent == kind_root or kind_root in target.parents,
                f"manifest target escapes owning {kind} directory: {mpath.relative_to(root)} -> {item_path}",
            )
            check(
                item_id not in seen_manifest_ids,
                f"duplicate manifest definition id {item_id!r} in {mpath.relative_to(root)}",
            )
            check(
                target not in seen_manifest_targets,
                f"duplicate manifest target {target.relative_to(root)} in {mpath.relative_to(root)}",
            )
            tdoc = json.loads(target.read_text(encoding="utf-8"))
            check(
                tdoc.get("id") == item_id,
                f"manifest id mismatch in {mpath.relative_to(root)}: {item_id!r} != {tdoc.get('id')!r} ({item_path})",
            )
            seen_manifest_ids[item_id] = mpath
            seen_manifest_targets[target] = mpath
            manifest_entries[(owner, kind, target)] = item_id

skipped_native = []
for kind, tool_bin in (("ledger", ledger_bin), ("seq", seq_bin)):
    fs_defs = sorted(
        p
        for kind_dir in skills_dir.glob(f"*/definitions/{kind}")
        if kind_dir.is_dir()
        for p in kind_dir.rglob("*.json")
        if p.is_file()
    )
    for dpath in fs_defs:
        owner = dpath.relative_to(skills_dir).parts[0]
        resolved = dpath.resolve()
        check(
            (owner, kind, resolved) in manifest_entries,
            f"unlisted {kind} definition: {dpath.relative_to(root)}",
        )
    kind_manifest = sorted(
        (target, item_id)
        for (_owner, m_kind, target), item_id in manifest_entries.items()
        if m_kind == kind
    )
    tool_ok = bool(tool_bin and os.access(tool_bin, os.X_OK))
    if tool_ok:
        for target, expected_id in kind_manifest:
            res = json.loads(
                subprocess.check_output(
                    [tool_bin, "definition", "check", "--definition", str(target), "--format", "json"]
                )
            )
            check(res["valid"] is True, f"invalid {kind} definition: {target.relative_to(root)}")
            check(
                res.get("definition", {}).get("id") == expected_id,
                f"{kind} definition id mismatch: {target.relative_to(root)}",
            )
    elif kind_manifest:
        skipped_native.append(f"{kind} ({len(kind_manifest)} definitions)")

def gfm_slug(text: str) -> str:
    s = re.sub(r"`([^`]*)`", r"\1", text.strip().lower())
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[^\w -]", "", s)
    return s.replace(" ", "-")

def index_anchors(path: Path) -> set[str]:
    anchors, counts, fence = set(), {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if m:
            tok, rest = m.group(1), m.group(2)
            if fence is None and not (tok[0] == "`" and "`" in rest):
                fence = (tok[0], len(tok)); continue
            if fence is not None and tok[0] == fence[0] and len(tok) >= fence[1] and rest.strip() == "":
                fence = None; continue
        if fence is not None:
            continue
        for am in re.finditer(r'<a\s+(?:id|name)=["\']([^"\']+)["\']', line):
            anchors.add(am.group(1))
        hm = re.match(r"^\s*#{1,6}\s+(.*?)\s*#*\s*$", line)
        if hm:
            base = gfm_slug(hm.group(1))
            n = counts.get(base, 0)
            counts[base] = n + 1
            anchors.add(base if n == 0 else f"{base}-{n}")
    return anchors

_CM_ESCAPABLE = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")

def _unescape_cm(s: str) -> str:
    out: list[str] = []
    i, n = 0, len(s)
    while i < n:
        if s[i] == "\\" and i + 1 < n and s[i + 1] in _CM_ESCAPABLE:
            out.append(s[i + 1])
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)

def _skip_code_span(line: str, i: int) -> int:
    n = len(line)
    j = i
    while j < n and line[j] == "`":
        j += 1
    ticks = j - i
    k = j
    while k < n:
        if line[k] == "`":
            m = k
            while m < n and line[m] == "`":
                m += 1
            if m - k == ticks:
                return m
            k = m
        else:
            k += 1
    return j

def _skip_optional_title(line: str, i: int) -> int | None:
    n = len(line)
    ws_start = i
    while i < n and line[i] in " \t":
        i += 1
    if i < n and line[i] == ")":
        return i
    if i == ws_start or i >= n:
        return None
    opener = line[i]
    if opener not in ('"', "'", "("):
        return None
    closer = ")" if opener == "(" else opener
    i += 1
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n and line[i + 1] in _CM_ESCAPABLE:
            i += 2
            continue
        if opener == "(" and ch == "(":
            return None
        if ch == closer:
            i += 1
            while i < n and line[i] in " \t":
                i += 1
            return i if i < n and line[i] == ")" else None
        i += 1
    return None

def iter_inline_links(line: str):
    """Yield (target, error_msg) for inline Markdown links (excluding images and code spans)."""
    n = len(line)
    i = 0
    while i < n:
        ch = line[i]
        if ch == "`":
            i = _skip_code_span(line, i)
            continue
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "!" and i + 1 < n and line[i + 1] == "[":
            i += 2
            continue
        if ch != "[":
            i += 1
            continue
        depth = 1
        j = i + 1
        while j < n and depth > 0:
            cj = line[j]
            if cj == "`":
                j = _skip_code_span(line, j)
            elif cj == "\\" and j + 1 < n:
                j += 2
            elif cj == "[":
                depth += 1
                j += 1
            elif cj == "]":
                depth -= 1
                j += 1
            else:
                j += 1
        if depth != 0 or j >= n or line[j] != "(":
            i += 1
            continue
        k = j + 1
        while k < n and line[k] in " \t":
            k += 1
        if k >= n:
            i += 1
            continue
        if line[k] == "<":
            dest_start = k + 1
            k = dest_start
            closed = False
            while k < n:
                ck = line[k]
                if ck == "\\" and k + 1 < n and line[k + 1] in _CM_ESCAPABLE:
                    k += 2
                elif ck == "<":
                    break
                elif ck == ">":
                    closed = True
                    break
                else:
                    k += 1
            if not closed:
                yield "", f"unclosed angle-bracket target {line[dest_start - 1:].strip()}"
                i = j + 1
                continue
            raw_dest = _unescape_cm(line[dest_start:k])
            close_paren = _skip_optional_title(line, k + 1)
            if close_paren is None:
                i += 1
                continue
            yield raw_dest, None
            i = close_paren + 1
        else:
            dest_start = k
            pdepth = 0
            while k < n:
                ck = line[k]
                if ck == "\\" and k + 1 < n and line[k + 1] in _CM_ESCAPABLE:
                    k += 2
                elif ck in " \t":
                    break
                elif ck == "(":
                    pdepth += 1
                    k += 1
                elif ck == ")":
                    if pdepth == 0:
                        break
                    pdepth -= 1
                    k += 1
                else:
                    k += 1
            if pdepth != 0:
                i += 1
                continue
            raw_dest = _unescape_cm(line[dest_start:k])
            close_paren = _skip_optional_title(line, k)
            if close_paren is None:
                i += 1
                continue
            if raw_dest:
                yield raw_dest, None
            i = close_paren + 1

md_files = [p for p in files if p.suffix == ".md"]
cache: dict[Path, set[str]] = {}
for p in md_files:
    fence = None
    for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if m:
            tok, rest = m.group(1), m.group(2)
            if fence is None and not (tok[0] == "`" and "`" in rest):
                fence = (tok[0], len(tok)); continue
            if fence is not None and tok[0] == fence[0] and len(tok) >= fence[1] and rest.strip() == "":
                fence = None; continue
        if fence is not None:
            continue
        for target, err in iter_inline_links(line):
            if err is not None:
                check(False, f"{p.relative_to(root)}:{idx}: {err}")
            if not target or re.match(r"^(https?:|mailto:|file:|conversation:|data:)", target):
                continue
            pp, _, frag = target.partition("#")
            dest = p if not pp else (p.parent / pp).resolve()
            check(dest.exists(), f"{p.relative_to(root)}:{idx}: missing target {target}")
            if frag and dest.is_file() and dest.suffix == ".md":
                cache.setdefault(dest, index_anchors(dest))
                check(
                    frag in cache[dest] or frag.lower() in cache[dest],
                    f"{p.relative_to(root)}:{idx}: missing anchor {target}",
                )
    check(fence is None, f"unclosed fence in {p.relative_to(root)}")

if skipped_native:
    print(
        f"SKIP: integrity structural checks ok ({len(md_files)} markdown files, "
        f"{len(manifest_entries)} manifest definitions), native definition checks skipped: "
        + ", ".join(skipped_native)
    )
    sys.exit(77)
print(f"integrity ok ({len(md_files)} markdown files, {len(manifest_entries)} manifest definitions)")
PY
}

dispatch_suite() {
  local suite=$1
  case "$suite" in
    integrity) run_integrity ;;
    tune) run_pytest tune "$SKILLS/tune/tests" ;;
    consilium) run_pytest consilium "$SKILLS/consilium/tests" ;;
    cas)
      node "$SKILLS/cas/tests/test-native-contract.mjs"
      ;;
    cybernating) node "$SKILLS/cybernating/tests/test-contract-integrity.mjs" ;;
    elenctic)
      run_pytest elenctic \
        --ignore="$SKILLS/elenctic/tests/test_construction_browser.py" \
        --ignore="$SKILLS/elenctic/tests/test_report_browser.py" \
        --ignore="$SKILLS/elenctic/tests/test_report_dom.py" \
        --ignore="$SKILLS/elenctic/tests/test_resolution_browser.py" \
        "$SKILLS/elenctic/tests"
      ;;
    extract-taste)
      probe_playwright_browser CHROME_PATH chrome || return $?
      uv run --no-project --with pytest --with pillow --with playwright pytest -q \
        -o "cache_dir=$CACHE_ROOT/pytest-extract-taste" "$SKILLS/extract-taste/tests"
      ;;
    grill-me)
      node "$SKILLS/grill-me/tests/test-contract-integrity.mjs"
      ;;
    land) run_pytest land "$SKILLS/land/tests" ;;
    learnings)
      require_bin ledger "$LEDGER_BIN" || return 77
      LEDGER_BIN="$LEDGER_BIN" run_pytest learnings "$SKILLS/learnings/tests"
      ;;
    ledger)
      require_bin ledger "$LEDGER_BIN" || return 77
      LEDGER_BIN="$LEDGER_BIN" run_pytest ledger \
        --ignore="$SKILLS/ledger/tests/test_owner_upgrade.py" "$SKILLS/ledger/tests"
      ;;
    reduce)
      node "$SKILLS/reduce/tests/test-contract-integrity.mjs"
      ;;
    review-fold)
      require_bin ledger "$LEDGER_BIN" || return 77
      require_bin "jaq or jq" "$JAQ_BIN" || return 77
      node "$SKILLS/review-fold/tests/test-counterexample-admission.mjs" &&
        JAQ_BIN="$JAQ_BIN" bash "$SKILLS/review-fold/tests/test-counterexample-corpus.sh"
      ;;
    seq)
      require_bin seq "$SEQ_BIN" || return 77
      require_bin "jaq or jq" "$JAQ_BIN" || return 77
      node "$SKILLS/seq/tests/test-search.mjs" "$SEQ_BIN" &&
        node "$SKILLS/seq/tests/test-token-usage.mjs" "$SEQ_BIN" &&
        JAQ_BIN="$JAQ_BIN" bash "$SKILLS/seq/tests/test-tool-evidence.sh" "$SEQ_BIN"
      ;;
    universalist)
      node "$SKILLS/universalist/tests/test-contract-integrity.mjs"
      ;;
    zig) run_pytest zig "$SKILLS/zig/tests" ;;
    actuating-fast)
      require_bin "jaq or jq" "$JAQ_BIN" || return 77
      node "$SKILLS/actuating/tests/test-contract-integrity.mjs" &&
        node "$SKILLS/actuating/tests/test-dispatch-options.mjs" &&
        node "$SKILLS/actuating/tests/test-auxiliary-discovery.mjs" &&
        node --test "$SKILLS/actuating/tests/test-focused-source.mjs" &&
        node "$SKILLS/actuating/tests/test-review-credit.mjs" &&
        node --test "$SKILLS/actuating/tests/test-review-action-fixture.mjs" &&
        node --test "$SKILLS/actuating/tests/test-review-discovery-audit.mjs" &&
        sh "$SKILLS/actuating/tests/test-construction-cycle-scenarios.sh" &&
        node --test "$SKILLS/actuating/tests/test-dependency-construction.mjs" \
          "$SKILLS/actuating/tests/test-continuation-construction.mjs" \
          "$SKILLS/actuating/tests/test-success-premises.mjs" &&
        sh "$SKILLS/actuating/tests/test-post-elimination-scenarios.sh" &&
        JAQ_BIN="$JAQ_BIN" sh "$SKILLS/actuating/tests/test-semantic-hotspot-scenarios.sh"
      ;;
    actuating-reconciler)
      require_bin ledger "$LEDGER_BIN" || return 77
      require_bin "jaq or jq" "$JAQ_BIN" || return 77
      LEDGER_BIN="$LEDGER_BIN" JAQ_BIN="$JAQ_BIN" bash "$SKILLS/actuating/tests/test-reconciler-contract.sh"
      ;;
    zig-examples)
      require_bin zig "$ZIG_BIN" || return 77
      uv run --no-project python "$SKILLS/zig/tests/check_zig_examples.py" --zig "$ZIG_BIN" --optimize debug &&
        uv run --no-project python "$SKILLS/zig/tests/check_zig_examples.py" --zig "$ZIG_BIN" --optimize safe
      ;;
    ledger-upgrade)
      require_bin ledger "$LEDGER_BIN" || return 77
      LEDGER_BIN="$LEDGER_BIN" run_pytest ledger-upgrade "$SKILLS/ledger/tests/test_owner_upgrade.py"
      ;;
    elenctic-browser)
      probe_playwright_browser ELENCTIC_CHROMIUM "" || return $?
      uv run --no-project --with pytest --with playwright pytest -q \
        -o "cache_dir=$CACHE_ROOT/pytest-elenctic-browser" \
        "$SKILLS/elenctic/tests/test_construction_browser.py" \
        "$SKILLS/elenctic/tests/test_report_browser.py" \
        "$SKILLS/elenctic/tests/test_report_dom.py" \
        "$SKILLS/elenctic/tests/test_resolution_browser.py"
      ;;
    elenctic-native-browser)
      probe_playwright_browser ELENCTIC_CHROMIUM "" || return $?
      ELENCTIC_NATIVE_BROWSER=1 PYTHONPATH="$SKILLS/elenctic/tests" \
        uv run --no-project --with playwright python -m unittest \
        test_resolution_browser.NativeResolutionTests.test_native_refresh -v
      ;;
    synesthesia-browser)
      probe_playwright_browser SYNESTHESIA_CHROMIUM "" || return $?
      uv run --no-project --with playwright python -I "$SKILLS/synesthesia/tests/test_one_note.py"
      ;;
    cc) uv run --no-project python -I "$SKILLS/cc/tests/test_cc.py" ;;
    cas-native)
      require_bin codex "$CODEX_BIN" || return 77
      uv run --no-project --with aiohttp==3.13.3 python \
        "$SKILLS/cas/tests/test_native_codex.py" --codex "$CODEX_BIN"
      ;;
    *)
      echo "error: unknown suite: $suite" >&2
      return 2
      ;;
  esac
}

for suite in "${SELECTED[@]}"; do
  printf '\n=== [%s] ===\n' "$suite"
  rc=0
  dispatch_suite "$suite" || rc=$?
  if [[ "$rc" -eq 0 ]]; then
    PASSED+=("$suite")
  elif [[ "$rc" -eq 77 ]]; then
    SKIPPED+=("$suite")
  else
    FAILED+=("$suite")
  fi
done

printf '\n=== Summary ===\n'
printf 'passed (%d):  %s\n' "${#PASSED[@]}" "${PASSED[*]:-none}"
printf 'skipped (%d): %s\n' "${#SKIPPED[@]}" "${SKIPPED[*]:-none}"
printf 'failed (%d):  %s\n' "${#FAILED[@]}" "${FAILED[*]:-none}"

if [[ ${#FAILED[@]} -gt 0 ]]; then
  exit 1
fi
if [[ "$STRICT" -eq 1 && ${#SKIPPED[@]} -gt 0 ]]; then
  exit 1
fi
