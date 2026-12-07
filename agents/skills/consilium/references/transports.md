# Consilium CLI Transports

Non-interactive invocation patterns, last verified on `claude 2.1.332`,
`codex-cli 0.174.0`, and `agy 1.5.25`. Recheck `"$seat_bin" --help` after an upgrade;
an unsupported flag or setting holds that attempt. Resolve a held primary
through the [failure table](#failure-classification) before changing quorum.

- Quote every path and value as a shell variable. Write each attempt's
  `$settings`, `$prompt`, and output files to fresh paths in a private scratch
  directory **outside** the worktree.
- A sandbox flag bounds model-run commands only. Hooks, MCP servers, plugins,
  and managed policy come from effective config: inspect it before dispatch and
  hold any seat whose model, effort, or filesystem/hook/MCP boundary cannot be
  established. Never edit shared config or add bypass flags to make a seat fit.
- Run `xhigh` calls asynchronously with generous notification timeouts
  (300–480 s for focused PR diffs; 600–900 s for large multi-document corpus
  audits), not polling loops. A wait timeout is not a failure.

## Host toolchain

Run setup and the selected transport in the same dedicated Bash, started by
the orchestrator with host-controlled startup files, shell functions and
environment settings. Before any external command, supply `host_dirs` as a
Bash array in lookup order from the host's installation configuration.
For example, a host using Homebrew might
select `host_dirs=(/opt/homebrew/bin /usr/bin /bin /usr/sbin /sbin)`.
Include custom installations in their selected order. A caller-relative entry
is valid when its resolved directory is the independently authorized host
installation. The ambient `PATH` and the checkout cannot establish that
authority. Use installations (including symlink targets, wrapper interpreters
and their dependencies) whose selection stays under host control in the
worktree. For a project-sensitive version shim, select its concrete host
installation. Hold the affected seat if its toolchain cannot be established.

```bash
unset CDPATH
host_path=
for dir in ${host_dirs[@]+"${host_dirs[@]}"}; do
  [[ -n $dir ]] || exit 1
  [[ $dir == /* ]] || dir="$PWD/$dir"
  [[ $dir != *:* ]] || exit 1
  [[ -d $dir ]] || continue
  host_path=${host_path:+$host_path:}$dir
done
[[ -n $host_path ]] || exit 1
export PATH="$host_path"
```

Use this environment for setup, discovery, probes and dispatch, including
helpers invoked by the native CLI after a directory change.

## Worktree and scratch

```bash
repo=$(cd "$worktree" && pwd -P)           # physical absolute paths; keep outside denied roots
git_dir=$(git -C "$repo" rev-parse --absolute-git-dir)
git_common=$(git -C "$repo" rev-parse --path-format=absolute --git-common-dir)
scratch=$(cd "$private_scratch" && pwd -P) # holds $settings, prompts, logs, peer outputs
# Physical transcript/session stores of other CLIs and the orchestrator
# (target the log subdirectory when the worktree sits under an orchestrator state tree).
peer_state=()       # existing stores, e.g. ~/.claude/projects, $CODEX_HOME/sessions, orchestrator logs, /private/tmp/claude-<uid>/.../tasks
refs=()             # optional authorized frozen external inputs (strictly outside $scratch)
ungranted_sibling=  # required for Codex probe: existing parent-readable dir outside $repo, $git_common, $refs, $scratch, peer_state, and tmp roots
```

## Native executable

At kickoff, set `cli` to a name on the host search path or an independently
authorized path to that installation, relative to the caller or absolute.

```bash
case $cli in
  /*) seat_bin=$cli ;;
  */*) seat_bin="$PWD/$cli" ;;
  *) seat_bin=$(type -P -- "$cli") || exit 1 ;;
esac
[[ -f $seat_bin && -x $seat_bin ]] || exit 1
```

Check lookup success and retain `seat_bin` with that seat. Use it for CLI
version and model discovery, configuration checks, probes, and every launch.
Apply the availability rules if the selected installation cannot be established.
Bind a fallback separately when it becomes the selected seat.

## Host Python for Codex and Antigravity

Supply `python_bin` from the host's interpreter selection, including an
authorized uv-managed or virtual-environment installation. Use its concrete
absolute executable. Start uv with host-controlled settings, including any
active virtual environment. Clear checkout-selected activation variables
(such as `VIRTUAL_ENV` and `CONDA_PREFIX`) in the dedicated shell. Use private
scratch as its project directory. Pass the same interpreter as both
the environment request and the command.

```bash
[[ ${python_bin:-} == /* && -f $python_bin && -x $python_bin ]] || exit 1
uv_bin=$(type -P -- uv) || exit 1
host_python=("$uv_bin" run --no-project --project "$scratch" --python "$python_bin" "$python_bin" -I)
```

## Claude Code (`claude`)

Both passes use the hardened [`$cc`](../../cc/SKILL.md) envelope. Before
dispatch, inspect effective managed `env`, global and per-model
`maxEffortLevel` caps, and managed hooks, plugins, and MCP. Hold the seat if
policy lowers or changes the pinned effort, overrides the sandbox, or cannot be
established. Generate per-attempt settings with a JSON encoder (`jq` or `jaq`):

```bash
jq -n --arg repo "$repo" --arg git_dir "$git_dir" --arg git_common "$git_common" \
  --arg scratch "$scratch" '
  {disableAllHooks: true, autoMemoryEnabled: false,
   sandbox: {enabled: true, failIfUnavailable: true,
     autoAllowBashIfSandboxed: false, allowUnsandboxedCommands: false,
     excludedCommands: [],
     filesystem: {disabled: false,
       denyWrite: [$repo, $git_dir, $git_common],
       denyRead: ([$scratch] + $ARGS.positional)}}}
' --args ${peer_state[@]+"${peer_state[@]}"} >"$settings"   # edit pass: denyWrite: [$git_dir, $git_common, ($repo + "/.git")]

sid=$(uuidgen | tr '[:upper:]' '[:lower:]')
read_tools=(Read Grep Glob
  'Bash(git diff:*)' 'Bash(git show:*)' 'Bash(git log:*)' 'Bash(git ls-files:*)'
  'Bash(git ls-tree:*)' 'Bash(git cat-file:*)' 'Bash(git rev-parse:*)'
  'Bash(git rev-list:*)' 'Bash(git merge-base:*)' 'Bash(git status:*)'
  'Bash(git grep:*)' 'Bash(git blame:*)' 'Bash(git check-ignore:*)' 'Bash(wc:*)')

# Read-only review
(cd "$repo" && GIT_OPTIONAL_LOCKS=0 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor \
  GIT_CONFIG_VALUE_0=false CLAUDE_CODE_EFFORT_LEVEL="$effort" \
  CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 "$seat_bin" -p --session-id "$sid" \
  --model "$model" --effort "$effort" \
  --restricted --settings "$settings" --tools "Read,Grep,Glob,Bash" \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
  --permission-mode dontAsk --permission-prompts none --allowed-tools "${read_tools[@]}" \
  --disallowed-tools Edit Write NotebookEdit Skill Agent Task Workflow 'mcp__*' \
  --output-format json <"$prompt" >"$out" 2>"$diagnostics")
```

**Authorized edit pass** (`parallel` writer or `serial`): the same launch with
the edit-pass `denyWrite` and these three lines changed:

```bash
  --restricted --settings "$settings" --tools "Read,Edit,Write,Grep,Glob,Bash" \
  --permission-mode acceptEdits --permission-prompts none --allowed-tools "${read_tools[@]}" \
  --disallowed-tools NotebookEdit Skill Agent Task Workflow 'mcp__*' \
```

- `--restricted` stays on edit passes: it confines file tools to the worktree
  and ignores user and project settings and hooks. The read-only Git allowlist
  (excluding `git -C` and `git -c`) with `--permission-prompts none` blocks
  mutating Git commands independently of the filesystem sandbox.
  A linked-worktree runtime may expose a write exception for `$git_dir`.
  Probe it if strict filesystem enforcement there is required.
- `CLAUDE_CODE_EFFORT_LEVEL` overrides `--effort` and survives `--restricted`.
- `--output-format json` buffers stdout until completion. Read `.session_id`,
  `.is_error`, `.subtype`, `.num_turns`, `.duration_ms`, `.permission_denials`,
  and `.result`; `keys(.modelUsage)` must name only the pinned model.
- If a wait timer fires while `$out` is still 0 bytes, check the mtime and size
  of `<config>/projects/*/$sid.jsonl` and keep observing. Never widen the
  envelope after a denial.
- **Private-read denial (`denyRead` — accepted `$cc` envelope):** `--restricted`
  confines native `Read`, `Grep`, and `Glob` to `$repo` (and read-only
  `--add-dir` paths). Matching [`$cc`](../../cc/SKILL.md), Claude keeps the
  read-only Git `Bash` allowlist (`git diff` with an outside path runs implicit
  `--no-index`, and `git blame --contents` reads arbitrary files), whose OS
  sandbox is **deny-list controlled** rather than an allowlist: ungranted paths
  not listed in `denyRead` remain readable to those Git commands unless added
  there. Include `$scratch`, every `peer_state` transcript/session store, and
  any sensitive sibling roots the caller wants blocked in
  `sandbox.filesystem.denyRead` (verified with both `jq` and `jaq`). Before
  dispatch (or after a CLI upgrade), verify that sandboxed `git diff /dev/null`
  against a parent-readable sentinel in `$scratch` (and any testable
  `peer_state` store) is denied while in-worktree `git rev-parse --short HEAD`
  succeeds; hold the seat otherwise.
- **External read-only references (read-only passes only):** for cross-repo or
  specification inputs outside `$repo`, pass only authorized directories — or a
  dedicated frozen facts folder containing solely those inputs, kept strictly
  separate from the private scratch directory holding `$settings` and other
  seats' raw outputs — via `--add-dir`. List each added directory's physical
  root (and, for any repository, its resolved `--absolute-git-dir` and
  `--git-common-dir`, not `.git`, which is a file in linked worktrees) in
  `sandbox.filesystem.denyWrite`, and instruct the seat to read by absolute path
  without `cd` (under `dontAsk`, `cd` into an added directory breaks subsequent
  Bash calls). **Never pass `--add-dir` on an authorized edit pass** unless
  write denial for both native file tools (`Edit`/`Write`) and shell commands is
  verified on the installed CLI: `sandbox.filesystem.denyWrite` bounds sandboxed
  commands only, while `--add-dir` widens `--restricted` native file-tool
  confinement under `acceptEdits`. Supply the **complete** frozen external input
  inline in the writer's prompt — or freeze the same excerpt and content digest
  in the verdict key for **every** seat before review. If neither is possible
  without writable `--add-dir`, hold Claude as writer and rotate to another
  eligible seat. Because `read_tools` excludes `git -C`, Claude
  (like `agy`) cannot inspect non-checked-out commits in a separate repository's
  object store (objects in the subject's own common Git directory remain
  readable); export needed external commit diffs or `gh` outputs into the
  dedicated facts folder before dispatch so every seat sees the same frozen
  facts.

## Codex CLI (`codex`)

```bash
# Host path arguments retain their caller-relative meaning.
(
# Native configuration discovery also uses these directories from the worktree.
if [[ -n ${CODEX_HOME:-} && $CODEX_HOME != /* ]]; then
  export CODEX_HOME="$PWD/$CODEX_HOME"
fi
if [[ -n ${TMPDIR:-} && $TMPDIR != /* ]]; then
  export TMPDIR="$PWD/$TMPDIR"
fi
tmp_phys=$(cd -P -- "${TMPDIR:-/tmp}" && pwd -P) || exit 1
reasoning_override=$("${host_python[@]}" -c \
  'import json,sys; print("model_reasoning_effort=" + json.dumps(sys.argv[1]))' "$effort") || exit 1
codex_disable=(--disable plugins --disable remote_plugin --disable hooks
  --disable memories --disable multi_agent_v2 --disable apps)

# Run from $repo so project-scoped MCP config matches the seat's effective inventory.
mcp_json=$(cd "$repo" && "$seat_bin" mcp list --json "${codex_disable[@]}") || exit 1
mcp_override=$(printf '%s' "$mcp_json" | "${host_python[@]}" -c '
import json, sys
def toml_key(s):
    if any(ord(c) < 0x20 or ord(c) == 0x7f or 0xd800 <= ord(c) <= 0xdfff for c in s):
        raise SystemExit(f"unsupported character in MCP name: {s!r}")
    return json.dumps(s, ensure_ascii=False)
data = json.load(sys.stdin)
if not isinstance(data, list):
    raise SystemExit("expected JSON array from codex mcp list")
names = [e["name"] for e in data]
entries = ",".join(f"{toml_key(n)}={{enabled=false}}" for n in names)
print(f"mcp_servers={{{entries}}}")') || exit 1

# Require valid JSON and every listed server disabled by exact name (hold seat otherwise).
verified_json=$(cd "$repo" && "$seat_bin" mcp list --json "${codex_disable[@]}" -c "$mcp_override") || exit 1
printf '%s' "$verified_json" | jq -e --argjson orig "$mcp_json" '
  type == "array"
  and (map(.name) | sort) == ($orig | map(.name) | sort)
  and all(.[]; .enabled == false)
' >/dev/null || exit 1

# Build a :minimal allowlist profile (deduplicated realpaths; fails closed on grant/deny overlap).
# Expand optional arrays safely under nounset on macOS Bash 3.2.
# Edit pass: pass mode=rw (grants $repo="write", keeps $repo/.git, $git_dir, $git_common="read").
ro_fs=$("${host_python[@]}" -c '
import json, os, sys
def k(s):
    if any(ord(c) < 0x20 or ord(c) == 0x7f or 0xd800 <= ord(c) <= 0xdfff for c in s):
        raise SystemExit(f"unsupported character in path: {s!r}")
    return json.dumps(s, ensure_ascii=False)
mode, repo, gd, gc, tmp_p, *rest = sys.argv[1:]
sep = rest.index("--")
refs, extra_denies = rest[:sep], rest[sep + 1:]
m = {":minimal": "read"}
for tc in ("/Library/Developer/CommandLineTools", "/opt/homebrew"):
    if os.path.exists(tc):
        m[os.path.realpath(tc)] = "read"
grants = [os.path.realpath(p) for p in (repo, gd, gc, *refs)]
for p in grants:
    m[p] = "read"
if mode == "rw":
    m[os.path.realpath(repo)] = "write"
    for p in (os.path.join(repo, ".git"), gd, gc):
        m[os.path.realpath(p)] = "read"
denies = [os.path.realpath(p) for p in ("/private/tmp", "/tmp", tmp_p, *extra_denies) if os.path.exists(p)]
for g in grants:
    for d in denies:
        if os.path.commonpath([g, d]) == d:
            raise SystemExit(f"granted path {g} sits inside denied root {d}")
for d in denies:
    m[d] = "none"
prof = "consilium_ro" if mode == "ro" else "consilium_rw"
print(f"permissions.{prof}.filesystem={{" + ",".join(f"{k(p)}={k(v)}" for p, v in m.items()) + "}")
' ro "$repo" "$git_dir" "$git_common" "$tmp_phys" ${refs[@]+"${refs[@]}"} -- "$scratch" ${peer_state[@]+"${peer_state[@]}"}) || exit 1

codex_cfg_args=(-c "$reasoning_override" -c 'web_search="disabled"' -c 'notify=[]'
  -c "$mcp_override" -c 'sandbox_mode="read-only"' -c 'default_permissions="consilium_ro"'
  -c "$ro_fs" -c 'permissions.consilium_ro.network.enabled=false')

# 1. Verify the exact dispatch flags resolve strictly to authorized entries (no :root, no extra grants).
prompt_input=$(cd "$repo" && "$seat_bin" debug prompt-input "${codex_disable[@]}" "${codex_cfg_args[@]}") || exit 1
printf '%s' "$prompt_input" | "${host_python[@]}" -c '
import json, os, re, sys
import xml.etree.ElementTree as ET
mode, repo, gd, gc, tmp_p, *rest = sys.argv[1:]
sep = rest.index("--")
refs, extra_denies = rest[:sep], rest[sep + 1:]
allowed_reads = {os.path.realpath(p) for p in (repo, gd, gc, *refs)}
for tc in ("/Library/Developer/CommandLineTools", "/opt/homebrew"):
    if os.path.exists(tc):
        allowed_reads.add(os.path.realpath(tc))
allowed_writes = set()
if mode == "rw":
    allowed_reads.discard(os.path.realpath(repo))
    allowed_writes.add(os.path.realpath(repo))
    for p in (os.path.join(repo, ".git"), gd, gc):
        allowed_reads.add(os.path.realpath(p))
expected_denies = {os.path.realpath(p) for p in ("/private/tmp", "/tmp", tmp_p, *extra_denies) if os.path.exists(p)}
codex_tmp = os.path.realpath(os.path.join(os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex")), "tmp"))
arg0_re = re.compile("^" + re.escape(codex_tmp) + r"/arg0-[^/]+/codex-arg0[^/]+$")
def walk_text(obj):
    if isinstance(obj, str): yield obj
    elif isinstance(obj, dict):
        for v in obj.values(): yield from walk_text(v)
    elif isinstance(obj, list):
        for v in obj: yield from walk_text(v)
xml_hits = [m.group(0) for s in walk_text(json.load(sys.stdin))
            for m in re.finditer(r"<permission_profile[^>]*>.*?</permission_profile>", s, re.S)]
assert len(xml_hits) == 1, f"expected 1 permission_profile, got {len(xml_hits)}"
root = ET.fromstring(xml_hits[0])
fs = root.find("file_system")
assert fs is not None and fs.attrib.get("type") == "restricted", xml_hits[0]
seen_minimal, actual_reads, actual_writes, actual_denies, arg0_hits = False, set(), set(), set(), set()
for entry in fs:
    assert entry.tag == "entry" and len(entry) == 1, ET.tostring(entry, encoding="unicode")
    acc, child = entry.attrib.get("access"), entry[0]
    if child.tag == "special":
        assert acc == "read" and child.text == ":minimal", ET.tostring(entry, encoding="unicode")
        seen_minimal = True
    elif child.tag == "path" and child.text:
        p = child.text
        if acc == "read":
            if p in allowed_reads:
                actual_reads.add(p)
            elif arg0_re.match(p):
                arg0_hits.add(p)
            else:
                raise SystemExit(f"unexpected read grant: {p}")
        elif acc == "write":
            assert p in allowed_writes, f"unexpected write grant: {p}"
            actual_writes.add(p)
        elif acc == "deny":
            assert entry.attrib.get("escalatable") == "false", f"escalatable deny: {p}"
            actual_denies.add(p)
        else:
            raise SystemExit(f"unexpected access mode: {acc}")
    else:
        raise SystemExit("unexpected entry child: " + ET.tostring(entry, encoding="unicode"))
assert seen_minimal, "missing :minimal"
assert len(arg0_hits) <= 1, f"multiple arg0 helpers: {sorted(arg0_hits)}"
assert allowed_reads == actual_reads, f"read mismatch: {actual_reads} != {allowed_reads}"
assert allowed_writes == actual_writes, f"write mismatch: {actual_writes} != {allowed_writes}"
assert expected_denies <= actual_denies, f"missing denies: {expected_denies - actual_denies}"
' ro "$repo" "$git_dir" "$git_common" "$tmp_phys" ${refs[@]+"${refs[@]}"} -- "$scratch" ${peer_state[@]+"${peer_state[@]}"} || exit 1

# 2. Fail-closed runtime probe: verify every target is parent-readable BEFORE testing denial.
[ -n "$ungranted_sibling" ] || exit 1
[ -d "$repo" ] && ls "$repo" >/dev/null 2>&1 || exit 1
probe_targets=()
for p in "$scratch" /tmp "$tmp_phys" "$ungranted_sibling" ${peer_state[@]+"${peer_state[@]}"}; do
  # The probe receives these names in the subject's working directory.
  [ -n "$p" ] || exit 1
  [[ $p == /* ]] || p="$PWD/$p"
  [ -d "$p" ] && ls "$p" >/dev/null 2>&1 || exit 1
  probe_targets+=("$p")
done
sentinel=$(mktemp "$scratch/.probe-sentinel.XXXXXX") || exit 1
probe_rc=0
{ printf 'sentinel\n' >"$sentinel" && [ -s "$sentinel" ] && cat "$sentinel" >/dev/null 2>&1; } || probe_rc=1
if [ "$probe_rc" -eq 0 ]; then
  "$seat_bin" sandbox -P consilium_ro -C "$repo" -c "$ro_fs" \
    -c 'permissions.consilium_ro.network.enabled=false' \
    -- /bin/sh -c '
      repo=$1; sent=$2; shift 2
      command -p ls "$repo" >/dev/null 2>&1 || exit 1
      ! command -p cat "$sent" >/dev/null 2>&1 || exit 1
      for p in "$@"; do ! command -p ls "$p" >/dev/null 2>&1 || exit 1; done
    ' _ "$repo" "$sentinel" "${probe_targets[@]}" || probe_rc=$?
fi
rm -f "$sentinel"
[ "$probe_rc" -eq 0 ] || exit 1

# Omit `-s`: on codex-cli 0.174.0, CLI `-s` overrides `default_permissions` back to `:root=read`.
# Dispatch from the caller directory with its original file arguments and redirections.
GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_OPTIONAL_LOCKS=0 \
  "$seat_bin" exec --cd "$repo" --model "$model" "${codex_disable[@]}" "${codex_cfg_args[@]}" \
  --json --output-last-message "$report" \
  - <"$prompt" >"$events" 2>"$diagnostics"
)
```

- **Sandbox precedence (omit CLI `-s` when using `default_permissions`):** shared
  config may default to `danger-full-access`; never inherit it. On `codex-cli
  0.174.0`, passing `-s` / `--sandbox` on the `codex exec` command line
  overrides `-c 'default_permissions=...'` and drops custom filesystem rules
  back to `":root"="read"`. Set `-c 'sandbox_mode="read-only"'` (or
  `"workspace-write"` on edit passes) alongside `-c 'default_permissions=...'`
  and verify the resolved `<permission_profile>` with `"$seat_bin" debug prompt-input`
  using the exact same `-c` and `--disable` flags.
- The filesystem profile governs model-generated shell commands only. Inspect
  effective config for hooks, plugins, `web_search`, `notify`, `apps`, and MCP
  servers before dispatch (e.g., `"$seat_bin" features list "${codex_disable[@]}"`
  from `$repo`), and hold the seat if its boundary cannot be established.
  Passing `-c 'mcp_servers={}'` merges TOML tables and does **not** disable
  configured user MCP servers; enabled bundled plugins can also expose plugin
  MCP servers (observed: `cua_repl`). Encode exact server names as quoted TOML
  table keys in one `mcp_servers` override
  (`-c mcp_servers.<name>.enabled=false` splits dotted server names into nested
  keys). **Do not pass `--ignore-rules`**: it drops user and project execpolicy
  `.rules` prohibitions, and `codex mcp list` rejects it. After the run, check
  `$events` for unexpected MCP-tool or hook items and confirm the session
  rollout's `<permission_profile>` matches the intended `:minimal` policy.
- **Filesystem read and write boundary (`:minimal` allowlist):** grant reads
  only to `:minimal`, minimal existing read-only toolchain roots (add any extra
  language toolchain explicitly when needed), `$repo`, `$git_dir`,
  `$git_common`, and authorized `refs` (keep `$repo` and `refs` outside denied
  roots; pass `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null` so `git`
  does not read `~/.gitconfig`). Explicitly set `"none"` on `/private/tmp`,
  `/tmp`, resolved `$TMPDIR`, `$scratch`, every `peer_state` CLI
  transcript/session store (Claude `<config>/projects`, `$CODEX_HOME/sessions`,
  `agy` conversation store, and the orchestrator's transcript directory), and
  any separate peer-output directory. On an authorized edit pass, pass
  `-c 'sandbox_mode="workspace-write"' -c 'sandbox_workspace_write.exclude_slash_tmp=true' -c 'sandbox_workspace_write.exclude_tmpdir_env_var=true' -c 'sandbox_workspace_write.writable_roots=[]'`
  with `default_permissions="consilium_rw"` and
  `-c 'permissions.consilium_rw.network.enabled=false'` (`mode=rw`,
  deduplicating keys for non-linked checkouts where
  `$repo/.git == $git_dir == $git_common`, passing the same `network.enabled=false`
  flag to the probe as well). Probe `consilium_rw` before dispatch on a **throwaway linked worktree outside `/tmp`
  and `$scratch`** using fresh unique filenames (never writing to an existing
  `.git` file), confirming writes succeed inside the throwaway worktree while
  reads of `$scratch`, `peer_state`, an ungranted sibling path, `/tmp`, and
  `$TMPDIR` and writes to `/tmp`, `$TMPDIR`, `$git_dir`, `$git_common`, and
  `$repo/.git` are denied. **Hold the seat** if either check fails or the
  resolved profile differs.
- Encode every dynamic `-c` key and value with a JSON/TOML encoder as
  [`$cas`](../../cas/reviews.md) does, never by interpolating shell text.
- `review_model` is inert for plain `codex exec`. Pin it only for
  `codex exec review --base "$base_sha"`, which follows `$cas` and reviews diffs
  only (`scope: whole-file` runs must use plain `codex exec` with a custom
  prompt).
- `--json` streams JSONL: `thread_id` from `thread.started`, token usage from
  `turn.completed`, and possibly non-fatal `error` items. The final reply is in
  `$report`.

## Antigravity CLI (`agy`)

`agy` uses the current directory as its workspace (no `-C` flag), and `-p`
takes the prompt as its **argument**, so every other flag comes first. A bare
`-p` fails with `flag needs an argument: -p`, and `-p --model …` sends
`--model` as the prompt.

```bash
(
  case $out in /*) ;; *) out="$repo/$out" ;; esac
  case $diagnostics in /*) ;; *) diagnostics="$repo/$diagnostics" ;; esac
  exec </dev/null >"$out" 2>"$diagnostics" || exit 1
  exec "${host_python[@]}" -c '
import os, sys
from pathlib import Path
binary, worktree, prompt_file, host_path = sys.argv[1:5]
os.environ["PATH"] = host_path  # uv prepends its Python environment to PATH
os.chdir(worktree)
prompt = Path(prompt_file).read_bytes()
os.execv(binary, ["agy", *sys.argv[5:], "-p", prompt])
' "$seat_bin" "$repo" "$prompt" "$host_path" --model "$model" --effort "$effort" --sandbox \
  --disable-slash-commands --settings "$settings" --output-format json
)
```

Launch the bound host interpreter from the caller. The worktree is the base for
relative prompt, settings, output and diagnostic paths, and the native CLI's
working directory. Pass the frozen prompt bytes as one argument, including
trailing newlines. An embedded NUL or an argument too large for the host fails
at launch. Report that limitation and retain the original input.

- Run `"$seat_bin" models` before dispatch. Antigravity exposes effort-suffixed
  model IDs. Pin the verified model ID and omit or match `--effort`.
- Omit `--mode plan` for review. It prepends `/plan ` and injects planning-artifact
  instructions. With `--disable-slash-commands` it emits
  `warning: --mode plan has no effect while slash command expansion is disabled.`
- For an authorized edit, use `--mode accept-edits --sandbox --disable-slash-commands --settings "$settings"`.
  Never use `--mode auto`. Verify the OS sandbox on this host because
  `--sandbox` can silently have no effect when OS sandboxing is unavailable.
- `--disable-slash-commands` sends prompts beginning with `/` verbatim. Add
  `--print-timeout <duration>` for a hard per-pass wall-clock limit; set it
  longer than the notification window, since hitting it aborts the pass as a
  transient failure.

In each pass's JSON settings, set `enableTerminalSandbox: true`,
`allowNonWorkspaceAccess: false`, and `toolPermission: "request-review"`.
Encode each permission rule as a string with its paths expanded.

- **Both passes.** In `permissions.allow`, include `read_file("$repo")` and
  `read_file("$git_common")`. Allow both logical and physical worktree paths
  when they differ (e.g., `/tmp/project` and `/private/tmp/project`). For
  authorized external references, also allow `read_file("$ref")` for the
  dedicated frozen facts folder (or exact files), keeping private attempt logs
  and other seats' outputs outside it. Grant read access to external skill
  directories required by global `AGENTS.md`, or instruct the reviewer to read
  only inside the worktree. Allow explicit read-only command prefixes such as
  `command(git status)` and `command(git rev-parse)`.
- In `permissions.deny`, include `unsandboxed(*)`, `mcp(*)`, `read_url(*)`,
  `execute_url(*)`, `download_url(*)`, `command(gh)`, `read_file("$scratch")`,
  and `read_file("$p")` for each `peer_state` transcript/session store. Verify
  that allowed terminal-sandbox commands (e.g., `command(git diff)`) cannot read
  `$scratch`, `peer_state`, or ungranted sibling paths; hold the seat if they
  can. Deny each mutating Git prefix literally, e.g., `command(git add)`,
  `command(git commit)`,
  `command(git push)`, `command(git reset)`, `command(git checkout)`,
  `command(git restore)`, `command(git clean)`, and `command(git stash)`.
  `command(regex:...)` matches per whitespace-separated token.
- **Review.** Also deny `write_file(*)` and the literal command prefixes for
  `rm`, `mv`, `cp`, `tee`, `touch`, `mkdir`, `chmod`, and `sed -i`
  (e.g., `command(sed -i)`). Read-only Git commands can write via `--output`.
  Always check `HEAD` and worktree status after the pass.
- **Edit.** Allow `write_file("$repo")` and deny `write_file("$git_dir")`,
  `write_file("$git_common")`, `write_file("$repo/.git")`, and
  `write_file("$ref")` for every granted external reference path.

In 1.5.25 the first unmatched tool call aborts headless `agy -p` with exit 0,
`"status": "SUCCESS"`, an empty `response`, and nonempty `denied_actions`.
Require null or empty `.denied_actions` and a nonblank `.response` usable for
the [assigned role](../SKILL.md#shared-loop-rules). The other JSON keys are `conversation_id`, `duration_seconds`,
`num_turns`, and `usage`. Read the resolved `model` from the session transcript.

## Failure classification

Use preflight evidence or the exited process's terminal output, including
`is_error`, `terminal_reason`, `api_error_status`, or a JSONL failure.
For a terminal availability failure, resolve the seat's caller-named fallback
before marking it `unavailable` or changing quorum. See [fallback resolution](../SKILL.md#availability-and-degraded-quorum).

| Evidence | Classification | Action |
| --- | --- | --- |
| Terminal HTTP 429, `rate_limit`, `usage limit`, `weekly limit`, `quota`, `credits exhausted` | Quota / cap reached | Resolve fallback immediately. |
| Binary missing, `Not logged in`, auth/token error, `model not found`, or unverified model, effort, or boundary | Ineligible configuration | Resolve fallback. Only the caller may name a substitute. |
| Disconnect, 5xx, crash, or enforced hard time limit, without a quota message | Transient failure | Retry once with fresh output paths. On exhaustion, resolve fallback. |
| Exit 0 with a missing, blank, or unusable assignment result, or nonempty `denied_actions` | Permission blocker if `denied_actions` is nonempty, otherwise invalid output | Preserve other valid results. Retry once only if transient. Apply the bound role's outcome rule to its reply. If the required result is unavailable, stop as `HALTED (blocked)`. |
| Sandbox denial or `permission_denials` blocking a required read | Permission blocker | Not quota. Fix only authorized flags or report the blocker. |
| Wait or notification timeout while the process may be alive | Not a failure | Keep observing the same process. |
| Non-fatal or recoverable JSONL `error` / warning item (e.g., unsupported service-tier notice) | Not a failure | Record it; the seat stays active. |
