#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Run a local CAT Cafe server for this skill: a pinned, verified release on loopback.

install verify and install the pinned release
start   install the pinned release if needed, run it, wait until it is healthy
status  report whether the server for a data directory is running
env     print shell exports for the running server (CAT_CAFE_URL, ...)
stop    stop the server this script started for a data directory
reservations  inspect endpoint reservations in the selected local state root
reconcile  retire an exact launch record or orphan reservation; never signals
"""
import codecs
import contextlib
import ctypes
from collections.abc import Mapping
from dataclasses import InitVar, dataclass, field
import datetime
import errno
import fcntl
import hashlib
import http.client
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import secrets
import shlex
import shutil
import signal
import socket
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from types import MappingProxyType
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

__all__ = [
    # Constants & exceptions
    "VERSION",
    "PORTS",
    "ADMISSION_TIMEOUT",
    "ServerError",
    "Busy",
    # Pure CLI parser & algebraic outcomes
    "ParsedCommand",
    "HelpRequest",
    "ParseError",
    "parse_cli",
    # Frozen algebraic domain types & LaunchRecord sum type
    "CanonicalPath",
    "GenerationToken",
    "HexDigest",
    "Pid",
    "UnsettledMark",
    "Ports",
    "ObservationDomain",
    "LinuxDomain",
    "DarwinDomain",
    "LinuxGeneration",
    "DarwinStartKey",
    "ProcessWitness",
    "LinuxWitness",
    "DarwinWitness",
    "ReservationOwner",
    "LaunchMetadata",
    "LaunchRecord",
    "ReservingRecord",
    "StartingNoPidRecord",
    "LaunchedRecord",
    "LegacyIncompleteRecord",
    # Lifecycle, inspection, cross-script & CLI entrypoints
    "read_state",
    "install",
    "start",
    "stop",
    "status",
    "env",
    "reservations",
    "reconcile",
    "managed_access",
    "main",
]

VERSION = "v0.11.0"
PORTS = {"http": 8000, "otlp_grpc": 4317, "otlp_http": 4318, "health": 13133}
ADMISSION_TIMEOUT = 30

_REPOSITORY = "thisisartium/cat-cafe"
# SHA-256 of each release archive, pinned here rather than read from the
# release's own checksums file, so a replaced asset is refused.
_ARCHIVES = {
    ("darwin", "amd64"): "23f3e11ba6e7fe9cab9adc0543759b28b081c751de41700f571ec0d011ccf1d0",
    ("darwin", "arm64"): "9032f72eb7bbb8e572154fa8fbb5c620d422b985d16b388d9525472679e4c780",
    ("linux", "amd64"): "fb37592c18511621cf655e9b98b957248f7165143d3aba5c66fe5dacbe579dc9",
    ("linux", "arm64"): "72861567ea140cb1a9720eacaa85af130a25b3fe613480f9b441b7e6e720e1d6",
}
_MEMBERS = ("catcafe", "catcafe-evaluator-python")
_WORKSPACE = _PROJECT = "default"
_DOWNLOAD_TIMEOUT = 300
# The embedded v0.11.0 profile supplies the traces/logs pipelines. Its OTel
# version otherwise adds a fifth listener for its own process metrics.
_COLLECTOR_OPTIONS = ("--set=service.telemetry.metrics.level=none",
                      "--set=service.telemetry.metrics.readers=[]")
_LAUNCH_ENV = "CAT_CAFE_SKILL_GENERATION"
_UNSET = object()
_DARWIN_LSTART = re.compile(
    r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun) "
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
    r"(?: [1-9]|[1-9]|[12][0-9]|3[01]) "
    r"([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9] [0-9]{4}\Z"
)
_DARWIN_MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
                  "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
_DARWIN_WEEKDAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
_MAX_RECORD_NESTING = 64
_RECORD_JSON_TOKENS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*("?)|[\[\]{}]', re.DOTALL)
_HOST_IS_DARWIN = sys.platform == "darwin"
_DARWIN_SYSCTL = None
_HEX_DIGITS = frozenset("0123456789abcdef")


def _safe_error_text(value):
    return str(value).encode("utf-8", "backslashreplace").decode("utf-8")


class ServerError(Exception):
    def __init__(self, *args):
        super().__init__(*(_safe_error_text(arg) if isinstance(arg, str) else arg for arg in args))


class Busy(ServerError):
    pass


# --- Primitive admission predicates (single owners) ---

def _has_surrogate_pair(value):
    return any(0xD800 <= ord(value[i]) <= 0xDBFF and 0xDC00 <= ord(value[i + 1]) <= 0xDFFF
               for i in range(len(value) - 1))


def _is_utf8_str(value):
    if type(value) is not str:
        return False
    try:
        value.encode("utf-8")
        return True
    except UnicodeEncodeError:
        return False


def _fsencodable(value):
    try:
        os.fsencode(value)
        return True
    except (TypeError, ValueError, UnicodeEncodeError):
        return False


def _exact_dict(value):
    return type(value) is dict and all(type(k) is str and not _has_surrogate_pair(k) for k in value)


def _valid_pid(pid):
    return type(pid) is int and 1 < pid <= 2**31 - 1


def _valid_digest(value, length=64):
    return type(value) is str and len(value) == length and all(c in _HEX_DIGITS for c in value)


def _valid_generation(value):
    return (type(value) is str and bool(value.strip()) and "\x00" not in value and
            _fsencodable(value) and
            all(not (0xD800 <= ord(c) <= 0xDFFF) or 0xDC80 <= ord(c) <= 0xDCFF for c in value))


def _witness_text(value):
    return type(value) is str and bool(value.strip()) and "\x00" not in value and not _has_surrogate_pair(value)


def _valid_text(value, *, trimmed=False):
    return (type(value) is str and bool(value.strip()) and "\x00" not in value and
            _fsencodable(value) and (not trimmed or value == value.strip()))


def _is_canonical_abs_path(raw):
    if (type(raw) is not str or not raw or "\x00" in raw or
            _has_surrogate_pair(raw) or not _fsencodable(raw)):
        return False
    if raw == "/":
        return True
    return (raw.startswith("/") and not raw.startswith("//") and not raw.endswith("/") and
            "//" not in raw and not any(part in ("", ".", "..") for part in raw.split("/")[1:]))


def _launch_token_bytes(generation, *, strict=False):
    token = GenerationToken.parse(generation)
    if token is None and strict:
        raise ServerError("process inspection failed; retain record")
    return token.env_entry_bytes if token is not None else None


def _clone_record_json(value):
    """Validate integer-only record JSON (exact built-in types, depth-bounded,
    no surrogate pairs or cycles) and return a fresh, unaliased copy."""
    t = type(value)
    if value is None or t is int or t is bool:
        return value
    if t is str:
        if _has_surrogate_pair(value):
            raise ValueError("surrogate pair in record string")
        return value
    if t not in (list, dict):
        raise ValueError(f"unsupported record value type: {t.__name__}")
    root = [] if t is list else {}
    active = {id(value)}
    stack = [(value, root, iter(value) if t is list else iter(value.items()), 1)]
    while stack:
        src, dst, it, depth = stack[-1]
        try:
            item = next(it)
        except StopIteration:
            stack.pop()
            active.remove(id(src))
            continue
        if type(src) is list:
            k, val = None, item
        else:
            k, val = item
            if type(k) is not str or _has_surrogate_pair(k):
                raise ValueError("invalid record key")
        vt = type(val)
        if val is None or vt is int or vt is bool:
            cloned = val
        elif vt is str:
            if _has_surrogate_pair(val):
                raise ValueError("surrogate pair in record string")
            cloned = val
        elif vt in (list, dict):
            if depth >= _MAX_RECORD_NESTING or id(val) in active:
                raise ValueError("record nesting or cycle limit exceeded")
            cloned = [] if vt is list else {}
            dst.append(cloned) if type(dst) is list else dst.__setitem__(k, cloned)
            active.add(id(val))
            stack.append((val, cloned, iter(val) if vt is list else iter(val.items()), depth + 1))
            continue
        else:
            raise ValueError(f"unsupported record value type: {vt.__name__}")
        dst.append(cloned) if type(dst) is list else dst.__setitem__(k, cloned)
    return root


def _record_digest(record):
    if isinstance(record, LaunchRecord):
        return record.record_sha256
    raw = dict(record) if isinstance(record, MappingProxyType) else record
    return hashlib.sha256(
        json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    ).hexdigest()


def _freeze_record_json(value):
    """Freeze an already admitted, depth-bounded JSON value."""
    if type(value) is dict:
        return MappingProxyType({k: _freeze_record_json(v) for k, v in value.items()})
    if type(value) is list:
        return tuple(_freeze_record_json(v) for v in value)
    return value


def _thaw_record_json(value):
    if type(value) is MappingProxyType:
        return {k: _thaw_record_json(v) for k, v in value.items()}
    if type(value) is tuple:
        return [_thaw_record_json(v) for v in value]
    return value


def _nonblank_path(value, label):
    try:
        raw = os.fspath(value)
    except TypeError as exc:
        raise ServerError(f"{label} is empty") from exc
    if type(raw) is not str or not raw.strip():
        raise ServerError(f"{label} is empty")
    if "\x00" in raw:
        raise ServerError(f"{label} contains NUL byte")
    return raw


def _home_relative(raw):
    return raw == "~" or raw.startswith("~/")


def _same_directory(left, right):
    """Compare admitted path spellings using the host filesystem for aliases."""
    if left == right:
        return True
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def _canonical_data_dir(data):
    """The one canonical Path identity of a data directory."""
    raw = _nonblank_path(_default_data_dir() if data is None else data, "--data-dir")
    if _home_relative(raw) and os.environ.get("HOME") == "":
        raise ServerError("invalid --data-dir: HOME must be an absolute path")
    try:
        expanded = Path(raw).expanduser() if _home_relative(raw) else Path(raw)
        if _home_relative(raw) and not expanded.is_absolute():
            raise ServerError("invalid --data-dir: HOME must be an absolute path")
        resolved = expanded.resolve()
    except ServerError:
        raise
    except (RuntimeError, ValueError, UnicodeEncodeError) as exc:
        raise ServerError(f"invalid --data-dir: {_safe_error_text(exc)}") from exc
    if not _is_canonical_abs_path(str(resolved)):
        raise ServerError(f"invalid --data-dir: {_safe_error_text(resolved)}")
    return resolved


# --- Frozen algebraic domain types (no stringified annotations for importlib safety) ---

@dataclass(frozen=True, slots=True)
class CanonicalPath:
    value: str

    def __post_init__(self):
        if not _is_canonical_abs_path(self.value):
            raise ValueError("expected a canonical absolute path")

    @classmethod
    def parse_strict(cls, raw):
        try:
            return cls(raw)
        except ValueError:
            return None

    @classmethod
    def from_user_data_dir(cls, raw):
        return cls(str(_canonical_data_dir(raw)))

    def as_path(self):
        return Path(self.value)

    def __str__(self):
        return self.value

    def __fspath__(self):
        return self.value


@dataclass(frozen=True, slots=True)
class GenerationToken:
    value: str
    env_entry_bytes: bytes = field(init=False, repr=False)

    def __post_init__(self):
        if not _valid_generation(self.value):
            raise ValueError("invalid launch generation")
        object.__setattr__(self, "env_entry_bytes", os.fsencode(f"{_LAUNCH_ENV}={self.value}"))

    @classmethod
    def parse(cls, raw):
        try:
            return cls(raw)
        except ValueError:
            return None


@dataclass(frozen=True, slots=True)
class HexDigest:
    value: str
    length: InitVar[int] = 64

    def __post_init__(self, length):
        if type(length) is not int or length <= 0 or not _valid_digest(self.value, length):
            raise ValueError("invalid lowercase hexadecimal digest")

    @classmethod
    def parse(cls, raw, *, length=64):
        try:
            return cls(raw, length)
        except ValueError:
            return None

    @classmethod
    def parse_64(cls, raw):
        return cls.parse(raw)

    @classmethod
    def parse_32(cls, raw):
        return cls.parse(raw, length=32)


@dataclass(frozen=True, slots=True)
class Pid:
    value: int

    def __post_init__(self):
        if not _valid_pid(self.value):
            raise ValueError("invalid process id")

    @classmethod
    def parse(cls, raw):
        try:
            return cls(raw)
        except ValueError:
            return None


@dataclass(frozen=True, slots=True, init=False)
class UnsettledMark(Mapping):
    raw: MappingProxyType

    def __init__(self, raw):
        if not _exact_dict(raw):
            raise ValueError("invalid unsettled mark")
        object.__setattr__(self, "raw", _freeze_record_json(_clone_record_json(raw)))

    @classmethod
    def from_field(cls, record):
        if not _exact_dict(record) or type(record.get("unsettled")) is not dict:
            return None
        try:
            return cls(record["unsettled"])
        except ValueError:
            return None

    @classmethod
    def _from_frozen(cls, raw):
        if type(raw) is not MappingProxyType:
            return None
        mark = object.__new__(cls)
        object.__setattr__(mark, "raw", raw)
        return mark

    def __getitem__(self, key):
        return _thaw_record_json(self.raw[key])

    def __iter__(self):
        return iter(self.raw)

    def __len__(self):
        return len(self.raw)

    def to_dict(self):
        return _thaw_record_json(self.raw)


@dataclass(frozen=True, slots=True)
class Ports:
    """Four distinct nonzero TCP ports for the pinned CAT Cafe local profile."""
    http: int
    otlp_grpc: int
    otlp_http: int
    health: int

    def __post_init__(self):
        vals = (self.http, self.otlp_grpc, self.otlp_http, self.health)
        if not (all(type(p) is int and 1 <= p <= 65535 for p in vals) and len(set(vals)) == 4):
            raise ValueError("choose four distinct nonzero TCP ports")

    @classmethod
    def from_mapping(cls, raw):
        if type(raw) is Ports:
            return raw
        if isinstance(raw, Ports):
            # Read the four admitted slots, independent of subtype accessors.
            try:
                raw = {name: getattr(Ports, name).__get__(raw)
                       for name in ("http", "otlp_grpc", "otlp_http", "health")}
            except AttributeError:
                return None
        if not _exact_dict(raw) or set(raw) != {"http", "otlp_grpc", "otlp_http", "health"}:
            return None
        try:
            return Ports(**raw)
        except ValueError:
            return None

    @classmethod
    def require(cls, raw):
        if isinstance(raw, Mapping) and not isinstance(raw, Ports):
            raw = dict(raw)
        parsed = Ports.from_mapping(raw)
        if parsed is None:
            raise ServerError("choose four distinct nonzero TCP ports")
        return parsed

    def to_dict(self):
        return {"http": self.http, "otlp_grpc": self.otlp_grpc,
                "otlp_http": self.otlp_http, "health": self.health}

    def items(self):
        return (("http", self.http), ("otlp_grpc", self.otlp_grpc),
                ("otlp_http", self.otlp_http), ("health", self.health))

    def values(self):
        return (self.http, self.otlp_grpc, self.otlp_http, self.health)


@dataclass(frozen=True, slots=True)
class ObservationDomain:
    """Base for admitted process/network observation domains."""

    @property
    def platform(self):
        raise NotImplementedError

    def to_dict(self):
        raise NotImplementedError

    def network_key(self):
        if isinstance(self, DarwinDomain):
            # Old and new managers reserve the same host-local sockets.
            return _DARWIN_REGISTRY_KEY
        raw = self.to_dict()
        if isinstance(self, LinuxDomain):
            raw = {k: v for k, v in raw.items() if k != "pid_ns"}
        return hashlib.sha256(json.dumps(raw, sort_keys=True, allow_nan=False).encode()).hexdigest()

    @classmethod
    def parse(cls, raw):
        if type(raw) in (LinuxDomain, DarwinDomain):
            return raw
        if not _exact_dict(raw):
            return None
        plat = raw.get("platform")
        if type(plat) is not str:
            return None
        if plat == "darwin":
            if set(raw) == {"platform", "boot"} and _valid_text(raw["boot"], trimmed=True):
                return DarwinDomain(raw["boot"])
            return None
        if plat == "linux" and set(raw) == {"platform", "boot", "pid_ns", "net_ns"}:
            if all(_valid_text(raw[k], trimmed=True) for k in ("boot", "pid_ns", "net_ns")):
                return LinuxDomain(boot=raw["boot"], pid_ns=raw["pid_ns"], net_ns=raw["net_ns"])
        return None


@dataclass(frozen=True, slots=True)
class LinuxDomain(ObservationDomain):
    boot: str
    pid_ns: str
    net_ns: str

    def __post_init__(self):
        if not all(_valid_text(v, trimmed=True) for v in (self.boot, self.pid_ns, self.net_ns)):
            raise ValueError("invalid linux observation domain field")

    @property
    def platform(self):
        return "linux"

    def to_dict(self):
        return {"platform": "linux", "boot": self.boot, "pid_ns": self.pid_ns, "net_ns": self.net_ns}


@dataclass(frozen=True, slots=True)
class DarwinDomain(ObservationDomain):
    boot: str

    def __post_init__(self):
        if not _valid_text(self.boot, trimmed=True):
            raise ValueError("invalid darwin boot identity")

    @property
    def platform(self):
        return "darwin"

    def to_dict(self):
        return {"platform": "darwin", "boot": self.boot}


# Physical registry name used by the first Darwin record format.
_DARWIN_REGISTRY_KEY = hashlib.sha256(json.dumps({"platform": "darwin"}).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class LinuxGeneration:
    """Admitted canonical Linux process generation key (boot_id, start_ticks)."""
    boot: str
    start_ticks: str

    def __post_init__(self):
        if not LinuxGeneration._is_valid(self.boot, self.start_ticks):
            raise ValueError("invalid Linux generation key")

    @staticmethod
    def _is_valid(boot, ticks):
        return (_valid_text(boot, trimmed=True) and
                type(ticks) is str and ticks.isascii() and ticks.isdecimal() and
                len(ticks) <= 20 and (len(ticks) == 1 or not ticks.startswith("0")) and
                int(ticks) <= 2**64 - 1)

    @classmethod
    def parse(cls, boot, ticks, *, expected_boot=None):
        if not cls._is_valid(boot, ticks) or (expected_boot is not None and boot != expected_boot):
            return None
        return cls(boot, ticks)

    @classmethod
    def from_dict(cls, raw, *, expected_boot=None):
        return cls.parse(raw.get("boot"), raw.get("start_ticks"), expected_boot=expected_boot) if _exact_dict(raw) else None

    def to_dict(self):
        return {"boot": self.boot, "start_ticks": self.start_ticks}


@dataclass(frozen=True, slots=True)
class DarwinStartKey:
    """Admitted LC_ALL=C TZ=UTC0 `ps -o lstart=` timestamp with canonical single-space separation."""
    started: str

    def __post_init__(self):
        norm = DarwinStartKey._normalize(self.started)
        if norm is None or norm != self.started:
            raise ValueError("invalid Darwin lstart key")

    @staticmethod
    def _normalize(value):
        if type(value) is not str or not _DARWIN_LSTART.fullmatch(value):
            return None
        normalized = " ".join(value.split())
        weekday, mon, day, _, year = normalized.split(" ")
        try:
            parsed = datetime.date(int(year), _DARWIN_MONTHS[mon], int(day))
        except ValueError:
            return None
        return normalized if parsed.weekday() == _DARWIN_WEEKDAYS[weekday] else None

    @classmethod
    def parse(cls, value):
        norm = cls._normalize(value)
        return cls(norm) if norm is not None else None


@dataclass(frozen=True, slots=True)
class ProcessWitness:
    """Complete platform-specific process ownership witness."""

    def same_identity_as(self, other):
        raise NotImplementedError

    def to_dict(self):
        raise NotImplementedError

    @classmethod
    def parse(cls, raw, *, domain, pid, expected_cwd=None):
        if type(domain) not in (LinuxDomain, DarwinDomain) or not _exact_dict(raw) or not _valid_pid(pid):
            return None
        try:
            cloned = _clone_record_json(raw)
        except ValueError:
            return None
        if type(cloned.get("pgid")) is not int or cloned["pgid"] != pid:
            return None
        if isinstance(domain, LinuxDomain):
            gen = LinuxGeneration.from_dict(cloned, expected_boot=domain.boot)
            exe, cwd, cmd = cloned.get("exe"), cloned.get("cwd"), cloned.get("command")
            if (gen is None or expected_cwd is None or not _is_canonical_abs_path(cwd) or
                    not _is_canonical_abs_path(expected_cwd) or not _same_directory(cwd, expected_cwd) or
                    not _is_canonical_abs_path(exe) or
                    type(cmd) is not list or not cmd or type(cmd[0]) is not str or not cmd[0] or
                    not all(type(a) is str and "\x00" not in a for a in cmd)):
                return None
            extra = tuple((k, v) for k, v in cloned.items() if k not in _LINUX_WITNESS_KEYS)
            return LinuxWitness(pgid=pid, generation=gen, exe=exe, cwd=cwd, command=tuple(cmd), extra_fields=extra)
        start_key = DarwinStartKey.parse(cloned.get("started"))
        cmd = cloned.get("command")
        if start_key is None or not _witness_text(cmd):
            return None
        extra = tuple((k, v) for k, v in cloned.items() if k not in _DARWIN_WITNESS_KEYS)
        return DarwinWitness(pgid=pid, start_key=start_key, command=cmd, extra_fields=extra,
                             recorded_start=cloned["started"])


_LINUX_WITNESS_KEYS = frozenset(("pgid", "boot", "start_ticks", "exe", "cwd", "command"))
_DARWIN_WITNESS_KEYS = frozenset(("pgid", "started", "command"))


def _witness_extensions(fields, reserved):
    extensions = {}
    for key, value in fields:
        if type(key) is not str or key in reserved or key in extensions:
            raise ValueError("invalid or duplicate process witness extension")
        extensions[key] = value
    frozen = _freeze_record_json(_clone_record_json(extensions))
    return tuple(sorted(frozen.items()))


@dataclass(frozen=True, slots=True)
class LinuxWitness(ProcessWitness):
    pgid: int
    generation: LinuxGeneration
    exe: str | None
    cwd: str
    command: tuple
    extra_fields: tuple = ()

    def __post_init__(self):
        if (not _valid_pid(self.pgid) or
                type(self.generation) is not LinuxGeneration or
                not _is_canonical_abs_path(self.cwd) or
                (self.exe is not None and not _witness_text(self.exe)) or
                type(self.command) is not tuple or not self.command or
                type(self.command[0]) is not str or not self.command[0] or
                not all(type(a) is str and "\x00" not in a and not _has_surrogate_pair(a) for a in self.command)):
            raise ValueError("invalid Linux process witness")
        object.__setattr__(self, "extra_fields", _witness_extensions(self.extra_fields, _LINUX_WITNESS_KEYS))

    def same_identity_as(self, other):
        # Generation (boot, start ticks) with pgid, cwd and argv identifies the
        # process; exe is provenance only (moving/deleting cached binary changes it).
        return (isinstance(other, LinuxWitness) and
                self.pgid == other.pgid and self.generation == other.generation and
                _same_directory(self.cwd, other.cwd) and self.command == other.command)

    def to_dict(self):
        out = {"pgid": self.pgid, "boot": self.generation.boot, "start_ticks": self.generation.start_ticks,
               "exe": self.exe, "cwd": self.cwd, "command": list(self.command)}
        for k, v in self.extra_fields:
            out[k] = _thaw_record_json(v)
        return out


@dataclass(frozen=True, slots=True)
class DarwinWitness(ProcessWitness):
    pgid: int
    start_key: DarwinStartKey
    command: str
    extra_fields: tuple = ()
    recorded_start: str | None = None

    def __post_init__(self):
        if (not _valid_pid(self.pgid) or
                type(self.start_key) is not DarwinStartKey or
                (self.recorded_start is not None and DarwinStartKey.parse(self.recorded_start) != self.start_key) or
                not _witness_text(self.command)):
            raise ValueError("invalid Darwin process witness")
        if self.recorded_start == self.start_key.started:
            object.__setattr__(self, "recorded_start", None)
        object.__setattr__(self, "extra_fields", _witness_extensions(self.extra_fields, _DARWIN_WITNESS_KEYS))

    def same_identity_as(self, other):
        return (isinstance(other, DarwinWitness) and
                self.pgid == other.pgid and self.start_key == other.start_key and
                self.command == other.command)

    def to_dict(self):
        out = {"pgid": self.pgid, "started": self.recorded_start or self.start_key.started, "command": self.command}
        for k, v in self.extra_fields:
            out[k] = _thaw_record_json(v)
        return out


@dataclass(frozen=True, slots=True)
class ReservationOwner:
    """Admitted cooperative endpoint reservation owner identity."""
    data_dir: str
    generation: str
    store_id: str

    def __post_init__(self):
        if (not _is_canonical_abs_path(self.data_dir) or
                not _valid_generation(self.generation) or
                not _valid_text(self.store_id)):
            raise ValueError("invalid reservation owner")

    @classmethod
    def from_dict(cls, raw):
        if isinstance(raw, cls):
            return raw
        if not _exact_dict(raw) or set(raw) != {"data_dir", "generation", "store_id"}:
            return None
        try:
            return cls(data_dir=raw["data_dir"], generation=raw["generation"], store_id=raw["store_id"])
        except ValueError:
            return None

    @classmethod
    def from_record(cls, raw):
        return cls.from_dict({k: raw.get(k) for k in ("data_dir", "generation", "store_id")})

    def to_dict(self):
        return {"data_dir": self.data_dir, "generation": self.generation, "store_id": self.store_id}


@dataclass(frozen=True, slots=True)
class LaunchMetadata:
    """Validated live/owned launch metadata fields required for describe() and managed_access()."""
    version: str
    ports: Ports
    store_id: str
    log: str
    binary: str
    provider_enabled: bool = False

    def __post_init__(self):
        if (type(self.ports) is not Ports or type(self.provider_enabled) is not bool or
                not all(_valid_text(v) for v in (self.version, self.store_id, self.log)) or
                not _fsencodable(self.log) or _parse_binary_path(self.binary) is None):
            raise ValueError("invalid launch metadata")

    @classmethod
    def from_record(cls, raw):
        if not _exact_dict(raw) or not _is_canonical_abs_path(raw.get("data_dir")):
            return None
        return cls._from_fields(raw, Ports.from_mapping(raw.get("ports")))

    @classmethod
    def _from_fields(cls, raw, ports):
        try:
            return cls(version=raw.get("version"), ports=ports,
                       store_id=raw.get("store_id"), log=raw.get("log"), binary=raw.get("binary"),
                       provider_enabled=raw.get("provider_enabled", False))
        except ValueError:
            return None


def _parse_reservation_directory(domain, raw_ep_dir, *, legacy_darwin=False):
    if not _is_canonical_abs_path(raw_ep_dir):
        return None
    recorded = Path(raw_ep_dir)
    if domain is None and not legacy_darwin:
        return None
    network_key = _DARWIN_REGISTRY_KEY if legacy_darwin else domain.network_key()
    if recorded.parts[-2:] != ("endpoint-reservations", network_key):
        return None
    return recorded


def _parse_binary_path(raw):
    return raw if _valid_text(raw) and _fsencodable(raw) and Path(raw).is_absolute() else None


@dataclass(frozen=True, slots=True, init=False)
class LaunchRecord:
    """Tagged algebraic lifecycle record parsed once from server.json.

    Retains an immutable snapshot of the exact on-disk dict (`_raw`) and its
    SHA-256 (`record_sha256`), preserving legacy/unknown keys and digest fidelity.
    """
    data_dir: str
    record_sha256: str
    _raw: MappingProxyType
    domain: ObservationDomain | None
    generation: str | None
    pid: int | None
    endpoint_directory: Path | None
    has_endpoint_directory: bool
    owner: ReservationOwner | None
    ports: Ports | None

    def __init__(self, *args, **kwargs):
        raise TypeError("construct lifecycle records with LaunchRecord.from_dict(data_dir, raw)")

    @property
    def raw(self):
        return MappingProxyType(self.to_raw_dict())

    @property
    def unsettled(self):
        return UnsettledMark._from_frozen(self._raw.get("unsettled"))

    @property
    def reservation_target(self):
        if self.has_endpoint_directory and self.endpoint_directory is not None and self.owner is not None:
            return (self.endpoint_directory, self.owner)
        return None

    def to_raw_dict(self):
        return _thaw_record_json(self._raw)

    def ref_dict(self):
        return {"record_sha256": self.record_sha256,
                **({"generation": self._raw["generation"]} if "generation" in self._raw else {})}

    def with_unsettled(self, *, reason="launch group not established ended", at=None):
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) if at is None else at
        updated = self.to_raw_dict()
        updated["unsettled"] = {"reason": reason, "at": stamp}
        return LaunchRecord.from_dict(self.data_dir, updated)

    @classmethod
    def from_dict(cls, data_dir, raw):
        dd = str(data_dir)
        if not _is_canonical_abs_path(dd) or not _exact_dict(raw):
            raise ServerError("invalid lifecycle record")
        try:
            cloned = _clone_record_json(raw)
        except ValueError as exc:
            raise ServerError(f"invalid record {Path(dd) / 'server.json'}: {exc}") from exc
        if not _is_canonical_abs_path(cloned.get("data_dir")) or not _same_directory(cloned["data_dir"], dd):
            raise ServerError(f"lifecycle record {Path(dd) / 'server.json'} does not identify this data directory")
        dd = cloned["data_dir"]
        gen = None
        if "generation" in cloned:
            if not _valid_generation(cloned["generation"]):
                raise ServerError(f"invalid lifecycle generation in {Path(dd) / 'server.json'}")
            gen = cloned["generation"]
        digest = _record_digest(cloned)
        frozen = _freeze_record_json(cloned)
        domain = ObservationDomain.parse(cloned.get("domain"))
        pid = cloned.get("pid") if _valid_pid(cloned.get("pid")) else None
        has_ep = "endpoint_directory" in cloned
        legacy_darwin = cloned.get("domain") == {"platform": "darwin"}
        ep_dir = _parse_reservation_directory(domain, cloned.get("endpoint_directory"), legacy_darwin=legacy_darwin)
        owner = ReservationOwner.from_record(cloned)
        ports = Ports.from_mapping(cloned.get("ports"))
        binary = _parse_binary_path(cloned.get("binary"))
        raw_phase = cloned.get("phase", "running")
        phase = raw_phase if type(raw_phase) is str else None
        common = dict(data_dir=dd, record_sha256=digest, _raw=frozen, domain=domain,
                      generation=gen, pid=pid, endpoint_directory=ep_dir,
                      has_endpoint_directory=has_ep, owner=owner, ports=ports)

        def make(variant, **fields):
            # Every slot, including the digest and tag, comes from this snapshot.
            record = object.__new__(variant)
            for name, value in (common | fields).items():
                object.__setattr__(record, name, value)
            return record

        # 1. ReservingRecord: admissible pre-launch intent (uniquely settles without PID).
        if (phase == "reserving" and not _exact_dict(cloned.get("unsettled")) and
                "pid" in cloned and cloned.get("pid") is None and "process" not in cloned and
                owner is not None and domain is not None and ep_dir is not None and ports is not None):
            return make(ReservingRecord)

        # 2. StartingNoPidRecord: interrupted spawn without recorded PID.
        if (phase == "starting" and "pid" in cloned and cloned.get("pid") is None and
                "process" not in cloned and gen is not None and domain is not None and
                ep_dir is not None and binary is not None):
            return make(StartingNoPidRecord, binary=binary, metadata=LaunchMetadata._from_fields(cloned, ports))

        # 3. LaunchedRecord: admitted PID + domain + coherent reservation & witness shape.
        unphased_generation = False
        if (phase in ("starting", "running", "stopping") and pid is not None and domain is not None and
                (not has_ep or (ep_dir is not None and owner is not None))):
            witness = None
            witness_ok = True
            if "process" in cloned:
                proc = cloned["process"]
                full = ProcessWitness.parse(proc, domain=domain, pid=pid, expected_cwd=dd)
                if full is not None:
                    witness = full
                elif (isinstance(domain, LinuxDomain) and
                      _exact_dict(proc) and set(proc) == {"boot", "start_ticks"}):
                    witness = LinuxGeneration.from_dict(proc, expected_boot=domain.boot)
                    unphased_generation = witness is not None and "phase" not in cloned
                    witness_ok = witness is not None and phase == "starting"
                else:
                    witness_ok = False
            if witness_ok:
                return make(LaunchedRecord, phase=phase, witness=witness,
                            binary=binary, metadata=LaunchMetadata._from_fields(cloned, ports))

        # 4. LegacyIncompleteRecord: total fallback for damaged/legacy/incomplete records.
        obs_gen = None
        if pid is not None and (domain is not None or legacy_darwin) and _exact_dict(cloned.get("process")):
            proc = cloned["process"]
            obs_gen = (LinuxGeneration.from_dict(proc, expected_boot=domain.boot)
                       if isinstance(domain, LinuxDomain) else DarwinStartKey.parse(proc.get("started")))
        return make(LegacyIncompleteRecord, observable_generation=obs_gen, unphased_generation=unphased_generation)


@dataclass(frozen=True, slots=True, init=False)
class ReservingRecord(LaunchRecord):
    def to_starting_no_pid(self):
        updated = self.to_raw_dict()
        updated["phase"] = "starting"
        return LaunchRecord.from_dict(self.data_dir, updated)


@dataclass(frozen=True, slots=True, init=False)
class StartingNoPidRecord(LaunchRecord):
    binary: str
    metadata: LaunchMetadata | None

    def with_spawned_pid(self, pid):
        updated = self.to_raw_dict()
        updated["pid"] = pid
        return LaunchRecord.from_dict(self.data_dir, updated)

    def with_witness(self, pid, witness):
        updated = self.to_raw_dict()
        updated["pid"] = pid
        updated["process"] = witness.to_dict()
        return LaunchRecord.from_dict(self.data_dir, updated)


@dataclass(frozen=True, slots=True, init=False)
class LaunchedRecord(LaunchRecord):
    phase: str
    witness: ProcessWitness | LinuxGeneration | None
    binary: str | None
    metadata: LaunchMetadata | None

    @property
    def linux_generation(self):
        if isinstance(self.witness, LinuxWitness):
            return self.witness.generation
        return self.witness if isinstance(self.witness, LinuxGeneration) else None

    @property
    def darwin_start_key(self):
        return self.witness.start_key if isinstance(self.witness, DarwinWitness) else None

    def with_partial_linux_generation(self, lgen):
        updated = self.to_raw_dict()
        updated["process"] = lgen.to_dict()
        return LaunchRecord.from_dict(self.data_dir, updated)

    def with_witness(self, pid, witness):
        updated = self.to_raw_dict()
        updated["pid"] = pid
        updated["process"] = witness.to_dict()
        return LaunchRecord.from_dict(self.data_dir, updated)

    def with_phase(self, phase):
        updated = self.to_raw_dict()
        updated["phase"] = phase
        return LaunchRecord.from_dict(self.data_dir, updated)


@dataclass(frozen=True, slots=True, init=False)
class LegacyIncompleteRecord(LaunchRecord):
    observable_generation: LinuxGeneration | DarwinStartKey | None
    unphased_generation: bool


# --- Paths, XDG, locks & atomic record I/O ---

def _xdg_home(var, *default):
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
        if _home_relative(raw) and os.environ.get("HOME") == "":
            raise ServerError(f"HOME must be an absolute path for {var}")
        try:
            base = Path(raw).expanduser() if _home_relative(raw) else Path(raw)
        except (RuntimeError, ValueError) as exc:
            raise ServerError(f"cannot expand {var}") from exc
        if not base.is_absolute():
            raise ServerError(f"{var} must be an absolute path")
    try:
        return (base / "cat-cafe-skill").resolve()
    except (RuntimeError, ValueError, UnicodeEncodeError) as exc:
        raise ServerError(f"invalid path for {var}: {_safe_error_text(exc)}") from exc


def _cache_home():
    return _xdg_home("XDG_CACHE_HOME", ".cache")


def _state_home():
    return _xdg_home("XDG_STATE_HOME", ".local", "state")


def _default_data_dir():
    return _state_home() / VERSION


def _target():
    system = {"darwin": "darwin", "linux": "linux"}.get(sys.platform)
    machine = {"arm64": "arm64", "aarch64": "arm64",
               "x86_64": "amd64", "amd64": "amd64"}.get(platform.machine().lower())
    if (system, machine) not in _ARCHIVES:
        raise ServerError(f"no pinned CAT Cafe release for {sys.platform}/{platform.machine()}")
    return system, machine


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@contextlib.contextmanager
def _locked(path, *, shared=False, deadline=None):
    owner_pid = os.getpid()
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
        try:
            yield
        finally:
            # flock follows the open file description across fork. The acquirer
            # ends the lease even if its child still has a descriptor alias.
            if os.getpid() == owner_pid:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _validate_timeout(timeout, label, *, low=0, high=600, allow_low=False):
    if (type(timeout) not in (int, float) or
            (type(timeout) is float and not math.isfinite(timeout)) or
            not ((low <= timeout <= high) if allow_low else (low < timeout <= high))):
        bracket = "[" if allow_low else "("
        raise ServerError(f"{label} must be in {bracket}{low}, {high}] seconds")
    return timeout


def _admission_deadline(timeout):
    _validate_timeout(timeout, "admission timeout", low=0, high=600, allow_low=True)
    return time.monotonic() + timeout


def _has_lifecycle_files(data):
    for entry in ("server.json", ".lifecycle.gate", ".lifecycle.lock"):
        try:
            os.lstat(data / entry)
            return True
        except FileNotFoundError:
            continue
    return False


@contextlib.contextmanager
def _lifecycle_lock(data, *, shared=False, timeout=ADMISSION_TIMEOUT):
    """Shared realization leases; exclusive mutation drains admitted requests."""
    deadline = _admission_deadline(timeout)
    with contextlib.ExitStack() as stack:
        with _locked(data / ".lifecycle.gate", deadline=deadline):
            stack.enter_context(_locked(data / ".lifecycle.lock", shared=shared, deadline=deadline))
        yield


def _check_record_nesting(text, limit=_MAX_RECORD_NESTING):
    depth = 0
    for match in _RECORD_JSON_TOKENS.finditer(text):
        token = match.group()
        if token[0] == '"':
            if not match.group(1):
                return
        elif token in ("[", "{"):
            depth += 1
            if depth > limit:
                raise ServerError(f"record nested deeper than {limit} levels")
        elif token in ("]", "}"):
            depth -= 1


def _sync_directory(path):
    directory = os.open(path, os.O_RDONLY)
    try:
        os.fsync(directory)
    except OSError as exc:
        if exc.errno not in (errno.EINVAL, errno.ENOTSUP):
            raise
    finally:
        os.close(directory)


def _atomic_json(path, value):
    payload = json.dumps(value, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".state-")
    try:
        with os.fdopen(fd, "w") as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        _sync_directory(path.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _remove_launch_record(data):
    (data / "server.json").unlink(missing_ok=True)
    _sync_directory(data)


def _read_json_record(path):
    """None means absent; malformed or inaccessible records fail closed."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except (OSError, UnicodeEncodeError, ValueError) as exc:
        raise ServerError(f"cannot read record {_safe_error_text(path)}: {_safe_error_text(exc)}") from exc
    try:
        try:
            mode = os.fstat(fd).st_mode
        except OSError as exc:
            raise ServerError(f"cannot read record {_safe_error_text(path)}: {_safe_error_text(exc)}") from exc
        if not stat.S_ISREG(mode):
            raise ServerError("not a regular record: " + str(path))

        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ServerError("duplicate record member: " + _safe_error_text(key))
                result[key] = value
            return result

        def reject_constant(value):
            raise ServerError("nonfinite record member: " + value)

        def reject_fraction(value):
            raise ServerError("lifecycle and reservation records require integer JSON numbers")

        try:
            with os.fdopen(os.dup(fd), "r", encoding="utf-8") as source:
                raw_text = source.read()
            _check_record_nesting(raw_text)
            value = json.loads(raw_text, object_pairs_hook=unique, parse_constant=reject_constant,
                               parse_float=reject_fraction)
        except OSError as exc:
            raise ServerError(f"cannot read record {_safe_error_text(path)}: {_safe_error_text(exc)}") from exc
        except (ValueError, ServerError, RecursionError) as exc:
            raise ServerError(f"invalid record {_safe_error_text(path)}: {_safe_error_text(exc)}") from exc
    finally:
        os.close(fd)
    if type(value) is not dict:
        raise ServerError("invalid object record: " + str(path))
    return value


