"""Build one fresh Claude review's sandbox settings. Does not launch Claude."""

import argparse
import json
import os
import stat
import sys
from pathlib import Path


def absolute(value):
    if not os.path.isabs(value):
        raise argparse.ArgumentTypeError(f"expected an absolute path: {value!r}")
    return Path(value)


def directory(value):
    path = absolute(value).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"missing directory: {value}")
    return path


def within(path, root):
    """Compare by identity: one directory can be spelled in several letter cases."""
    return any(part == root or part.exists() and root.exists() and part.samefile(root)
               for part in (path, *path.parents))


def settings(args):
    runtimes = Path("/tmp").resolve() / f"cc-{os.getuid()}"
    runtime = args.runtime.resolve()
    if args.runtime.is_symlink() or runtime.parent != runtimes:
        raise ValueError(f"expected a runtime directory directly inside {runtimes}: {args.runtime}")
    for path in (runtimes, runtime):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError(f"expected private runtime directory: {path}")
    default = os.path.expanduser("~/.claude")
    config = os.environ.get("CLAUDE_CONFIG_DIR") or default
    temporary, system = (os.environ.get(name) or "/tmp" for name in ("CLAUDE_CODE_TMPDIR", "TMPDIR"))
    for name, value in (("CLAUDE_CONFIG_DIR", config), ("CLAUDE_CODE_TMPDIR", temporary), ("TMPDIR", system)):
        if not os.path.isabs(value):
            raise ValueError(f"expected an absolute {name}: {value!r}")
    shared = {Path("/tmp/claude").resolve(),
              *(Path(root).resolve() / f"claude-{os.getuid()}" for root in ("/tmp", temporary, system))}
    transcripts = {(Path(root) / "projects").resolve() for root in (config, default)}
    private = [args.scratch, *sorted(transcripts), *sorted(shared), *args.peers]
    subjects = [args.repo, args.git_dir, args.git_common, *args.sources]
    for root in subjects:
        if any(within(path, root) for path in (*private, runtimes)):
            raise ValueError(f"private review state inside readable source: {root}")
    protected = [*subjects, *private]
    for root in protected:
        if within(runtime, root) or within(root, runtime):
            raise ValueError(f"runtime conflicts with protected path: {root}")
    unreadable = [*private, runtimes]
    return {
        "disableAllHooks": True, "autoMemoryEnabled": False,
        "sandbox": {
            "enabled": True, "failIfUnavailable": True, "excludedCommands": [],
            "autoAllowBashIfSandboxed": False, "allowUnsandboxedCommands": False,
            "filesystem": {"disabled": False, "denyRead": list(map(str, unreadable)),
                           "allowRead": [str(path) for path in (*subjects, runtime)
                                         if any(within(path, root) for root in unreadable)],
                           "denyWrite": list(map(str, protected))},
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "git-dir", "git-common", "scratch"):
        parser.add_argument("--" + name, type=directory, required=True)
    parser.add_argument("--runtime", type=absolute, required=True)
    parser.add_argument("--sources", type=directory, nargs="*", action="extend", default=[])
    parser.add_argument("--peers", type=directory, nargs="*", action="extend", default=[])
    try:
        json.dump(settings(parser.parse_args()), sys.stdout)
    except (OSError, ValueError) as error:
        parser.error(str(error))
