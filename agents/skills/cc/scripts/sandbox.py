"""Create one Claude review's runtime directory and sandbox settings. Does not launch Claude.

Observed denials: on macOS with Claude Code 2.1.357, including names containing
[, * or ?, paths typed in another letter case, added sources, and a linked
worktree's own Git directory, for which Claude Code lists a write exception. On
Linux with sandbox-runtime 0.0.84 alone, including a name containing [, a
directory created after the settings and the backup pattern. The Claude CLI is
untested on Linux.
"""

import argparse
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def absolute(value):
    if not os.path.isabs(value):
        raise argparse.ArgumentTypeError(f"expected an absolute path: {value!r}")
    return Path(value)


def existing(value):
    path = absolute(value).resolve()
    if not path.exists():
        raise argparse.ArgumentTypeError(f"missing path: {value}")
    return path


def directory(value):
    path = existing(value)
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"missing directory: {value}")
    return path


def within(path, root):
    """Compare by identity: one directory can be spelled in several letter cases."""
    return any(part == root or part.exists() and root.exists() and part.samefile(root)
               for part in (path, *path.parents))


def prepare(args):
    runtimes = Path("/tmp").resolve() / f"cc-{os.getuid()}"
    default = os.path.expanduser("~/.claude")
    config = os.environ.get("CLAUDE_CONFIG_DIR") or default
    # Claude's default is /tmp on macOS and Node's os.tmpdir() on Linux.
    names = () if sys.platform == "darwin" else ("TMPDIR", "TMP", "TEMP")
    source = next(filter(os.environ.get, names), None)
    system = os.environ[source] if source else "/tmp"
    temporary = os.environ.get("CLAUDE_CODE_TMPDIR") or system
    for name, value in (("CLAUDE_CONFIG_DIR", config), (source, system), ("CLAUDE_CODE_TMPDIR", temporary)):
        if not os.path.isabs(value):
            raise ValueError(f"expected an absolute {name}: {value!r}")
    # Links such as skills may lead into the reviewed repository; links to sessions must not.
    transcripts = {Path(root, "projects").resolve() for root in (config, default)}
    configs = {*transcripts, *(Path(root, name).resolve() for root in (config, default) for name in ("", "history.jsonl")),
               Path(default + ".json").resolve()}
    shared = {Path("/tmp/claude").resolve(),
              *((Path(root) / f"claude-{os.getuid()}").resolve() for root in ("/tmp", system, temporary))}
    private = [args.scratch, *sorted(configs), *sorted(shared), *args.peers]
    unreadable = [*private, runtimes]
    # A sandbox pattern, so it also covers later backups.
    backups = str(Path(default).parent.resolve() / ".claude.json.*")
    subjects = [args.repo, args.git_dir, args.git_common, *args.sources]
    for root in subjects:
        for path in unreadable:
            if within(path, root):
                raise ValueError(f"private review state inside readable source: {path} is in {root}")
        for path in (args.scratch, runtimes, *transcripts):
            if within(root, path):
                raise ValueError(f"readable source inside private review state: {root} is in {path}")
    for path in private:
        if within(runtimes, path):
            raise ValueError(f"protected path contains the runtime directories: {path}")
    if not within(args.settings.parent.resolve(), args.scratch):
        raise ValueError(f"settings must be inside {args.scratch}: {args.settings}")
    if os.path.lexists(args.settings):
        raise ValueError(f"settings already exist: {args.settings}")
    runtimes.mkdir(mode=0o700, exist_ok=True)
    info = runtimes.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError(f"expected a private directory: {runtimes}")
    runtime = Path(tempfile.mkdtemp(dir=runtimes))
    settings = {
        "disableAllHooks": True, "autoMemoryEnabled": False,
        "sandbox": {
            "enabled": True, "failIfUnavailable": True, "excludedCommands": [],
            "autoAllowBashIfSandboxed": False, "allowUnsandboxedCommands": False,
            "filesystem": {"disabled": False, "denyRead": [*map(str, unreadable), backups],
                           "allowRead": [str(path) for path in subjects
                                         if any(within(path, root) for root in private)] + [str(runtime)],
                           "denyWrite": [*map(str, [*subjects, *private]), backups]},
        },
    }
    content = json.dumps(settings, ensure_ascii=False).encode()  # refuses paths JSON cannot name
    with open(args.settings, "xb") as file:
        file.write(content)
    return runtime


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    for name in ("repo", "git-dir", "git-common", "scratch"):
        parser.add_argument("--" + name, type=directory, required=True)
    parser.add_argument("--sources", type=directory, nargs="*", action="extend", default=[])
    parser.add_argument("--peers", type=existing, nargs="*", action="extend", default=[])
    parser.add_argument("--settings", type=absolute, required=True, help="new file to write inside scratch")
    try:
        print(prepare(parser.parse_args()))
    except (OSError, ValueError) as error:
        parser.error(str(error))