def _existing_directory(path):
    try:
        mode = path.stat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(mode):
        raise ServerError("not a directory: " + str(path))
    return True


# --- Domains & cooperative endpoint reservation registry ---

def _observation_domain():
    """Identify the local process/network observation domain, or fail closed."""
    if sys.platform == "linux":
        if int(Path("/proc/self/stat").read_bytes().split(b" ", 1)[0]) != os.getpid():
            raise ServerError("procfs does not describe this PID namespace")
        dom = ObservationDomain.parse({
            "platform": "linux",
            "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "pid_ns": os.readlink("/proc/self/ns/pid"),
            "net_ns": os.readlink("/proc/self/ns/net"),
        })
        if dom is None:
            raise ServerError("invalid linux process observation domain")
        return dom
    if sys.platform == "darwin":
        if not _HOST_IS_DARWIN:
            raise ServerError("darwin boot identity unavailable")
        # kern.bootsessionuuid is immutable for the lifetime of this kernel.
        buf = ctypes.create_string_buffer(64)
        size = ctypes.c_size_t(len(buf))
        query = ctypes.CDLL(None, use_errno=True).sysctlbyname
        query.argtypes = (ctypes.c_char_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
                          ctypes.c_void_p, ctypes.c_size_t)
        if query(b"kern.bootsessionuuid", buf, ctypes.byref(size), None, 0) != 0:
            raise ServerError("darwin boot identity unavailable")
        try:
            return DarwinDomain(buf.value.decode("ascii"))
        except ValueError as exc:
            raise ServerError("invalid darwin boot identity") from exc
    raise ServerError("unsupported process observation domain")


