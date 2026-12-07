#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Run a local CAT Cafe server for this skill: a pinned, verified release on loopback.

start   install the pinned release if needed, run it, wait until it is healthy
status  report whether the server for a data directory is running
env     print shell exports for the running server (CAT_CAFE_URL, ...)
stop    stop the server this script started for a data directory
reservations  inspect endpoint reservations in the selected local state root
reconcile  retire an exact launch record or orphan reservation; never signals
"""
import argparse
import contextlib
import ctypes
import datetime
import io
import errno
import fcntl
import hashlib
import http.client
import json
import math
import os
import platform
import re
import shlex
import secrets
import shutil
import signal
import stat
import struct
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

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
ADMISSION_TIMEOUT = 30
DOWNLOAD_TIMEOUT = 300
_UNSET = object()
DARWIN_LSTART = re.compile(
    r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun) "
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
    r"(?: [1-9]|[1-9]|[12][0-9]|3[01]) "
    r"([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9] [0-9]{4}\Z"
)
DARWIN_MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
                 "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
DARWIN_WEEKDAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
MAX_RECORD_NESTING = 64
RECORD_JSON_TOKENS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*("?)|[\[\]{}]', re.DOTALL)
_HOST_IS_DARWIN = sys.platform == "darwin"
_DARWIN_SYSCTL = None


def safe_error_text(value):
    return str(value).encode("utf-8", "backslashreplace").decode("utf-8")


class ServerError(Exception):
    def __init__(self, *args):
        super().__init__(*(safe_error_text(arg) if isinstance(arg, str) else arg for arg in args))


class Busy(ServerError):
    pass


def xdg_home(var, *default):
    raw = os.environ.get(var)
    if raw is None or raw == "":
        if "HOME" in os.environ:
            home = os.environ["HOME"]
            if not home.strip() or "\x00" in home:
                raise ServerError(f"HOME must be an absolute path for {var}")
            home_path = Path(home)
        else:
            try:
                home_path = Path.home()
            except (RuntimeError, ValueError) as exc:
                raise ServerError(f"cannot resolve home directory for {var}") from exc
        if not home_path.is_absolute():
            raise ServerError(f"HOME must be an absolute path for {var}")
        base = home_path.joinpath(*default)
    else:
        if not raw.strip() or "\x00" in raw:
            raise ServerError(f"{var} must be an absolute path")
        if (raw == "~" or raw.startswith("~/")) and os.environ.get("HOME") == "":
            raise ServerError(f"HOME must be an absolute path for {var}")
        try:
            base = Path(raw).expanduser() if raw.startswith("~") else Path(raw)
        except (RuntimeError, ValueError) as exc:
            raise ServerError(f"cannot expand {var}") from exc
        if not base.is_absolute():
            raise ServerError(f"{var} must be an absolute path")
    try:
        return (base / "cat-cafe-skill").resolve()
    except (RuntimeError, ValueError, UnicodeEncodeError) as exc:
        raise ServerError(f"invalid path for {var}: {safe_error_text(exc)}") from exc


def cache_home():
    return xdg_home("XDG_CACHE_HOME", ".cache")


def state_home():
    return xdg_home("XDG_STATE_HOME", ".local", "state")


def default_data_dir():
    return state_home() / VERSION


def nonblank_path(value, label):
    try:
        raw = os.fspath(value)
    except TypeError as exc:
        raise ServerError(f"{label} is empty") from exc
    if type(raw) is not str or not raw.strip():
        raise ServerError(f"{label} is empty")
    if "\x00" in raw:
        raise ServerError(f"{label} contains NUL byte")
    return raw


def canonical_data_dir(data):
    """The one identity of a data directory: every command and the record's
    data_dir name it this way."""
    raw = nonblank_path(data, "--data-dir")
    if (raw == "~" or raw.startswith("~/")) and os.environ.get("HOME") == "":
        raise ServerError("invalid --data-dir: HOME must be an absolute path")
    try:
        expanded = Path(raw).expanduser() if raw.startswith("~") else Path(raw)
        if raw.startswith("~") and not expanded.is_absolute():
            raise ServerError("invalid --data-dir: HOME must be an absolute path")
        return expanded.resolve()
    except ServerError:
        raise
    except (RuntimeError, ValueError, UnicodeEncodeError) as exc:
        raise ServerError(f"invalid --data-dir: {safe_error_text(exc)}") from exc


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


@contextlib.contextmanager
def locked(path, *, shared=False, deadline=None):
    """Protect environment identity, not the domain's read/write semantics."""
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        mode = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        if deadline is None:
            fcntl.flock(fd, mode)
        else:
            while True:
                try:
                    fcntl.flock(fd, mode | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise Busy("admission timed out waiting for " + path.name)
                    time.sleep(min(0.025, remaining))
        yield
    finally:
        os.close(fd)


def validate_timeout(timeout, label, *, low=0, high=600, allow_low=False):
    if (type(timeout) not in (int, float) or
            (type(timeout) is float and not math.isfinite(timeout))):
        bracket = "[" if allow_low else "("
        raise ServerError(f"{label} must be in {bracket}{low}, {high}] seconds")
    if not ((low <= timeout <= high) if allow_low else (low < timeout <= high)):
        bracket = "[" if allow_low else "("
        raise ServerError(f"{label} must be in {bracket}{low}, {high}] seconds")
    return timeout


def admission_deadline(timeout):
    validate_timeout(timeout, "admission timeout", low=0, high=600, allow_low=True)
    return time.monotonic() + timeout


def has_lifecycle_files(data):
    """Whether data contains any lifecycle record or lock entry (symlinks included)."""
    for entry in ("server.json", ".lifecycle.gate", ".lifecycle.lock"):
        try:
            os.lstat(data / entry)
            return True
        except FileNotFoundError:
            continue
    return False


@contextlib.contextmanager
def lifecycle_lock(data, *, shared=False, timeout=ADMISSION_TIMEOUT):
    """Shared realization leases; exclusive mutation drains admitted requests.

    Once a mutation holds the gate, new requests cannot replenish the
    shared leases. This is not a FIFO/fairness guarantee for gate admission
    or a bound on the duration of an existing HTTP request.
    """
    deadline = admission_deadline(timeout)
    with contextlib.ExitStack() as stack:
        with locked(data / ".lifecycle.gate", deadline=deadline):
            stack.enter_context(locked(data / ".lifecycle.lock", shared=shared, deadline=deadline))
        yield


def check_record_nesting(text, limit=MAX_RECORD_NESTING):
    depth = 0
    for match in RECORD_JSON_TOKENS.finditer(text):
        token = match.group()
        if token[0] == '"':
            if not match.group(1):
                return
        elif token == "[" or token == "{":
            depth += 1
            if depth > limit:
                raise ServerError(f"record nested deeper than {limit} levels")
        elif token == "]" or token == "}":
            depth -= 1


def atomic_json(path, value):
    # One-shot json.dumps uses CPython's C encoder, matching record_digest()
    # instead of json.dump()'s shallower pure-Python recursion limit.
    payload = json.dumps(value, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".state-")
    try:
        with os.fdopen(fd, "w") as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        sync_directory(path.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


def sync_directory(path):
    """A rename is durable only once its directory is (macOS records are not
    boot-scoped, so an intent lost to a crash would strand a reservation
    published after it)."""
    directory = os.open(path, os.O_RDONLY)
    try:
        os.fsync(directory)
    except OSError as exc:
        if exc.errno not in (errno.EINVAL, errno.ENOTSUP):
            raise
    finally:
        os.close(directory)


def read_json_record(path):
    """None means absent; malformed or inaccessible records fail closed."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except (OSError, UnicodeEncodeError, ValueError) as exc:
        raise ServerError(f"cannot read record {safe_error_text(path)}: {safe_error_text(exc)}") from exc
    try:
        try:
            mode = os.fstat(fd).st_mode
        except OSError as exc:
            raise ServerError(f"cannot read record {safe_error_text(path)}: {safe_error_text(exc)}") from exc
        if not stat.S_ISREG(mode):
            raise ServerError("not a regular record: " + str(path))
        # Duplicate members and nonfinite constants are not valid record
        # representations. The digest identifies one unambiguous object.
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ServerError("duplicate record member: " + safe_error_text(key))
                result[key] = value
            return result
        def reject_constant(value):
            raise ServerError("nonfinite record member: " + value)
        def reject_fraction(value):
            raise ServerError("lifecycle and reservation records require integer JSON numbers")
        try:
            with os.fdopen(os.dup(fd), "r", encoding="utf-8") as source:
                raw_text = source.read()
            check_record_nesting(raw_text)
            value = json.loads(raw_text, object_pairs_hook=unique, parse_constant=reject_constant,
                               parse_float=reject_fraction)
        except OSError as exc:
            raise ServerError(f"cannot read record {safe_error_text(path)}: {safe_error_text(exc)}") from exc
        except (ValueError, ServerError, RecursionError) as exc:
            # Name the file: the operator must find and inspect it.
            raise ServerError(f"invalid record {safe_error_text(path)}: {safe_error_text(exc)}") from exc
    finally:
        os.close(fd)
    if type(value) is not dict:
        raise ServerError("invalid object record: " + str(path))
    return value


def existing_directory(path):
    try:
        mode = path.stat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(mode):
        raise ServerError("not a directory: " + str(path))
    return True


def record_digest(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def record_ref(state):
    if not _exact_dict(state):
        raise ServerError("invalid lifecycle record")
    return {"record_sha256": record_digest(state),
            **({"generation": state["generation"]} if "generation" in state else {})}


def _has_surrogate_pair(value):
    return any(0xD800 <= ord(value[i]) <= 0xDBFF and 0xDC00 <= ord(value[i + 1]) <= 0xDFFF
               for i in range(len(value) - 1))


def _is_utf8_str(value):
    if type(value) is not str:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _exact_dict(value):
    return type(value) is dict and all(type(k) is str and not _has_surrogate_pair(k) for k in value)


DOMAIN_KEYS = {
    "linux": frozenset({"platform", "boot", "pid_ns", "net_ns"}),
    "darwin": frozenset({"platform"}),
}


def _fsencodable(value):
    try:
        os.fsencode(value)
    except (TypeError, ValueError, UnicodeEncodeError):
        return False
    return True


def _valid_domain_record(domain):
    if not _exact_dict(domain):
        return False
    plat = domain.get("platform")
    if type(plat) is not str or plat not in DOMAIN_KEYS or set(domain) != DOMAIN_KEYS[plat]:
        return False
    return all(type(v) is str and bool(v) and v == v.strip() and "\x00" not in v and
               not _has_surrogate_pair(v) for v in domain.values())


def _same_platform_domain(domain, platform):
    return _valid_domain_record(domain) and domain["platform"] == platform


def _exact_witness_value(value):
    active = set()
    stack = [(value, 0, False)]
    while stack:
        node, depth, leaving = stack.pop()
        if leaving:
            active.remove(node)
            continue
        kind = type(node)
        if node is None or kind is int:
            continue
        if kind is str:
            if _has_surrogate_pair(node):
                return False
            continue
        if kind is list:
            if depth >= MAX_RECORD_NESTING or id(node) in active:
                return False
            nid = id(node)
            active.add(nid)
            stack.append((nid, depth, True))
            for item in node:
                stack.append((item, depth + 1, False))
            continue
        if kind is dict:
            if depth >= MAX_RECORD_NESTING or id(node) in active:
                return False
            nid = id(node)
            active.add(nid)
            stack.append((nid, depth, True))
            for k, v in node.items():
                if type(k) is not str or _has_surrogate_pair(k):
                    return False
                stack.append((v, depth + 1, False))
            continue
        return False
    return True


def valid_digest(value):
    return (type(value) is str and len(value) == 64 and
            all(c in "0123456789abcdef" for c in value))


def observation_domain():
    """Identify the local process/network observation domain, or fail closed."""
    if sys.platform == "linux":
        # /proc may have been mounted from another PID namespace.
        if int(Path("/proc/self/stat").read_bytes().split(b" ", 1)[0]) != os.getpid():
            raise ServerError("procfs does not describe this PID namespace")
        return {"platform": "linux",
                "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                "pid_ns": os.readlink("/proc/self/ns/pid"),
                "net_ns": os.readlink("/proc/self/ns/net")}
    if sys.platform == "darwin":
        return {"platform": "darwin"}
    raise ServerError("unsupported process observation domain")


def same_process_domain(state, *, strict=False):
    recorded = state.get("domain") if _exact_dict(state) else None
    if not _same_platform_domain(recorded, sys.platform):
        return False
    try:
        current = observation_domain()
    except (OSError, ValueError, KeyError, TypeError, ServerError) as exc:
        if strict:
            raise ServerError(f"observation domain unavailable: {exc}") from exc
        return False
    return recorded == current


def same_domain(state):
    try:
        if not same_process_domain(state):
            return False
        if "endpoint_directory" in state:
            reservation_directory(state)
        return True
    except (OSError, ValueError, KeyError, TypeError, ServerError):
        # A malformed record is not this domain's; it stays reconcilable.
        return False


def in_process_domain(state, *, strict=False):
    return True if same_domain(state) else same_process_domain(state, strict=strict)


def network_domain_key(domain):
    # Competing Linux PID namespaces can share a network namespace. Do not
    # include pid_ns in this key there: the resource is a TCP endpoint, not a PID.
    strip_pid_ns = _same_platform_domain(domain, "linux")
    network = {k: v for k, v in domain.items() if not (strip_pid_ns and k == "pid_ns")}
    return hashlib.sha256(json.dumps(network, sort_keys=True, allow_nan=False).encode()).hexdigest()


def endpoint_directory(domain):
    return state_home() / "endpoint-reservations" / network_domain_key(domain)


def valid_reservation_owner(owner):
    return (_exact_dict(owner) and set(owner) == {"data_dir", "generation", "store_id"} and
            all(type(v) is str and v.strip() and "\x00" not in v and
                not _has_surrogate_pair(v) for v in owner.values()) and
            _fsencodable(owner["data_dir"]) and _fsencodable(owner["generation"]) and
            Path(owner["data_dir"]).is_absolute())


def reservation_owner(state):
    if not _exact_dict(state):
        raise ServerError("invalid reservation owner")
    owner = {k: state.get(k) for k in ("data_dir", "generation", "store_id")}
    if not valid_reservation_owner(owner):
        raise ServerError("invalid reservation owner")
    return owner


def reservation_identified(state):
    """The record names an admissible reservation root for its own domain."""
    if not _exact_dict(state) or not _valid_domain_record(state.get("domain")):
        return False
    try:
        reservation_directory(state)
    except (ServerError, TypeError, ValueError):
        return False
    return True


def reservation_directory(state):
    # Existing launches name their original root; the ambient root is
    # only a default for new launches and orphan reservation inspection.
    if not _exact_dict(state):
        raise ServerError("invalid reservation domain")
    domain = state.get("domain")
    if not _valid_domain_record(domain):
        raise ServerError("invalid reservation domain")
    raw = state.get("endpoint_directory")
    if type(raw) is not str or not raw or "\x00" in raw:
        raise ServerError("managed endpoint reservation root changed")
    try:
        os.fsencode(raw)
        key = network_domain_key(domain)
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ServerError("managed endpoint reservation root changed") from exc
    recorded = Path(raw)
    if (not recorded.is_absolute() or ".." in recorded.parts or
            len(recorded.parts) < 3 or recorded.parts[-2:] != ("endpoint-reservations", key)):
        raise ServerError("managed endpoint reservation root changed")
    return recorded


def endpoint_records(directory):
    records = read_json_record(directory / "owners.json")
    if records is None:
        return {}
    for port, owner in records.items():
        if (not port.isascii() or not port.isdecimal() or len(port) > 5 or
                str(int(port)) != port or not 1 <= int(port) <= 65535 or
                not valid_reservation_owner(owner)):
            raise ServerError(f"invalid endpoint reservation record {directory / 'owners.json'}")
    return records


def reservation_groups(directory, records):
    """Identify a launch's exact set of reserved ports, not just a directory."""
    groups = {}
    for port, owner in records.items():
        key = record_digest(owner)
        if key not in groups:
            groups[key] = {"owner": owner, "ports": [],
                           "endpoint_directory": str(directory)}
        groups[key]["ports"].append(int(port))
    result = []
    for group in groups.values():
        group["ports"].sort()
        result.append({**group, "reservation_sha256": record_digest(group)})
    return sorted(result, key=lambda group: (group["owner"]["data_dir"], group["ports"]))


def reservations():
    directory = endpoint_directory(observation_domain())
    # Atomic publication makes inspection a consistent snapshot. Retirement
    # rechecks the exact group under the registry lock.
    return {"status": "reservations", "endpoint_directory": str(directory),
            "reservations": reservation_groups(directory, endpoint_records(directory))}


def reserve_endpoints(state, *, admission_timeout=ADMISSION_TIMEOUT):
    if not _exact_dict(state):
        raise ServerError("invalid record server.json: expected object")
    raw_ports = state.get("ports")
    if not valid_ports(raw_ports):
        raise ServerError("invalid reservation ports")
    port_values = list(raw_ports.values())
    directory = reservation_directory(state)
    owner = reservation_owner(state)
    deadline = admission_deadline(admission_timeout)
    lock_path = directory / ".lock"
    with contextlib.ExitStack() as stack:
        try:
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        except (OSError, UnicodeEncodeError, ValueError) as exc:
            raise ServerError(
                f"cannot access reservation registry {safe_error_text(directory)}: "
                f"{safe_error_text(exc)}") from exc
        try:
            stack.enter_context(locked(lock_path, deadline=deadline))
        except Busy:
            raise
        except (OSError, UnicodeEncodeError, ValueError) as exc:
            raise ServerError(
                f"cannot lock reservation registry {safe_error_text(lock_path)}: "
                f"{safe_error_text(exc)}") from exc
        records = endpoint_records(directory)
        wanted = {str(port) for port in port_values}
        owned_ports = {port for port, previous in records.items() if previous == owner}
        if owned_ports and owned_ports != wanted:
            raise ServerError(f"launch generation {owner['generation']} already reserved different ports "
                              f"for {owner['data_dir']}; inspect its launch or reservations and reconcile before reuse")
        for previous in records.values():
            if previous != owner and (previous["data_dir"] == owner["data_dir"] or
                                      previous["store_id"] == owner["store_id"]):
                raise ServerError(f"data directory {owner['data_dir']} already reserved by {previous['data_dir']}; "
                                  "inspect its launch or reservations and reconcile before reuse")
            if previous != owner and previous["generation"] == owner["generation"]:
                raise ServerError(f"launch generation {owner['generation']} already reserved by "
                                  f"{previous['data_dir']}; inspect its launch or reservations and reconcile before reuse")
        for port in port_values:
            previous = records.get(str(port))
            if previous is not None and previous != owner:
                # A missing or unreadable launch record is not a retirement.
                raise ServerError(f"endpoint 127.0.0.1:{port} reserved by {previous['data_dir']}; "
                                  "inspect its launch or reservations and reconcile before reuse")
        for port in port_values:
            records[str(port)] = owner
        atomic_json(directory / "owners.json", records)


def valid_ports(ports):
    if not _exact_dict(ports) or set(ports) != set(PORTS):
        return False
    values = list(ports.values())
    return (all(type(p) is int and 1 <= p <= 65535 for p in values) and
            len(set(values)) == len(PORTS))


def endpoints_reserved(state):
    if not _exact_dict(state):
        return False
    try:
        directory = reservation_directory(state)
        owner = reservation_owner(state)
        ports = state["ports"]
    except (ValueError, KeyError, TypeError, AttributeError, ServerError):
        return False  # a malformed lifecycle record reserves nothing
    if not valid_ports(ports):
        return False
    port_values = list(ports.values())
    # Damaged or unreadable owners.json must fail closed naming the file.
    records = endpoint_records(directory)
    return all(records.get(str(port)) == owner for port in port_values)


def _endpoint_record_identity(state):
    if not _exact_dict(state):
        raise ServerError("invalid record server.json: expected object")
    data_dir = state.get("data_dir")
    record = (Path(data_dir) / "server.json"
              if type(data_dir) is str and data_dir.strip() and "\x00" not in data_dir
              else "server.json")
    try:
        return reservation_directory(state), reservation_owner(state)
    except (ServerError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ServerError(f"invalid record {record}: {exc}") from exc


def release_endpoints(state, *, admission_timeout=ADMISSION_TIMEOUT, busy_as_error=True):
    # Caller holds the directory's exclusive lifecycle lease and has
    # established non-launch or termination. Never release another launch.
    if not _exact_dict(state):
        raise ServerError("invalid record server.json: expected object")
    deadline = admission_deadline(admission_timeout)
    if "endpoint_directory" not in state:
        return
    directory, owner = _endpoint_record_identity(state)
    if not existing_directory(directory):
        return
    try:
        with locked(directory / ".lock", deadline=deadline):
            records = endpoint_records(directory)
            remaining = {port: witness for port, witness in records.items() if witness != owner}
            if remaining != records:
                atomic_json(directory / "owners.json", remaining)
    except Busy as exc:
        if not busy_as_error:
            raise
        # The process may already be stopped. Do not describe a failed
        # cleanup as failure to acquire the initial lifecycle lease.
        raise ServerError("endpoint reservation cleanup unavailable; retain launch record") from exc


def member_digest(tar, name):
    info = tar.getmember(name)
    if not info.isfile():
        raise ServerError(f"{name} is not a regular archive member")
    with tar.extractfile(info) as source:
        h = hashlib.sha256()
        for block in iter(lambda: source.read(1 << 20), b""):
            h.update(block)
        return h.hexdigest()


def verify_install(home, expected):
    archive = home / "release.tar.gz"
    if archive.is_symlink() or not archive.is_file() or sha256(archive) != expected:
        raise ServerError("cached archive is absent or differs from pinned release; repair cache explicitly")
    with tarfile.open(archive, "r:gz") as tar:
        for name in MEMBERS:
            member = home / name
            if (member.is_symlink() or not member.is_file() or not os.access(member, os.X_OK) or
                    sha256(member) != member_digest(tar, name)):
                raise ServerError(f"cached {name} differs from pinned archive; repair cache explicitly")
    return home / "catcafe"


def resolve_explicit_archive(archive):
    raw = nonblank_path(archive, "--archive")
    if (raw == "~" or raw.startswith("~/")) and os.environ.get("HOME") == "":
        raise ServerError("HOME must be an absolute path to expand --archive")
    try:
        path = Path(raw).expanduser() if raw.startswith("~") else Path(raw)
        os.fsencode(str(path))
    except (RuntimeError, ValueError, UnicodeEncodeError) as exc:
        raise ServerError(f"invalid --archive: {safe_error_text(exc)}") from exc
    if raw.startswith("~") and not path.is_absolute():
        raise ServerError("HOME must be an absolute path to expand --archive")
    if "\x00" in str(path):
        raise ServerError("--archive contains NUL byte")
    return path


def verify_explicit_archive(path, expected, name):
    try:
        if not path.is_file():
            raise ServerError(f"--archive is not a regular file: {safe_error_text(path)}")
        actual = sha256(path)
    except OSError as exc:
        raise ServerError(f"cannot read --archive {safe_error_text(path)}: {safe_error_text(exc)}") from exc
    if actual != expected:
        raise ServerError(f"{name} has SHA-256 {actual}, not the pinned {expected}")


def install(archive=None, *, admission_timeout=ADMISSION_TIMEOUT):
    """Publish one verified archive and members; verify bytes again on reuse."""
    archive_path = resolve_explicit_archive(archive) if archive is not None else None
    deadline = admission_deadline(admission_timeout)
    system, machine = target()
    expected = ARCHIVES[(system, machine)]
    # Distinguish this layout from the old marker-only experimental cache.
    parent = cache_home() / VERSION
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    home = parent / f"{system}_{machine}-verified"
    name = f"catcafe_{VERSION[1:]}_{system}_{machine}.tar.gz"
    with locked(parent / f".{system}_{machine}.lock", deadline=deadline):
        if home.is_symlink():
            raise ServerError("refusing symlinked release cache")
        if home.exists():
            if archive_path is not None:
                verify_explicit_archive(archive_path, expected, name)
            return verify_install(home, expected)
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            staging = Path(tmp) / "release"
            staging.mkdir(mode=0o700)
            private_archive = staging / "release.tar.gz"
            if archive_path is None:
                gh = shutil.which("gh")
                if gh is None:
                    raise ServerError("downloading the release needs gh with repository access or --archive")
                try:
                    done = subprocess.run([gh, "release", "download", VERSION, "--repo", REPOSITORY,
                                           "--pattern", name, "--dir", tmp],
                                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                          timeout=DOWNLOAD_TIMEOUT)
                except subprocess.TimeoutExpired as exc:
                    raise ServerError(f"gh release download timed out after {DOWNLOAD_TIMEOUT}s") from exc
                if done.returncode:
                    raise ServerError("gh release download failed: " + done.stderr.strip()[-400:])
                archive_path = Path(tmp) / name
            # Verification and extraction use the same private snapshot, not
            # two opens of a caller-controlled archive path.
            src_label = "--archive" if archive is not None else "archive"
            try:
                if not archive_path.is_file():
                    raise ServerError(f"{src_label} is not a regular file: {safe_error_text(archive_path)}")
                shutil.copyfile(archive_path, private_archive)
                os.chmod(private_archive, 0o600)
            except OSError as exc:
                raise ServerError(
                    f"cannot read {src_label} {safe_error_text(archive_path)}: {safe_error_text(exc)}"
                ) from exc
            actual = sha256(private_archive)
            if actual != expected:
                raise ServerError(f"{name} has SHA-256 {actual}, not the pinned {expected}")
            with tarfile.open(private_archive, "r:gz") as tar:
                for member in MEMBERS:
                    info = tar.getmember(member)
                    if not info.isfile():
                        raise ServerError(f"{member} in {name} is not a regular file")
                    with tar.extractfile(info) as src, open(staging / member, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.chmod(staging / member, 0o700)
            verify_install(staging, expected)
            os.replace(staging, home)
        return home / "catcafe"


def endpoints(state):
    ports = state["ports"]
    # The origin's one spelling, which clients require: no default port.
    return {"url": "http://127.0.0.1" + ("" if ports["http"] == 80 else f":{ports['http']}"),
            "otlp_http": f"http://127.0.0.1:{ports['otlp_http']}",
            "otlp_grpc": f"127.0.0.1:{ports['otlp_grpc']}",
            "health": f"http://127.0.0.1:{ports['health']}/status"}


def require_launch_metadata(state, data=None):
    """Single structural owner for live/owned lifecycle record fields."""
    is_dict = _exact_dict(state)
    data_dir = state.get("data_dir") if is_dict else None
    record = (data / "server.json" if data is not None else
              Path(data_dir) / "server.json"
              if type(data_dir) is str and data_dir.strip() and "\x00" not in data_dir
              else "server.json")
    if (not is_dict or not valid_ports(state.get("ports")) or
            not valid_pid(state.get("pid")) or
            not all(type(state.get(k)) is str and state[k].strip()
                    for k in ("version", "store_id", "data_dir", "log")) or
            type(state.get("provider_enabled")) is not bool):
        raise ServerError(f"invalid record {record}: missing or invalid launch metadata")


def describe(state, status="running"):
    require_launch_metadata(state)
    where = endpoints(state)
    env = {"CAT_CAFE_URL": where["url"], "CAT_CAFE_WORKSPACE": WORKSPACE,
           "CAT_CAFE_PROJECT": PROJECT, "CAT_CAFE_MANAGED_DATA": state["data_dir"],
           "CAT_CAFE_STORE_ID": state["store_id"], "CAT_CAFE_TOKEN": "",
           "OTEL_EXPORTER_OTLP_ENDPOINT": where["otlp_http"],
           "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
           "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": where["otlp_http"] + "/v1/traces",
           "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT": where["otlp_http"] + "/v1/logs",
           "OTEL_EXPORTER_OTLP_TRACES_PROTOCOL": "http/protobuf",
           "OTEL_EXPORTER_OTLP_LOGS_PROTOCOL": "http/protobuf",
           "OTEL_EXPORTER_OTLP_HEADERS": "", "OTEL_EXPORTER_OTLP_TRACES_HEADERS": "",
           "OTEL_EXPORTER_OTLP_LOGS_HEADERS": "", "OTEL_METRICS_EXPORTER": "none"}
    # Both spellings carry every inherited exclusion (programs read either),
    # deduplicated so repeated `eval "$(server.py env)"` is idempotent.
    inherited = [h for key in ("NO_PROXY", "no_proxy") for h in (os.getenv(key) or "").split(",") if h]
    env["NO_PROXY"] = env["no_proxy"] = ",".join(dict.fromkeys(inherited + ["127.0.0.1", "localhost", "::1"]))
    return {"status": status, **record_ref(state), "version": state["version"], "pid": state["pid"],
            **where, "workspace": WORKSPACE, "project": PROJECT,
            "store_id": state["store_id"], "provider_enabled": state["provider_enabled"],
            "data_dir": state["data_dir"], "log": state["log"], "env": env}


class NoRedirect(HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, *args, **kwargs):
        return None


def healthy(state):
    # Readiness is meaningful only for the launch that reserved all four
    # endpoints before preflight. This excludes cooperating substitutions,
    # not arbitrary processes outside the reservation protocol.
    version = state.get("version") if _exact_dict(state) else None
    if (type(version) is not str or not version.strip() or
            not same_domain(state) or not endpoints_reserved(state)):
        return False
    where = endpoints(state)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(where["health"], timeout=2) as response:
            if response.status != 200:
                return False
        with opener.open(where["url"] + "/api/info", timeout=2) as response:
            if response.status != 200:
                return False
            info = json.loads(response.read(65536))
            return type(info) is dict and info.get("version") == version
    except HTTPError as exc:
        # Not ready yet (e.g. 503 while starting); release the response.
        exc.close()
        return False
    except (URLError, OSError, ValueError, RecursionError, AttributeError, http.client.HTTPException):
        return False


def valid_pid(pid):
    return type(pid) is int and 1 < pid <= 2**31 - 1


def run_ps(args):
    """ps output is part of the ownership witness, so it has one spelling: a
    fixed locale and timezone, never the caller's TZ or LC_* settings. Under
    LC_ALL=C, ps escapes any non-ASCII or non-printable byte (vis(3)), so its
    output is ASCII whatever processes are named or carry; surrogateescape
    keeps decoding total regardless."""
    env = {"PATH": os.environ.get("PATH") or "/usr/bin:/bin", "LC_ALL": "C", "TZ": "UTC0"}
    return subprocess.run(["ps", *args], capture_output=True, text=True, errors="surrogateescape", env=env)


def ps_escape(text):
    """A path as ps (LC_ALL=C) prints it, by vis(3) as witnessed on macOS:
    graphic ASCII, space and backslash raw; tab, newline and meta-space as
    \\ooo; other control bytes as ^X; a high byte as "M-" or "M^" and its low
    seven bits (0xa9 is "M-)", 0x84 is "M^D", 0xff is "M^?")."""
    out = []
    for byte in os.fsencode(text):
        if 0x20 <= byte <= 0x7e:
            out.append(chr(byte))
        elif byte in (0x09, 0x0a) or byte & 0x7f == 0x20:
            out.append(f"\\{byte:03o}")
        else:
            low = byte & 0x7f
            glyph = "^" + ("?" if low == 0x7f else chr(low + 0x40)) if low < 0x20 or low == 0x7f else "-" + chr(low)
            out.append(("M" if byte & 0x80 else "") + glyph)
    return "".join(out)


def ps(pid, *columns):
    return run_ps(["-ww"] + [arg for column in columns for arg in ("-o", column + "=")] + ["-p", str(pid)])


# Each child this process launched, by PID, until its own Popen reaps it.
# Only these are reaped, and only through that Popen (which keeps the real
# exit code): server.py is also loaded into host processes, whose children
# must never be reaped here. Holding the Popen keeps it from subprocess's own
# background reaping, so no entry outlives its child and a reused PID is
# never mistaken for it.
LAUNCHED = {}
REAPING = {}
LAUNCHED_LOCK = threading.RLock()


def register_launched(process, generation):
    process._cat_cafe_generation = generation
    with LAUNCHED_LOCK:
        if getattr(process, "returncode", None) is None:
            LAUNCHED[process.pid] = process


def forget_launched(pid, handle):
    with LAUNCHED_LOCK:
        if LAUNCHED.get(pid) is handle:
            del LAUNCHED[pid]


def child_exited(process):
    with LAUNCHED_LOCK:
        if getattr(process, "returncode", None) is not None:
            forget_launched(process.pid, process)
            return True
        if id(process) in REAPING:
            return False
        if process.poll() is not None:
            forget_launched(process.pid, process)
            return True
        return False


def wait_launched(pid, handle, timeout):
    """Wait outside LAUNCHED_LOCK while blocking concurrent poll() TOCTOU."""
    key = id(handle)
    with LAUNCHED_LOCK:
        if getattr(handle, "returncode", None) is not None:
            forget_launched(pid, handle)
            return handle.returncode
        REAPING[key] = REAPING.get(key, 0) + 1
    try:
        return handle.wait(timeout=timeout)
    finally:
        with LAUNCHED_LOCK:
            remaining = REAPING.get(key, 0) - 1
            if remaining > 0:
                REAPING[key] = remaining
            else:
                REAPING.pop(key, None)
            if getattr(handle, "returncode", None) is not None:
                forget_launched(pid, handle)


def signal_unreaped_group(process, sig):
    """Signal process's session group only while the leader stays unreaped."""
    with LAUNCHED_LOCK:
        if id(process) in REAPING:
            return False
        if getattr(process, "returncode", None) is not None or process.poll() is not None:
            forget_launched(process.pid, process)
            return False
        signal_group(process.pid, sig)
        return True


def reap_launched(pid, generation=None):
    """Once exit is established, reap our child (if it is one) and forget it.

    Its last threads may still be exiting (Linux shows a zombie leader before
    the process can be reaped), so wait briefly. Unreaped, the handle stays
    for a later observation to reap.
    """
    with LAUNCHED_LOCK:
        launched = LAUNCHED.get(pid) if valid_pid(pid) else None
    if launched is not None:
        recorded = getattr(launched, "_cat_cafe_generation", None)
        if recorded is not None and (type(generation) is not str or generation != recorded):
            return
        with contextlib.suppress(subprocess.TimeoutExpired):
            wait_launched(pid, launched, timeout=5)


def alive(pid, generation=_UNSET):
    if not valid_pid(pid):
        return False
    with LAUNCHED_LOCK:
        launched = LAUNCHED.get(pid)
        if launched is not None:
            recorded = getattr(launched, "_cat_cafe_generation", None)
            reaping = id(launched) in REAPING
            if getattr(launched, "returncode", None) is not None:
                forget_launched(pid, launched)
                # Manager-launched handles always carry _cat_cafe_generation;
                # once reaped, never vouch for an untagged or other-generation query.
                if recorded is None or (type(generation) is str and generation == recorded):
                    return False
            elif not reaping:
                same_gen = (recorded is None or generation is _UNSET or
                            (type(generation) is str and generation == recorded))
                if same_gen and launched.poll() is not None:
                    # Reaped just now from unreaped state under LAUNCHED_LOCK
                    # with no concurrent wait_launched: the OS could not have
                    # reused the PID while our child remained unreaped.
                    forget_launched(pid, launched)
                    return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def linux_stat(pid):
    """The fields after the command name, parsed from bytes: a process may name
    itself anything, so the name is never decoded."""
    raw = (Path("/proc") / str(pid) / "stat").read_bytes()
    prefix, sep, suffix = raw.rpartition(b")")
    fields = suffix.decode("ascii").split()
    if not sep or int(prefix.split(b" ", 1)[0]) != pid or len(fields) < 20:
        raise ValueError("invalid procfs process observation")
    num_threads = int(fields[17])
    if num_threads < 0:
        raise ValueError("invalid procfs process observation")
    return {"state": fields[0], "pgid": int(fields[2]), "num_threads": num_threads,
            "start_ticks": fields[19]}


def generation_key(boot, ticks):
    """Admit the canonical Linux generation representation before comparison."""
    if (type(boot) is not str or not boot or boot != boot.strip() or
            "\x00" in boot or _has_surrogate_pair(boot) or
            type(ticks) is not str or not ticks.isascii() or not ticks.isdecimal() or
            len(ticks) > 20 or (len(ticks) > 1 and ticks.startswith("0")) or
            int(ticks) > 2**64 - 1):
        return None
    return boot, ticks


def linux_generation(pid, *, strict=False):
    """Generation is available without observing the process's exe or cwd."""
    if not valid_pid(pid):
        return None
    try:
        ticks = linux_stat(pid)["start_ticks"]
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return None
    except (OSError, ValueError, IndexError) as exc:
        if strict:
            raise ServerError("process generation inspection failed; retain record") from exc
        return None
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except (OSError, UnicodeDecodeError) as exc:
        if strict:
            raise ServerError("process generation inspection failed; retain record") from exc
        return None
    key = generation_key(boot, ticks)
    if key is None and strict:
        raise ServerError("process generation inspection failed; retain record")
    return key


def darwin_start_key(value):
    """Admit an LC_ALL=C TZ=UTC0 `ps -o lstart=` timestamp (valid Gregorian date
    and weekday, no trailing newline) and normalize spacing."""
    if type(value) is not str or not DARWIN_LSTART.fullmatch(value):
        return None
    normalized = " ".join(value.split())
    weekday, mon, day, _, year = normalized.split(" ")
    try:
        parsed = datetime.date(int(year), DARWIN_MONTHS[mon], int(day))
    except ValueError:
        return None
    if parsed.weekday() != DARWIN_WEEKDAYS[weekday]:
        return None
    return normalized


def process_liveness(pid, generation=_UNSET):
    """A failed inspection is not evidence of exit."""
    if not valid_pid(pid):
        return "unknown"
    try:
        if not alive(pid, generation):
            return "stopped"
        threads = None
        if sys.platform == "linux":
            try:
                info = linux_stat(pid)
                state = info["state"]
                threads = info.get("num_threads")
            except (OSError, ValueError, IndexError, KeyError, TypeError):
                state = ""
        else:
            done = ps(pid, "stat")
            state = done.stdout.strip() if done.returncode == 0 else ""
        if state.startswith(("Z", "X", "x")):
            if sys.platform == "linux":
                if type(threads) is int and 0 <= threads <= 1:
                    return "stopped"
                if type(threads) is int and threads > 1:
                    return "running"
                return "unknown" if alive(pid, generation) else "stopped"
            return "stopped"
        if state and state[0] in "RSDTtIUWLPK":
            return "running"
        return "unknown" if alive(pid, generation) else "stopped"
    except OSError:
        return "unknown"


_DEFAULT_PROCESS_LIVENESS = process_liveness


def observe_liveness(pid, generation=_UNSET):
    if process_liveness is _DEFAULT_PROCESS_LIVENESS:
        return process_liveness(pid, generation)
    return process_liveness(pid)


def process_identity(pid, generation=_UNSET):
    """Observe one generation and the additional ownership witness."""
    if not valid_pid(pid) or not alive(pid, generation):
        return None
    if sys.platform == "linux":
        try:
            proc = Path("/proc") / str(pid)
            before = linux_stat(pid)
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            exe = os.readlink(proc / "exe")
            cwd = os.readlink(proc / "cwd")
            command = [os.fsdecode(arg) for arg in (proc / "cmdline").read_bytes().split(b"\0")[:-1]]
            after = linux_stat(pid)
            if (before["start_ticks"] != after["start_ticks"] or before["pgid"] != after["pgid"] or
                    after["state"] in ("Z", "X", "x") or not command):
                return None
            return {"pgid": after["pgid"], "boot": boot, "start_ticks": after["start_ticks"],
                    "exe": exe, "cwd": cwd, "command": command}
        except (OSError, ValueError, IndexError):
            return None
    try:
        done = ps(pid, "pgid", "lstart", "command")
    except OSError:
        return None
    parts = done.stdout.rstrip("\n").lstrip().split(maxsplit=6)
    if done.returncode or len(parts) != 7 or not parts[0].isdigit():
        return None  # an unreadable observation is not evidence
    started = darwin_start_key(" ".join(parts[1:6]))
    if started is None:
        return None
    return {"pgid": int(parts[0]), "started": started, "command": parts[6]}


_DEFAULT_PROCESS_IDENTITY = process_identity


def observe_identity(pid, generation=_UNSET):
    if process_identity is _DEFAULT_PROCESS_IDENTITY:
        return process_identity(pid, generation)
    return process_identity(pid)


def same_process(current, witness):
    if not (_exact_dict(current) and _exact_dict(witness) and
            _exact_witness_value(current) and _exact_witness_value(witness)):
        return False
    if sys.platform == "linux":
        # The generation (boot, start ticks) with cwd and argv identifies the
        # process; the executable path is provenance only, since moving,
        # replacing or deleting the cached binary changes it in procfs.
        current = {k: v for k, v in current.items() if k not in ("started", "exe")}
        witness = {k: v for k, v in witness.items() if k not in ("started", "exe")}
    else:
        cur_start = darwin_start_key(current.get("started"))
        wit_start = darwin_start_key(witness.get("started"))
        if cur_start is None or wit_start is None:
            return False
        current = {**current, "started": cur_start}
        witness = {**witness, "started": wit_start}
    return current == witness


def recorded_generation(state, witness=None):
    if not _exact_dict(state):
        return None
    domain = state.get("domain")
    witness = state.get("process") if witness is None else witness
    if not _same_platform_domain(domain, "linux") or not _exact_dict(witness):
        return None
    key = generation_key(witness.get("boot"), witness.get("start_ticks"))
    return key if key is not None and key[0] == domain["boot"] else None


def generation_relation(state, *, strict=False):
    """Compare only admitted generation keys from the same observation domain."""
    if sys.platform != "linux" or not in_process_domain(state, strict=strict):
        return "unknown"
    recorded = recorded_generation(state)
    if recorded is None:
        return "unknown"
    if not valid_pid(state.get("pid")):
        return "unknown"
    current = linux_generation(state["pid"], strict=True) if strict else linux_generation(state["pid"])
    if type(current) is not tuple or len(current) != 2:
        if strict and current is not None:
            raise ServerError("process generation inspection failed; retain record")
        return "unknown"
    observed = generation_key(*current)
    if observed is None:
        if strict:
            raise ServerError("process generation inspection failed; retain record")
        return "unknown"
    if observed[0] != recorded[0]:
        return "unknown"
    return "same" if observed == recorded else "different"


def complete_process_witness(state, witness):
    if not _exact_dict(state):
        return False
    pid = state.get("pid")
    if (not valid_pid(pid) or not _exact_dict(witness) or not _exact_witness_value(witness) or
            type(witness.get("pgid")) is not int or witness["pgid"] != pid):
        return False
    if sys.platform == "linux":
        command = witness.get("command")
        data_dir = state.get("data_dir")
        exe = witness.get("exe")
        cwd = witness.get("cwd")
        return (recorded_generation(state, witness) is not None and
                type(exe) is str and "\x00" not in exe and Path(exe).is_absolute() and
                type(cwd) is str and "\x00" not in cwd and type(data_dir) is str and cwd == data_dir and
                type(command) is list and bool(command) and type(command[0]) is str and bool(command[0]) and
                all(type(arg) is str and "\x00" not in arg for arg in command))
    cmd = witness.get("command")
    return (darwin_start_key(witness.get("started")) is not None and
            type(cmd) is str and bool(cmd.strip()) and "\x00" not in cmd)


def ours(state):
    if not _exact_dict(state):
        return False
    witness = state.get("process")
    if (unsettled_mark(state) or not same_domain(state) or
            record_phase(state) not in ("starting", "running", "stopping") or
            not complete_process_witness(state, witness)):
        return False
    current = observe_identity(state["pid"], state.get("generation"))
    return (complete_process_witness(state, current) and
            same_process(current, witness))


def _darwin_sysctl():
    global _DARWIN_SYSCTL
    if _DARWIN_SYSCTL is None:
        libc = ctypes.CDLL(None, use_errno=True)
        fn = libc.sysctl
        fn.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p,
                       ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t]
        fn.restype = ctypes.c_int
        _DARWIN_SYSCTL = fn
    return _DARWIN_SYSCTL


def darwin_process_environ(pid, *, strict=False):
    """Read exact NUL-delimited envp entries on macOS via CTL_KERN/KERN_PROCARGS2.

    Unlike `ps -wwE`, this skips exec_path, its pointer-aligned NUL padding,
    and argc argv entries, so command-line arguments and space-separated words
    inside unrelated variables never match. XNU places apple[] vectors directly
    after envp without an empty-string terminator; those kernel-fixed keys never
    match LAUNCH_ENV. Retries short or truncated buffers and returns None when
    the process exited or its environment is unreadable (raising ServerError
    under strict=True when inspection fails).
    """
    if not valid_pid(pid):
        return None
    if not _HOST_IS_DARWIN:
        if strict:
            raise ServerError("process inspection failed; retain record")
        return None
    try:
        sysctl = _darwin_sysctl()
    except (OSError, AttributeError) as exc:
        if strict:
            raise ServerError("process inspection failed; retain record") from exc
        return None
    mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN=1, KERN_PROCARGS2=49
    unreadable = (errno.ESRCH, errno.EPERM, errno.EACCES, errno.EINVAL)
    align = ctypes.sizeof(ctypes.c_void_p)
    for attempt in range(4):
        size = ctypes.c_size_t(0)
        ctypes.set_errno(0)
        if sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0:
            err = ctypes.get_errno()
            if err in unreadable:
                return None
            if strict:
                raise ServerError("process inspection failed; retain record")
            return None
        if size.value < 4:
            continue
        buf_len = size.value + (1024 << attempt)
        buf = ctypes.create_string_buffer(buf_len)
        out_size = ctypes.c_size_t(buf_len)
        ctypes.set_errno(0)
        if sysctl(mib, 3, buf, ctypes.byref(out_size), None, 0) != 0:
            err = ctypes.get_errno()
            if err == errno.ENOMEM:
                continue
            if err in unreadable:
                return None
            if strict:
                raise ServerError("process inspection failed; retain record")
            return None
        # XNU returns 0 with out_size == buf_len (rather than ENOMEM) when a
        # buffer is too small, zero-filling or truncating the payload.
        if out_size.value >= buf_len:
            continue
        raw = buf.raw[:out_size.value]
        if len(raw) < 4:
            continue
        argc = struct.unpack_from("i", raw, 0)[0]
        if argc < 0:
            continue
        pos = raw.find(b"\0", 4)
        if pos <= 4:
            continue
        # XNU aligns argv[0] to sizeof(void *) bytes after exec_path plus its
        # NUL terminator; scanning past all NULs would drop empty argv[0] = "".
        padded = 4 + (((pos - 4) + 1 + align - 1) & ~(align - 1))
        if padded > len(raw) or raw[pos:padded] != b"\0" * (padded - pos):
            continue
        pos = padded
        truncated = False
        for _ in range(argc):
            nul = raw.find(b"\0", pos)
            if nul < 0:
                truncated = True
                break
            pos = nul + 1
        if truncated:
            continue
        entries = []
        while pos < len(raw):
            nul = raw.find(b"\0", pos)
            if nul < 0:
                truncated = True
                break
            entry = raw[pos:nul]
            pos = nul + 1
            if not entry:
                continue
            entries.append(entry)
        if truncated:
            continue
        return entries
    if strict:
        raise ServerError("process inspection failed; retain record")
    return None


def _launch_token_bytes(generation, *, strict=False):
    if type(generation) is not str or "\x00" in generation or _has_surrogate_pair(generation):
        if strict:
            raise ServerError("process inspection failed; retain record")
        return None
    try:
        return os.fsencode(f"{LAUNCH_ENV}={generation}")
    except (UnicodeEncodeError, ValueError) as exc:
        if strict:
            raise ServerError("process inspection failed; retain record") from exc
        return None


def launch_token_carriers(generation, *, strict=False):
    """PIDs of visible processes whose environment carries this launch's generation."""
    token_bytes = _launch_token_bytes(generation, strict=strict)
    if token_bytes is None:
        return []
    if sys.platform == "linux":
        found = []
        try:
            entries = list(Path("/proc").iterdir())
        except OSError as exc:
            if strict:
                raise ServerError("process inspection failed; retain record") from exc
            return []
        for entry in entries:
            if entry.name.isdigit():
                try:
                    if token_bytes in (entry / "environ").read_bytes().split(b"\0"):
                        found.append(int(entry.name))
                except (FileNotFoundError, ProcessLookupError, PermissionError):
                    continue
                except OSError as exc:
                    if strict:
                        raise ServerError("process inspection failed; retain record") from exc
                    continue
        return found
    try:
        done = run_ps(["-A", "-o", "pid="])
    except OSError as exc:
        if strict:
            raise ServerError("process inspection failed; retain record") from exc
        return []
    if done.returncode != 0:
        if strict:
            raise ServerError("process inspection failed; retain record")
        return []
    found = []
    for line in done.stdout.splitlines():
        text = line.strip()
        if text.isdigit():
            pid = int(text)
            if valid_pid(pid):
                env = darwin_process_environ(pid, strict=strict)
                if env is not None and token_bytes in env:
                    found.append(pid)
    return found


def interrupted_launch_witness(state):
    """Find and witness a launch that start left before recording its witness.

    However early start was interrupted after spawning (with or without a
    recorded PID or Linux generation), the launch is the session leader
    whose environment carries this launch's generation, a 128-bit token
    only its own processes inherit, running this launch's binary (argv's
    last element: the launch passes no arguments), in this data directory
    on Linux, and of any recorded generation. Returns (pid, witness):
    exactly what start would have recorded. Absence proves nothing: a child
    between fork and exec does not carry the token yet.
    """
    generation, binary = (state.get("generation"), state.get("binary")) if _exact_dict(state) else (None, None)
    if (not _exact_dict(state) or unsettled_mark(state) or not same_domain(state) or record_phase(state) != "starting" or
            type(generation) is not str or not generation.strip() or
            type(binary) is not str or not binary.strip() or "\x00" in binary or
            not Path(binary).is_absolute() or "pid" not in state or
            complete_process_witness(state, state.get("process"))):
        return None
    pid = state["pid"]
    has_process = "process" in state
    recorded = None
    if pid is None:
        if has_process:
            return None
        candidates = launch_token_carriers(generation)
    elif valid_pid(pid):
        if has_process:
            proc = state["process"]
            if (sys.platform != "linux" or not _exact_dict(proc) or
                    set(proc) != {"boot", "start_ticks"}):
                return None
            recorded = recorded_generation(state, proc)
            if recorded is None:
                return None
        candidates = [pid]
    else:
        return None
    escaped = None
    if sys.platform != "linux":
        try:
            escaped = ps_escape(binary)
        except UnicodeEncodeError:
            return None
    found = []
    for candidate in candidates:
        trial = {**state, "pid": candidate}
        current = observe_identity(candidate, generation)
        if not complete_process_witness(trial, current):
            continue  # also requires a session leader (pgid == pid)
        command = current["command"]
        if not (command[-1] == binary if type(command) is list else
                (command == escaped or command.endswith(" " + escaped))):
            continue
        if sys.platform == "linux" and recorded is not None and recorded_generation(trial, current) != recorded:
            continue
        if carries_launch(candidate, generation):
            found.append((candidate, current))
    return found[0] if len(found) == 1 else None


def superseded(state):
    """A different admitted generation in the same domain establishes exit."""
    if not _exact_dict(state):
        return False
    if sys.platform == "darwin":
        # A process's start time never changes: another lstart for the
        # recorded PID (read with LC_ALL=C TZ=UTC0) means the original exited.
        witness = state.get("process")
        if not in_process_domain(state) or not complete_process_witness(state, witness):
            return False
        recorded = darwin_start_key(witness.get("started"))
        if recorded is None:
            return False
        current = observe_identity(state["pid"], state.get("generation"))
        observed = darwin_start_key(current.get("started")) if _exact_dict(current) else None
        return observed is not None and observed != recorded
    return generation_relation(state) == "different"


def record_phase(state):
    """A record's phase: one reading everywhere (a record from before phases
    were recorded is running)."""
    phase = state.get("phase", "running") if _exact_dict(state) else None
    return phase if type(phase) is str else None


def unsettled_mark(state):
    """Whether a record carries the unsettled mark settle_record writes."""
    return _exact_dict(state) and _exact_dict(state.get("unsettled"))


def is_reserving_intent(state):
    """Whether state is an admissible pre-launch reserving intent (never unsettled)."""
    if unsettled_mark(state) or record_phase(state) != "reserving":
        return False
    owner = {k: state.get(k) for k in ("data_dir", "generation", "store_id")}
    return ("pid" in state and state.get("pid") is None and "process" not in state and
            valid_reservation_owner(owner) and reservation_identified(state) and
            valid_ports(state.get("ports")))


def ownership(state):
    """Classify recorded evidence, not merely the current occupant of a PID."""
    if unsettled_mark(state):
        # Marked only once its leader's exit was established (settle_record):
        # stopped, whoever holds the PID now. Its group is re-examined on
        # retirement, never signalled without the generation's proof.
        return "stopped"
    if not same_domain(state):
        return "unknown"
    pid = state.get("pid")
    phase = record_phase(state)
    if phase == "reserving":
        # Only an admissible pre-launch intent establishes non-launch.
        return "stopped" if is_reserving_intent(state) else "unknown"
    if phase not in ("starting", "running", "stopping"):
        return "unknown"
    if phase == "starting" and (found := interrupted_launch_witness(state)) is not None:
        state["pid"], state["process"] = found  # the caller acts on the completed witness
        return "owned"
    if not valid_pid(pid):
        return "unknown"
    # A returned PID alone is spawn evidence, not the identity of the
    # original generation. Legacy or damaged witnesses remain reconcilable.
    if sys.platform == "linux":
        if recorded_generation(state) is None:
            return "unknown"
    elif not complete_process_witness(state, state.get("process")):
        return "unknown"
    observed = observe_liveness(pid, state.get("generation"))
    if observed == "stopped":
        return observed
    try:
        if superseded(state):
            return "stopped"
        if observed == "running" and ours(state):
            return "owned"
    except (OSError, ValueError, KeyError):
        pass
    return "stopped" if observe_liveness(pid, state.get("generation")) == "stopped" else "unknown"


def persist_witness(data, state):
    if not _exact_dict(state):
        return "unknown"
    before = (state.get("pid"), state.get("process"))
    observed = ownership(state)
    if observed == "owned" and (state.get("pid"), state.get("process")) != before:
        atomic_json(data / "server.json", state)
    return observed


def read_state(data):
    state = read_json_record(data / "server.json")
    if state is not None:
        if state.get("data_dir") != str(data):
            raise ServerError(f"lifecycle record {data / 'server.json'} does not identify this data directory")
        if "generation" in state and (type(state["generation"]) is not str or
                                      not state["generation"].strip()):
            raise ServerError(f"invalid lifecycle generation in {data / 'server.json'}")
    return state


def store_identity(data, create=False):
    store = data / "store"
    path = store / "identity.json"
    for target in (store, path):
        if target.is_symlink():
            raise ServerError(f"managed storage must not be a symlink: {safe_error_text(target)}")
    if create:
        store.mkdir(exist_ok=True, mode=0o700)
        for name in ("cat_cafe.db", "cat_cafe.db-wal", "cat_cafe.db-shm", "traces", "messages", "wasm-cache"):
            if (store / name).is_symlink():
                raise ServerError(f"managed storage path must not be a symlink: {safe_error_text(store / name)}")
        if not path.exists():
            atomic_json(path, {"store_id": secrets.token_hex(16)})
    for target in (store, path):
        if target.is_symlink():
            raise ServerError(f"managed storage must not be a symlink: {safe_error_text(target)}")
    # The strict record reader fails closed, naming the file, on any damage.
    record = read_json_record(path)
    if record is None:
        raise ServerError(f"managed storage identity {path} is unavailable")
    identity = record.get("store_id")
    if type(identity) is not str or len(identity) != 32 or any(c not in "0123456789abcdef" for c in identity):
        raise ServerError(f"invalid managed storage identity in {path}")
    return identity


def owned_launch_integrity(state, data):
    """Eagerly check launch metadata, reservation registry, and store identity
    so damaged files fail closed naming the affected file."""
    require_launch_metadata(state, data)
    return endpoints_reserved(state), store_identity(data)


def managed_source(data, url, expected=None, *, check_health=True):
    """Verify the cooperating manager's storage and process witness."""
    data = canonical_data_dir(data)
    if not existing_directory(data):
        raise ServerError("managed CAT Cafe data directory is unavailable")
    state = read_state(data)
    if not state or not ours(state):
        raise ServerError("managed CAT Cafe source is not established")
    reserved, identity = owned_launch_integrity(state, data)
    normalized_url = (url[:-1] if url.endswith("/") else url) if type(url) is str else None
    if (normalized_url is None or record_phase(state) != "running" or not reserved or
            endpoints(state)["url"] != normalized_url or
            identity != state["store_id"] or (check_health and not healthy(state))):
        raise ServerError("managed CAT Cafe source is not established")
    if expected is not None and (type(expected) is not str or state["store_id"] != expected):
        raise ServerError("managed CAT Cafe storage identity changed")
    return state["store_id"]


@contextlib.contextmanager
def managed_access(data, url, expected):
    """Share the realization lifetime with other requests, exclude mutation."""

    data = canonical_data_dir(data)
    if not existing_directory(data):
        raise ServerError("managed CAT Cafe data directory is unavailable")
    if not has_lifecycle_files(data):
        raise ServerError("managed CAT Cafe source is not established")
    with lifecycle_lock(data, shared=True):
        # The intended operation establishes responsiveness; health probes
        # are for status/start, not a premise of every domain request.
        managed_source(data, url, expected, check_health=False)
        yield


def port_free(port):
    """Free: bindable on loopback and, where that bind is not conclusive, no
    process accepting loopback connections.

    The bind uses SO_REUSEADDR like the server's own listeners, so a port in
    TIME_WAIT after a stop is free. Linux refuses that bind while any listener
    holds the port, so it is conclusive there; a connect probe would only risk
    a self-connection (target in the ephemeral range) whose TIME_WAIT blocks
    binding the port for a minute. macOS lets the bind succeed beside a wildcard
    listener, so there a refused connection must establish that nothing listens.
    """
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    if sys.platform != "darwin":
        return True
    for _ in range(5):
        with socket.socket() as probe:
            probe.settimeout(1)
            try:
                probe.connect(("127.0.0.1", port))
            except ConnectionRefusedError:
                return True
            except OSError as exc:
                if exc.errno == errno.EINVAL:
                    continue  # macOS declined a self-connection; probe again
                return False
            return False
    return False


def tail(path, lines=20, limit=64 * 1024):
    """The log's last lines, reading only its last `limit` bytes."""
    try:
        with open(path, "rb") as log:
            log.seek(max(0, log.seek(0, os.SEEK_END) - limit))
            return "\n".join(log.read().decode(errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def provider_credentials():
    keys = {}
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        val = os.getenv(key)
        if val is not None and val != "":
            if not val.strip():
                raise ServerError(f"{key} must not be whitespace-only")
            keys[key] = val
    if not keys:
        raise ServerError("--enable-providers requires explicit provider credentials")
    return keys


def local_environment(data, binary, ports, providers=False):
    if type(providers) is not bool:
        raise ServerError("providers must be a boolean")
    # Ambient DB/plugin/collector configuration and credentials are not
    # authority. Select the entire local profile explicitly.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "TMP", "TEMP",
                                     "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR")
           if k in os.environ}
    store = data / "store"
    env.update({"CAT_HTTP_ENDPOINT": f"127.0.0.1:{ports['http']}",
                "CAT_OTLP_GRPC_ENDPOINT": f"127.0.0.1:{ports['otlp_grpc']}",
                "CAT_OTLP_HTTP_ENDPOINT": f"127.0.0.1:{ports['otlp_http']}",
                "CAT_HEALTH_ENDPOINT": f"127.0.0.1:{ports['health']}",
                "DATA_DIR": str(store), "TRACE_DATA_DIR": str(store / "traces"),
                "DB_DRIVER": "sqlite", "DB_DSN": str(store / "cat_cafe.db"),
                "CAT_PLUGIN_DIR": str(binary.parent),
                "CAT_WASM_CACHE_DIR": str(store / "wasm-cache"),
                "CAT_ONLINE_EVALS": "false", "NO_PROXY": "127.0.0.1,localhost,::1",
                "no_proxy": "127.0.0.1,localhost,::1"})
    if providers:
        env.update(provider_credentials())
    return env


def _validate_launch_environment(archive):
    """Validate platform/XDG/domain prerequisites before mutating launch state."""
    if archive is None:
        target()
    cache_home()
    state_home()
    domain = observation_domain()
    return domain, endpoint_directory(domain)


def start(data, ports, archive=None, timeout=60, providers=False, *, admission_timeout=ADMISSION_TIMEOUT):
    if not valid_ports(ports):
        raise ServerError("choose four distinct nonzero TCP ports")
    ports = dict(ports)
    if type(providers) is not bool:
        raise ServerError("providers must be a boolean")
    archive_path = None
    if archive is not None:
        archive_path = resolve_explicit_archive(archive)
        system, machine = target()
        name = f"catcafe_{VERSION[1:]}_{system}_{machine}.tar.gz"
        verify_explicit_archive(archive_path, ARCHIVES[(system, machine)], name)
    validate_timeout(timeout, "startup timeout", low=0, high=600)
    admission_deadline(admission_timeout)
    data = canonical_data_dir(data)
    if any(ch in str(data) for ch in ("?", "#", "\n", "\r")):
        raise ServerError("data directory has an ambiguous SQLite path")
    if not existing_directory(data) or not has_lifecycle_files(data):
        if providers:
            provider_credentials()
        _validate_launch_environment(archive_path)
    data.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Never change the permissions of a directory the caller already had
    # (it may be shared); require it to be private instead.
    if data.stat().st_mode & 0o077:
        raise ServerError(f"data directory {data} is accessible to other users; "
                          "choose a private dedicated directory (chmod 700)")
    with lifecycle_lock(data, timeout=admission_timeout):
        return start_locked(data, ports, archive_path, timeout, providers,
                            admission_timeout=admission_timeout)


def start_locked(data, ports, archive, timeout, providers, *, admission_timeout=ADMISSION_TIMEOUT):
    if not valid_ports(ports):
        raise ServerError("choose four distinct nonzero TCP ports")
    ports = dict(ports)
    state = read_state(data)
    retired_predecessor = False
    if state:
        observed = persist_witness(data, state)
        if observed == "owned":
            reserved, identity = owned_launch_integrity(state, data)
            if (state["version"] != VERSION or state["ports"] != ports or
                    state.get("provider_enabled") != providers):
                raise ServerError("server already runs with different configuration; stop it first")
            phase = record_phase(state)
            ready = (phase in ("starting", "running") and reserved and
                     identity == state["store_id"] and healthy(state))
            if phase == "starting" and ready and ours(state):
                # An interrupted launch whose witness ownership re-derived:
                # finish what that start would have recorded without double-probing.
                state["phase"] = "running"
                atomic_json(data / "server.json", state)
                return {**describe(state), "already_running": True}
            if phase == "running" and ready:
                return {**describe(state), "already_running": True}
            raise ServerError("owned server is unhealthy or storage changed; inspect before restart")
        if observed != "stopped":
            raise ServerError("server ownership is unknown; do not overwrite the launch record")
        if providers:
            provider_credentials()
        domain, ep_dir = _validate_launch_environment(archive)
        unsettled = retire_launch(data, state, admission_timeout=admission_timeout,
                                  pre_signalled=False)  # its plugins may outlive a leader that died on its own
        if unsettled:
            raise ServerError("the previous launch's process group is unsettled (members may still run); "
                              "its record and endpoint reservation are kept. Once they have ended, retire "
                              f"it with reconcile --expected-record {unsettled['record_sha256']}")
        retired_predecessor = True
    else:
        if providers:
            provider_credentials()
        domain, ep_dir = _validate_launch_environment(archive)
    try:
        binary = (install(archive, admission_timeout=admission_timeout)
                  if admission_timeout != ADMISSION_TIMEOUT else install(archive)).resolve()
    except Busy as exc:
        if retired_predecessor:
            raise ServerError(str(exc)) from exc
        raise
    identity = store_identity(data, create=True)
    env = local_environment(data, binary, ports, providers)
    log_path = data / "server.log"
    state = {"pid": None, "version": VERSION, "binary": str(binary), "ports": dict(ports),
             "data_dir": str(data), "log": str(log_path), "store_id": identity,
             "provider_enabled": providers, "generation": secrets.token_hex(16),
             "domain": domain, "endpoint_directory": str(ep_dir),
             "phase": "reserving"}
    # Publish intent first, so an interrupted reservation is recoverable.
    # The reserving phase cannot have launched. Starting without a PID is
    # ambiguous and keeps the reservation until explicit reconciliation.
    atomic_json(data / "server.json", state)
    process = None
    refused = False
    spawn_uncertain = False
    try:
        try:
            if admission_timeout != ADMISSION_TIMEOUT:
                reserve_endpoints(state, admission_timeout=admission_timeout)
            else:
                reserve_endpoints(state)
        except Busy as exc:
            refused = True  # raised before writing: nothing was reserved
            if retired_predecessor:
                raise ServerError(str(exc)) from exc
            raise
        except ServerError:
            refused = True  # raised before writing: nothing was reserved
            raise
        busy = [f"{label}={port}" for label, port in ports.items() if not port_free(port)]
        if busy:
            raise ServerError("ports in use on 127.0.0.1: " + ", ".join(busy))
        state["phase"] = "starting"
        atomic_json(data / "server.json", state)
        fd = os.open(log_path, os.O_CREAT | os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "ab") as log:
            try:
                process = subprocess.Popen([str(binary)], cwd=data, stdin=subprocess.DEVNULL,
                                           env={**env, LAUNCH_ENV: state["generation"]},
                                           stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            except (OSError, ValueError, TypeError, subprocess.SubprocessError):
                # Rejected before forking, or fork/exec failed (Popen reaps a
                # failed exec): no server runs.
                raise
            except BaseException:
                spawn_uncertain = True  # interrupted, perhaps after the fork
                raise
        state["pid"] = process.pid
        register_launched(process, state["generation"])
        deadline = time.monotonic() + timeout
        # Retain the successful spawn before attempting its interpretation.
        # A bare PID is deliberately not an ownership or exit witness.
        atomic_json(data / "server.json", state)
        # Linux may not have published argv when Popen returns. Retry the
        # stronger witness without discarding the already retained evidence.
        while True:
            if not same_domain(state):
                raise ServerError("launch observation domain changed")
            if sys.platform == "linux" and recorded_generation(state) is None and not child_exited(process):
                key = linux_generation(process.pid)
                if key is not None and key[0] == domain["boot"] and not child_exited(process):
                    state["process"] = {"boot": key[0], "start_ticks": key[1]}
                    atomic_json(data / "server.json", state)
            candidate = observe_identity(process.pid, state["generation"])
            if child_exited(process):
                raise ServerError(f"CAT Cafe exited with status {process.returncode}:\n" + tail(log_path))
            if complete_process_witness(state, candidate):
                prior = recorded_generation(state)
                if prior is not None and recorded_generation(state, candidate) != prior:
                    raise ServerError("launched process generation changed during witness acquisition")
                state["process"] = candidate
                atomic_json(data / "server.json", state)
                break
            if time.monotonic() >= deadline:
                raise ServerError("cannot establish identity of launched server")
            time.sleep(0.05)
        while time.monotonic() < deadline:
            if child_exited(process):
                raise ServerError(f"CAT Cafe exited with status {process.returncode}:\n" + tail(log_path))
            if healthy(state) and ours(state):
                state["phase"] = "running"
                atomic_json(data / "server.json", state)
                return describe(state)
            time.sleep(0.25)
        raise ServerError(f"CAT Cafe did not become healthy within {timeout}s:\n" + tail(log_path))
    except BaseException as failure:
        # Clean up the child we actually own, not another invocation's PID.
        # If cleanup fails the launch record remains for reconciliation, and
        # the error reports both the cleanup failure and the original one.
        if spawn_uncertain:
            # A child may run without a recorded PID: the starting intent is
            # uncertain, so keep it and the reservation for reconciliation.
            raise ServerError("launch interrupted while spawning; a server may be running: launch "
                              f"record and reservation retained ({type(failure).__name__})") from failure
        try:
            if process is not None:
                state["pid"] = process.pid
                register_launched(process, state["generation"])
                try:
                    # Signal under LAUNCHED_LOCK while the unreaped leader still pins pgid == pid.
                    if signal_unreaped_group(process, signal.SIGTERM):
                        try:
                            wait_launched(process.pid, process, timeout=10)
                        except subprocess.TimeoutExpired:
                            if signal_unreaped_group(process, signal.SIGKILL):
                                wait_launched(process.pid, process, timeout=10)
                finally:
                    # Reaped by its own Popen: drop the handle at once, so it can
                    # never vouch for a later holder of the PID. Unreaped (cleanup
                    # failed), it stays, so a later stop here still reaps it.
                    if getattr(process, "returncode", None) is not None:
                        forget_launched(process.pid, process)
                if getattr(process, "returncode", None) is None:
                    raise ServerError("launched process exit not established (possibly being reaped concurrently)")
            # Whatever survives the leader (it may have crashed after spawning
            # a plugin), where the group is provably the launch's.
            unsettled = retire_launch(data, state, release=not refused,
                                      admission_timeout=admission_timeout, pre_signalled=True)
        except Exception as cleanup:
            raise ServerError(f"launch cleanup failed ({cleanup}); launch record retained; "
                              f"launch failed first: {failure}") from failure
        if unsettled and isinstance(failure, Exception):
            raise ServerError(f"{failure}\nIts process group is unsettled (members may still run); its record "
                              "and endpoint reservation are kept. Once they have ended, retire it with "
                              f"reconcile --expected-record {unsettled['record_sha256']}") from failure
        raise


def signal_owned(state, sig):
    if not ours(state):
        raise ServerError("process ownership changed; refusing signal")
    pid = state["pid"]
    if pidfd_signal(state, pid, sig):
        return
    # macOS lacks pidfds, and an older kernel or a seccomp profile may refuse
    # them at runtime: use the generation witness immediately before
    # signalling the leader. This is not an atomic OS capability against
    # adversarial PID reuse.
    if not ours(state):
        raise ServerError("process ownership changed; refusing signal")
    os.kill(pid, sig)


def signal_group(pgid, sig):
    """Signal a process group; callers establish that it is the launch's."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, sig)


# Every launched process inherits this launch's generation in its environment.
LAUNCH_ENV = "CAT_CAFE_SKILL_GENERATION"


def group_members(pgid):
    """PIDs of the visible processes whose process group is pgid."""
    if sys.platform == "linux":
        members = []
        for entry in Path("/proc").iterdir():
            if entry.name.isdigit():
                try:
                    if linux_stat(int(entry.name))["pgid"] == pgid:
                        members.append(int(entry.name))
                except (FileNotFoundError, ProcessLookupError):
                    continue  # exited during the scan
                except PermissionError:
                    continue  # another user's (hidepid): never this user's launch
                except (OSError, ValueError, IndexError) as exc:
                    raise ServerError("process group inspection failed; retain record") from exc
        return members
    done = run_ps(["-A", "-o", "pid=,pgid="])
    if done.returncode != 0:
        # A failed inspection is not an empty group: the caller keeps the record.
        raise ServerError("process group inspection failed; retain record")
    members = []
    for line in done.stdout.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1] == str(pgid) and fields[0].isdigit():
            members.append(int(fields[0]))
    return members


def carries_launch(pid, generation, *, strict=False):
    """Whether a process's environment, read, carries this launch's
    generation. Anything else (gone, unreadable, without it) proves nothing;
    with strict=True, inspection failures raise ServerError instead of False."""
    token_bytes = _launch_token_bytes(generation, strict=strict)
    if token_bytes is None:
        return False
    if sys.platform == "linux":
        try:
            return token_bytes in (Path("/proc") / str(pid) / "environ").read_bytes().split(b"\0")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            return False
        except OSError as exc:
            if strict:
                raise ServerError("process inspection failed; retain record") from exc
            return False
    env = darwin_process_environ(pid, strict=strict)
    return env is not None and token_bytes in env


def _state_superseded(state):
    try:
        return superseded(state)
    except (OSError, ValueError, KeyError):
        return False


def launch_remnants_unsettled(state):
    """Non-signalling observation sharing end_launch_group()'s settlement rule."""
    if not _exact_dict(state):
        return True
    if unsettled_mark(state):
        return True
    if is_reserving_intent(state):
        return False
    if record_phase(state) == "reserving":
        return True
    pgid, generation = state.get("pid"), state.get("generation")
    has_gen = type(generation) is str and bool(generation.strip())
    if not has_gen and "endpoint_directory" in state:
        return True
    if not valid_pid(pgid):
        return False
    try:
        if not in_process_domain(state, strict=True):
            return True
        if not _state_superseded(state) and live_members(pgid, generation if has_gen else None):
            return True
        return bool(launch_token_carriers(generation, strict=True)) if has_gen else False
    except (OSError, ServerError):
        return True


def _end_launch_group_status(state):
    """Return (settled, signalled) for end_launch_group()."""
    if not _exact_dict(state):
        return False, False
    if is_reserving_intent(state):
        return True, False
    marked = unsettled_mark(state)
    if record_phase(state) == "reserving" and not marked:
        return False, False
    pgid, generation = state.get("pid"), state.get("generation")
    has_gen = type(generation) is str and bool(generation.strip())
    if not has_gen and ("endpoint_directory" in state or (marked and not valid_pid(pgid))):
        return False, False
    if not valid_pid(pgid) and not marked:
        return True, False  # no launched group
    signalled = False
    try:
        if not in_process_domain(state, strict=True):
            return False, False  # unobservable here: keep the generation
        if valid_pid(pgid) and not _state_superseded(state):
            members = live_members(pgid, generation if has_gen else None)
            if members:
                if not has_gen or not any(carries_launch(member, generation) for member in members):
                    # Without a generation (or a member carrying it), nothing proves
                    # ownership to SIGKILL. Members that exited while being read prove
                    # nothing: unsettled only while unproven members still live.
                    if not has_gen or live_members(pgid, generation):
                        return False, False
                else:
                    signalled = True
                    signal_group(pgid, signal.SIGKILL)
                    deadline = time.monotonic() + 2
                    while live_members(pgid, generation):
                        if time.monotonic() >= deadline:
                            return False, True
                        time.sleep(0.05)
        return (not launch_token_carriers(generation, strict=True) if has_gen else True), signalled
    except (OSError, ServerError):
        return False, signalled


def end_launch_group(state):
    """Kill what remains of a launch's process group, where provably the
    launch's, and report whether the launch is settled.

    The launch made the server a session leader, so its group id is its PID.
    A member carrying the launch generation proves the group is the launch's
    (a group id is not reused while the group exists); every member is then
    the server's descendant, even one that dropped the variable, and the
    group is killed. Settled (True): no proven/unproven group member remains
    (group ended, another process holds the recorded PID, or proven group
    emptied after SIGKILL) AND no live detached process carries the launch's
    generation token. Unsettled (False): members remain that no proof covers,
    a detached generation carrier still runs, inspection failed, or members
    outlived SIGKILL. Signals remain strictly scoped to the proven pgid."""
    settled, _ = _end_launch_group_status(state)
    return settled


_DEFAULT_END_LAUNCH_GROUP = end_launch_group


def live_members(pgid, generation=_UNSET):
    """The group's members that have not exited (an unreaped zombie has)."""
    return [member for member in group_members(pgid) if observe_liveness(member, generation) != "stopped"]


def retire_launch(data, state, *, release=True, admission_timeout=ADMISSION_TIMEOUT,
                  pre_signalled=True):
    """The one retirement of an exited launch: end what remains of its group
    where provable, reap it, and, once the group is settled, release its
    endpoints and delete its record. Returns {} when settled, else the
    unsettled report."""
    if not _exact_dict(state):
        raise ServerError("invalid lifecycle record")
    if end_launch_group is _DEFAULT_END_LAUNCH_GROUP:
        settled, did_signal = _end_launch_group_status(state)
    else:
        settled = end_launch_group(state)
        did_signal = True
    if in_process_domain(state):
        try:
            is_superseded = superseded(state)
        except (OSError, ValueError, KeyError):
            is_superseded = False
        if not is_superseded:
            reap_launched(state.get("pid"), state.get("generation"))
    if release and settled:
        busy_as_error = pre_signalled or did_signal
        if admission_timeout != ADMISSION_TIMEOUT or not busy_as_error:
            release_endpoints(state, admission_timeout=admission_timeout,
                              busy_as_error=busy_as_error)
        else:
            release_endpoints(state)
    elif release and not unsettled_mark(state) and "endpoint_directory" in state:
        _endpoint_record_identity(state)
    return settle_record(data, state, settled)


def settle_record(data, state, settled):
    """Delete a settled launch's record. An unsettled launch's termination is
    not established, so its record (the generation that can prove and end its
    group) and its endpoint reservation stay: the record is marked, every later
    stop or start re-examines the group (and settles it once it ended), status
    reports it, and reconcile --expected-record retires it on attestation."""
    if not _exact_dict(state):
        raise ServerError("invalid lifecycle record")
    record = data / "server.json"
    if settled:
        record.unlink(missing_ok=True)
        return {}
    if unsettled_mark(state):
        return {"launch_group": "unsettled", **record_ref(state)}  # already marked
    marked = {**state, "unsettled": {
        "reason": "launch group not established ended",
        "at": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}}
    atomic_json(record, marked)
    return {"launch_group": "unsettled", **record_ref(marked)}


def pidfd_signal(state, pid, sig):
    """Signal through a pidfd; False when pidfds are unavailable here.

    Python exposes the calls by build headers, not by what the running kernel
    (pidfd_open needs Linux 5.3) or a seccomp profile allows.
    """
    if not (hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal")):
        return False
    try:
        fd = os.pidfd_open(pid)
    except OSError as exc:
        if exc.errno in (errno.ENOSYS, errno.EPERM):
            return False
        raise
    try:
        if not ours(state):
            raise ServerError("process ownership changed; refusing signal")
        signal.pidfd_send_signal(fd, sig)
    except OSError as exc:
        if exc.errno in (errno.ENOSYS, errno.EPERM):
            return False
        raise
    finally:
        os.close(fd)
    return True


def signal_if_owned(state, sig, deadline):
    """Deliver sig while the recorded process is provably ours; return without
    signalling only once its exit is established. While the recorded process
    remains (its generation or start time still at the PID) with its identity
    unreadable, or inspection cannot run at all, it is re-observed until the
    deadline, never taken as delivery; the deadline then fails with the record
    retained. Any other unestablished observation fails at once, record kept."""
    while True:
        try:
            signal_owned(state, sig)
            return
        except (ServerError, OSError) as exc:
            observed = shutdown_observation(state)
            if observed == "stopped":
                return
            if observed == "changed":
                raise
            if time.monotonic() >= deadline:
                raise ServerError(f"{signal.Signals(sig).name} not delivered before its deadline "
                                  "(ownership not re-witnessed, or the signal refused); retain record") from exc
        time.sleep(0.1)


def same_linux_generation(state, *, strict=False):
    """Enough evidence for continued observation, never authority to signal."""
    return generation_relation(state, strict=strict) == "same"


def await_shutdown(state, deadline):
    while True:
        observed = shutdown_observation(state)
        if observed == "stopped":
            return True
        if observed == "changed":
            raise ServerError("server ownership changed or is unknown during shutdown; retain record")
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)


def same_darwin_start(state, *, strict=False):
    """On macOS, the recorded process still runs (exiting) when its PID shows
    the recorded start time, even while its command is unreadable mid-exit.
    Enough for continued observation, never authority to signal."""
    if not _exact_dict(state):
        return False
    witness = state.get("process")
    if (sys.platform != "darwin" or not in_process_domain(state, strict=strict) or
            not _exact_dict(witness) or
            not valid_pid(state.get("pid"))):
        return False
    recorded = darwin_start_key(witness.get("started"))
    if recorded is None:
        return False
    try:
        done = ps(state["pid"], "lstart")
    except OSError as exc:
        if strict:
            raise ServerError("process inspection failed; retain record") from exc
        return False
    if done.returncode != 0:
        if strict and alive(state["pid"], state.get("generation")):
            raise ServerError("process inspection failed; retain record")
        return False
    observed = darwin_start_key(done.stdout.rstrip("\n").strip(" "))
    if observed is None:
        if strict and alive(state["pid"], state.get("generation")):
            raise ServerError("process inspection failed; retain record")
        return False
    return observed == recorded


def recorded_process_running(state, *, strict=False):
    """The recorded process still runs (perhaps exiting, identity unreadable):
    its Linux generation or macOS start time is still at the recorded PID.
    Enough to keep observing or to refuse retirement; never signal authority."""
    return same_linux_generation(state, strict=strict) or same_darwin_start(state, strict=strict)


def shutdown_observation(state):
    """The one observation signalling and waiting share: "owned", "stopped",
    "unwitnessed" (the recorded process remains at its PID with its identity
    unreadable: keep observing, never a signal authority) or "changed". An
    exit between two observations is re-observed, never assumed. An inspection
    that fails to run (ps cannot fork or procfs I/O error) establishes nothing:
    unwitnessed."""
    try:
        observed = ownership(state)
        if observed in ("owned", "stopped"):
            return observed
        if recorded_process_running(state, strict=True):
            return "unwitnessed"
        return "stopped" if ownership(state) == "stopped" else "changed"
    except (OSError, ServerError):
        return "unwitnessed"


def stop(data, timeout=15, *, admission_timeout=ADMISSION_TIMEOUT):
    validate_timeout(timeout, "stop timeout", low=0, high=600)
    admission_deadline(admission_timeout)
    data = canonical_data_dir(data)
    if not existing_directory(data) or not has_lifecycle_files(data):
        return {"status": "unrecorded", "data_dir": str(data)}
    with lifecycle_lock(data, timeout=admission_timeout):
        state = read_state(data)
        if state is None:
            return {"status": "unrecorded", "data_dir": str(data)}
        observed = persist_witness(data, state)
        if observed == "unknown":
            raise ServerError("server ownership is unknown; refusing to signal or erase record")
        if observed == "owned":
            grace = time.monotonic() + timeout
            signal_if_owned(state, signal.SIGTERM, grace)
            if not await_shutdown(state, grace):
                final = time.monotonic() + 5
                signal_if_owned(state, signal.SIGKILL, final)
                if not await_shutdown(state, final):
                    raise ServerError("server shutdown not established; retain record")
        # A plugin may outlive its leader (exited on SIGTERM, killed, or dead
        # on its own before this stop).
        return {"status": "stopped", "data_dir": str(data),
                **retire_launch(data, state, admission_timeout=admission_timeout,
                                pre_signalled=(observed == "owned"))}


def retirement_archive(directory, prefix, record, reason, target):
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    archived = directory / f"{prefix}.reconciled-{stamp}-{secrets.token_hex(4)}"
    atomic_json(archived, {**record, "reconciled": {
        "reason": reason, "at": stamp, **target}})
    return archived


def reconcile_orphan_locked(data, expected, reason, *, admission_timeout=ADMISSION_TIMEOUT):
    # The directory lease excludes a new launch at this path. No inference
    # of process exit is made from the missing record; the operator attests
    # retirement of the exact reservation group in this observation domain.
    if read_state(data) is not None:
        raise ServerError("launch record exists; reconcile its record instead")
    directory = endpoint_directory(observation_domain())
    if not existing_directory(directory):
        raise ServerError("reservation root unavailable; inspect the original state root")
    with locked(directory / ".lock", deadline=admission_deadline(admission_timeout)):
        records = endpoint_records(directory)
        group = next((g for g in reservation_groups(directory, records)
                      if g["reservation_sha256"] == expected and
                      g["owner"]["data_dir"] == str(data)), None)
        if group is None:
            raise ServerError("reservation changed or unavailable; inspect reservations again")
        if launch_token_carriers(group["owner"]["generation"], strict=True):
            raise ServerError("recorded process generation still observable; retirement not established")
        archived = retirement_archive(directory, "reservation", group, reason,
                                      {"reservation_sha256": expected})
        remaining = {port: owner for port, owner in records.items()
                     if owner != group["owner"]}
        atomic_json(directory / "owners.json", remaining)
    return {"status": "reconciled", "data_dir": str(data),
            "reservation_sha256": expected, "record": str(archived)}


def reconcile(data, reason, *, expected_record=None, expected_reservation=None,
              admission_timeout=ADMISSION_TIMEOUT):
    """Retire an exact predecessor on an explicit operator attestation."""
    if not _is_utf8_str(reason) or not reason.strip():
        raise ServerError("reconcile requires a reason")
    if ((expected_record is None) == (expected_reservation is None) or
            not valid_digest(expected_record if expected_record is not None else expected_reservation)):
        raise ServerError("reconcile requires exactly one valid expected record or reservation digest")
    admission_deadline(admission_timeout)
    data = canonical_data_dir(data)
    if expected_reservation is not None:
        dir_exists = existing_directory(data)
        if not dir_exists or not has_lifecycle_files(data):
            # Avoid creating directories or lock files for a mistyped path that
            # does not match a live reservation. Checked again under both locks.
            if not any(group["reservation_sha256"] == expected_reservation and
                       group["owner"]["data_dir"] == str(data)
                       for group in reservations()["reservations"]):
                raise ServerError("reservation changed or unavailable; inspect reservations again")
            if not dir_exists:
                data.mkdir(parents=True, exist_ok=True, mode=0o700)
    elif not existing_directory(data) or not has_lifecycle_files(data):
        raise ServerError("launch record unavailable; inspect reservations for an orphan")
    with lifecycle_lock(data, timeout=admission_timeout):
        if expected_reservation is not None:
            return reconcile_orphan_locked(data, expected_reservation, reason.strip(),
                                           admission_timeout=admission_timeout)
        state = read_state(data)
        if state is None or record_digest(state) != expected_record:
            raise ServerError("launch record changed or unavailable; inspect status again")
        same_here = in_process_domain(state, strict=True)
        observed = ownership(state)
        if observed == "owned":
            raise ServerError("server is owned and running; stop it instead of reconciling")
        pid, gen = state.get("pid"), state.get("generation")
        has_gen = type(gen) is str and bool(gen.strip())
        if same_here:
            if observed != "stopped" and recorded_process_running(state, strict=True):
                raise ServerError("recorded process generation still observable; retirement not established")
            if has_gen and valid_pid(pid) and carries_launch(pid, gen, strict=True):
                raise ServerError("recorded process generation still observable; retirement not established")
        if has_gen:
            recorded_domain = state.get("domain")
            if sys.platform == "linux" and not _same_platform_domain(recorded_domain, "linux"):
                try:
                    observation_domain()
                except (OSError, ValueError, KeyError, TypeError, ServerError) as exc:
                    raise ServerError(f"observation domain unavailable: {exc}") from exc
            if launch_token_carriers(gen, strict=True):
                raise ServerError("recorded process generation still observable; retirement not established")
        # Decide before archiving whether the record identifies its reservation
        # exactly. A legacy/incomplete/malformed record retires alone; any
        # orphan reservation is separately adjudicated. Never signal here.
        owner_known = valid_reservation_owner(
            {k: state.get(k) for k in ("data_dir", "generation", "store_id")})
        if "endpoint_directory" in state:
            releasable = owner_known and reservation_identified(state)
        else:
            releasable = False  # the record predates endpoint reservations
        retained = not releasable and ("endpoint_directory" in state or not owner_known)
        # Validate the registry under its lock before archiving the attestation
        # so lock contention or damaged owners.json never leaves stray files.
        # The attestation is still persisted before rewriting owners.json.
        if releasable:
            directory = reservation_directory(state)
            owner = reservation_owner(state)
            if existing_directory(directory):
                with locked(directory / ".lock", deadline=admission_deadline(admission_timeout)):
                    records = endpoint_records(directory)
                    archived = retirement_archive(data, "server.json", state, reason.strip(),
                                                  {"record_sha256": expected_record})
                    remaining = {port: witness for port, witness in records.items() if witness != owner}
                    if remaining != records:
                        atomic_json(directory / "owners.json", remaining)
            else:
                archived = retirement_archive(data, "server.json", state, reason.strip(),
                                              {"record_sha256": expected_record})
        else:
            archived = retirement_archive(data, "server.json", state, reason.strip(),
                                          {"record_sha256": expected_record})
        (data / "server.json").unlink()
        return {"status": "reconciled", "data_dir": str(data),
                "record_sha256": expected_record, "record": str(archived),
                **({"reservations_retained": True} if retained else {})}


def status(data, *, admission_timeout=ADMISSION_TIMEOUT):
    admission_deadline(admission_timeout)
    data = canonical_data_dir(data)
    if not existing_directory(data) or not has_lifecycle_files(data):
        return {"status": "unrecorded", "data_dir": str(data)}
    with lifecycle_lock(data, shared=True, timeout=admission_timeout):
        state = read_state(data)
        if state is None:
            return {"status": "unrecorded", "data_dir": str(data)}
        # The digest identifies the record on disk (reconcile names it), even
        # where ownership re-derived an interrupted launch's PID and witness.
        on_disk = record_ref(state)
        observed = ownership(state)
        if observed == "unknown":
            return {"status": "ownership_unknown", "data_dir": str(data), "pid": state.get("pid"),
                    **on_disk}
        if observed == "stopped":
            unsettled = launch_remnants_unsettled(state)
            return {"status": "stopped", "data_dir": str(data), **on_disk,
                    **({"launch_group": "unsettled"} if unsettled else {})}
        reserved, identity = owned_launch_integrity(state, data)
        return {**describe(state, "running" if record_phase(state) == "running" and reserved and
                        identity == state["store_id"] and healthy(state) else "unhealthy"), **on_disk}


COMMAND_OPTIONS = {
    "start": frozenset({"data_dir", "archive", "timeout", "admission_timeout",
                        "enable_providers", *(label + "_port" for label in PORTS)}),
    "stop": frozenset({"data_dir", "timeout", "admission_timeout"}),
    "status": frozenset({"data_dir", "admission_timeout"}),
    "env": frozenset({"data_dir", "admission_timeout"}),
    "reservations": frozenset(),
    "reconcile": frozenset({"data_dir", "admission_timeout", "reason",
                            "expected_record", "expected_reservation"}),
}


def build_parser():
    """The single authoritative CLI grammar."""
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     allow_abbrev=False)
    parser.add_argument("command", choices=["start", "status", "env", "stop", "reservations", "reconcile"])
    parser.add_argument("--data-dir",
                        help=f"start/status/env/stop/reconcile: server state, logs and data (default: STATE_ROOT/{VERSION})")
    parser.add_argument("--archive",
                        help=f"start: a downloaded release archive for this platform ({VERSION})")
    parser.add_argument("--timeout", type=float,
                        help="start: seconds to wait for health (default 60); "
                             "stop: seconds of SIGTERM grace before SIGKILL (default 15)")
    parser.add_argument("--admission-timeout", type=float, default=None,
                        help=f"start/status/env/stop/reconcile: seconds to wait for gate and lease (default {ADMISSION_TIMEOUT}, 0: nonblocking)")
    parser.add_argument("--enable-providers", action="store_true",
                        help="start: explicitly enable provider credentials (queued jobs may then realize "
                             "paid work; online rule evaluations stay disabled)")
    parser.add_argument("--reason", help="reconcile: why the exact recorded launch no longer runs")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--expected-record", help="reconcile: record_sha256 from status")
    target.add_argument("--expected-reservation", help="reconcile: reservation_sha256 from reservations")
    for label, port in PORTS.items():
        parser.add_argument("--" + label.replace("_", "-") + "-port", type=int,
                            default=None, help=f"start: {label} loopback port (default {port})")
    return parser


def _exits_zero_help(raw):
    """Return True iff build_parser().parse_known_args(raw) exits 0 via help."""
    parser = build_parser()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            parser.parse_known_args(raw)
    except SystemExit as exc:
        return exc.code == 0
    return False


def _action_accepts_env(action):
    if action.type is None:
        return True
    try:
        action.type("env")
    except (ValueError, TypeError):
        return False
    return True


def _command_candidates(raw):
    """Derive all reachable first-positional tokens from build_parser() without
    calling parse_known_args() or raising SystemExit.

    Option-vs-positional classification delegates directly to the active
    interpreter's parser._parse_optional() with allow_abbrev=False (handling
    exact long options, opt=value forms, short-option clusters, negative
    numbers, and tokens containing spaces without duplicating CPython version
    differences). Known short-option clusters consume no following token unless
    `'-' + tok` prefixes a value-taking long option (such as `-http-port` or
    `-health-port`); unknown single-token options without '=' (including
    abbreviated long options) branch over 0-or-1 argument so typoed or
    truncated pre-command flags cannot mask `env`.
    """
    parser = build_parser()
    long_opts = {}
    short_opts = {}
    commands = frozenset()
    for action in parser._actions:
        if action.dest == "command":
            commands = frozenset(action.choices)
        spec = (action.nargs != 0, _action_accepts_env(action))
        for opt in action.option_strings:
            if opt.startswith("--"):
                long_opts[opt] = spec
            elif opt.startswith("-"):
                short_opts[opt] = spec

    def is_option(tok):
        if not tok.startswith("-") or tok == "-":
            return False
        if tok == "--":
            return True
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                return parser._parse_optional(tok) is not None
            except SystemExit:
                return True

    def tag(tok):
        return tok if tok in commands else ""

    n = len(raw)
    states = [set() for _ in range(n + 1)]
    states[0].add(None)
    terminals = set()
    saw_double_dash = False
    consumed_env = False
    consumed_env_invalid = False

    for i in range(n):
        cur = states[i]
        if not cur:
            continue
        tok = raw[i]
        can_take = i + 1 < n and not is_option(raw[i + 1])
        if tok == "--":
            saw_double_dash = True
            rest = tag(raw[i + 1]) if i + 1 < n else None
            for fp in cur:
                terminals.add(rest if fp is None else fp)
            continue
        if is_option(tok) and tok.startswith("--"):
            opt, has_eq, _ = tok.partition("=")
            if opt in long_opts:
                takes, accepts_env = long_opts[opt]
                if takes and not has_eq and can_take:
                    if raw[i + 1] == "env":
                        consumed_env = True
                        if not accepts_env and None in cur:
                            consumed_env_invalid = True
                    states[i + 2].update(cur)
                else:
                    states[i + 1].update(cur)
            elif has_eq:
                states[i + 1].update(cur)
            else:
                states[i + 1].update(cur)
                if can_take:
                    if raw[i + 1] == "env":
                        consumed_env = True
                    states[i + 2].update(cur)
            continue
        if is_option(tok):
            if tok in short_opts:
                takes, accepts_env = short_opts[tok]
                if takes and can_take:
                    if raw[i + 1] == "env":
                        consumed_env = True
                        if not accepts_env and None in cur:
                            consumed_env_invalid = True
                    states[i + 2].update(cur)
                else:
                    states[i + 1].update(cur)
            elif tok[:2] in short_opts:
                states[i + 1].update(cur)
                if ("=" not in tok and can_take and not short_opts[tok[:2]][0] and
                        any(k.startswith("-" + tok) and long_opts[k][0] for k in long_opts)):
                    if raw[i + 1] == "env":
                        consumed_env = True
                    states[i + 2].update(cur)
            else:
                states[i + 1].update(cur)
                if "=" not in tok and can_take:
                    if raw[i + 1] == "env":
                        consumed_env = True
                    states[i + 2].update(cur)
            continue
        t = tag(tok)
        for fp in cur:
            states[i + 1].add(t if fp is None else fp)

    terminals.update(states[n])
    return terminals, commands, saw_double_dash, consumed_env, consumed_env_invalid


def invoked_command(raw):
    """The unique known subcommand found by scanning raw against build_parser()'s
    exact-option grammar ("--", option values, -h/--help), or None when absent,
    unrecognized, or ambiguous across unknown/truncated options."""
    terminals, commands, _, _, _ = _command_candidates(raw)
    if len(terminals) == 1:
        only = next(iter(terminals))
        return only if only in commands else None
    return None


def main(argv=None):
    raw = sys.argv[1:] if argv is None else list(argv)
    terminals, _, saw_double_dash, consumed_env, consumed_env_invalid = _command_candidates(raw)
    env_consumed = (
        terminals <= {None, ""}
        and consumed_env
        and (consumed_env_invalid or (None in terminals and not saw_double_dash and not _exits_zero_help(raw)))
    )
    if "env" in terminals or env_consumed:
        return env_boundary(raw)
    return run(raw)


def env_boundary(raw):
    """env's stdout is shell code for `eval`: only a successful export reaches
    it. Whatever else the invocation would print there (usage, help, a stray
    message) goes to stderr instead, and stdout gets `false` so the eval
    fails. Enforced here, at the output, whatever path produced the output."""
    captured = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured):
            code = run(raw)
        exported = code == 0
    except SystemExit as exc:
        code, exported = (exc.code if type(exc.code) is int else 0 if exc.code is None else 2), False
    except BaseException as exc:  # interrupted (KeyboardInterrupt) or unexpected: eval must fail
        captured.write(f"\n{type(exc).__name__}: {exc}")
        code, exported = 130 if isinstance(exc, KeyboardInterrupt) else 1, False
    if exported:
        # The output is env's product: losing it is a failure. If stdout is
        # writable but cannot encode the export text, emit ASCII `false` so
        # `eval "$(server.py env)"` fails instead of succeeding silently.
        return emit(captured.getvalue().rstrip("\n"), 0, lost=1, fallback="false")
    warn(captured.getvalue().rstrip("\n"))
    return emit("false", code or 2, fallback="false")  # no export reached stdout: never 0, help included


def run(raw):
    parser = build_parser()
    # argparse itself identifies the command (exact options, "--", option
    # values); unknown or truncated arguments come back as extras.
    args, extras = parser.parse_known_args(raw)
    if extras:
        parser.error("unrecognized arguments: " + " ".join(extras))
    allowed = COMMAND_OPTIONS[args.command]
    for dest, value in vars(args).items():
        if dest == "command" or dest in allowed:
            continue
        if (dest == "enable_providers" and value) or (dest != "enable_providers" and value is not None):
            parser.error(f"option --{dest.replace('_', '-')} is not valid for {args.command}")
    admission_timeout = ADMISSION_TIMEOUT if args.admission_timeout is None else args.admission_timeout
    try:
        if args.command == "reservations":
            result = reservations()
        else:
            if args.archive is not None:
                nonblank_path(args.archive, "--archive")
            data = canonical_data_dir(default_data_dir() if args.data_dir is None else args.data_dir)
            if args.command == "start":
                ports = {label: port if getattr(args, label + "_port") is None else getattr(args, label + "_port")
                         for label, port in PORTS.items()}
                result = start(data, ports, args.archive, 60 if args.timeout is None else args.timeout,
                               args.enable_providers, admission_timeout=admission_timeout)
            elif args.command == "stop":
                result = stop(data, 15 if args.timeout is None else args.timeout,
                              admission_timeout=admission_timeout)
            elif args.command == "reconcile":
                result = reconcile(data, args.reason, expected_record=args.expected_record,
                                   expected_reservation=args.expected_reservation,
                                   admission_timeout=admission_timeout)
            else:
                result = status(data, admission_timeout=admission_timeout)
                if args.command == "env":
                    if result["status"] != "running":
                        raise ServerError(f"no running CAT Cafe server for {data} "
                                          f"(status: {result['status']}); see status")
                    print("\n".join(f"export {k}={shlex.quote(v)}" for k, v in result["env"].items()))
                    return 0  # env_boundary releases it
        return emit(json.dumps(result, indent=2, sort_keys=True), 0)
    except Busy as exc:
        failure = {"status": "busy", "message": safe_error_text(exc)}
    except (ServerError, OSError, ValueError, KeyError, tarfile.TarError) as exc:
        failure = {"status": "error", "message": safe_error_text(exc)}
    except Exception as exc:
        # Every command reports every failure, expected or not, as JSON.
        failure = {"status": "error", "message": f"unexpected {type(exc).__name__}: {safe_error_text(exc)}"}
    if args.command == "env":
        warn(json.dumps(failure))  # env_boundary makes the eval fail
        return 1
    return emit(json.dumps(failure), 1)


def _encoding_matches_utf8(text, encoding):
    if encoding is None or encoding == "":
        return True
    if type(encoding) is not str:
        return False
    try:
        return text.encode(encoding, "strict") == text.encode("utf-8")
    except (UnicodeEncodeError, LookupError, TypeError):
        return False


def warn(text):
    """Write to stderr only. With stderr closed (None), print(file=sys.stderr)
    would write to stdout, which for env would reach `eval`."""
    if text and sys.stderr is not None:
        payload = text
        encoding = getattr(sys.stderr, "encoding", None)
        if not _encoding_matches_utf8(text + "\n", encoding):
            payload = text.encode("ascii", "backslashreplace").decode("ascii")
        try:
            print(payload, file=sys.stderr)
            sys.stderr.flush()
        except UnicodeEncodeError:
            with contextlib.suppress(OSError, ValueError, AttributeError):
                print(text.encode("ascii", "backslashreplace").decode("ascii"), file=sys.stderr)
                sys.stderr.flush()
        except (OSError, ValueError, AttributeError):
            pass


def emit(text, code, lost=None, fallback=None):
    """Write a result; the exit status reflects the command, not delivery
    (unless the output is the product: then `lost` is the status). Flushed
    here, so a loss is known now; settle_streams keeps interpreter exit from
    replacing the status."""
    encoding_failed = False
    try:
        encoding = getattr(sys.stdout, "encoding", None)
        if not _encoding_matches_utf8(text + "\n", encoding):
            encoding_failed = True
            raise ValueError(f"stdout encoding {encoding!r} is not UTF-8")
        print(text)
        sys.stdout.flush()
    except (OSError, ValueError, AttributeError) as exc:  # closed, or no stdout at all
        warn("result could not be written to stdout; it follows:\n" + text)
        if fallback is not None and (encoding_failed or isinstance(exc, UnicodeEncodeError)):
            with contextlib.suppress(OSError, ValueError, AttributeError):
                fb_encoding = getattr(sys.stdout, "encoding", None)
                if _encoding_matches_utf8(fallback + "\n", fb_encoding):
                    print(fallback)
                    sys.stdout.flush()
                else:
                    raw_buf = getattr(sys.stdout, "buffer", None)
                    if raw_buf is not None:
                        raw_buf.write((fallback + "\n").encode("ascii"))
                        raw_buf.flush()
        return code if lost is None else lost
    return code


def settle_streams():
    """Interpreter exit flushes stdout and stderr, and a failed flush there
    replaces the exit status with 120. Flush both now, and point a stream
    that cannot be written at /dev/null, so the status stands whatever was
    lost (stdout and stderr may both be a closed pipe: `2>&1 | head`)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except (OSError, ValueError, AttributeError):  # closed pipe or file, or None
            with contextlib.suppress(OSError, ValueError, AttributeError):
                target_fd = stream.fileno()
                devnull = os.open(os.devnull, os.O_WRONLY)
                if devnull != target_fd:
                    try:
                        os.dup2(devnull, target_fd)
                    finally:
                        os.close(devnull)


if __name__ == "__main__":
    try:
        exit_status = main()
    finally:
        settle_streams()
    sys.exit(exit_status)
