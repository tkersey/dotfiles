#!/usr/bin/env python3
"""Run a local CAT Cafe server for this skill: a pinned, verified release on loopback.

start   install the pinned release if needed, run it, wait until it is healthy
status  report whether the server for a data directory is running
env     print shell exports for the running server (CAT_CAFE_URL, ...)
stop    stop the server this script started for a data directory
"""
import argparse
import hashlib
import json
import os
import platform
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import warnings
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

VERSION = "v0.11.0"
REPOSITORY = "thisisartium/cat-cafe"
# SHA-256 of each release archive, pinned here rather than read from the
# release's own checksums file, so a replaced asset is refused.
ARCHIVES = {
    ("darwin", "amd64"): "23f3e11ba6e7fe9cab9adc0543759b28b081c751de41700f571ec0d011ccf1d0",
    ("darwin", "arm64"): "9032f72eb7bbb8e572154fa8fbb5c620d422b985d16b388d9525472679e4c780",
    ("linux", "amd64"): "fb37592c18511621cf655e9b98b957248f7165143d3aba5c66fe5dacbe579dc9",
    ("linux", "arm64"): "72861567ea140cb1a9720eacaa85af130a25b3fe613480f9b441b7e6e720e1d6",
}
# The server and the Python evaluator plugin it looks for beside itself.
MEMBERS = ("catcafe", "catcafe-evaluator-python")
PORTS = {"http": 8000, "otlp_grpc": 4317, "otlp_http": 4318, "health": 13133}
# Every server has a default workspace holding a default project.
WORKSPACE = PROJECT = "default"


class ServerError(Exception):
    pass


def cache_home():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "cat-cafe-skill"


def default_data_dir():
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return base / "cat-cafe-skill" / VERSION