def _same_process_domain(record, *, strict=False):
    if record.domain is None or record.domain.platform != sys.platform:
        return False
    try:
        current = _observation_domain()
    except (OSError, ValueError, KeyError, TypeError, ServerError) as exc:
        if strict:
            raise ServerError(f"observation domain unavailable: {exc}") from exc
        return False
    return record.domain == current


def _same_domain(record):
    try:
        return (_same_process_domain(record) and
                (not record.has_endpoint_directory or record.endpoint_directory is not None))
    except (OSError, ValueError, KeyError, TypeError, ServerError):
        return False


def _in_process_domain(record, *, strict=False):
    return True if _same_domain(record) else _same_process_domain(record, strict=strict)


def _endpoint_directory(domain):
    return _state_home() / "endpoint-reservations" / domain.network_key()


def _endpoint_records(directory):
    records = _read_json_record(directory / "owners.json")
    if records is None:
        return {}
    admitted = {}
    for port, owner in records.items():
        parsed = ReservationOwner.from_dict(owner)
        if (not port.isascii() or not port.isdecimal() or len(port) > 5 or
                str(int(port)) != port or not 1 <= int(port) <= 65535 or parsed is None):
            raise ServerError(f"invalid endpoint reservation record {directory / 'owners.json'}")
        admitted[port] = parsed
    return admitted


def _serialize_owners(records):
    return {port: owner.to_dict() for port, owner in records.items()}


def _reservation_groups(directory, records):
    groups = {}
    for port, owner in records.items():
        owner_dict = owner.to_dict()
        key = _record_digest(owner_dict)
        if key not in groups:
            groups[key] = {"owner": owner_dict, "ports": [], "endpoint_directory": str(directory)}
        groups[key]["ports"].append(int(port))
    result = []
    for group in groups.values():
        group["ports"].sort()
        result.append({**group, "reservation_sha256": _record_digest(group)})
    return sorted(result, key=lambda group: (group["owner"]["data_dir"], group["ports"]))


def reservations():
    directory = _endpoint_directory(_observation_domain())
    return {"status": "reservations", "endpoint_directory": str(directory),
            "reservations": _reservation_groups(directory, _endpoint_records(directory))}


def _reserve_endpoints(directory, owner, ports, *, admission_timeout=ADMISSION_TIMEOUT):
    deadline = _admission_deadline(admission_timeout)
    lock_path = directory / ".lock"
    with contextlib.ExitStack() as stack:
        try:
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        except (OSError, UnicodeEncodeError, ValueError) as exc:
            raise ServerError(f"cannot access reservation registry {_safe_error_text(directory)}: "
                              f"{_safe_error_text(exc)}") from exc
        try:
            stack.enter_context(_locked(lock_path, deadline=deadline))
        except Busy:
            raise
        except (OSError, UnicodeEncodeError, ValueError) as exc:
            raise ServerError(f"cannot lock reservation registry {_safe_error_text(lock_path)}: "
                              f"{_safe_error_text(exc)}") from exc
        records = _endpoint_records(directory)
        port_values = ports.values()
        wanted = {str(port) for port in port_values}
        owned_ports = {port for port, previous in records.items() if previous == owner}
        if owned_ports and owned_ports != wanted:
            raise ServerError(f"launch generation {owner.generation} already reserved different ports "
                              f"for {owner.data_dir}; inspect its launch or reservations and reconcile before reuse")
        for previous in records.values():
            if previous != owner and (_same_directory(previous.data_dir, owner.data_dir) or
                                      previous.store_id == owner.store_id):
                raise ServerError(f"data directory {owner.data_dir} already reserved by {previous.data_dir}; "
                                  "inspect its launch or reservations and reconcile before reuse")
            if previous != owner and previous.generation == owner.generation:
                raise ServerError(f"launch generation {owner.generation} already reserved by "
                                  f"{previous.data_dir}; inspect its launch or reservations and reconcile before reuse")
        for port in port_values:
            previous = records.get(str(port))
            if previous is not None and previous != owner:
                raise ServerError(f"endpoint 127.0.0.1:{port} reserved by {previous.data_dir}; "
                                  "inspect its launch or reservations and reconcile before reuse")
        for port in port_values:
            records[str(port)] = owner
        _atomic_json(directory / "owners.json", _serialize_owners(records))


