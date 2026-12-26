### Installation ###
```
git clone https://github.com/tkersey/dotfiles.git ~/.dotfiles && cd ~/.dotfiles && ./install
```

If Violet Agent has prepared its skill, the installer links it into the shared
skills directory. If you set up Violet Agent later, rerun `./install --symlink`.
An existing `agents/skills/violet` entry is left alone.

### Ghostty

See [Ghostty configuration](ghostty/README.md) for themes, agent-session shortcuts,
the one-time tip-cask migration, and local validation.

### Codex configuration

The shared Codex config is installed as a symlink:

| Repository file | Symlink |
| --- | --- |
| `codex/config.toml` | `/etc/codex/config.toml` |

The active user config (`$CODEX_HOME/config.toml`, normally
`~/.codex/config.toml`) remains a writable, machine-local file. It is not
installed or tracked by this repository.

Quit Codex/ChatGPT and running Codex CLI sessions and preserve any config edits
that should be kept. If an older installation linked the user config into the
repository, replace that symlink with a regular file preserving its contents
before updating your checkout. The installer no longer manages that destination.
Then update your checkout and run the existing installer as your normal user:

```sh
cd ~/.dotfiles
./install --symlink
```

The default `./install` includes the same symlink step. The installer requests
`sudo` only when creating or replacing `/etc/codex/config.toml`. For an existing
config file or old symlink, choose `o` at that destination's overwrite prompt
to replace it with the new link. Overwrite removes the old file or link; keep
any needed contents before selecting it. Choose `s` to preserve an existing
file instead.

Reopen Codex after installation. Reusable preferences, including TUI presets
(`tui.presets`), belong in `codex/config.toml`, even when Codex initially
saves them in the user file. Trust entries, installation-specific paths,
application state, and intentional local overrides stay in the user config.
User values override system defaults: when migrating reusable settings, remove
their superseded user entries once the shared file is installed and loads
successfully, then verify the affected settings resolve as intended.

The system config links into this checkout, so repository updates affect the
shared defaults. Keep the checkout at a revision containing
`codex/config.toml`. This installation deliberately trusts the mutable
checkout as executable configuration; review changes to its linked config
and hook implementation accordingly.

### Standing prompts

The shared [global instructions](agents/AGENTS.md) include the `$metanoetic`
and `$adequacy` passages directly, even on hosts without skill discovery.
When editing either passage, copy the text between the skill's frontmatter
and `## Application` into its matching global section. Check both copies with
`uv run --no-project python -m unittest discover -s agents/skills/tune/tests -p test_agents_md.py`.

### Skill continuity advisories

`agents/hooks/skill_continuity.py` issues bounded recovery hints, not a
reconstruction of the agent's loaded instructions. On Codex compaction it
emits a stateless reminder to recover missing standing prompts and other
still-relevant governing context. Claude Code's native compaction handling
is unchanged.

On prompt submission in either host, it compares sampled content and resolved
locators of conventional global and working-directory/ancestor instruction
candidates, candidate skill-root identities, immediate child skill packages'
`SKILL.md` entrypoints (including uncommitted edits), and the committed skill
trees in this shared checkout. It checks conventional user and ancestor
`.claude/skills` or `.agents/skills` roots, not the host's authoritative catalog.
The first observation establishes only a baseline; subsequent differences in
content or comparison scope are grounds for native re-resolution, not proof
of changed active instructions. Directory labels in advisories are not
invocation IDs; distinct locators remain distinct even when names coincide.
It does not read transcripts, infer skill invocations, or automatically load
a skill. A private, disposable per-user temporary cache holds fingerprints
and bounded conventional entrypoint labels, not transcript paths or instruction
text. Unchanged observations do not rewrite it.

The comparison is bounded to 32 ancestor directories, 256 immediate children
per candidate root, 128 candidate package directories in total, and 256 KiB
per observed file. Exceeding a bound or losing an observation can make the
comparison incomplete. Only shallow entrypoints are sampled; there is no
recursive package scan. Uncommitted deeper references, arbitrary files outside
the observed committed trees, other host-selected sources, changes before the
first retained baseline, and transient changes between observations are not
generally detected. Silence is not evidence of freshness or recovery.
Use the actual governing sources when an edit is known, including your own
edits, and preserve frozen workflow bindings. The manual reload preset remains
available. The prompt hooks run from `claude/settings.json` and
`codex/config.toml`. When Codex loads these hooks from the system config layer
(`/etc/codex/config.toml`), they are managed and eligible to run without
`/hooks` approval. Updates to the linked configuration or hook code can affect
subsequent executions without another per-hook approval. Managed trust is a
host authorization classification, not a guarantee of source integrity,
elevated OS privileges, execution, delivery, or successful recovery. Verify
the effective source and trust status with `hooks/list`; use native execution
evidence to establish delivery and recovery.

### Ledger maintenance

Native Ledger writes report validation, publication, and storage errors in their
normal results. Preparation uses native transaction finalization, leaving no
second payload archive. No scheduler, background status worker, or desktop
notification is installed.

For a separate bounded storage inspection, use `ledger maintain` with an explicit
managed store. It reports incomplete inspection and unresolved native work without
changing history. See [storage maintenance](agents/skills/ledger/references/storage-maintenance.md).