def target():
    system = {"darwin": "darwin", "linux": "linux"}.get(sys.platform)
    machine = {"arm64": "arm64", "aarch64": "arm64",
               "x86_64": "amd64", "amd64": "amd64"}.get(platform.machine().lower())
    if (system, machine) not in ARCHIVES:
        raise ServerError(f"no pinned CAT Cafe release for {sys.platform}/{platform.machine()}")
    return system, machine


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def install(archive=None):
    """Return the pinned server binary, downloading and verifying it once."""
    system, machine = target()
    expected = ARCHIVES[(system, machine)]
    home = cache_home() / VERSION / f"{system}_{machine}"
    if (home / "archive.sha256").is_file() and \
            (home / "archive.sha256").read_text().strip() == expected and \
            all((home / m).is_file() for m in MEMBERS):
        return home / "catcafe"
    name = f"catcafe_{VERSION[1:]}_{system}_{machine}.tar.gz"
    home.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home.parent) as tmp:
        if archive is None:
            gh = shutil.which("gh")
            if gh is None:
                raise ServerError("downloading the release needs the GitHub CLI (gh) with access to "
                                  f"{REPOSITORY}; or pass --archive with {name}")
            done = subprocess.run([gh, "release", "download", VERSION, "--repo", REPOSITORY,
                                   "--pattern", name, "--dir", tmp],
                                  capture_output=True, text=True)
            if done.returncode != 0:
                raise ServerError("gh release download failed: " + done.stderr.strip()[-400:])
            archive = Path(tmp) / name
        actual = sha256(archive)
        if actual != expected:
            raise ServerError(f"{name} has SHA-256 {actual}, not the pinned {expected}")
        staging = Path(tmp) / "release"
        staging.mkdir()
        with tarfile.open(archive, "r:gz") as tar:
            # Extract only the named regular files, never paths from the archive.
            for member in MEMBERS:
                info = tar.getmember(member)
                if not info.isfile():
                    raise ServerError(f"{member} in {name} is not a regular file")
                with tar.extractfile(info) as src, open(staging / member, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                os.chmod(staging / member, 0o755)
        (staging / "archive.sha256").write_text(expected + "\n")
        if home.exists():
            shutil.rmtree(home)
        os.replace(staging, home)
    return home / "catcafe"


def endpoints(state):
    ports = state["ports"]
    return {"url": f"http://127.0.0.1:{ports['http']}",
            "otlp_http": f"http://127.0.0.1:{ports['otlp_http']}",
            "otlp_grpc": f"127.0.0.1:{ports['otlp_grpc']}",
            "health": f"http://127.0.0.1:{ports['health']}/status"}


def describe(state, status="running"):
    where = endpoints(state)
    return {"status": status, "version": state["version"], "pid": state["pid"],
            **where, "workspace": WORKSPACE, "project": PROJECT,
            "data_dir": state["data_dir"], "log": state["log"],
            "env": {"CAT_CAFE_URL": where["url"], "CAT_CAFE_WORKSPACE": WORKSPACE,
                    "CAT_CAFE_PROJECT": PROJECT,
                    "OTEL_EXPORTER_OTLP_ENDPOINT": where["otlp_http"]}}


def healthy(state):
    where = endpoints(state)
    try:
        for url in (where["health"], where["url"] + "/api/info"):
            with urlopen(url, timeout=2) as response:
                if response.status != 200:
                    return False
        return True
    except HTTPError as exc:
        # Not ready yet (e.g. 503 while starting); release the response.
        exc.close()
        return False
    except (URLError, OSError, ValueError):
        return False


def alive(pid):
    try:
        # Reap it if it is our own exited child, so it does not linger.
        if os.waitpid(pid, os.WNOHANG)[0] == pid:
            return False
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def ours(state):
    """The recorded pid still runs the binary this script started."""
    if not alive(state["pid"]):
        return False
    done = subprocess.run(["ps", "-o", "command=", "-p", str(state["pid"])],
                          capture_output=True, text=True)
    command, binary = done.stdout.strip(), state["binary"]
    # A pid reused by another program does not name our binary.
    return command == binary or command.startswith(binary + " ") or (" " + binary) in command


def read_state(data):
    path = data / "server.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def port_free(port):
    with socket.socket() as s:
        # Like the server's own listeners: a port still in TIME_WAIT after a
        # stop is free, one another process listens on is not.
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def tail(path, lines=20):
    try:
        return "\n".join(Path(path).read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def start(data, ports, archive=None, timeout=60):
    data.mkdir(parents=True, exist_ok=True)
    os.chmod(data, 0o700)
    state = read_state(data)
    if state and ours(state):
        if state["ports"] != ports:
            raise ServerError(f"a server already runs for {data} on other ports; stop it first")
        return {**describe(state), "already_running": True}
    busy = [f"{label}={port}" for label, port in ports.items() if not port_free(port)]
    if busy:
        raise ServerError("ports in use on 127.0.0.1: " + ", ".join(busy) +
                          " (choose others with --http-port, --otlp-http-port, ...)")
    binary = install(archive)
    store = data / "store"
    store.mkdir(exist_ok=True)
    log_path = data / "server.log"
    # CAT Cafe has no authentication: listen on loopback only.
    env = {**os.environ,
           "CAT_HTTP_ENDPOINT": f"127.0.0.1:{ports['http']}",
           "CAT_OTLP_GRPC_ENDPOINT": f"127.0.0.1:{ports['otlp_grpc']}",
           "CAT_OTLP_HTTP_ENDPOINT": f"127.0.0.1:{ports['otlp_http']}",
           "CAT_HEALTH_ENDPOINT": f"127.0.0.1:{ports['health']}",
           "DATA_DIR": str(store), "TRACE_DATA_DIR": str(store / "traces")}
    with open(log_path, "ab") as log:
        process = subprocess.Popen([str(binary)], cwd=data, env=env, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    state = {"pid": process.pid, "version": VERSION, "binary": str(binary), "ports": ports,
             "data_dir": str(data), "log": str(log_path), "started": time.time()}
    (data / "server.json").write_text(json.dumps(state, indent=2) + "\n")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ServerError(f"CAT Cafe exited with status {process.returncode}:\n" + tail(log_path))
        if healthy(state):
            # The server outlives this command by design.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ResourceWarning)
                del process
            return describe(state)
        time.sleep(0.25)
    stop(data)
    raise ServerError(f"CAT Cafe did not become healthy within {timeout}s:\n" + tail(log_path))


def stop(data, timeout=15):
    state = read_state(data)
    if state is None:
        return {"status": "stopped", "data_dir": str(data)}
    if ours(state):
        os.killpg(state["pid"], signal.SIGTERM)
        deadline = time.monotonic() + timeout
        while alive(state["pid"]) and time.monotonic() < deadline:
            time.sleep(0.1)
        if alive(state["pid"]):
            os.killpg(state["pid"], signal.SIGKILL)
    (data / "server.json").unlink(missing_ok=True)
    return {"status": "stopped", "data_dir": str(data)}


def status(data):
    state = read_state(data)
    if state is None or not ours(state):
        return {"status": "stopped", "data_dir": str(data)}
    return describe(state, "running" if healthy(state) else "unhealthy")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["start", "status", "env", "stop"])
    parser.add_argument("--data-dir", default=str(default_data_dir()),
                        help="server state, logs and data (default: %(default)s)")
    parser.add_argument("--archive", help=f"a downloaded release archive for this platform ({VERSION})")
    parser.add_argument("--timeout", type=float, default=60, help="seconds to wait for health")
    for label, port in PORTS.items():
        parser.add_argument("--" + label.replace("_", "-") + "-port", type=int, default=port)
    args = parser.parse_args(argv)
    data = Path(args.data_dir).expanduser().absolute()
    ports = {label: getattr(args, label + "_port") for label in PORTS}
    try:
        if args.command == "start":
            result = start(data, ports, args.archive, args.timeout)
        elif args.command == "stop":
            result = stop(data)
        else:
            result = status(data)
            if args.command == "env":
                if result["status"] != "running":
                    raise ServerError(f"no running CAT Cafe server for {data}; run start first")
                print("\n".join(f"export {k}={shlex.quote(v)}" for k, v in result["env"].items()))
                return 0
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (ServerError, OSError, ValueError, KeyError, tarfile.TarError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