def _endpoints_reserved(record):
    if record.reservation_target is None or record.ports is None:
        return False
    directory, owner = record.reservation_target
    records = _endpoint_records(directory)
    return all(records.get(str(port)) == owner for port in record.ports.values())


def _require_endpoint_identity(record):
    if record.reservation_target is None:
        raise ServerError(f"invalid record {Path(record.data_dir) / 'server.json'}: invalid reservation identity")
    return record.reservation_target


def _release_endpoints(record, *, admission_timeout=ADMISSION_TIMEOUT, busy_as_error=True):
    deadline = _admission_deadline(admission_timeout)
    if not record.has_endpoint_directory:
        return
    directory, owner = _require_endpoint_identity(record)
    if not _existing_directory(directory):
        return
    try:
        with _locked(directory / ".lock", deadline=deadline):
            records = _endpoint_records(directory)
            remaining = {port: witness for port, witness in records.items() if witness != owner}
            if remaining != records:
                _atomic_json(directory / "owners.json", _serialize_owners(remaining))
    except Busy as exc:
        if not busy_as_error:
            raise
        raise ServerError("endpoint reservation cleanup unavailable; retain launch record") from exc


# --- Archive & binary installation ---

def _member_digest(tar, name):
    info = tar.getmember(name)
    if not info.isfile():
        raise ServerError(f"{name} is not a regular archive member")
    with tar.extractfile(info) as source:
        h = hashlib.sha256()
        for block in iter(lambda: source.read(1 << 20), b""):
            h.update(block)
        return h.hexdigest()


def _verify_install(home, expected):
    archive = home / "release.tar.gz"
    if archive.is_symlink() or not archive.is_file() or _sha256(archive) != expected:
        raise ServerError("cached archive is absent or differs from pinned release; repair cache explicitly")
    with tarfile.open(archive, "r:gz") as tar:
        for name in _MEMBERS:
            member = home / name
            if (member.is_symlink() or not member.is_file() or not os.access(member, os.X_OK) or
                    _sha256(member) != _member_digest(tar, name)):
                raise ServerError(f"cached {name} differs from pinned archive; repair cache explicitly")
    return home / "catcafe"


def _resolve_explicit_archive(archive):
    raw = _nonblank_path(archive, "--archive")
    if _home_relative(raw) and os.environ.get("HOME") == "":
        raise ServerError("HOME must be an absolute path to expand --archive")
    try:
        path = Path(raw).expanduser() if _home_relative(raw) else Path(raw)
        os.fsencode(str(path))
    except (RuntimeError, ValueError, UnicodeEncodeError) as exc:
        raise ServerError(f"invalid --archive: {_safe_error_text(exc)}") from exc
    if _home_relative(raw) and not path.is_absolute():
        raise ServerError("HOME must be an absolute path to expand --archive")
    if "\x00" in str(path):
        raise ServerError("--archive contains NUL byte")
    return path.absolute()


def _verify_explicit_archive(path, expected, name):
    try:
        if not path.is_file():
            raise ServerError(f"--archive is not a regular file: {_safe_error_text(path)}")
        actual = _sha256(path)
    except OSError as exc:
        raise ServerError(f"cannot read --archive {_safe_error_text(path)}: {_safe_error_text(exc)}") from exc
    if actual != expected:
        raise ServerError(f"{name} has SHA-256 {actual}, not the pinned {expected}")


def install(archive=None, *, admission_timeout=ADMISSION_TIMEOUT):
    """Publish one verified archive and members; verify bytes again on reuse."""
    archive_path = _resolve_explicit_archive(archive) if archive is not None else None
    deadline = _admission_deadline(admission_timeout)
    system, machine = _target()
    expected = _ARCHIVES[(system, machine)]
    parent = _cache_home() / VERSION
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    home = parent / f"{system}_{machine}-verified"
    name = f"catcafe_{VERSION[1:]}_{system}_{machine}.tar.gz"
    with _locked(parent / f".{system}_{machine}.lock", deadline=deadline):
        if home.is_symlink():
            raise ServerError("refusing symlinked release cache")
        if home.exists():
            if archive_path is not None:
                _verify_explicit_archive(archive_path, expected, name)
            return _verify_install(home, expected)
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            staging = Path(tmp) / "release"
            staging.mkdir(mode=0o700)
            private_archive = staging / "release.tar.gz"
            if archive_path is None:
                gh = shutil.which("gh")
                if gh is None:
                    raise ServerError("downloading the release needs gh with repository access or --archive")
                try:
                    done = subprocess.run([gh, "release", "download", VERSION, "--repo", _REPOSITORY,
                                           "--pattern", name, "--dir", tmp],
                                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                          timeout=_DOWNLOAD_TIMEOUT)
                except subprocess.TimeoutExpired as exc:
                    raise ServerError(f"gh release download timed out after {_DOWNLOAD_TIMEOUT}s") from exc
                if done.returncode:
                    raise ServerError("gh release download failed: " + done.stderr.strip()[-400:])
                archive_path = Path(tmp) / name
            src_label = "--archive" if archive is not None else "archive"
            try:
                if not archive_path.is_file():
                    raise ServerError(f"{src_label} is not a regular file: {_safe_error_text(archive_path)}")
                shutil.copyfile(archive_path, private_archive)
                os.chmod(private_archive, 0o600)
            except OSError as exc:
                raise ServerError(f"cannot read {src_label} {_safe_error_text(archive_path)}: "
                                  f"{_safe_error_text(exc)}") from exc
            actual = _sha256(private_archive)
            if actual != expected:
                raise ServerError(f"{name} has SHA-256 {actual}, not the pinned {expected}")
            with tarfile.open(private_archive, "r:gz") as tar:
                for member in _MEMBERS:
                    info = tar.getmember(member)
                    if not info.isfile():
                        raise ServerError(f"{member} in {name} is not a regular file")
                    with tar.extractfile(info) as src, open(staging / member, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.chmod(staging / member, 0o700)
            _verify_install(staging, expected)
            os.replace(staging, home)
        return home / "catcafe"


# --- Endpoint descriptions & health probes ---

def _endpoints(ports):
    return {"url": "http://127.0.0.1" + ("" if ports.http == 80 else f":{ports.http}"),
            "otlp_http": f"http://127.0.0.1:{ports.otlp_http}",
            "otlp_grpc": f"127.0.0.1:{ports.otlp_grpc}",
            "health": f"http://127.0.0.1:{ports.health}/status"}


def _require_metadata(record):
    if not isinstance(record, LaunchedRecord) or record.metadata is None:
        raise ServerError(f"invalid record {Path(record.data_dir) / 'server.json'}: missing or invalid launch metadata")
    return record.metadata


def _describe(record, status_label="running"):
    meta = _require_metadata(record)
    where = _endpoints(meta.ports)
    env_map = {
        "CAT_CAFE_URL": where["url"], "CAT_CAFE_WORKSPACE": _WORKSPACE,
        "CAT_CAFE_PROJECT": _PROJECT, "CAT_CAFE_MANAGED_DATA": record.data_dir,
        "CAT_CAFE_STORE_ID": meta.store_id, "CAT_CAFE_TOKEN": "",
        "OTEL_EXPORTER_OTLP_ENDPOINT": where["otlp_http"],
        "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": where["otlp_http"] + "/v1/traces",
        "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT": where["otlp_http"] + "/v1/logs",
        "OTEL_EXPORTER_OTLP_TRACES_PROTOCOL": "http/protobuf",
        "OTEL_EXPORTER_OTLP_LOGS_PROTOCOL": "http/protobuf",
        "OTEL_EXPORTER_OTLP_HEADERS": "", "OTEL_EXPORTER_OTLP_TRACES_HEADERS": "",
        "OTEL_EXPORTER_OTLP_LOGS_HEADERS": "", "OTEL_METRICS_EXPORTER": "none",
    }
    inherited = [h for key in ("NO_PROXY", "no_proxy") for h in (os.getenv(key) or "").split(",") if h]
    env_map["NO_PROXY"] = env_map["no_proxy"] = ",".join(
        dict.fromkeys(inherited + ["127.0.0.1", "localhost", "::1"])
    )
    return {"status": status_label, **record.ref_dict(), "version": meta.version,
            "pid": record.pid, **where, "workspace": _WORKSPACE, "project": _PROJECT,
            "store_id": meta.store_id, "provider_enabled": meta.provider_enabled,
            "data_dir": record.data_dir, "log": meta.log, "env": env_map}


class _NoRedirect(HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, *args, **kwargs):
        return None


def _healthy(record):
    if not isinstance(record, LaunchedRecord) or record.metadata is None or not _same_domain(record) or not _endpoints_reserved(record):
        return False
    where = _endpoints(record.metadata.ports)
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(where["health"], timeout=2) as response:
            if response.status != 200:
                return False
        with opener.open(where["url"] + "/api/info", timeout=2) as response:
            if response.status != 200:
                return False
            info = json.loads(response.read(65536))
            return type(info) is dict and info.get("version") == record.metadata.version
    except HTTPError as exc:
        exc.close()
        return False
    except (URLError, OSError, ValueError, RecursionError, AttributeError, http.client.HTTPException):
        return False


# --- OS process observation, reaping & launch-group settlement ---

def _run_ps(args):
    env_map = {"PATH": os.environ.get("PATH") or "/usr/bin:/bin", "LC_ALL": "C", "TZ": "UTC0"}
    return subprocess.run(["ps", *args], capture_output=True, text=True,
                          errors="surrogateescape", env=env_map)


def _ps_escape(text):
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


def _ps(pid, *columns):
    return _run_ps(["-ww"] + [arg for column in columns for arg in ("-o", column + "=")] + ["-p", str(pid)])


_LAUNCHED = {}
_REAPING = {}
_CHILD_OWNER = os.getpid()
_CHILD_LOCKS = {_CHILD_OWNER: threading.RLock()}


def _child_lock():
    """Forked hosts inherit neither the parent's wait authority nor its lock."""
    global _CHILD_OWNER, _LAUNCHED, _REAPING
    pid = os.getpid()
    if pid != _CHILD_OWNER:
        # The child may have started several threads before its first call.
        lock = _CHILD_LOCKS.setdefault(pid, threading.RLock())
        with lock:
            if pid != _CHILD_OWNER:
                _CHILD_LOCKS.pop(_CHILD_OWNER, None)
                _LAUNCHED, _REAPING = {}, {}
                _CHILD_OWNER = pid
    return _CHILD_LOCKS[pid]


def _register_launched(process, generation):
    process._cat_cafe_generation = generation
    with _child_lock():
        if getattr(process, "returncode", None) is None:
            _LAUNCHED[process.pid] = process


def _forget_launched(pid, handle):
    with _child_lock():
        if _LAUNCHED.get(pid) is handle:
            del _LAUNCHED[pid]


_POPEN_POLL = subprocess.Popen.poll


def _poll_child(process):
    # All manager polls hold the child lock and exclude an active manager wait.
    # Custom handles supply their own poll. For the POSIX handle, retain the
    # status from waitpid itself: Popen also uses zero when it sees ECHILD.
    if getattr(process.poll, "__func__", None) is not _POPEN_POLL:
        return process.poll()
    if process.returncode is None:
        try:
            pid, status = os.waitpid(process.pid, os.WNOHANG)
        except ChildProcessError:
            process.returncode = 0  # Popen's terminal bookkeeping; no observed exit code.
        else:
            if pid and (os.WIFEXITED(status) or os.WIFSIGNALED(status)):
                process.returncode = os.waitstatus_to_exitcode(status)
                process._cat_cafe_exit_code = process.returncode
    return process.returncode


def _child_exited(process):
    with _child_lock():
        if getattr(process, "returncode", None) is not None:
            _forget_launched(process.pid, process)
            return True
        if id(process) in _REAPING:
            return False
        if _poll_child(process) is not None:
            _forget_launched(process.pid, process)
            return True
        return False


def _wait_launched(pid, handle, timeout):
    key = id(handle)
    with _child_lock():
        if getattr(handle, "returncode", None) is not None:
            _forget_launched(pid, handle)
            return handle.returncode
        _REAPING[key] = _REAPING.get(key, 0) + 1
    try:
        return handle.wait(timeout=timeout)
    finally:
        with _child_lock():
            remaining = _REAPING.get(key, 0) - 1
            if remaining > 0:
                _REAPING[key] = remaining
            else:
                _REAPING.pop(key, None)
            if getattr(handle, "returncode", None) is not None:
                _forget_launched(pid, handle)


def _signal_group(pgid, sig):
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, sig)


def _signal_unreaped_group(process, sig):
    with _child_lock():
        if id(process) in _REAPING:
            return False
        if getattr(process, "returncode", None) is not None or _poll_child(process) is not None:
            _forget_launched(process.pid, process)
            return False
        _signal_group(process.pid, sig)
        return True


def _signal_failed_start(process, record, sig, exclusive_wait):
    if exclusive_wait and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL:
        # The embedding host leaves wait status for this child to its owner.
        return _signal_unreaped_group(process, sig)
    with _child_lock():
        if id(process) in _REAPING or _child_exited(process):
            return False
    return _signal_launch_member(record, process.pid, sig)


def _reap_launched(pid, generation=None):
    if not _valid_pid(pid):
        return
    with _child_lock():
        launched = _LAUNCHED.get(pid)
    if launched is not None:
        recorded = getattr(launched, "_cat_cafe_generation", None)
        if recorded is not None and (type(generation) is not str or generation != recorded):
            return
        with contextlib.suppress(subprocess.TimeoutExpired):
            _wait_launched(pid, launched, timeout=5)


def _alive(pid, generation=_UNSET):
    if not _valid_pid(pid):
        return False
    with _child_lock():
        launched = _LAUNCHED.get(pid)
        if launched is not None:
            recorded = getattr(launched, "_cat_cafe_generation", None)
            reaping = id(launched) in _REAPING
            if getattr(launched, "returncode", None) is not None:
                _forget_launched(pid, launched)
                if recorded is None or (type(generation) is str and generation == recorded):
                    return False
            elif not reaping:
                same_gen = (recorded is None or generation is _UNSET or
                            (type(generation) is str and generation == recorded))
                if same_gen and _poll_child(launched) is not None:
                    _forget_launched(pid, launched)
                    return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _linux_stat(pid):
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


def _linux_generation(pid, *, strict=False):
    if not _valid_pid(pid):
        return None
    try:
        ticks = _linux_stat(pid)["start_ticks"]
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
    key = LinuxGeneration.parse(boot, ticks)
    if key is None and strict:
        raise ServerError("process generation inspection failed; retain record")
    return key


