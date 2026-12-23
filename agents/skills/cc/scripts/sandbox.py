"""Build one fresh Claude review's sandbox settings. Does not launch Claude."""

import argparse
import json
import os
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


def settings(args):
    if args.runtime.is_symlink():
        raise ValueError("runtime slot cannot be a symlink")
    runtime = args.runtime.resolve()
    wave = runtime.parent
    for path in (wave, runtime):
        if not path.is_dir():
            raise ValueError(f"missing runtime directory: {path}")
        info = path.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError(f"expected private runtime directory: {path}")
    siblings = sorted(p for p in wave.iterdir() if p != runtime)
    if any(p.is_symlink() or not p.is_dir() for p in siblings):
        raise ValueError("runtime parent must contain only preallocated review directories")
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    if not os.path.isabs(config):
        raise ValueError(f"expected an absolute CLAUDE_CONFIG_DIR: {config!r}")
    projects = Path(config) / "projects"
    peers = [args.scratch, projects.resolve(), *args.peers, *siblings]
    subjects = [args.repo, args.git_dir, args.git_common, *args.sources]
    writers = [runtime]
    unreadable = list(peers)
    if sys.platform == "darwin":
        shared = Path("/tmp").resolve() / f"claude-{os.getuid()}"
        writers.append(shared)
        unreadable.extend((shared, shared / "s"))
        peers.append(shared / "s")
        if shared.is_dir():
            peers.extend(sorted(p for p in shared.iterdir() if p.name != "s" and p.is_dir()))
    for root in subjects:
        if any(path.is_relative_to(root) for path in unreadable):
            raise ValueError(f"private review state inside readable source: {root}")
    protected = [*subjects, *peers]
    for root in protected:
        if any(path.is_relative_to(root) for path in writers) or root.is_relative_to(runtime):
            raise ValueError(f"runtime conflicts with protected path: {root}")
    return {
        "disableAllHooks": True, "autoMemoryEnabled": False,
        "sandbox": {
            "enabled": True, "failIfUnavailable": True, "excludedCommands": [],
            "autoAllowBashIfSandboxed": False, "allowUnsandboxedCommands": False,
            "filesystem": {"disabled": False, "denyRead": list(map(str, unreadable)),
                           "allowRead": [str(path) for path in subjects
                                         if any(path.is_relative_to(root) for root in unreadable)],
                           "denyWrite": list(map(str, protected))},
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "git-dir", "git-common", "scratch"):
        parser.add_argument("--" + name, type=directory, required=True)
    parser.add_argument("--runtime", type=absolute, required=True)
    parser.add_argument("--sources", type=directory, nargs="*", default=[])
    parser.add_argument("--peers", type=directory, nargs="*", default=[])
    try:
        json.dump(settings(parser.parse_args()), sys.stdout)
    except (OSError, ValueError) as error:
        parser.error(str(error))