def _process_liveness(pid, generation=_UNSET):
    if not _valid_pid(pid):
        return "unknown"
    try:
        if not _alive(pid, generation):
            return "stopped"
        threads = None
        if sys.platform == "linux":
            try:
                info = _linux_stat(pid)
                state, threads = info["state"], info.get("num_threads")
            except (OSError, ValueError, IndexError, KeyError, TypeError):
                state = ""
        else:
            done = _ps(pid, "stat")
            state = done.stdout.strip() if done.returncode == 0 else ""
        if type(state) is str and state.startswith(("Z", "X", "x")):
            if sys.platform == "linux":
                if type(threads) is int and 0 <= threads <= 1:
                    return "stopped"
                if type(threads) is int and threads > 1:
                    return "running"
                return "unknown" if _alive(pid, generation) else "stopped"
            return "stopped"
        if type(state) is str and state and state[0] in "RSDTtIUWLPK":
            return "running"
        return "unknown" if _alive(pid, generation) else "stopped"
    except OSError:
        return "unknown"


_DEFAULT_PROCESS_LIVENESS = _process_liveness


def _observe_liveness(pid, generation=_UNSET):
    return _process_liveness(pid, generation) if _process_liveness is _DEFAULT_PROCESS_LIVENESS else _process_liveness(pid)


def _process_identity(pid, generation=_UNSET):
    if not _valid_pid(pid) or not _alive(pid, generation):
        return None
    if sys.platform == "linux":
        try:
            proc = Path("/proc") / str(pid)
            before = _linux_stat(pid)
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            exe = os.readlink(proc / "exe")
            cwd = os.readlink(proc / "cwd")
            command = [os.fsdecode(arg) for arg in (proc / "cmdline").read_bytes().split(b"\0")[:-1]]
            after = _linux_stat(pid)
            if (before["start_ticks"] != after["start_ticks"] or before["pgid"] != after["pgid"] or
                    after["state"] in ("Z", "X", "x") or not command):
                return None
            gen = LinuxGeneration.parse(boot, after["start_ticks"])
            if (gen is None or not _is_canonical_abs_path(cwd) or
                    not _valid_pid(after["pgid"])):
                return None
            return LinuxWitness(pgid=after["pgid"], generation=gen, exe=exe, cwd=cwd, command=tuple(command))
        except (OSError, ValueError, IndexError):
            return None
    try:
        done = _ps(pid, "pgid", "lstart", "command")
    except OSError:
        return None
    parts = done.stdout.rstrip("\n").lstrip().split(maxsplit=6)
    if done.returncode or len(parts) != 7 or not parts[0].isdigit():
        return None
    start_key = DarwinStartKey.parse(" ".join(parts[1:6]))
    if start_key is None:
        return None
    try:
        return DarwinWitness(pgid=int(parts[0]), start_key=start_key, command=parts[6])
    except ValueError:
        return None


_DEFAULT_PROCESS_IDENTITY = _process_identity


def _observe_identity(pid, generation=_UNSET):
    return _process_identity(pid, generation) if _process_identity is _DEFAULT_PROCESS_IDENTITY else _process_identity(pid)


def _record_linux_generation(record):
    if isinstance(record, LaunchedRecord):
        return record.linux_generation
    if isinstance(record, LegacyIncompleteRecord) and isinstance(record.observable_generation, LinuxGeneration):
        return record.observable_generation
    return None


def _record_darwin_start(record):
    if isinstance(record, LaunchedRecord):
        return record.darwin_start_key
    if isinstance(record, LegacyIncompleteRecord) and isinstance(record.observable_generation, DarwinStartKey):
        return record.observable_generation
    return None


def _generation_relation(record, *, strict=False):
    if sys.platform != "linux" or not _in_process_domain(record, strict=strict):
        return "unknown"
    recorded = _record_linux_generation(record)
    if recorded is None or record.pid is None:
        return "unknown"
    observed = _linux_generation(record.pid, strict=True) if strict else _linux_generation(record.pid)
    if observed is None:
        return "unknown"
    if not isinstance(observed, LinuxGeneration):
        if strict:
            raise ServerError("process generation inspection failed; retain record")
        return "unknown"
    if observed.boot != recorded.boot:
        return "unknown"
    return "same" if observed == recorded else "different"


def _matches_launch_witness(record, candidate, pid):
    if isinstance(record.domain, LinuxDomain):
        return (isinstance(candidate, LinuxWitness) and candidate.pgid == pid and
                candidate.generation.boot == record.domain.boot and _same_directory(candidate.cwd, record.data_dir))
    return isinstance(record.domain, DarwinDomain) and isinstance(candidate, DarwinWitness) and candidate.pgid == pid


def _ours(record):
    if (not isinstance(record, LaunchedRecord) or record.unsettled is not None or
            not _same_domain(record) or not isinstance(record.witness, ProcessWitness)):
        return False
    current = _observe_identity(record.pid, record.generation)
    return _matches_launch_witness(record, current, record.pid) and current.same_identity_as(record.witness)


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


def _darwin_process_environ(pid, *, strict=False):
    """Read exact NUL-delimited envp entries on macOS via CTL_KERN/KERN_PROCARGS2."""
    if not _valid_pid(pid):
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
            if ctypes.get_errno() in unreadable:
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
            if entry:
                entries.append(entry)
        if not truncated:
            return entries
    if strict:
        raise ServerError("process inspection failed; retain record")
    return None


def _launch_token_carriers(generation, *, strict=False):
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
        return found
    try:
        done = _run_ps(["-A", "-o", "pid="])
    except OSError as exc:
        if strict:
            raise ServerError("process inspection failed; retain record") from exc
        return []
    if done.returncode != 0 or not done.stdout.strip():
        if strict:
            raise ServerError("process inspection failed; retain record")
        return []
    found = []
    for line in done.stdout.splitlines():
        text = line.strip()
        if not (text.isascii() and text.isdecimal() and len(text) <= 10 and int(text) <= 2**31 - 1):
            if strict:
                raise ServerError("process inspection failed; retain record")
            continue
        pid = int(text)
        if _valid_pid(pid):
            env_entries = _darwin_process_environ(pid, strict=strict)
            if env_entries is not None and token_bytes in env_entries:
                found.append(pid)
    return found


def _carries_launch(pid, generation, *, strict=False):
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
    env_entries = _darwin_process_environ(pid, strict=strict)
    return env_entries is not None and token_bytes in env_entries


def _matches_start(record, current, pid):
    if not _matches_launch_witness(record, current, pid):
        return False
    if isinstance(current, LinuxWitness):
        suffix = (record.binary, *_COLLECTOR_OPTIONS)
        matches_binary = current.command[-1] == record.binary or current.command[-len(suffix):] == suffix
    else:
        try:
            binary = _ps_escape(record.binary)
        except UnicodeEncodeError:
            return False
        commands = (binary, " ".join((binary, *_COLLECTOR_OPTIONS)))
        matches_binary = any(current.command == cmd or current.command.endswith(" " + cmd) for cmd in commands)
    return matches_binary and _carries_launch(pid, record.generation)


def _interrupted_launch_witness(record):
    if (not isinstance(record, (LaunchedRecord, StartingNoPidRecord)) or
            record.unsettled is not None or not _same_domain(record) or
            record.generation is None or record.binary is None):
        return None
    if isinstance(record, LaunchedRecord):
        if record.phase != "starting" or isinstance(record.witness, ProcessWitness):
            return None
        prior_lgen = record.witness if isinstance(record.witness, LinuxGeneration) else None
        candidates = [record.pid]
    elif isinstance(record, StartingNoPidRecord):
        prior_lgen = None
        candidates = _launch_token_carriers(record.generation)
    else:
        return None
    found = []
    for pid in candidates:
        current = _observe_identity(pid, record.generation)
        if (_matches_start(record, current, pid) and
                (prior_lgen is None or current.generation == prior_lgen)):
            found.append((pid, current))
    return found[0] if len(found) == 1 else None


def _superseded(record):
    if sys.platform == "darwin":
        if not _in_process_domain(record) or record.pid is None:
            return False
        recorded = _record_darwin_start(record)
        if recorded is None:
            return False
        current = _observe_identity(record.pid, record.generation)
        return isinstance(current, DarwinWitness) and current.start_key != recorded
    return _generation_relation(record) == "different"


def _state_superseded(record):
    try:
        return _superseded(record)
    except (OSError, ValueError, KeyError):
        return False


def _ownership(record):
    """Classify recorded evidence, returning (classification, maybe_enriched_record)."""
    if record.unsettled is not None:
        try:
            if _marked_leader_may_run(record):
                return "unknown", record
        except (OSError, ServerError):
            return "unknown", record
        return "stopped", record
    if isinstance(record, ReservingRecord):
        return ("stopped" if _same_domain(record) else "unknown"), record
    # Only a coherent unphased Linux key admits legacy passive exit observation.
    if (isinstance(record, LegacyIncompleteRecord) and not record.unphased_generation) or not _same_domain(record):
        return "unknown", record
    if isinstance(record, StartingNoPidRecord) or (isinstance(record, LaunchedRecord) and record.phase == "starting"):
        found = _interrupted_launch_witness(record)
        if found is not None:
            enriched = record.with_witness(*found)
            if isinstance(enriched, LaunchedRecord) and isinstance(enriched.witness, ProcessWitness):
                return "owned", enriched
            return "unknown", record
        if isinstance(record, StartingNoPidRecord):
            return "unknown", record
    if sys.platform == "linux":
        if _record_linux_generation(record) is None:
            return "unknown", record
    elif not isinstance(record, LaunchedRecord) or not isinstance(record.witness, DarwinWitness):
        return "unknown", record
    observed = _observe_liveness(record.pid, record.generation)
    if observed == "stopped":
        return "stopped", record
    try:
        if _superseded(record):
            return "stopped", record
        if observed == "running" and _ours(record):
            return "owned", record
    except (OSError, ValueError, KeyError):
        pass
    return ("stopped" if _observe_liveness(record.pid, record.generation) == "stopped" else "unknown"), record


def _persist_witness(data, record):
    observed, enriched = _ownership(record)
    if observed == "owned" and enriched is not record:
        _atomic_json(data / "server.json", enriched.to_raw_dict())
    return observed, enriched


def read_state(data):
    """Read and admit server.json into a frozen LaunchRecord, or None if absent."""
    canon = _canonical_data_dir(data)
    raw = _read_json_record(canon / "server.json")
    return None if raw is None else LaunchRecord.from_dict(canon, raw)


def _store_identity(data, create=False):
    store = data / "store"
    path = store / "identity.json"
    for target in (store, path):
        if target.is_symlink():
            raise ServerError(f"managed storage must not be a symlink: {_safe_error_text(target)}")
    if create:
        store.mkdir(exist_ok=True, mode=0o700)
        for name in ("cat_cafe.db", "cat_cafe.db-wal", "cat_cafe.db-shm", "traces", "messages", "wasm-cache"):
            if (store / name).is_symlink():
                raise ServerError(f"managed storage path must not be a symlink: {_safe_error_text(store / name)}")
        if not path.exists():
            _atomic_json(path, {"store_id": secrets.token_hex(16)})
    for target in (store, path):
        if target.is_symlink():
            raise ServerError(f"managed storage must not be a symlink: {_safe_error_text(target)}")
    record = _read_json_record(path)
    if record is None:
        raise ServerError(f"managed storage identity {path} is unavailable")
    identity = record.get("store_id")
    if not _valid_digest(identity, length=32):
        raise ServerError(f"invalid managed storage identity in {path}")
    return identity


def _owned_launch_integrity(record, data):
    _require_metadata(record)
    return _endpoints_reserved(record), _store_identity(data)


def _managed_source(data, url, expected=None, *, check_health=True):
    canon = _canonical_data_dir(data)
    if not _existing_directory(canon):
        raise ServerError("managed CAT Cafe data directory is unavailable")
    record = read_state(canon)
    if not isinstance(record, LaunchedRecord) or not _ours(record):
        raise ServerError("managed CAT Cafe source is not established")
    reserved, identity = _owned_launch_integrity(record, canon)
    meta = _require_metadata(record)
    normalized_url = (url[:-1] if url.endswith("/") else url) if type(url) is str else None
    if (normalized_url is None or record.phase != "running" or not reserved or
            _endpoints(meta.ports)["url"] != normalized_url or
            identity != meta.store_id or (check_health and not _healthy(record))):
        raise ServerError("managed CAT Cafe source is not established")
    if expected is not None and (type(expected) is not str or meta.store_id != expected):
        raise ServerError("managed CAT Cafe storage identity changed")
    return meta.store_id


@contextlib.contextmanager
def managed_access(data, url, expected):
    """Share the realization lifetime with other requests, exclude mutation."""
    if not _valid_digest(expected, length=32):
        raise ServerError("managed CAT Cafe storage identity is required")
    canon = _canonical_data_dir(data)
    if not _existing_directory(canon):
        raise ServerError("managed CAT Cafe data directory is unavailable")
    if not _has_lifecycle_files(canon):
        raise ServerError("managed CAT Cafe source is not established")
    with _lifecycle_lock(canon, shared=True):
        _managed_source(canon, url, expected, check_health=False)
        yield canon


# --- Startup, port probing & local environment ---

def _port_free(port):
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
                    continue
                return False
            return False
    return False


def _tail(path, lines=20, limit=64 * 1024):
    try:
        with open(path, "rb") as log:
            log.seek(max(0, log.seek(0, os.SEEK_END) - limit))
            return "\n".join(log.read().decode(errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def _provider_credentials():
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


def _local_environment(data, binary, ports, providers=False):
    if type(providers) is not bool:
        raise ServerError("providers must be a boolean")
    env_map = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "TMP", "TEMP",
                                          "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR")
               if k in os.environ}
    store = data / "store"
    env_map.update({
        "CAT_HTTP_ENDPOINT": f"127.0.0.1:{ports.http}",
        "CAT_OTLP_GRPC_ENDPOINT": f"127.0.0.1:{ports.otlp_grpc}",
        "CAT_OTLP_HTTP_ENDPOINT": f"127.0.0.1:{ports.otlp_http}",
        "CAT_HEALTH_ENDPOINT": f"127.0.0.1:{ports.health}",
        "DATA_DIR": str(store), "TRACE_DATA_DIR": str(store / "traces"),
        "DB_DRIVER": "sqlite", "DB_DSN": str(store / "cat_cafe.db"),
        "CAT_PLUGIN_DIR": str(binary.parent),
        "CAT_WASM_CACHE_DIR": str(store / "wasm-cache"),
        "CAT_ONLINE_EVALS": "false", "NO_PROXY": "127.0.0.1,localhost,::1",
        "no_proxy": "127.0.0.1,localhost,::1",
    })
    if providers:
        env_map.update(_provider_credentials())
    return env_map


# This short-lived child keeps its PID and session across exec. Until it
# receives the complete generation from the parent it cannot run CAT Cafe.
# The control socket closes at exec, so only the bootstrap can report rejection.
_EXEC_BOOTSTRAP = r"""
import os, signal, socket, sys

fd, timeout, binary, token_key, *options = sys.argv[1:]
control = socket.socket(fileno=int(fd))
control.set_inheritable(False)
control.settimeout(float(timeout))
try:
    with control.makefile("rb") as reader:
        grant = reader.read(33)
    if len(grant) != 33 or grant[:1] != b"G":
        sys.exit(125)
    generation = grant[1:].decode("ascii")
    env = dict(os.environ)
    env.pop("LC_CTYPE", None)  # CPython may add this while coercing its locale.
    env[token_key] = generation
    for name in ("SIGPIPE", "SIGXFZ", "SIGXFSZ"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.SIG_DFL)
    control.sendall(b"+")  # The complete grant was received; exec still must be observed.
    os.execve(binary, [binary, *options], env)
except Exception as exc:
    try:
        print(f"CAT Cafe exec failed: {exc}", file=sys.stderr, flush=True)
    finally:
        control.sendall(b"!")
    sys.exit(126)
"""


def _grant_launch(control, generation, deadline):
    control.sendall(b"G" + generation.encode("ascii"))
    control.settimeout(max(0, deadline - time.monotonic()))
    reply = control.recv(1)
    if reply not in (b"+", b"!"):
        raise ServerError("inconclusive launch acknowledgment")
    return reply == b"!"


def _bootstrap_refused(control):
    # A fork of the embedding process can retain the bootstrap's socket end.
    # Neither its closure nor the absence of a byte identifies the target.
    try:
        return control.recv(1) == b"!"
    except BlockingIOError:
        return False


def _child_exit_error(process, log_path):
    observed = getattr(process, "_cat_cafe_exit_code", None)
    if observed is None and process.returncode != 0:
        observed = process.returncode
    status = f"with status {observed}" if observed is not None else "(status unavailable)"
    return ServerError(f"CAT Cafe exited {status}:\n" + _tail(log_path))


def _validate_launch_environment(archive):
    if archive is None:
        _target()
    _cache_home()
    _state_home()
    domain = _observation_domain()
    return domain, _endpoint_directory(domain)


def start(data, ports, archive=None, timeout=60, providers=False, *, allow_online_rule_jobs=False,
          admission_timeout=ADMISSION_TIMEOUT, exclusive_child_wait=False):
    """Start CAT Cafe. Judge credentials require both providers and allow_online_rule_jobs.

    A host may promise that only this manager waits for its child via exclusive_child_wait.
    """
    if type(exclusive_child_wait) is not bool:
        raise ServerError("exclusive_child_wait must be a boolean")
    admitted_ports = Ports.require(ports)
    if type(providers) is not bool:
        raise ServerError("providers must be a boolean")
    if type(allow_online_rule_jobs) is not bool:
        raise ServerError("allow_online_rule_jobs must be a boolean")
    if providers != allow_online_rule_jobs:
        raise ServerError("paid startup requires both --enable-providers and --allow-online-rule-jobs: "
                          "v0.11.0 can charge for queued jobs and new jobs scheduled by online rules")
    archive_path = None
    if archive is not None:
        archive_path = _resolve_explicit_archive(archive)
        system, machine = _target()
        name = f"catcafe_{VERSION[1:]}_{system}_{machine}.tar.gz"
        _verify_explicit_archive(archive_path, _ARCHIVES[(system, machine)], name)
    _validate_timeout(timeout, "startup timeout", low=0, high=600)
    _admission_deadline(admission_timeout)
    canon = _canonical_data_dir(data)
    if any(ch in str(canon) for ch in ("?", "#", "\n", "\r")):
        raise ServerError("data directory has an ambiguous SQLite path")
    if not _existing_directory(canon) or not _has_lifecycle_files(canon):
        if providers:
            _provider_credentials()
        _validate_launch_environment(archive_path)
    canon.mkdir(parents=True, exist_ok=True, mode=0o700)
    if canon.stat().st_mode & 0o077:
        raise ServerError(f"data directory {canon} is accessible to other users; "
                          "choose a private dedicated directory (chmod 700)")
    with _lifecycle_lock(canon, timeout=admission_timeout):
        return _start_locked(canon, admitted_ports, archive_path, timeout, providers,
                             admission_timeout=admission_timeout, exclusive_child_wait=exclusive_child_wait)


def _start_locked(data, ports, archive, timeout, providers, *, admission_timeout=ADMISSION_TIMEOUT,
                  exclusive_child_wait=False):
    prev = read_state(data)
    retired_predecessor = False
    if prev is not None:
        observed, prev = _persist_witness(data, prev)
        if observed == "owned":
            reserved, identity = _owned_launch_integrity(prev, data)
            meta = _require_metadata(prev)
            if meta.version != VERSION or meta.ports != ports or meta.provider_enabled != providers:
                raise ServerError("server already runs with different configuration; stop it first")
            ready = (prev.phase in ("starting", "running") and reserved and
                     identity == meta.store_id and _healthy(prev))
            if prev.phase == "starting" and ready and _ours(prev):
                prev = prev.with_phase("running")
                _atomic_json(data / "server.json", prev.to_raw_dict())
                return {**_describe(prev), "already_running": True}
            if prev.phase == "running" and ready:
                return {**_describe(prev), "already_running": True}
            raise ServerError("owned server is unhealthy or storage changed; inspect before restart")
        if observed != "stopped":
            raise ServerError("server ownership is unknown; do not overwrite the launch record")
        if providers:
            _provider_credentials()
        domain, ep_dir = _validate_launch_environment(archive)
        unsettled = _retire_launch(data, prev, admission_timeout=admission_timeout, pre_signalled=False)
        if unsettled:
            raise ServerError("the previous launch's process group is unsettled (members may still run); "
                              "its record and endpoint reservation are kept. Once they have ended, retire "
                              f"it with reconcile --expected-record {unsettled['record_sha256']}")
        retired_predecessor = True
    else:
        if providers:
            _provider_credentials()
        domain, ep_dir = _validate_launch_environment(archive)
    try:
        binary = (install(archive, admission_timeout=admission_timeout)
                  if admission_timeout != ADMISSION_TIMEOUT else install(archive)).resolve()
    except Busy as exc:
        if retired_predecessor:
            raise ServerError(str(exc)) from exc
        raise
    identity = _store_identity(data, create=True)
    env_map = _local_environment(data, binary, ports, providers)
    log_path = data / "server.log"
    gen = secrets.token_hex(16)
    record = LaunchRecord.from_dict(data, {
        "pid": None, "version": VERSION, "binary": str(binary), "ports": ports.to_dict(),
        "data_dir": str(data), "log": str(log_path), "store_id": identity,
        "provider_enabled": providers, "generation": gen,
        "domain": domain.to_dict(), "endpoint_directory": str(ep_dir), "phase": "reserving",
    })
    _atomic_json(data / "server.json", record.to_raw_dict())
    process, refused, pid_persisted = None, False, False
    launch_stage = "not_launched"
    try:
        try:
            if admission_timeout != ADMISSION_TIMEOUT:
                _reserve_endpoints(record.endpoint_directory, record.owner, record.ports,
                                   admission_timeout=admission_timeout)
            else:
                _reserve_endpoints(record.endpoint_directory, record.owner, record.ports)
        except Busy as exc:
            refused = True
            if retired_predecessor:
                raise ServerError(str(exc)) from exc
            raise
        except ServerError:
            refused = True
            raise
        busy = [f"{label}={port}" for label, port in ports.items() if not _port_free(port)]
        if busy:
            raise ServerError("ports in use on 127.0.0.1: " + ", ".join(busy))
        record = record.to_starting_no_pid()
        _atomic_json(data / "server.json", record.to_raw_dict())
        deadline = time.monotonic() + timeout
        control, child_control = socket.socketpair()
        with control, child_control:
            try:
                fd = os.open(log_path, os.O_CREAT | os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "ab") as log:
                    exclusive_wait = exclusive_child_wait and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL
                    process = subprocess.Popen(
                        [sys.executable, "-I", "-S", "-c", _EXEC_BOOTSTRAP,
                         str(child_control.fileno()), str(timeout), str(binary), _LAUNCH_ENV, *_COLLECTOR_OPTIONS],
                        cwd=data, stdin=subprocess.DEVNULL, env=env_map, stdout=log,
                        stderr=subprocess.STDOUT, pass_fds=(child_control.fileno(),), start_new_session=True)
                child_control.close()
                record = record.with_spawned_pid(process.pid)
                _atomic_json(data / "server.json", record.to_raw_dict())
                pid_persisted = True
                _register_launched(process, gen)
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ServerError(f"CAT Cafe did not become healthy within {timeout}s")
                control.settimeout(remaining)
                launch_stage = "grant_in_flight"
                rejected = _grant_launch(control, gen, deadline)
                launch_stage = "not_launched" if rejected else "observing"
            finally:
                # Explicit shutdown also delivers EOF through aliases inherited by
                # a fork in the host; a partial or absent grant cannot start CAT Cafe.
                with contextlib.suppress(OSError):
                    control.shutdown(socket.SHUT_WR)
            # Never wait for close-on-exec EOF from a possibly shared socket.
            control.setblocking(False)
            while True:
                if rejected or _bootstrap_refused(control):
                    launch_stage = "not_launched"
                    raise ServerError("CAT Cafe executable could not start:\n" + _tail(log_path))
                if not _same_domain(record):
                    raise ServerError("launch observation domain changed")
                if isinstance(domain, LinuxDomain) and record.linux_generation is None and not _child_exited(process):
                    key = _linux_generation(process.pid)
                    if key is not None and key.boot == domain.boot and not _child_exited(process):
                        record = record.with_partial_linux_generation(key)
                        _atomic_json(data / "server.json", record.to_raw_dict())
                candidate = _observe_identity(process.pid, gen)
                if _child_exited(process):
                    if _bootstrap_refused(control):
                        launch_stage = "not_launched"
                        raise ServerError("CAT Cafe executable could not start:\n" + _tail(log_path))
                    raise _child_exit_error(process, log_path)
                if _matches_start(record, candidate, process.pid):
                    prior = record.linux_generation
                    if prior is not None and isinstance(candidate, LinuxWitness) and candidate.generation != prior:
                        raise ServerError("launched process generation changed during witness acquisition")
                    record = record.with_witness(process.pid, candidate)
                    _atomic_json(data / "server.json", record.to_raw_dict())
                    break
                if time.monotonic() >= deadline:
                    raise ServerError("cannot establish identity of launched server")
                time.sleep(0.05)
        while time.monotonic() < deadline:
            if _child_exited(process):
                raise _child_exit_error(process, log_path)
            if _healthy(record) and _ours(record):
                record = record.with_phase("running")
                _atomic_json(data / "server.json", record.to_raw_dict())
                return _describe(record)
            time.sleep(0.25)
        raise ServerError(f"CAT Cafe did not become healthy within {timeout}s:\n" + _tail(log_path))
    except BaseException as failure:
        if launch_stage == "grant_in_flight":
            raise ServerError("launch interrupted while spawning; a server may be running: launch "
                              f"record and reservation retained ({type(failure).__name__})") from failure
        try:
            if process is not None:
                if isinstance(record, StartingNoPidRecord):
                    record = record.with_spawned_pid(process.pid)
                if not pid_persisted:
                    _atomic_json(data / "server.json", record.to_raw_dict())
                _register_launched(process, gen)
                if launch_stage == "not_launched":
                    # No grant, or a definite pre-exec rejection. Only the
                    # bootstrap can remain, and it exits when its socket closes.
                    _wait_launched(process.pid, process, timeout=10)
                    _forget_launched(process.pid, process)
                    process = None
            if process is None:
                if not refused:
                    if admission_timeout != ADMISSION_TIMEOUT:
                        _release_endpoints(record, admission_timeout=admission_timeout, busy_as_error=True)
                    else:
                        _release_endpoints(record)
                unsettled = _settle_record(data, record, True)
            else:
                try:
                    if _signal_failed_start(process, record, signal.SIGTERM, exclusive_wait):
                        try:
                            _wait_launched(process.pid, process, timeout=10)
                        except subprocess.TimeoutExpired:
                            if _signal_failed_start(process, record, signal.SIGKILL, exclusive_wait):
                                _wait_launched(process.pid, process, timeout=10)
                finally:
                    if getattr(process, "returncode", None) is not None:
                        _forget_launched(process.pid, process)
                if getattr(process, "returncode", None) is None:
                    raise ServerError("launched process exit not established (possibly being reaped concurrently)")
                unsettled = _retire_launch(data, record, release=not refused,
                                           admission_timeout=admission_timeout, pre_signalled=True)
        except Exception as cleanup:
            raise ServerError(f"launch cleanup failed ({cleanup}); launch record retained; "
                              f"launch failed first: {failure}") from failure
        if unsettled and isinstance(failure, Exception):
            raise ServerError(f"{failure}\nIts process group is unsettled (members may still run); its record "
                              "and endpoint reservation are kept. Once they have ended, retire it with "
                              f"reconcile --expected-record {unsettled['record_sha256']}") from failure
        raise


# --- Signalling, group settlement & retirement ---

def _pidfd_signal(record, sig):
    if not (hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal")):
        return False
    try:
        fd = os.pidfd_open(record.pid)
    except OSError as exc:
        if exc.errno in (errno.ENOSYS, errno.EPERM):
            return False
        raise
    try:
        if not _ours(record):
            raise ServerError("process ownership changed; refusing signal")
        signal.pidfd_send_signal(fd, sig)
    except OSError as exc:
        if exc.errno in (errno.ENOSYS, errno.EPERM):
            return False
        raise
    finally:
        os.close(fd)
    return True


def _signal_owned(record, sig):
    if not _ours(record):
        raise ServerError("process ownership changed; refusing signal")
    if _pidfd_signal(record, sig):
        return
    if not _ours(record):
        raise ServerError("process ownership changed; refusing signal")
    os.kill(record.pid, sig)


def _group_members(pgid):
    if sys.platform == "linux":
        members = []
        for entry in Path("/proc").iterdir():
            if entry.name.isdigit():
                try:
                    if _linux_stat(int(entry.name))["pgid"] == pgid:
                        members.append(int(entry.name))
                except (FileNotFoundError, ProcessLookupError):
                    continue
                except (OSError, ValueError, IndexError) as exc:
                    raise ServerError("process group inspection failed; retain record") from exc
        return members
    done = _run_ps(["-A", "-o", "pid=,pgid="])
    if done.returncode != 0 or not done.stdout.strip():
        raise ServerError("process group inspection failed; retain record")
    members = []
    for line in done.stdout.splitlines():
        fields = line.split()
        if len(fields) != 2 or not all(field.isascii() and field.isdecimal() for field in fields):
            raise ServerError("process group inspection failed; retain record")
        if fields[1] == str(pgid):
            members.append(int(fields[0]))
    return members


def _live_members(pgid, generation=_UNSET):
    return [m for m in _group_members(pgid) if _observe_liveness(m, generation) != "stopped"]


def _darwin_member_token(lib, pid):
    # Mach returns the kernel's audit token for this task-name port. The
    # lookup requires a live task and is subject to the host's access policy.
    port_type = ctypes.c_uint32
    caller = port_type.in_dll(lib, "mach_task_self_")
    task = port_type()
    if lib.task_name_for_pid(caller, pid, ctypes.byref(task)) != 0 or not task.value:
        raise ServerError("cannot identify launch group member; retain record")
    try:
        token = (ctypes.c_uint32 * 8)()  # audit_token_t
        count = ctypes.c_uint32(len(token))
        if lib.task_info(task, 15, token, ctypes.byref(count)) != 0 or count.value != len(token):
            raise ServerError("cannot obtain launch group member audit token; retain record")
        return token
    finally:
        lib.mach_port_deallocate(caller, task)


def _signal_launch_member(record, pid, sig):
    """Check this member's launch evidence after acquiring its kernel identity."""
    if not isinstance(record, LaunchedRecord) or not _valid_generation(record.generation):
        return False

    def matches():
        return os.getpgid(pid) == record.pid and _carries_launch(pid, record.generation, strict=True)

    try:
        if sys.platform == "linux":
            fd = os.pidfd_open(pid)
            try:
                if not matches():
                    return False
                signal.pidfd_send_signal(fd, sig)
            finally:
                os.close(fd)
        elif _HOST_IS_DARWIN and sys.platform == "darwin":
            lib = ctypes.CDLL(None)
            deliver = lib.proc_signal_with_audittoken
            token = _darwin_member_token(lib, pid)
            if not matches():
                return False
            error = deliver(token, sig)
            if error:
                raise OSError(error, os.strerror(error))
        else:
            return False
    except ProcessLookupError:
        return False
    except (AttributeError, ValueError) as exc:
        raise ServerError("generation-bound group member signalling unavailable; retain record") from exc
    return True


def _settlement_status(record, *, kill=False):
    """Single settlement rule over LaunchRecord variants.

    Returns (settled, signalled). Only ReservingRecord settles without a valid
    PID; StartingNoPidRecord and PID-less LegacyIncompleteRecord fail closed.
    """
    if isinstance(record, LegacyIncompleteRecord):
        if (record.pid is None or record.domain is None or
                (record.has_endpoint_directory and record.reservation_target is None) or
                (record.generation is None and (record.has_endpoint_directory or
                                                (record.unsettled is None and not record.unphased_generation)))):
            return False, False
        try:
            if not _in_process_domain(record, strict=True):
                return False, False
            if record.unsettled is not None and _marked_leader_may_run(record):
                return False, False
            if not (record.unphased_generation and _state_superseded(record)) and _live_members(record.pid, record.generation):
                return False, False
            return (record.generation is None or not _launch_token_carriers(record.generation, strict=True)), False
        except (OSError, ServerError):
            return False, False
    if not kill and record.unsettled is not None:
        return False, False
    if isinstance(record, ReservingRecord):
        return True, False
    if isinstance(record, StartingNoPidRecord) or record.pid is None:
        return False, False
    gen = record.generation
    if gen is None and record.has_endpoint_directory:
        return False, False
    signalled = False
    try:
        if not _in_process_domain(record, strict=True):
            return False, False
        if not _state_superseded(record):
            members = _live_members(record.pid, gen)
            if members:
                if not kill or gen is None:
                    return False, False
                # The pinned evaluator runs Python in-process. After the
                # server exits, these children cannot create another plugin.
                for member in members:
                    if _signal_launch_member(record, member, signal.SIGKILL):
                        signalled = True
                deadline = time.monotonic() + 2
                while _live_members(record.pid, gen):
                    if not signalled or time.monotonic() >= deadline:
                        return False, signalled
                    time.sleep(0.05)
        return (not _launch_token_carriers(gen, strict=True) if gen is not None else True), signalled
    except (OSError, ServerError):
        return False, signalled


def _settle_record(data, record, settled):
    record_path = data / "server.json"
    if settled:
        _remove_launch_record(data)
        return {}
    if record.unsettled is not None:
        return {"launch_group": "unsettled", **record.ref_dict()}
    marked = record.with_unsettled()
    _atomic_json(record_path, marked.to_raw_dict())
    return {"launch_group": "unsettled", **marked.ref_dict()}


def _retire_launch(data, record, *, release=True, admission_timeout=ADMISSION_TIMEOUT, pre_signalled=True):
    settled, did_signal = _settlement_status(record, kill=not isinstance(record, LegacyIncompleteRecord))
    if _in_process_domain(record) and not _state_superseded(record):
        _reap_launched(record.pid, record.generation)
    if release and settled:
        busy_as_error = pre_signalled or did_signal
        if admission_timeout != ADMISSION_TIMEOUT or not busy_as_error:
            _release_endpoints(record, admission_timeout=admission_timeout, busy_as_error=busy_as_error)
        else:
            _release_endpoints(record)
    elif release and record.has_endpoint_directory and (
            record.unsettled is None or (isinstance(record, LegacyIncompleteRecord) and record.generation is not None)):
        _require_endpoint_identity(record)
    return _settle_record(data, record, settled)


def _same_linux_generation(record, *, strict=False):
    return _generation_relation(record, strict=strict) == "same"


def _same_darwin_start(record, *, strict=False):
    if sys.platform != "darwin" or not _in_process_domain(record, strict=strict) or record.pid is None:
        return False
    return _darwin_pid_has_start(record, strict=strict)


def _darwin_pid_has_start(record, *, strict=False):
    recorded = _record_darwin_start(record)
    if recorded is None:
        return False
    try:
        done = _ps(record.pid, "lstart")
    except OSError as exc:
        if strict:
            raise ServerError("process inspection failed; retain record") from exc
        return False
    if done.returncode != 0:
        if strict and _alive(record.pid, record.generation):
            raise ServerError("process inspection failed; retain record")
        return False
    observed = DarwinStartKey.parse(done.stdout.rstrip("\n").strip(" "))
    if observed is None:
        if strict and _alive(record.pid, record.generation):
            raise ServerError("process inspection failed; retain record")
        return False
    return observed == recorded


def _recorded_process_running(record, *, strict=False):
    if _record_linux_generation(record) is not None:
        return _same_linux_generation(record, strict=strict)
    return _record_darwin_start(record) is not None and _same_darwin_start(record, strict=strict)


def _marked_leader_may_run(record):
    return (_recorded_process_running(record, strict=True) and
            _observe_liveness(record.pid, record.generation) != "stopped")


def _shutdown_observation(record):
    try:
        observed, _ = _ownership(record)
        if observed in ("owned", "stopped"):
            return observed
        if _recorded_process_running(record, strict=True):
            return "unwitnessed"
        return "stopped" if _ownership(record)[0] == "stopped" else "changed"
    except (OSError, ServerError):
        return "unwitnessed"


def _signal_if_owned(record, sig, deadline):
    while True:
        try:
            _signal_owned(record, sig)
            return
        except (ServerError, OSError) as exc:
            observed = _shutdown_observation(record)
            if observed == "stopped":
                return
            if observed == "changed":
                raise
            if time.monotonic() >= deadline:
                raise ServerError(f"{signal.Signals(sig).name} not delivered before its deadline "
                                  "(ownership not re-witnessed, or the signal refused); retain record") from exc
        time.sleep(0.1)


def _await_shutdown(record, deadline):
    while True:
        observed = _shutdown_observation(record)
        if observed == "stopped":
            return True
        if observed == "changed":
            raise ServerError("server ownership changed or is unknown during shutdown; retain record")
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)


def stop(data, timeout=15, *, admission_timeout=ADMISSION_TIMEOUT):
    _validate_timeout(timeout, "stop timeout", low=0, high=600)
    _admission_deadline(admission_timeout)
    canon = _canonical_data_dir(data)
    if not _existing_directory(canon) or not _has_lifecycle_files(canon):
        return {"status": "unrecorded", "data_dir": str(canon)}
    with _lifecycle_lock(canon, timeout=admission_timeout):
        record = read_state(canon)
        if record is None:
            return {"status": "unrecorded", "data_dir": str(canon)}
        observed, record = _persist_witness(canon, record)
        if observed == "unknown":
            raise ServerError("server ownership is unknown; refusing to signal or erase record")
        if observed == "owned":
            grace = time.monotonic() + timeout
            _signal_if_owned(record, signal.SIGTERM, grace)
            if not _await_shutdown(record, grace):
                final = time.monotonic() + 5
                _signal_if_owned(record, signal.SIGKILL, final)
                if not _await_shutdown(record, final):
                    raise ServerError("server shutdown not established; retain record")
        return {"status": "stopped", "data_dir": record.data_dir,
                **_retire_launch(canon, record, admission_timeout=admission_timeout,
                                 pre_signalled=(observed == "owned"))}


# --- Exact-target reconciliation, status & env ---

def _retirement_archive(directory, prefix, record, reason, target_ref):
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    attestation = {"reason": reason, "at": stamp, **target_ref}
    if "reconciled" in record:
        attestation["previous_reconciled"] = record["reconciled"]
    while True:
        # The caller holds the exclusive lifecycle or reservation lock for this prefix.
        archived = directory / f"{prefix}.reconciled-{stamp}-{secrets.token_hex(4)}"
        try:
            archived.lstat()
        except FileNotFoundError:
            break
    _atomic_json(archived, {**record, "reconciled": attestation})
    return archived


def _reconcile_orphan_locked(data, expected, reason, *, admission_timeout=ADMISSION_TIMEOUT):
    if read_state(data) is not None:
        raise ServerError("launch record exists; reconcile its record instead")
    directory = _endpoint_directory(_observation_domain())
    if not _existing_directory(directory):
        raise ServerError("reservation root unavailable; inspect the original state root")
    with _locked(directory / ".lock", deadline=_admission_deadline(admission_timeout)):
        records = _endpoint_records(directory)
        group = next((g for g in _reservation_groups(directory, records)
                      if g["reservation_sha256"] == expected and
                      _same_directory(g["owner"]["data_dir"], str(data))), None)
        if group is None:
            raise ServerError("reservation changed or unavailable; inspect reservations again")
        owner = ReservationOwner.from_dict(group["owner"])
        if _launch_token_carriers(owner.generation, strict=True):
            raise ServerError("recorded process generation still observable; retirement not established")
        archived = _retirement_archive(directory, "reservation", group, reason, {"reservation_sha256": expected})
        remaining = {port: rec_owner for port, rec_owner in records.items() if rec_owner != owner}
        _atomic_json(directory / "owners.json", _serialize_owners(remaining))
    return {"status": "reconciled", "data_dir": str(data),
            "reservation_sha256": expected, "record": str(archived)}


def reconcile(data, reason, *, expected_record=None, expected_reservation=None,
              admission_timeout=ADMISSION_TIMEOUT):
    """Retire an exact predecessor on an explicit operator attestation; never signals."""
    if not _is_utf8_str(reason) or not reason.strip():
        raise ServerError("reconcile requires a reason")
    if ((expected_record is None) == (expected_reservation is None) or
            not _valid_digest(expected_record if expected_record is not None else expected_reservation)):
        raise ServerError("reconcile requires exactly one valid expected record or reservation digest")
    _admission_deadline(admission_timeout)
    canon = _canonical_data_dir(data)
    if expected_reservation is not None:
        dir_exists = _existing_directory(canon)
        if not dir_exists or not _has_lifecycle_files(canon):
            if not any(group["reservation_sha256"] == expected_reservation and
                       _same_directory(group["owner"]["data_dir"], str(canon))
                       for group in reservations()["reservations"]):
                raise ServerError("reservation changed or unavailable; inspect reservations again")
            if not dir_exists:
                canon.mkdir(parents=True, exist_ok=True, mode=0o700)
    elif not _existing_directory(canon) or not _has_lifecycle_files(canon):
        raise ServerError("launch record unavailable; inspect reservations for an orphan")
    with _lifecycle_lock(canon, timeout=admission_timeout):
        if expected_reservation is not None:
            return _reconcile_orphan_locked(canon, expected_reservation, reason.strip(),
                                            admission_timeout=admission_timeout)
        record = read_state(canon)
        if record is None or record.record_sha256 != expected_record:
            raise ServerError("launch record changed or unavailable; inspect status again")
        same_here = _in_process_domain(record, strict=True)
        observed, _ = _ownership(record)
        if observed == "owned":
            raise ServerError("server is owned and running; stop it instead of reconciling")
        if (sys.platform == "darwin" and isinstance(record, LegacyIncompleteRecord) and
                record.domain is None and isinstance(record.observable_generation, DarwinStartKey) and
                _darwin_pid_has_start(record, strict=True)):
            raise ServerError("recorded process generation still observable; retirement not established")
        if same_here:
            if _recorded_process_running(record, strict=True):
                raise ServerError("recorded process generation still observable; retirement not established")
            if record.generation is not None and record.pid is not None and _carries_launch(
                    record.pid, record.generation, strict=True):
                raise ServerError("recorded process generation still observable; retirement not established")
        if record.generation is not None:
            if sys.platform == "linux" and not isinstance(record.domain, LinuxDomain):
                try:
                    _observation_domain()
                except (OSError, ValueError, KeyError, TypeError, ServerError) as exc:
                    raise ServerError(f"observation domain unavailable: {exc}") from exc
            if _launch_token_carriers(record.generation, strict=True):
                raise ServerError("recorded process generation still observable; retirement not established")
        releasable = record.reservation_target is not None
        retained = (not releasable) and (record.has_endpoint_directory or record.owner is None)
        raw_snapshot = record.to_raw_dict()
        if releasable:
            directory, owner = record.reservation_target
            if _existing_directory(directory):
                with _locked(directory / ".lock", deadline=_admission_deadline(admission_timeout)):
                    records = _endpoint_records(directory)
                    archived = _retirement_archive(canon, "server.json", raw_snapshot, reason.strip(),
                                                   {"record_sha256": expected_record})
                    remaining = {port: witness for port, witness in records.items() if witness != owner}
                    if remaining != records:
                        _atomic_json(directory / "owners.json", _serialize_owners(remaining))
            else:
                archived = _retirement_archive(canon, "server.json", raw_snapshot, reason.strip(),
                                               {"record_sha256": expected_record})
        else:
            archived = _retirement_archive(canon, "server.json", raw_snapshot, reason.strip(),
                                           {"record_sha256": expected_record})
        _remove_launch_record(canon)
        return {"status": "reconciled", "data_dir": record.data_dir,
                "record_sha256": expected_record, "record": str(archived),
                **({"reservations_retained": True} if retained else {})}


def status(data, *, admission_timeout=ADMISSION_TIMEOUT):
    _admission_deadline(admission_timeout)
    canon = _canonical_data_dir(data)
    if not _existing_directory(canon) or not _has_lifecycle_files(canon):
        return {"status": "unrecorded", "data_dir": str(canon)}
    with _lifecycle_lock(canon, shared=True, timeout=admission_timeout):
        record = read_state(canon)
        if record is None:
            return {"status": "unrecorded", "data_dir": str(canon)}
        on_disk = record.ref_dict()
        observed, enriched = _ownership(record)
        if observed == "unknown":
            return {"status": "ownership_unknown", "data_dir": record.data_dir,
                    "pid": record.raw.get("pid"), **on_disk}
        if observed == "stopped":
            settled, _ = _settlement_status(record, kill=False)
            return {"status": "stopped", "data_dir": record.data_dir, **on_disk,
                    **({"launch_group": "unsettled"} if not settled else {})}
        reserved, identity = _owned_launch_integrity(enriched, canon)
        meta = _require_metadata(enriched)
        label = ("running" if enriched.phase == "running" and reserved and
                 identity == meta.store_id and _healthy(enriched) else "unhealthy")
        return {**_describe(enriched, label), **on_disk}


def env(data, *, admission_timeout=ADMISSION_TIMEOUT):
    """Return shell export lines for a running managed server, or raise ServerError."""
    canon = _canonical_data_dir(data)
    result = status(canon, admission_timeout=admission_timeout)
    if result["status"] != "running":
        raise ServerError(f"no running CAT Cafe server for {canon} "
                          f"(status: {result['status']}); see status")
    return "\n".join(f"export {k}={shlex.quote(v)}" for k, v in result["env"].items())


# --- Total pure CLI parser (single owner of grammar and eval-safe env routing) ---

_VALID_COMMANDS = ("install", "start", "status", "env", "stop", "reservations", "reconcile")
_COMMAND_OPTIONS = {
    "install": frozenset({"archive"}),
    "start": frozenset({"data_dir", "archive", "timeout", "admission_timeout",
                        "enable_providers", "allow_online_rule_jobs", *(label + "_port" for label in PORTS)}),
    "stop": frozenset({"data_dir", "timeout", "admission_timeout"}),
    "status": frozenset({"data_dir", "admission_timeout"}),
    "env": frozenset({"data_dir", "admission_timeout"}),
    "reservations": frozenset(),
    "reconcile": frozenset({"data_dir", "admission_timeout", "reason",
                            "expected_record", "expected_reservation"}),
}
# flag -> (dest, takes_value, kind, accepts_env, mutex_peer)
_CLI_SPEC = {
    "-h": ("help", False, "help", False, None),
    "--help": ("help", False, "help", False, None),
    "--enable-providers": ("enable_providers", False, "flag", False, None),
    "--allow-online-rule-jobs": ("allow_online_rule_jobs", False, "flag", False, None),
    "--data-dir": ("data_dir", True, "str", True, None),
    "--archive": ("archive", True, "str", True, None),
    "--timeout": ("timeout", True, "float", False, None),
    "--admission-timeout": ("admission_timeout", True, "float", False, None),
    "--reason": ("reason", True, "str", True, None),
    "--expected-record": ("expected_record", True, "str", True, "expected_reservation"),
    "--expected-reservation": ("expected_reservation", True, "str", True, "expected_record"),
    "--http-port": ("http_port", True, "int", False, None),
    "--otlp-grpc-port": ("otlp_grpc_port", True, "int", False, None),
    "--otlp-http-port": ("otlp_http_port", True, "int", False, None),
    "--health-port": ("health_port", True, "int", False, None),
}
_USAGE_TEXT = (
    "usage: server.py [-h] [--data-dir DATA_DIR] [--archive ARCHIVE] "
    "[--timeout TIMEOUT] [--admission-timeout ADMISSION_TIMEOUT] [--enable-providers --allow-online-rule-jobs] "
    "[--reason REASON] [--expected-record RECORD | --expected-reservation RESERVATION] "
    "[--http-port PORT] [--otlp-grpc-port PORT] [--otlp-http-port PORT] [--health-port PORT] "
    "{install,start,status,env,stop,reservations,reconcile}"
)
_HELP_TEXT = (f"{_USAGE_TEXT}\n\n{(__doc__ or '').strip()}\n\n"
              "Paid evaluations (start only)\n"
              "  --enable-providers        Pass configured judge credentials to CAT Cafe.\n"
              "  --allow-online-rule-jobs  Authorize new paid jobs scheduled by online rules.\n"
              "Use both flags together. Either flag alone stops startup. With neither flag,\n"
              "credentials stay out of the server. With both, queued and rule-generated jobs\n"
              "can incur charges in the background.")
_NEG_NUM_RE = re.compile(r"^-(?:\d+|\d*\.\d+)$", re.ASCII)


@dataclass(frozen=True, slots=True)
class ParsedCommand:
    command: str
    data_dir: str | None = None
    archive: str | None = None
    timeout: float | None = None
    admission_timeout: float = ADMISSION_TIMEOUT
    enable_providers: bool = False
    reason: str | None = None
    expected_record: str | None = None
    expected_reservation: str | None = None
    http_port: int = PORTS["http"]
    otlp_grpc_port: int = PORTS["otlp_grpc"]
    otlp_http_port: int = PORTS["otlp_http"]
    health_port: int = PORTS["health"]
    allow_online_rule_jobs: bool = False


@dataclass(frozen=True, slots=True)
class HelpRequest:
    text: str
    env_targeted: bool


@dataclass(frozen=True, slots=True)
class ParseError:
    message: str
    usage: str
    env_targeted: bool


def _is_option_token(tok):
    if len(tok) < 2 or tok[0] != "-" or tok == "--" or _NEG_NUM_RE.match(tok):
        return False
    opt, _, _ = tok.partition("=")
    return opt in _CLI_SPEC or " " not in tok


def _is_env_targeted(raw, *, is_valid_help):
    """Single-grammar branch reachability for eval-safe `env` output routing."""
    def tag(tok):
        return tok if tok in _VALID_COMMANDS else ""

    n = len(raw)
    states = [set() for _ in range(n + 1)]
    states[0].add((None, False, False, False))
    terminals = set()
    for i in range(n):
        cur = states[i]
        if not cur:
            continue
        tok = raw[i]
        if tok == "--":
            rest = tag(raw[i + 1]) if i + 1 < n else None
            for fp, ec, ei, _ in cur:
                terminals.add((rest if fp is None else fp, ec, ei, True))
            continue
        if _is_option_token(tok):
            can_take = i + 1 < n and raw[i + 1] != "--" and not _is_option_token(raw[i + 1])
            opt, has_eq, _ = tok.partition("=")
            spec = _CLI_SPEC.get(opt)
            if spec is not None:
                _, takes, _, accepts_env, _ = spec
                if takes and not has_eq and can_take:
                    nxt_env = raw[i + 1] == "env"
                    for fp, ec, ei, dd in cur:
                        states[i + 2].add((None, True, ei or not accepts_env, dd) if (nxt_env and fp is None)
                                          else (fp, ec, ei, dd))
                else:
                    states[i + 1].update(cur)
            else:
                states[i + 1].update(cur)
                if not has_eq and can_take:
                    nxt_env = raw[i + 1] == "env"
                    for fp, ec, ei, dd in cur:
                        states[i + 2].add((fp, ec or (nxt_env and fp is None), ei, dd))
            continue
        t = tag(tok)
        for fp, ec, ei, dd in cur:
            states[i + 1].add((t if fp is None else fp, ec, ei, dd))
    terminals.update(states[n])
    if any(fp == "env" or (fp in (None, "") and ei) for fp, _, ei, _ in terminals):
        return True
    fps = {fp for fp, _, _, _ in terminals}
    return (fps <= {None, ""} and
            any(fp is None and ec and not dd for fp, ec, _, dd in terminals) and
            not is_valid_help)


def parse_cli(argv=None):
    """Pure, total single-owner parser for server.py CLI arguments."""
    if argv is None:
        raw = list(sys.argv[1:])
    else:
        if isinstance(argv, (str, bytes)):
            raise TypeError("argv must be a sequence of strings")
        raw = list(argv)
        if not all(type(t) is str for t in raw):
            raise TypeError("argv elements must be exact str")
    values = {}
    seen, command, extra_positionals, unknowns = set(), None, [], []
    err_msg, saw_help = None, False
    i, n = 0, len(raw)
    while i < n:
        tok = raw[i]
        if tok == "--":
            for rem in raw[i + 1:]:
                if command is None:
                    if rem not in _VALID_COMMANDS:
                        err_msg = f"argument command: invalid choice: {rem!r}"
                        break
                    command = rem
                else:
                    extra_positionals.append(rem)
            break
        if _is_option_token(tok):
            opt, has_eq, eq_val = tok.partition("=")
            spec = _CLI_SPEC.get(opt)
            if spec is None:
                unknowns.append(tok)
                i += 1
                continue
            dest, takes, kind, _, peer = spec
            if kind == "help":
                if has_eq:
                    err_msg = f"argument {opt}: ignored explicit argument {eq_val!r}"
                else:
                    saw_help = True
                break
            if dest in seen:
                err_msg = f"argument {opt}: may not be repeated"
                break
            if not takes:
                if has_eq:
                    err_msg = f"argument {opt}: ignored explicit argument {eq_val!r}"
                    break
                seen.add(dest)
                values[dest] = True
                i += 1
                continue
            if has_eq:
                raw_val, step = eq_val, 1
            else:
                if i + 1 >= n or raw[i + 1] == "--" or _is_option_token(raw[i + 1]):
                    err_msg = f"argument {opt}: expected one argument"
                    break
                raw_val, step = raw[i + 1], 2
            if peer and peer in seen:
                err_msg = f"argument {opt}: not allowed with argument --{peer.replace('_', '-')}"
                break
            try:
                conv = float(raw_val) if kind == "float" else int(raw_val) if kind == "int" else raw_val
            except ValueError:
                err_msg = f"argument {opt}: invalid {kind} value: {raw_val!r}"
                break
            seen.add(dest)
            values[dest] = conv
            i += step
            continue
        if command is None:
            if tok not in _VALID_COMMANDS:
                err_msg = f"argument command: invalid choice: {tok!r}"
                break
            command = tok
        else:
            extra_positionals.append(tok)
        i += 1

    if saw_help:
        return HelpRequest(text=_HELP_TEXT, env_targeted=_is_env_targeted(raw, is_valid_help=True))
    if err_msg is None and command is None:
        err_msg = "the following arguments are required: command"
    if err_msg is None and (unknowns or extra_positionals):
        err_msg = "unrecognized arguments: " + " ".join(unknowns + extra_positionals)
    if err_msg is None:
        for dest in sorted(seen - _COMMAND_OPTIONS[command]):
            err_msg = f"option --{dest.replace('_', '-')} is not valid for {command}"
            break
    if err_msg is None and command == "reconcile":
        if "reason" not in seen:
            err_msg = "reconcile requires --reason"
        elif not ({"expected_record", "expected_reservation"} & seen):
            err_msg = "reconcile requires --expected-record or --expected-reservation"
    if err_msg is not None:
        return ParseError(message=err_msg, usage=_USAGE_TEXT,
                          env_targeted=_is_env_targeted(raw, is_valid_help=False))
    return ParsedCommand(command=command, **values)


def _dispatch(parsed):
    admission_timeout = parsed.admission_timeout
    try:
        if parsed.command == "install":
            result = {"status": "installed", "version": VERSION, "binary": str(install(parsed.archive))}
        elif parsed.command == "reservations":
            result = reservations()
        else:
            if parsed.archive is not None:
                _nonblank_path(parsed.archive, "--archive")
            data = _canonical_data_dir(parsed.data_dir)
            if parsed.command == "start":
                port_map = {label: getattr(parsed, label + "_port") for label in PORTS}
                result = start(data, port_map, parsed.archive, 60 if parsed.timeout is None else parsed.timeout,
                               parsed.enable_providers, allow_online_rule_jobs=parsed.allow_online_rule_jobs,
                               admission_timeout=admission_timeout,
                               exclusive_child_wait=__name__ == "__main__")
            elif parsed.command == "stop":
                result = stop(data, 15 if parsed.timeout is None else parsed.timeout,
                              admission_timeout=admission_timeout)
            elif parsed.command == "reconcile":
                result = reconcile(data, parsed.reason, expected_record=parsed.expected_record,
                                   expected_reservation=parsed.expected_reservation,
                                   admission_timeout=admission_timeout)
            elif parsed.command == "env":
                return _emit(env(data, admission_timeout=admission_timeout), 0, lost=1, fallback="false")
            else:
                result = status(data, admission_timeout=admission_timeout)
        return _emit(json.dumps(result, indent=2, sort_keys=True), 0)
    except Busy as exc:
        failure = {"status": "busy", "message": _safe_error_text(exc)}
    except (ServerError, OSError, ValueError, KeyError, tarfile.TarError) as exc:
        failure = {"status": "error", "message": _safe_error_text(exc)}
    except Exception as exc:
        failure = {"status": "error", "message": f"unexpected {type(exc).__name__}: {_safe_error_text(exc)}"}
    if parsed.command == "env":
        _warn(json.dumps(failure))
        return _emit("false", 1, fallback="false")
    return _emit(json.dumps(failure), 1)


def _env_dispatch(parsed):
    try:
        return _dispatch(parsed)
    except SystemExit as exc:
        code = exc.code if type(exc.code) is int else 0 if exc.code is None else 2
        _warn(f"SystemExit: {exc}")
        return _emit("false", code or 2, fallback="false")
    except BaseException as exc:
        _warn(f"{type(exc).__name__}: {exc}")
        return _emit("false", 130 if isinstance(exc, KeyboardInterrupt) else 1, fallback="false")


def main(argv=None):
    parsed = parse_cli(argv)
    if isinstance(parsed, HelpRequest):
        if parsed.env_targeted:
            _warn(parsed.text.rstrip("\n"))
            return _emit("false", 2, fallback="false")
        raise SystemExit(_emit(parsed.text, 0))
    if isinstance(parsed, ParseError):
        _warn(f"{parsed.usage}\nserver.py: error: {parsed.message}")
        if parsed.env_targeted:
            return _emit("false", 2, fallback="false")
        raise SystemExit(2)
    return _env_dispatch(parsed) if parsed.command == "env" else _dispatch(parsed)


# --- Stream encoding & delivery ---

def _binary_stream(stream):
    if isinstance(stream, (codecs.StreamWriter, codecs.StreamReaderWriter, codecs.StreamRecoder)):
        return stream.stream
    if isinstance(stream, (io.RawIOBase, io.BufferedIOBase)):
        return stream
    return getattr(stream, "buffer", None)


def _write_frame(stream, frame):
    """Deliver a complete UTF-8 frame, or a complete frame to a text capture."""
    encoded = frame.encode("utf-8")
    binary = _binary_stream(stream)
    if binary is None:
        if not isinstance(stream, io.StringIO) and not _utf8_encoding(stream):
            raise ValueError("stream has no UTF-8 output capability")
        sink, data = stream, frame
    else:
        stream.flush()
        sink, data = binary, memoryview(encoded)
    start, size = 0, len(data)
    while start < len(data):
        chunk = data[start:start + size]
        written = sink.write(chunk)
        if type(written) is not int or not 0 < written <= len(chunk):
            raise OSError("stream did not accept the result")
        start += written
        size = written
    sink.flush()


def _utf8_encoding(stream):
    if isinstance(stream, codecs.StreamReaderWriter):
        return isinstance(stream.writer, codecs.getwriter("utf-8"))
    encoding = getattr(stream, "encoding", None)
    if encoding is None:
        return isinstance(stream, (io.StringIO, io.RawIOBase, io.BufferedIOBase, codecs.getwriter("utf-8")))
    try:
        return codecs.lookup(encoding).name == "utf-8"
    except (LookupError, TypeError):
        return False


def _write_line(stream, text, *, errors="strict"):
    if errors != "strict":
        text = text.encode("utf-8", errors).decode("utf-8")
    _write_frame(stream, text + "\n")


def _warn(text):
    if text and sys.stderr is not None:
        with contextlib.suppress(OSError, ValueError, AttributeError, TypeError):
            _write_line(sys.stderr, text, errors="backslashreplace")


def _emit(text, code, lost=None, fallback=None):
    compatible = True
    try:
        compatible = _utf8_encoding(sys.stdout)
        if not compatible:
            raise UnicodeError("stdout encoding is not UTF-8")
        _write_line(sys.stdout, text)
    except (OSError, ValueError, AttributeError, TypeError):
        _warn("result could not be written to stdout; it follows:\n" + text)
        if fallback is not None and not compatible:
            with contextlib.suppress(OSError, ValueError, AttributeError, TypeError):
                _write_line(sys.stdout, fallback)
        return code if lost is None else lost
    return code


def _settle_streams():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except (OSError, ValueError, AttributeError):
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
        _settle_streams()
    sys.exit(exit_status)
