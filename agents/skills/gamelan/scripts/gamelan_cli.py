# /// script
# requires-python = ">=3.11"
# dependencies = ["gamelan==0.0.11"]
# ///
"""A durable Gamelan session with explicit CAT Cafe operation dispatch."""
import argparse
import base64
import codecs
import contextlib
import copy
from dataclasses import dataclass
from functools import partial, wraps
import hashlib
import importlib.metadata
import importlib.util
import io
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
from urllib.parse import urlsplit

__all__ = [
    # Constants
    "VERSION",
    "STORE_VERSION",
    "INTERPRETATION_CONTRACT",
    "CAT_EFFECTS",
    "RECEIPTS",
    "MAX_NESTING",
    # Types
    "Lexeme",
    "Machine",
    # Canonical JSON & Evidence Codecs
    "encode",
    "decode",
    "digest",
    "read",
    "external_json",
    "lexical_json",
    # SQLite Run Store & Replay Lifecycle
    "open_run",
    "initialize",
    "stage",
    "stored",
    "assimilate",
    "show",
    "receipts",
    "pending_receipts",
    # CAT Cafe Preparation, Live Invocation & Stdlib-Only Observation Verifier
    "load_cat_cafe",
    "prepare_cat_cafe",
    "invoke_cat_cafe",
    "dispatch_cat_cafe",
    "cat_observation",
    # Simulation & CLI Entrypoint
    "simulate",
    "main",
]

VERSION = "0.0.11"
_RESULT_FIELDS = frozenset({"key", "outcome", "result", "receipt"})
_CAT_FORMS = (frozenset({"type", "key", "operation", "arguments"}),
              frozenset({"type", "key", "operation", "arguments_json"}))
_EFFECTS = ("paid_or_compute", "write", "ongoing")
RECEIPTS = {"resolve", "cat-observe", "abandon", "decline"}
# Format 2: journal digests omit the view's observation contract. Format 1
# came only from pre-release builds; it is refused, never reinterpreted.
STORE_VERSION = 2
INTERPRETATION_CONTRACT = "cat-cafe.observation/v22"
# Statuses CAT Cafe derives from a response; its interpreter checks each.
_INTERPRETED = ("ok", "partial", "pending", "unverified_measurement", "inconclusive",
                "measurement_failed")
_POSITIVE_STATUSES = (*_INTERPRETED, "measurement_mismatch")
_MEASUREMENT_STATUSES = ("unverified_measurement", "inconclusive")
_ALL_OBSERVED_STATUSES = (*_POSITIVE_STATUSES, "failed", "rejected", "effect_unknown")
# Failure statuses CAT Cafe reports only for one effect class: an unknown or
# refused (nothing sent) effect, versus a failed read or local computation.
_EFFECT_ONLY = ("effect_unknown", "rejected")
_NON_EFFECT_ONLY = ("failed",)
# Each operation's effect class under this observation contract (CAT Cafe's
# describe(); a test keeps them equal). Replay checks claims without CAT Cafe.
CAT_EFFECTS = {
    "server.info": "read", "projects.list": "read", "traces.search": "read",
    "traces.get": "read", "traces.node": "read", "scores.list": "read",
    "scores.record": "write", "evaluators.kinds": "read", "evaluators.list": "read",
    "evaluators.get": "read", "evaluators.test": "paid_or_compute",
    "evaluators.publish": "write", "evaluators.revise": "write",
    "jobs.submit": "paid_or_compute", "jobs.get": "read", "jobs.list": "read",
    "jobs.replay": "paid_or_compute", "datasets.list": "read", "datasets.get": "read",
    "datasets.examples": "read", "datasets.import": "write", "datasets.add": "write",
    "experiments.list": "read", "experiments.get": "read", "experiments.runs": "read",
    "experiments.evaluations": "read", "experiments.compare": "read",
    "rules.list": "read", "rules.get": "read", "rules.create": "ongoing",
    "rules.update": "ongoing", "rules.preview": "read", "rules.backfill": "paid_or_compute",
    "compare.paired": "local", "datasets.fingerprint": "local", "calibrate.binary": "local",
}

# Every JSON document Gamelan admits (programs, operations, receipts, journal
# rows, envelopes, captures, arguments, authorization files) passes one
# structural rule, so whether it parses never depends on the interpreter, its
# settings or the current stack, and replay reaches what admission recorded:
# strict UTF-8, at most MAX_NESTING levels (checked without recursion), and
# integer literals of at most _MAX_INTEGER_DIGITS digits, which int() accepts
# under every int_max_str_digits setting Python permits.
MAX_NESTING = 128
# A result fold wraps already-admitted documents inside internal event dicts
# (+3 for cat-observe data_exact.value; +6 for abandon over retained effect_unknown).
_INTERNAL_RESULT_WRAPPER_DEPTH = 6
_AUTH_FIELDS = frozenset({"run", "occurrence", "operation", "scope", "arguments"})
_MAX_INTEGER_DIGITS = 640
_MAX_EXTERNAL_INT = 10**_MAX_INTEGER_DIGITS
# Unrolled string pattern: constant-memory on multi-megabyte strings (an
# alternation inside the repeat keeps backtracking state per character). The
# closing quote is optional, so an unterminated string ends the scan instead
# of being rescanned from every escaped quote: linear on malformed input too.
_JSON_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_JSON_TOKENS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*("?)|[\[\]{}]', re.DOTALL)
_SURROGATES = re.compile('\\\\u[dD][89a-fA-F]|[\ud800-\udfff]')
_CAT_REQUEST_KEYS = frozenset({"type", "key", "operation", "scope", "arguments", "arguments_json"})
_HEX_CHARS = frozenset("0123456789abcdef")

_UNIVERSAL_INTERP_KEYS = frozenset({"contract", "envelope_sha256", "arguments_sha256",
                                    "expected_interpreter_sha256", "capture_mismatch"})
_EVAL_INTERP_KEYS = frozenset({
    "data_from_capture", "status_inconsistent", "status_reason",
    "observed_status", "observed_error", "interpreter_sha256",
    "collection_encoding", "measurement_projection", "coverage_limitation",
})
_KNOWN_INTERPRETATION_KEYS = _UNIVERSAL_INTERP_KEYS | _EVAL_INTERP_KEYS | frozenset({
    "retained", "projection_rejected",
})


# --- Primitive validation, JSON codecs & single-read path ingress ---

def _require(condition, message):
    if not condition:
        raise ValueError(message)


_JSON_ENCODER = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                                 allow_nan=False)


def _encoded_members(container):
    """Yield each member's punctuation and its unencoded child."""
    prefix = ""
    if isinstance(container, dict):
        for key, child in sorted(container.items()):
            if not isinstance(key, str):
                if key is not None and not isinstance(key, (int, float)):
                    raise TypeError(f"keys must be str, int, float, bool or None, not {type(key).__name__}")
                key = _JSON_ENCODER.encode(key)
            yield prefix + _JSON_ENCODER.encode(key) + ":", child
            prefix = ","
    else:
        for child in container:
            yield prefix, child
            prefix = ","


def encode(value):
    """Format-2 canonical JSON. Container depth consumes no Python call frames."""
    out = io.StringIO()
    active = set()
    stack = []
    while True:
        if isinstance(value, (dict, list, tuple)):
            identity = id(value)
            if identity in active:
                raise ValueError("Circular reference detected")
            active.add(identity)
            opener, closer = ("{", "}") if isinstance(value, dict) else ("[", "]")
            out.write(opener)
            stack.append((identity, closer, _encoded_members(value)))
        else:
            out.write(_JSON_ENCODER.encode(value))
        while stack:
            identity, closer, members = stack[-1]
            member = next(members, None)
            if member is not None:
                prefix, value = member
                out.write(prefix)
                break
            out.write(closer)
            active.remove(identity)
            stack.pop()
        else:
            return out.getvalue()


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def _safe_error_text(value):
    return str(value).encode("utf-8", "backslashreplace").decode("utf-8")


def _is_utf8_str(value):
    if type(value) is not str:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _exact_dict(value):
    return type(value) is dict and all(_is_utf8_str(k) for k in value)


def _hex_digest(value, length=64):
    return type(value) is str and len(value) == length and set(value) <= _HEX_CHARS


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate JSON key: " + _safe_error_text(key))
        result[key] = value
    return result


def _require_text(value):
    """Admitted strings are Unicode text: a lone surrogate cannot be encoded."""
    stack = [value]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            node.encode("utf-8")
        elif isinstance(node, dict):
            stack.extend(node)
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)


def _check_nesting(text, max_depth=MAX_NESTING):
    depth = 0
    for match in _JSON_TOKENS.finditer(text):
        token = match.group()
        if token[0] == '"':
            if not match.group(1):
                # Unterminated: the parser rejects the document at or before
                # this point, never deeper than the depth already scanned.
                return
        elif token == "[" or token == "{":
            depth += 1
            if depth > max_depth:
                raise ValueError(f"JSON nested deeper than {max_depth} levels")
        elif token == "]" or token == "}":
            depth -= 1


def _parse_json(source, parse_int, parse_float):
    """Let the stdlib read scalars at their original offsets. Stack only containers."""
    scalar = json.JSONDecoder(parse_int=parse_int, parse_float=parse_float,
                              parse_constant=_unsupported).raw_decode
    whitespace = json.decoder.WHITESPACE.match
    if source.startswith("\ufeff"):
        raise json.JSONDecodeError("Unexpected UTF-8 BOM (decode using utf-8-sig)", source, 0)
    pos = whitespace(source, 0).end()
    frames = []
    state = "value"
    while True:
        if state == "key":
            if source[pos:pos + 1] != '"':
                raise json.JSONDecodeError("Expecting property name enclosed in double quotes", source, pos)
            key, pos = scalar(source, pos)
            frames[-1][1].append(key)
            pos = whitespace(source, pos).end()
            if source[pos:pos + 1] != ":":
                raise json.JSONDecodeError("Expecting ':' delimiter", source, pos)
            pos = whitespace(source, pos + 1).end()
            state = "value"
        if state == "value":
            token = source[pos:pos + 1]
            if token in ("{", "["):
                obj = token == "{"
                pos = whitespace(source, pos + 1).end()
                if source[pos:pos + 1] != ("}" if obj else "]"):
                    frames.append(([], [] if obj else None))
                    state = "key" if obj else "value"
                    continue
                value = {} if obj else []
                pos += 1
            else:
                value, pos = scalar(source, pos)

        pos = whitespace(source, pos).end()
        if not frames:
            if pos != len(source):
                raise json.JSONDecodeError("Extra data", source, pos)
            return value
        items, keys = frames[-1]
        items.append(value)
        closer = "]" if keys is None else "}"
        delimiter = source[pos:pos + 1]
        if delimiter == closer:
            frames.pop()
            value = items if keys is None else _unique(zip(keys, items))
            pos += 1
            state = "complete"
        elif delimiter == ",":
            comma = pos
            pos = whitespace(source, pos + 1).end()
            if sys.version_info >= (3, 13) and source[pos:pos + 1] == closer:
                kind = "array" if keys is None else "object"
                raise json.JSONDecodeError(f"Illegal trailing comma before end of {kind}", source, comma)
            state = "value" if keys is None else "key"
        else:
            raise json.JSONDecodeError("Expecting ',' delimiter", source, pos)


def _admit_json(source, *, parse_int, parse_float, max_depth=MAX_NESTING):
    if type(source) is bytes:
        source = source.decode("utf-8")  # strict; never sniff UTF-16/32
    elif type(source) is bytearray:
        source = bytes(source).decode("utf-8")
    elif type(source) is not str:
        raise TypeError("JSON input must be str, bytes, or bytearray")
    _check_nesting(source, max_depth=max_depth)
    value = _parse_json(source, parse_int, parse_float)
    if _SURROGATES.search(source):
        _require_text(value)  # escapes may pair validly; only then encodable
    return value


def _bounded_int(text):
    if len(text.lstrip("-")) > _MAX_INTEGER_DIGITS:
        raise ValueError(f"integer literal longer than {_MAX_INTEGER_DIGITS} digits")
    return int(text)


def _integer(text):
    value = _bounded_int(text)
    _require(-(2**63) <= value < 2**63, "integer outside signed 64-bit range")
    return value


def _unsupported(text):
    raise ValueError("unsupported numeric value: " + text)


def decode(text, *, max_depth=MAX_NESTING):
    return _admit_json(text, parse_int=_integer, parse_float=_unsupported, max_depth=max_depth)


def _require_admitted(value, *, allow_float=False, max_depth=MAX_NESTING,
                      external_int_limit=_MAX_EXTERNAL_INT):
    """Ensure value is a pure JSON tree within Gamelan's structural bounds.

    Rejects non-string dict keys, tuples, subclasses, cycles, lone or paired
    UTF-16 surrogates (which json.dumps(ensure_ascii=True) would fuse on
    decode), floats (unless allow_float), out-of-range integers, and nesting
    deeper than max_depth (default MAX_NESTING) without recursion.
    """
    _require(type(allow_float) is bool, "allow_float must be a boolean")
    active = set()
    stack = [(value, 0, False)]
    while stack:
        node, depth, leaving = stack.pop()
        if leaving:
            active.remove(node)
            continue
        kind = type(node)
        if node is None or kind is bool:
            continue
        if kind is int:
            if allow_float:
                _require(external_int_limit is None or -external_int_limit < node < external_int_limit,
                         f"integer literal longer than {_MAX_INTEGER_DIGITS} digits")
            else:
                _require(-(2**63) <= node < 2**63, "integer outside signed 64-bit range")
            continue
        if kind is float:
            _require(allow_float and math.isfinite(node), f"unsupported numeric value: {node}")
            continue
        if kind is str:
            node.encode("utf-8")
            continue
        if kind is list:
            next_depth = depth + 1
            _require(next_depth <= max_depth, f"JSON nested deeper than {max_depth} levels")
            nid = id(node)
            _require(nid not in active, "circular reference in JSON value")
            active.add(nid)
            stack.append((nid, depth, True))
            for item in node:
                stack.append((item, next_depth, False))
            continue
        if kind is dict:
            next_depth = depth + 1
            _require(next_depth <= max_depth, f"JSON nested deeper than {max_depth} levels")
            nid = id(node)
            _require(nid not in active, "circular reference in JSON value")
            active.add(nid)
            stack.append((nid, depth, True))
            for key, item in node.items():
                _require(type(key) is str, "JSON object keys must be strings")
                key.encode("utf-8")
                stack.append((item, next_depth, False))
            continue
        raise ValueError(f"unsupported JSON value type: {kind.__name__}")


def _clone_admitted(value):
    """Iterative unaliased clone for admitted pure-JSON (+ Lexeme) trees."""
    t = type(value)
    if value is None or t in (bool, int, float, str, Lexeme):
        return value
    if t not in (list, dict):
        return copy.deepcopy(value)
    root = [] if t is list else {}
    stack = [(value, root, iter(value) if t is list else iter(value.items()))]
    while stack:
        src, dst, it = stack[-1]
        try:
            item = next(it)
        except StopIteration:
            stack.pop()
            continue
        if type(src) is list:
            k, val = None, item
        else:
            k, val = item
        vt = type(val)
        if val is None or vt in (bool, int, float, str, Lexeme):
            cloned = val
        elif vt is list:
            cloned = []
            dst.append(cloned) if type(dst) is list else dst.__setitem__(k, cloned)
            stack.append((val, cloned, iter(val)))
            continue
        elif vt is dict:
            cloned = {}
            dst.append(cloned) if type(dst) is list else dst.__setitem__(k, cloned)
            stack.append((val, cloned, iter(val.items())))
            continue
        else:
            cloned = copy.deepcopy(val)
        dst.append(cloned) if type(dst) is list else dst.__setitem__(k, cloned)
    return root


def _canonical_snapshot(value, *, max_depth=MAX_NESTING):
    """Bind the detached admitted value to the exact canonical text used for custody."""
    _require_admitted(value, max_depth=max_depth)
    text = encode(value)
    return text, decode(text, max_depth=max_depth)


def _encode_admitted(value, *, max_depth=MAX_NESTING):
    return _canonical_snapshot(value, max_depth=max_depth)[0]


def _snapshot_path(path, message="path is empty"):
    """Single-read path ingress: invokes os.fspath at most once and enforces exact str."""
    try:
        raw = os.fspath(path)
    except TypeError as exc:
        raise ValueError(message) from exc
    _require(type(raw) is str and bool(raw.strip()) and "\x00" not in raw, message)
    try:
        os.fsencode(raw)
    except UnicodeEncodeError as exc:
        raise ValueError(message) from exc
    return Path(raw)


def read(path):
    return decode(_snapshot_path(path, "file path is empty").read_text(encoding="utf-8"))


def _shape(value, keys):
    _require(_exact_dict(value) and set(value) == set(keys),
             "expected object with fields: " + ", ".join(sorted(keys)))


def _name(value):
    return _is_utf8_str(value) and bool(value.strip())


def _tag(value):
    return _name(value) and ":" not in value


def _expanded(value):
    pending = [value]
    while pending:
        node = pending.pop()
        if type(node) is dict:
            _require(node.get("op") != "Macro", "expand macros before admission")
            pending.extend(node.values())
        elif type(node) is list:
            pending.extend(node)


def _validate_utf8_name(value, message):
    _require(type(value) is str and bool(value.strip()), message)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(message) from exc
    return value


def _admit_authorization(authorization):
    """Validate an effect authorization envelope, allowing one outer wrapper
    level so an admitted 128-level arguments_json value remains authorizable."""
    _shape(authorization, _AUTH_FIELDS)
    _require_admitted(authorization, allow_float=True, max_depth=MAX_NESTING + 1)
    for key in _AUTH_FIELDS:
        _require_admitted(authorization[key], allow_float=True, max_depth=MAX_NESTING)


def external_json(text, *, max_depth=MAX_NESTING):
    value = _admit_json(text, parse_int=_bounded_int, parse_float=float, max_depth=max_depth)
    encode(value)
    return value


def _cat_request(request):
    return _exact_dict(request) and "operation" in request


def _cat_arguments(request):
    """A record composes safely; JSON text carries fractional numbers."""
    _require(_exact_dict(request) and set(request) <= _CAT_REQUEST_KEYS,
             "invalid CAT Cafe request shape")
    for meta_key in ("type", "key"):
        if meta_key in request:
            _require(_is_utf8_str(request[meta_key]), f"invalid CAT Cafe request {meta_key}")
    has_record = "arguments" in request
    has_json = "arguments_json" in request
    _require(has_record != has_json,
             "CAT Cafe request requires exactly one of arguments or arguments_json")
    if has_record:
        args = request["arguments"]
        _require(_exact_dict(args), "CAT Cafe arguments must be an object")
        _require_admitted(args, max_depth=MAX_NESTING - 1)
        return args
    raw = request["arguments_json"]
    _require(type(raw) is str, "CAT Cafe arguments_json must be JSON text")
    args = external_json(raw)
    _require(type(args) is dict, "CAT Cafe arguments_json must decode to an object")
    return args


def _conforms(actual, expected):
    """Every field of expected is present in actual with a conforming value."""
    pending = [(actual, expected)]
    while pending:
        actual, expected = pending.pop()
        if type(actual) is not type(expected):
            return False
        if type(expected) is dict:
            if not expected.keys() <= actual.keys():
                return False
            pending.extend((actual[k], v) for k, v in expected.items())
        elif type(expected) is list:
            if len(actual) != len(expected):
                return False
            pending.extend(zip(actual, expected))
        elif actual != expected:
            return False
    return True


def _state_digest(view):
    """A journal digest attests the run's state. The observation contract is
    bound per observation instead (each retained interpretation records its
    own, and replay refuses another), so a run without CAT Cafe observations
    replays under a later contract. The kernel stays bound: it is fixed for a
    run."""
    return digest({k: v for k, v in view.items() if k != "observation_contract"})


# --- CAT Cafe scope, binding & attribution validation ---

def _validate_canonical_origin(origin):
    """Require one canonical bare HTTP(S) origin spelling matching cat_cafe.scope_of()."""
    _require(type(origin) is str and not any(
        ord(ch) <= 0x20 or ord(ch) == 0x7f or ch.isspace() for ch in origin),
        "CAT Cafe scope origin must not contain whitespace or controls")
    u = urlsplit(origin)
    _require(u.scheme in {"http", "https"} and bool(u.hostname) and
             u.username is None and u.password is None and
             not u.query and not u.fragment and u.path == "",
             "CAT Cafe scope origin must be a bare HTTP(S) origin without trailing slash")
    _require(u.port != 0, "CAT Cafe scope origin port must be nonzero")
    u.hostname.encode("idna").decode("ascii")
    _require(u.hostname.isascii(), "CAT Cafe scope origin host must use ASCII (IDNA) form")
    _require(origin == u.scheme + "://" + u.netloc, "CAT Cafe scope origin must be spelled canonically")
    host = u.hostname
    if ":" in host:
        _require("%" not in host and u.netloc.startswith("["), "ambiguous IPv6 origin")
        addr = ipaddress.IPv6Address(host)
        _require(addr.ipv4_mapped is None and not addr.is_unspecified, "invalid IPv6 origin")
        canonical = "[" + addr.compressed + "]"
    else:
        labels = host.split(".")
        if all(re.fullmatch(r"[0-9]+|0[xX][0-9a-fA-F]*", label) for label in labels):
            _require(not ipaddress.IPv4Address(host).is_unspecified, "unspecified IPv4 origin")
        _require(all(re.fullmatch(r"[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?", label)
                     for label in labels) and len(host) <= 253,
                 "invalid CAT Cafe scope origin hostname")
        canonical = host
    if u.port is not None and u.port != {"http": 80, "https": 443}[u.scheme]:
        canonical += f":{u.port}"
    _require(u.netloc == canonical, f"CAT Cafe scope origin must be spelled canonically: {u.scheme}://{canonical}")


def _validate_scope(scope):
    _require(_exact_dict(scope) and set(scope) in (
        {"origin", "workspace", "project"}, {"origin", "workspace", "project", "store_id"}),
        "invalid CAT Cafe scope")
    _require(all(map(_name, scope.values())), "incomplete CAT Cafe scope")
    _validate_canonical_origin(scope["origin"])
    for field in ("workspace", "project"):
        val = scope[field]
        _require(all(0x20 <= ord(c) <= 0x7e for c in val) and val == val.strip() and
                 val not in {".", ".."} and not any(c in val for c in "/\\\r\n"),
                 f"invalid CAT Cafe scope {field}")
    if "store_id" in scope:
        _require(_hex_digest(scope["store_id"], 32), "invalid managed store identity")


def _validate_binding(binding):
    _require(_exact_dict(binding) and set(binding) in (
        {"effect", "scope", "authorization"}, {"effect", "scope", "authorization", "interpreter_sha256"}),
        "invalid CAT Cafe binding")
    if "interpreter_sha256" in binding:
        _require(_hex_digest(binding["interpreter_sha256"]), "invalid interpreter identity")
    effect = binding["effect"]
    _require(type(effect) is str and effect in ("local", "read", *_EFFECTS), "unknown CAT Cafe effect class")
    if effect == "local":
        _require(binding["scope"] is None, "local operation has no remote scope")
    else:
        _validate_scope(binding["scope"])
    grant = binding["authorization"]
    if effect in _EFFECTS:
        _require(_hex_digest(grant),
                 "effect claim must record its authorization digest")
    else:
        _require(grant is None, "read/local operation carries no authorization")


def _cat_receipt_identity(item):
    _require(_exact_dict(item), "invalid CAT Cafe obligation")
    request = item.get("request")
    _require(_exact_dict(request) and _name(request.get("operation")),
             "invalid CAT Cafe request")
    request = request.copy()
    binding = item.get("binding")
    _validate_binding(binding)
    binding = _clone_admitted(binding)
    _require(binding["effect"] == CAT_EFFECTS.get(request["operation"]),
             "CAT Cafe binding effect class differs from observation contract catalog")
    if "scope" in request:
        _validate_scope(request["scope"])
        _require(binding["scope"] is not None and request["scope"] == binding["scope"],
                 "CAT Cafe request scope differs from claim")
    return request, binding


def _validate_cat_item(item):
    request, binding = _cat_receipt_identity(item)
    return request, binding, _clone_admitted(_cat_arguments(request))


def _cat_attribution(item, envelope_json):
    """Check the receipt identifies this invocation, without interpreting it."""
    request, binding = _cat_receipt_identity(item)
    return _attributed_envelope(request["operation"], binding, envelope_json)


def _attributed_envelope(operation, binding, envelope_json):
    _require(type(envelope_json) is str, "CAT Cafe response must be JSON text")
    envelope = external_json(envelope_json)
    _require(type(envelope) is dict and
             envelope.get("operation") == operation,
             "CAT Cafe operation mismatch")
    scope = binding["scope"]
    expected_scope = None if scope is None else {
        k: v for k, v in scope.items() if k != "origin"
    }
    _require(envelope.get("scope") == expected_scope, "CAT Cafe response scope mismatch")
    status = envelope.get("status")
    _require(status in (*_ALL_OBSERVED_STATUSES, "acquired"), "unrecognized CAT Cafe result status")
    # CAT Cafe's dispatch contract partitions failure statuses by effect
    # class: an effect it cannot establish is effect_unknown (rejected when
    # nothing was sent), never failed, which is terminal only where nothing
    # can have happened.
    effectful = binding["effect"] in _EFFECTS
    _require(status not in (_NON_EFFECT_ONLY if effectful else _EFFECT_ONLY),
             f"CAT Cafe does not report {status} for "
             f"{'an effectful' if effectful else 'a read or local'} invocation")
    return envelope


# --- Frozen capture & two-phase observation admission carriers ---

@dataclass(frozen=True, slots=True)
class Lexeme:
    """A JSON number's literal text."""
    text: str

    def __post_init__(self):
        _require(type(self.text) is str and _JSON_NUMBER.fullmatch(self.text) is not None,
                 "Lexeme requires a JSON number literal")


@dataclass(frozen=True, slots=True)
class _NoCapture:
    pass


@dataclass(frozen=True, slots=True)
class _CorruptCapture:
    pass


@dataclass(frozen=True, slots=True)
class _VerifiedCapture:
    complete: bool
    complete_2xx: bool
    sha256: str
    raw_bytes: bytes


@dataclass(frozen=True, slots=True)
class _AdmittedInterpretation:
    cell: str  # "corrupt_capture" | "retained" | "effect_violation" | "inconsistent" | "evaluated"
    acquired: bool
    effective_status: str
    interpretation_meta: dict
    projection_rejected: str | None
    retained: str | None
    observed_error: str | None
    status_reason: str | None
    data_from_capture: bool
    collection_encoding: str | None
    coverage_limitation: str | None
    measurement_projection: dict | None
    effect_violation_msg: str | None


# Declarative cell permissions: (required_keys, optional_keys) beyond universal keys.
_CELL_PERMISSIONS = {
    "corrupt_capture": (
        frozenset(),
        frozenset({"projection_rejected"}),
    ),
    "retained": (
        frozenset({"retained"}),
        frozenset({"projection_rejected"}),
    ),
    "effect_violation": (
        frozenset({"observed_status"}),
        frozenset({"interpreter_sha256", "observed_error", "data_from_capture",
                   "projection_rejected", "status_inconsistent"}),
    ),
    "inconsistent_acquired": (
        frozenset({"observed_status", "status_inconsistent"}),
        frozenset({"interpreter_sha256", "status_reason", "projection_rejected",
                   "data_from_capture", "observed_error"}),
    ),
    "inconsistent_attested": (
        frozenset({"status_inconsistent"}),
        frozenset({"interpreter_sha256", "status_reason", "projection_rejected"}),
    ),
}


def _verify_capture(envelope, *, compare_data=True):
    """Single-pass capture custody verification returning an algebraic capture state."""
    if not _exact_dict(envelope):
        return _CorruptCapture()
    if "capture" not in envelope:
        return _NoCapture()
    capture = envelope.get("capture")
    if not _exact_dict(capture):
        return _CorruptCapture()
    try:
        enc = capture.get("encoding")
        body = capture.get("body")
        nbytes = capture.get("bytes")
        complete = capture.get("complete")
        sha = capture.get("sha256")
        if (type(enc) is not str or enc != "base64" or
                type(body) is not str or
                type(nbytes) is not int or not 0 <= nbytes <= 16 * 1024 * 1024 or
                len(body) != 4 * ((nbytes + 2) // 3) or
                type(complete) is not bool or
                type(sha) is not str):
            return _CorruptCapture()
        raw = base64.b64decode(body, validate=True)
        if len(raw) != nbytes or hashlib.sha256(raw).hexdigest() != sha:
            return _CorruptCapture()
        code = capture.get("http_status")
        complete_2xx = complete is True and type(code) is int and 200 <= code < 300
        verified = _VerifiedCapture(complete=complete, complete_2xx=complete_2xx, sha256=sha, raw_bytes=raw)
        if compare_data and not _capture_matches_data(verified, envelope):
            return _CorruptCapture()
        return verified
    except (ValueError, TypeError, UnicodeError):
        return _CorruptCapture()


def _capture_matches_data(verified, envelope):
    if "data" not in envelope:
        return True
    try:
        data = envelope["data"]
        _require_admitted(data, allow_float=True)
        return verified.complete and encode(external_json(verified.raw_bytes)) == encode(data)
    except (ValueError, TypeError, UnicodeError):
        return False


def _capture_integrity(envelope):
    """Check captured bytes and their normalized data, not caller authenticity."""
    return isinstance(_verify_capture(envelope), _VerifiedCapture)


def _evidence_ref(text):
    raw = text.encode()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


@dataclass(frozen=True, slots=True)
class _Interpreter:
    contract: str
    source_sha: str
    admit: object

    @classmethod
    def from_module(cls, module):
        return cls(getattr(module, "INTERPRETATION_CONTRACT", None),
                   getattr(module, "__gamelan_source_sha256__", None),
                   getattr(module, "admit_observation", None))


def _derive_interpretation(operation, item, cat_module=None, retain_reason=None):
    """Derive once, after custody. Replay consumes the recorded decision.

    The versioned contract decides compatibility. Source digests of the
    dispatching and interpreting implementations are provenance, not a gate:
    an edit that keeps the contract must not strand a pending receipt.
    """
    if retain_reason is not None:
        _validate_utf8_name(retain_reason, "invalid retention reason")
    _require(_exact_dict(operation) and type(operation.get("op")) is str,
             "operation must be an object with a string op")
    if operation["op"] != "cat-observe":
        return None
    text = operation.get("envelope_json")
    request, binding, request_args = _validate_cat_item(item)
    envelope = _attributed_envelope(request["operation"], binding, text)
    args_sha256 = digest(request_args)
    decision = {"contract": INTERPRETATION_CONTRACT}
    measurement = (envelope["status"] in _MEASUREMENT_STATUSES or
                   "measurement_projection" in envelope or "measurement_withhold" in envelope)
    # CAT Cafe alone interprets every observation, whatever its status; Gamelan
    # decides only custody (a capture failing its digest) and explicit retention.
    pinned = binding.get("interpreter_sha256")
    if pinned is not None:
        decision["expected_interpreter_sha256"] = pinned
    capture_state = _verify_capture(envelope)
    if isinstance(capture_state, _CorruptCapture):
        decision["capture_mismatch"] = True
        # Match cat_observation(): custody failure takes precedence over retention.
        if measurement:
            decision["projection_rejected"] = "capture integrity mismatch"
    elif retain_reason is not None:
        decision["retained"] = "interpretation retained without evaluation: " + retain_reason
        if measurement:
            decision["projection_rejected"] = decision["retained"]
    else:
        # Resolve an explicitly supplied directory only after custody.
        # The automatic dispatch path already holds the loaded module.
        if cat_module is None:
            module = load_cat_cafe(Path(__file__).resolve().parents[2] / "cat-cafe")
        elif isinstance(cat_module, (str, os.PathLike)):
            module = load_cat_cafe(cat_module)
        else:
            module = cat_module
        selected = module if isinstance(module, _Interpreter) else _Interpreter.from_module(module)
        mod_contract = selected.contract
        _require(type(mod_contract) is str and mod_contract == INTERPRETATION_CONTRACT,
                 "CAT Cafe interpretation contract is incompatible; receipt remains retained")
        actual = selected.source_sha
        _require(_hex_digest(actual), "interpreter implementation identity is unavailable")
        # Enforce Gamelan's 128-level / 640-digit structural bound on acquired
        # complete 2xx captures lacking data before calling the interpreter, so
        # recorded decisions never depend on ambient int_max_str_digits or stack
        # depth. For attested non-acquired positive statuses lacking data,
        # cat-cafe.observation checks missing data before decoding captures.
        structural_error = None
        if (envelope["status"] == "acquired" and "data" not in envelope and
                isinstance(capture_state, _VerifiedCapture) and capture_state.complete_2xx):
            try:
                external_json(capture_state.raw_bytes)
            except ValueError as exc:
                msg = _safe_error_text(exc)
                if msg.startswith(("JSON nested deeper than ", "integer literal longer than ")):
                    structural_error = msg
        if structural_error is not None:
            reason = f"CAT Cafe data is not admissible: {structural_error}"
            effect = binding["effect"]
            decision = {
                "contract": INTERPRETATION_CONTRACT,
                "observed_status": "effect_unknown" if effect in _EFFECTS else "failed",
                "observed_error": reason,
                **({"projection_rejected": "operation or status carries no measurement"}
                   if "measurement_projection" in envelope or "measurement_withhold" in envelope else {}),
            }
        else:
            raw_decision = selected.admit(
                _clone_admitted(envelope),
                request_args,
                binding["effect"],
            )
            _, decision = _canonical_snapshot(raw_decision)
            _require(type(decision) is dict and decision.get("contract") == INTERPRETATION_CONTRACT,
                     "CAT Cafe did not return the required interpretation contract")
            decision.pop("retained", None)
            decision.pop("capture_mismatch", None)
            decision["interpreter_sha256"] = actual
        if pinned is not None:
            decision["expected_interpreter_sha256"] = pinned
        else:
            decision.pop("expected_interpreter_sha256", None)
    return {**decision, "envelope_sha256": _evidence_ref(text)["sha256"], "arguments_sha256": args_sha256}


def _admit_interpretation(interpretation, envelope, env_sha256, binding, capture_state, args_sha256):
    """Phase 1: total declarative admission of an observation interpretation.

    Validates closed key universe, exact contract/digest/binding, every marker
    domain, cell key permissions, capture/data preconditions, and full JSON
    admissibility BEFORE Phase 2 performs any projection or capture decode.
    """
    is_dict = _exact_dict(interpretation)
    recorded = interpretation.get("contract") if is_dict else None
    if type(recorded) is str and recorded != INTERPRETATION_CONTRACT:
        raise ValueError(f"observation interpreted under {recorded[:64]!r}; this version replays only "
                         f"{INTERPRETATION_CONTRACT}: preserve the run (receipts still reads its custody)")
    env_sha = interpretation.get("envelope_sha256") if is_dict else None
    _require(is_dict and type(recorded) is str and recorded == INTERPRETATION_CONTRACT and
             type(env_sha) is str and env_sha == env_sha256,
             "recorded interpretation does not identify the receipt")
    # Closed top-level key universe: reject unrecognized markers upfront.
    _require(set(interpretation) <= _KNOWN_INTERPRETATION_KEYS,
             "interpretation contains unrecognized fields")

    # Provenance & pinned-binding bi-implication (interpreter_sha256 is provenance, not a gate).
    if "interpreter_sha256" in interpretation:
        _require(_hex_digest(interpretation["interpreter_sha256"]),
                 "invalid recorded interpreter digest")
    pinned = binding.get("interpreter_sha256")
    if pinned is not None:
        _require("expected_interpreter_sha256" in interpretation,
                 "recorded interpretation omits pinned expected interpreter digest")
    if "expected_interpreter_sha256" in interpretation:
        _require(_hex_digest(interpretation["expected_interpreter_sha256"]),
                 "invalid recorded expected interpreter digest")
        _require(interpretation["expected_interpreter_sha256"] == pinned,
                 "recorded expected interpreter digest differs from claim binding")

    # Upfront per-field domain checks (independent of mode/cell early returns).
    complete_2xx = isinstance(capture_state, _VerifiedCapture) and capture_state.complete_2xx
    corrupt_capture = isinstance(capture_state, _CorruptCapture)
    unevaluated = corrupt_capture or "retained" in interpretation
    acquired = envelope["status"] == "acquired"

    projection_rejected = None
    if "projection_rejected" in interpretation:
        val = interpretation["projection_rejected"]
        _require(type(val) is str and bool(val.strip()), "invalid projection_rejected marker")
        projection_rejected = val

    retained = None
    if "retained" in interpretation:
        val = interpretation["retained"]
        _require(type(val) is str and bool(val.strip()), "invalid retained interpretation marker")
        retained = val

    data_from_capture = False
    if "data_from_capture" in interpretation:
        val = interpretation["data_from_capture"]
        _require(type(val) is bool, "invalid data_from_capture marker")
        _require(acquired, "data_from_capture requires an acquired observation")
        if val is True:
            _require(complete_2xx, "recorded data lacks a verified capture")
        data_from_capture = val

    inconsistent = False
    if "status_inconsistent" in interpretation:
        val = interpretation["status_inconsistent"]
        _require(type(val) is bool, "invalid status_inconsistent marker")
        inconsistent = val

    status_reason = None
    if "status_reason" in interpretation:
        val = interpretation["status_reason"]
        _require(type(val) is str and bool(val.strip()), "invalid status_reason marker")
        _require(inconsistent is True, "status_reason requires status_inconsistent")
        status_reason = val

    collection_encoding = None
    if "collection_encoding" in interpretation:
        val = interpretation["collection_encoding"]
        _require(type(val) is str and val in ("null", "array"), "invalid collection_encoding marker")
        collection_encoding = val

    effective_status = envelope["status"]
    observed_error = None
    if acquired:
        if "observed_status" in interpretation or not unevaluated:
            _require("observed_status" in interpretation, "invalid recorded observation status")
            obs_st = interpretation["observed_status"]
            _require(type(obs_st) is str and obs_st in _ALL_OBSERVED_STATUSES,
                     "invalid recorded observation status")
            effective_status = obs_st
        if "observed_error" in interpretation:
            _require("observed_status" in interpretation, "observed_error requires observed_status")
            err_val = interpretation["observed_error"]
            _require(type(err_val) is str and bool(err_val.strip()), "invalid observed_error marker")
            _require(effective_status not in _INTERPRETED,
                     "interpreted positive status cannot carry observed_error")
            observed_error = err_val
    else:
        _require("observed_status" not in interpretation and "observed_error" not in interpretation,
                 "observed_status and observed_error require an acquired observation")

    has_data_source = "data" in envelope or (acquired and data_from_capture)

    if collection_encoding is not None:
        _require(not unevaluated and not inconsistent and effective_status == "ok" and has_data_source,
                 "collection_encoding requires an ok observation with data")

    coverage_limitation = interpretation.get("coverage_limitation")
    if "coverage_limitation" in interpretation:
        _require(_name(coverage_limitation),
                 "invalid coverage_limitation marker")
        _require(not unevaluated and not inconsistent and effective_status == "partial" and
                 envelope["operation"] in ("traces.search", "rules.preview", "rules.backfill"),
                 "coverage_limitation requires an evaluated partial trace population")

    measurement_projection = None
    if "measurement_projection" in interpretation:
        proj = interpretation["measurement_projection"]
        _require(projection_rejected is None,
                 "measurement_projection conflicts with projection_rejected")
        _require(not unevaluated and not inconsistent and
                 effective_status in _MEASUREMENT_STATUSES and has_data_source,
                 "measurement_projection requires a completed measurement observation with data")
        if proj["source"] == "capture":
            _require(complete_2xx and type(proj.get("capture_sha256")) is str and
                     proj["capture_sha256"] == capture_state.sha256,
                     "capture measurement_projection requires matching verified complete 2xx capture")
        else:
            _require("capture_sha256" not in proj,
                     "normalized measurement_projection cannot carry capture_sha256")
            _require("capture" not in envelope,
                     "captured observation requires capture measurement_projection")
        measurement_projection = proj

    # Disjoint cell classification & declarative key-table enforcement.
    effectful = binding["effect"] in _EFFECTS
    effect_violation_msg = None
    interp_keys = set(interpretation) - _UNIVERSAL_INTERP_KEYS

    if corrupt_capture:
        _require("retained" not in interpretation,
                 "corrupt capture interpretation cannot carry retained marker")
        cell, perm_key = "corrupt_capture", "corrupt_capture"
    elif retained is not None:
        cell, perm_key = "retained", "retained"
    elif inconsistent:
        cell = "inconsistent"
        perm_key = "inconsistent_acquired" if acquired else "inconsistent_attested"
    elif acquired and (effective_status == "rejected" or
                       effective_status in (_NON_EFFECT_ONLY if effectful else _EFFECT_ONLY)):
        cell, perm_key = "effect_violation", "effect_violation"
        effect_violation_msg = (
            f"interpreter reported {effective_status} for an acquired "
            f"{'effectful' if effectful else 'read or local'} response"
        )
    else:
        cell, perm_key = "evaluated", None

    if perm_key is not None:
        req_keys, opt_keys = _CELL_PERMISSIONS[perm_key]
        _require(req_keys <= interp_keys and interp_keys <= (req_keys | opt_keys),
                 "unevaluated interpretation cannot carry evaluation markers"
                 if cell in ("corrupt_capture", "retained")
                 else f"{cell} interpretation carries inadmissible markers")
    else:
        # Evaluated cell preconditions (checked before any capture JSON decode).
        if effective_status in _POSITIVE_STATUSES:
            if "capture" in envelope:
                _require(complete_2xx, "positive status lacks a verified complete 2xx capture")
            _require("interpreter_sha256" in interpretation,
                     "recorded interpretation omits interpreter digest")
            if effective_status in _MEASUREMENT_STATUSES:
                _require(measurement_projection is not None or projection_rejected is not None,
                         "completed measurement observation requires measurement_projection or projection_rejected")
            _require(has_data_source, "positive status requires decoded response data")
        elif effective_status == "rejected":
            _require("capture" not in envelope and "data" not in envelope,
                     "rejected observation cannot carry response evidence")
            _require("interpreter_sha256" in interpretation,
                     "recorded interpretation omits interpreter digest")

    _require(_hex_digest(interpretation.get("arguments_sha256")) and
             interpretation["arguments_sha256"] == args_sha256,
             "recorded interpretation does not identify the request arguments")
    _require("capture_mismatch" not in interpretation or interpretation["capture_mismatch"] is True,
             "invalid capture_mismatch marker")
    # Full structural JSON admissibility runs unconditionally inside Phase 1.
    _require_admitted(interpretation)
    meta = {
        "contract": interpretation["contract"],
        "sha256": digest(interpretation),
        **{k: interpretation[k] for k in ("interpreter_sha256", "expected_interpreter_sha256")
           if k in interpretation},
    }
    return _AdmittedInterpretation(
        cell=cell,
        acquired=acquired,
        effective_status=effective_status,
        interpretation_meta=meta,
        projection_rejected=projection_rejected,
        retained=retained,
        observed_error=observed_error,
        status_reason=status_reason,
        data_from_capture=data_from_capture,
        collection_encoding=collection_encoding,
        coverage_limitation=coverage_limitation,
        measurement_projection=measurement_projection,
        effect_violation_msg=effect_violation_msg,
    )


def _project_observation(admitted, envelope, envelope_json, binding, capture_state):
    """Phase 2: pure deterministic projection from _AdmittedInterpretation."""
    result = {
        "status": admitted.effective_status if admitted.cell == "evaluated" else envelope["status"],
        "envelope_json": envelope_json,
        "data_projected": False,
        "scope": _clone_admitted(binding["scope"]),
        "interpretation": _clone_admitted(admitted.interpretation_meta),
    }
    if admitted.projection_rejected is not None:
        result["projection_rejected"] = admitted.projection_rejected
    if not isinstance(capture_state, _NoCapture):
        result["capture_verified"] = isinstance(capture_state, _VerifiedCapture)

    def failed_observation(reason):
        result["status"] = "effect_unknown" if binding["effect"] in _EFFECTS else "failed"
        result["error"] = reason
        return result, _cat_summary(result, envelope)

    if admitted.cell == "corrupt_capture":
        return failed_observation("CAT Cafe capture integrity mismatch")
    if admitted.cell == "retained":
        return failed_observation(admitted.retained)
    if admitted.cell == "effect_violation":
        return failed_observation(admitted.effect_violation_msg)
    if admitted.cell == "inconsistent":
        return failed_observation(admitted.status_reason or
                                  admitted.projection_rejected or
                                  "CAT Cafe status is inconsistent with evidence")

    # Evaluated cell.
    status = admitted.effective_status
    result["status"] = status
    if admitted.acquired and admitted.observed_error is not None:
        result["error"] = admitted.observed_error
    elif (status not in _INTERPRETED or not admitted.acquired and status == "measurement_failed"):
        # Positive attestations can contain stale incidental error text. A
        # failed measurement (including revision mismatch) carries its reason.
        if _is_utf8_str(envelope.get("error")):
            result["error"] = envelope["error"]
    if admitted.coverage_limitation is not None:
        result["coverage_limitation"] = admitted.coverage_limitation

    env_for_summary = envelope
    if admitted.acquired and admitted.data_from_capture:
        try:
            data = external_json(capture_state.raw_bytes)
        except ValueError as exc:
            # Deterministic for admission and replay; the capture is retained.
            return failed_observation(f"CAT Cafe data is not admissible: {_safe_error_text(exc)}")
        env_for_summary = {**envelope, "data": data}

    # Job identity and the expected-revision postcondition are part of the
    # status CAT Cafe derives (its contract), checked there for acquired and
    # attested envelopes alike, not mirrored here.
    if "data" in env_for_summary:
        # One representation for all data. Do not duplicate the same large
        # integer-only tree under both data and data_exact.
        exact = _exact_projection(envelope_json, capture_state)
        if exact is not None:
            if admitted.collection_encoding is not None:
                # The recorded interpretation, not a guess from the
                # operation name, establishes this domain equivalence.
                _require((admitted.collection_encoding == "null" and
                          exact["value"] is None and not exact["numbers"]) or
                         (admitted.collection_encoding == "array" and type(exact["value"]) is list),
                         "collection interpretation differs from retained data")
                exact["collection_encoding"] = admitted.collection_encoding
                if admitted.collection_encoding == "null":
                    exact["value"] = []
            result["data_exact"] = exact
            result["data_projected"] = not exact["numbers"]
        else:
            _require(admitted.collection_encoding is None,
                     "collection interpretation differs from retained data")
            result["data_projection_rejected"] = "data cannot be projected; inspect retained envelope"
        if type(env_for_summary["data"]) is dict and status not in ("failed", "rejected"):
            for field in ("id", "next_cursor", "revision_id"):
                value = env_for_summary["data"].get(field)
                if type(value) is str:
                    result[field] = value

    if admitted.measurement_projection is not None:
        result["measurement_projection"] = _clone_admitted(admitted.measurement_projection)

    if status in _POSITIVE_STATUSES:
        _require("data" in env_for_summary, "positive status requires decoded response data")
        data_val = env_for_summary["data"]
        if data_val is None:
            _require(status == "ok" and admitted.collection_encoding == "null",
                     "null response data requires ok status with collection_encoding null")
        elif status == "ok":
            _require(type(data_val) in (dict, list),
                     "positive status requires object or array response data")
        else:
            _require(type(data_val) is dict,
                     "non-ok positive status requires object response data")

    return result, _cat_summary(result, env_for_summary)


def cat_observation(item, envelope_json, interpretation):
    """Stdlib-only replay verifier for a CAT Cafe observation and its recorded interpretation."""
    request, binding, arguments = _validate_cat_item(item)
    envelope = _attributed_envelope(request["operation"], binding, envelope_json)
    env_sha256 = _evidence_ref(envelope_json)["sha256"]
    args_sha256 = digest(arguments)
    if type(interpretation) is dict:
        interpretation = interpretation.copy()
        if (type(interpretation.get("contract")) is str and
                interpretation["contract"] == INTERPRETATION_CONTRACT and
                "measurement_projection" in interpretation):
            # Every other admitted decision field is a scalar. Detach this
            # tree before checking capture evidence or using the decision.
            proj = interpretation["measurement_projection"]
            proj = proj.copy() if type(proj) is dict else proj
            _require(_exact_dict(proj) and type(proj.get("source")) is str and
                     proj["source"] in ("capture", "normalized") and
                     ("contract" not in proj or type(proj["contract"]) is str and
                      proj["contract"] == INTERPRETATION_CONTRACT),
                     "invalid measurement projection")
            _require_admitted(proj)
            interpretation["measurement_projection"] = decode(encode(proj))
    capture_bytes = _verify_capture(envelope, compare_data=False)
    mismatch = _exact_dict(interpretation) and interpretation.get("capture_mismatch") is True
    capture_state = _CorruptCapture() if mismatch else capture_bytes
    admitted = _admit_interpretation(interpretation, envelope, env_sha256, binding, capture_state, args_sha256)
    actual_mismatch = (isinstance(capture_bytes, _CorruptCapture) or
                       isinstance(capture_bytes, _VerifiedCapture) and
                       not _capture_matches_data(capture_bytes, envelope))
    _require(mismatch == actual_mismatch, "recorded capture disposition differs from evidence")
    return _project_observation(admitted, envelope, envelope_json, binding, capture_state)


# --- Lexical projection & summary views ---

def lexical_json(source):
    """Parse JSON keeping every number outside the VM's domain as its text."""
    def whole(text):
        # Avoid converting arbitrarily large integer lexemes to Python ints.
        if len(text) <= 20 and -(2**63) <= int(text) < 2**63:
            return int(text)
        return Lexeme(text)
    return _admit_json(source, parse_int=whole, parse_float=Lexeme)


def _exact_projection(envelope_json, capture_state):
    """Data with unrepresentable numbers as null, plus each one's path and text.

    Strings stay strings and original nulls are not listed, so no type is
    erased; ids, children and cursors stay visible to the program.
    """
    try:
        if isinstance(capture_state, _VerifiedCapture) and capture_state.complete:
            source, value = "capture", lexical_json(capture_state.raw_bytes)
        else:
            source, value = "envelope", lexical_json(envelope_json)["data"]
        numbers = []

        stack = []

        def project(node, path):
            if isinstance(node, Lexeme):
                numbers.append({"path": list(path), "text": node.text})
                return None
            if isinstance(node, dict):
                # The format-2 value has sorted keys. Numeric paths are recorded
                # in the original document's order, including in nested objects.
                output = dict.fromkeys(sorted(node))
                children = iter(node.items())
            elif isinstance(node, list):
                output = [None] * len(node)
                children = enumerate(node)
            else:
                return node
            stack.append((children, output, path))
            return output

        projected = project(value, ())
        while stack:
            children, output, path = stack[-1]
            entry = next(children, None)
            if entry is None:
                stack.pop()
            else:
                key, child = entry
                output[key] = project(child, path + (key,))
        return {"numbers": numbers, "source": source, "value": projected}
    except (ValueError, KeyError, TypeError):
        # Includes data beyond MAX_NESTING; within it recursion cannot fail.
        return None


def _cat_summary(result, envelope):
    """What the view shows of an observation; `show` returns the full result.

    Computed for each replayed admission. View and successor digest omit
    full CAT Cafe observation bodies; domain state and requests may still
    contain materialized evidence.
    """
    _require(_exact_dict(result) and _exact_dict(envelope), "invalid CAT Cafe summary input")
    summary = {k: (_clone_admitted(result[k]) if k == "scope" else result[k])
               for k in ("status", "data_projected", "scope", "id", "next_cursor", "revision_id",
                         "coverage_limitation")
               if k in result}
    summary["envelope"] = _evidence_ref(result["envelope_json"])
    if "capture_verified" in result:
        summary["capture_verified"] = result["capture_verified"]
    if "measurement_projection" in result:
        projection = result["measurement_projection"]
        source = projection.get("source")
        summary["measurement_projection"] = {
            "source": source if type(source) is str and source in ("capture", "normalized") else None,
            "sha256": digest(projection)}
    if "projection_rejected" in result:
        summary["projection_rejected"] = result["projection_rejected"]
    if "data_exact" in result:
        summary["data_exact"] = {"source": result["data_exact"]["source"],
                                 "numbers": len(result["data_exact"]["numbers"]),
                                 "sha256": digest(result["data_exact"])}
        if "collection_encoding" in result["data_exact"]:
            summary["data_exact"]["collection_encoding"] = result["data_exact"]["collection_encoding"]
    if "data_projection_rejected" in result:
        summary["data_projection_rejected"] = result["data_projection_rejected"]
    summary["interpretation"] = _clone_admitted(result["interpretation"])
    if "data" in envelope:
        summary["data_sha256"] = digest(envelope["data"])
    error = (result["error"] if "error" in result
             else envelope.get("error") if envelope.get("status") not in ("acquired", *_INTERPRETED)
             else None)
    if _is_utf8_str(error):
        summary["error"] = error[:256]
    capture = envelope.get("capture")
    if _exact_dict(capture):
        summary["capture"] = {
            k: capture[k] for k in ("bytes", "sha256", "complete", "http_status")
            if k in capture and (
                (k == "bytes" and type(capture[k]) is int and -(2**63) <= capture[k] < 2**63) or
                (k == "http_status" and (capture[k] is None or
                                         (type(capture[k]) is int and -(2**63) <= capture[k] < 2**63))) or
                (k == "complete" and type(capture[k]) is bool) or
                (k == "sha256" and _is_utf8_str(capture[k]) and len(capture[k]) <= 128))}
    return summary


def _public(record):
    """A record as the view shows it: evidence summaries in place of results."""
    summary = record.get("summary")
    skip = {"summary", "observations", "late_observations"}
    if summary is not None:
        skip.add("result")
    out = {k: _clone_admitted(v) for k, v in record.items() if k not in skip}
    if summary is not None:
        out["result"] = _clone_admitted(summary)
    for key in ("observations", "late_observations"):
        if key in record:
            out[key] = [_public(x) for x in record[key]]
    return out


def _full(record):
    """A record with its complete results, as `show` returns it."""
    skip = {"summary", "observations", "late_observations"}
    out = {k: _clone_admitted(v) for k, v in record.items() if k not in skip}
    for key in ("observations", "late_observations"):
        if key in record:
            out[key] = [_full(x) for x in record[key]]
    return out


def _receipt_summary(operation):
    if "envelope_json" not in operation:
        return operation
    out = {k: v for k, v in operation.items() if k != "envelope_json"}
    out["envelope"] = _evidence_ref(operation["envelope_json"])
    return out


# --- Gamelan Rust kernel bridge & state machine ---

def _call_kernel(fn, *args, **kwargs):
    """Normalize PyO3 PanicException (a BaseException subclass in gamelan==0.0.11,
    e.g. i64::MIN / -1 overflow) to RuntimeError while propagating interrupts."""
    try:
        return fn(*args, **kwargs)
    except Exception:
        raise
    except BaseException as exc:
        if type(exc).__name__ == "PanicException" and type(exc).__module__ == "pyo3_runtime":
            raise RuntimeError(f"Gamelan kernel panic: {_safe_error_text(exc)}") from exc
        raise


def _kernel():
    _require(importlib.metadata.version("gamelan") == VERSION,
             "Gamelan SDK version differs from the pinned version")
    from gamelan import SessionRunner, SessionConfig, load_transducer, validate
    return SessionRunner, SessionConfig, load_transducer, validate


def _operation_snapshot(operation):
    """Bind semantic admission to the exact JSON body used for custody."""
    _require(_exact_dict(operation), "operation must be an object")
    return _canonical_snapshot(operation)


def _machine_access(method):
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self._lock:
            self._require_untainted()
            return method(self, *args, **kwargs)
    return locked


class _RunnerObservation:
    """Live read-only SDK queries, taken against an admitted Machine revision."""
    def __init__(self, machine):
        self._machine = machine

    def __getattr__(self, name):
        if name in ("is_idle", "events_processed", "event_log", "pending"):
            return self._machine._read_runner(name)
        if name in ("get_state", "snapshot", "check_inbound"):
            return partial(self._machine._read_runner, name)
        raise AttributeError(name)


class _MachineState:
    """Sole owner of the runner and its admitted continuation."""
    def __init__(self, program, run=None):
        _shape(program, {"version", "transducers", "stimuli", "routes", "complete"})
        program_body, program = _canonical_snapshot(program)
        _require(type(program["version"]) is int and program["version"] == 1,
                 "unsupported program version")
        if run is not None:
            _validate_utf8_name(run, "invalid run identity")
        stimuli, routes = program["stimuli"], program["routes"]
        _require(isinstance(stimuli, list) and all(map(_tag, stimuli)) and
                 len(set(stimuli)) == len(stimuli), "invalid stimuli")
        _require(isinstance(routes, dict) and all(map(_tag, routes)) and
                 all(map(_tag, routes.values())) and
                 len(set(routes.values())) == len(routes), "invalid routes")
        _require(not set(stimuli).intersection(routes.values()),
                 "stimulus and result tags must be disjoint")
        tds = program["transducers"]
        _require(isinstance(tds, list) and tds, "no transducers")
        _expanded(tds)
        Runner, Config, load, validate = _kernel()
        loaded = [_call_kernel(load, encode(td)) for td in tds]
        errors = _call_kernel(validate, loaded)
        _require(not errors, "SDK ownership/shape validation: " + repr(errors))
        slots = {}
        names = set()
        for td in tds:
            _require(_name(td["name"]) and td["name"] not in names,
                     "transducer names must be unique and nonempty")
            names.add(td["name"])
            for slot in td["slots"]:
                _require(_name(slot["name"]) and slot["name"] not in slots and
                         slot["name"] not in _RESULT_FIELDS, "invalid or reserved slot")
                slots[slot["name"]] = slot["initial"]
            for rule in td["rules"]:
                _require(rule["on"] in stimuli or rule["on"] in routes.values(),
                         "rule uses undeclared event tag")
        complete = program["complete"]
        _require(isinstance(complete, str) and complete in slots and
                 slots[complete].get("type") == "Bool", "completion slot must be Boolean")
        config = _call_kernel(Config, encode({
            "dispatch_rules": [{"request_type": k, "result_type": v}
                               for k, v in sorted(routes.items())],
            "outbound_checks": [], "inbound_checks": [],
        }))
        self._runner = _call_kernel(Runner, loaded, config)
        self._program_body = program_body
        self._program_digest = hashlib.sha256(program_body.encode()).hexdigest()
        self._complete = complete
        self._stimuli = frozenset(stimuli)
        self._routes = routes
        self._lock = threading.RLock()
        self._transitioning = False
        self.run = run
        self.slots = set(slots)
        self.revision = 0
        self.work = {}
        self.completed = []
        # Remote scopes this run may use. The first remote claim admits its
        # scope; further scopes need an explicit admit-scope operation, so a
        # changed environment cannot silently redirect later reads.
        self.cat_scopes = []
        # Distinct late evidence is not a proof of contradiction. When its
        # original disposition was folded, it requires explicit review of
        # the continuation before any further work may be admitted.
        self.late = []
        self.affirmations = []
        # Set when the program cannot react to a real result. The result is
        # still recorded; the program admits no further stimuli or claims.
        self.fault = None
        self._receipt_digests = frozenset()
        self._fold_committed = False
        self._tainted = False
        self._initial_digest = _state_digest(self.view())

    @property
    def runner(self):
        return _RunnerObservation(self)

    @_machine_access
    def _read_runner(self, name, *args, **kwargs):
        value = getattr(self._runner, name)
        return value(*args, **kwargs) if callable(value) else value

    @property
    def program(self):
        return decode(self._program_body)

    def _require_untainted(self):
        _require(not self._transitioning, "machine transition is in progress")
        _require(not self._tainted,
                 "machine state is invalidated after a rejected post-fold transition; reconstruct from journal")

    @_machine_access
    def disputes(self):
        affirmed = {rev for decision in self.affirmations for rev in decision["late_revisions"]}
        return [entry["revision"] for entry in self.late
                if entry["requires_review"] and entry["revision"] not in affirmed]

    @_machine_access
    def view(self):
        state = _call_kernel(self._runner.get_state)
        _require_admitted(state)
        done = state[self._complete]
        _require(type(done) is bool, "completion slot ceased to be Boolean")
        _require(set(state) == self.slots, "kernel changed declared slot set")
        keys = [item["request"]["key"] for item in self.work.values()]
        _require(len(keys) == len(set(keys)), "duplicate outstanding obligation")
        if self.fault is None:
            pending = _call_kernel(lambda: self._runner.pending)
            _require(sorted(keys) == sorted(pending),
                     "kernel pending and outstanding obligations disagree")
        available = [_public(i) for i in self.work.values() if i["state"] == "ready"]
        disputed = self.disputes()
        ready, blocked = ([], available) if self.fault or disputed else (available, [])
        claimed = [_public(i) for i in self.work.values() if i["state"] == "claimed"]
        status = ("faulted" if self.fault else "disputed" if disputed else
                  "awaiting_effects" if self.work else "complete" if done else "quiescent")
        return {"run": self.run, "revision": self.revision, "status": status,
                "program": self._program_digest, "kernel": VERSION,
                "observation_contract": INTERPRETATION_CONTRACT,
                "fault": _clone_admitted(self.fault), "state": state, "ready": ready,
                "blocked": blocked, "claimed": claimed,
                "completed": [_public(i) for i in self.completed],
                "late_evidence": _clone_admitted(self.late), "disputes": disputed,
                "affirmations": _clone_admitted(self.affirmations),
                "cat_scopes": _clone_admitted(self.cat_scopes)}

    @_machine_access
    def show(self, oid):
        _require(type(oid) is str, "occurrence id must be a string")
        item = self.work.get(oid) or next((i for i in self.completed if i["id"] == oid), None)
        _require(item is not None, "unknown occurrence")
        return _full(item)

    @staticmethod
    def classify(item, summary):
        # These are provenance/disposition classes, not logical equivalence
        # or contradiction. Exact receipt duplicates are rejected at custody.
        if item["outcome"] == "unresolved":
            return "after_abandonment"
        if summary is not None and summary.get("status") == "effect_unknown":
            return "inconclusive"
        return "additional"

    def fold(self, event_tag, data):
        """Deliver a declared stimulus under the same admission rules as apply."""
        self.apply({"op": "event", "tag": event_tag, "data": data})

    def _fold(self, event_tag, data, *, max_depth=MAX_NESTING):
        _require(type(data) is dict and not self.slots.intersection(data),
                 "event must be an object without slot shadowing")
        _, data = _canonical_snapshot(data, max_depth=max_depth)
        _require(_call_kernel(self._runner.check_inbound, event_tag, data) is None,
                 "inbound checks are not supported")
        before = self._runner.events_processed
        # The pinned kernel increments this counter when it installs the new
        # state and pending set, before either binding converts the result.
        self._fold_committed = True
        try:
            result = _call_kernel(self._runner.fold_event, event_tag, data)
        except BaseException:
            # If the counter cannot be read, the transition stays indeterminate.
            with contextlib.suppress(BaseException):
                self._fold_committed = self._runner.events_processed != before
            raise
        _require_admitted(_call_kernel(self._runner.get_state))
        keys = {item["request"]["key"] for item in self.work.values()}
        admitted = []
        for i, action in enumerate(result.requests):
            request = action.request
            _require(action.action == "Dispatch" and type(request) is dict,
                     "unsupported checked or non-record request")
            _require_admitted(request)
            if _cat_request(request):
                _require(set(request) - {"scope"} in _CAT_FORMS and _name(request["operation"]) and
                         ("arguments" in request or
                          type(request["arguments_json"]) is str) and
                         type(_cat_arguments(request)) is dict,
                         "CAT Cafe request requires type, key, operation and exactly "
                         "one of an arguments record or arguments_json object text")
                if "scope" in request:
                    _validate_scope(request["scope"])
            else:
                _require({"type", "key", "objective"} <= set(request) <=
                         {"type", "key", "objective", "input", "skill"},
                         "invalid intelligent-work request shape")
                _require(_name(request["objective"]) and
                         ("skill" not in request or _name(request["skill"])),
                         "objective and optional skill must be nonempty strings")
            kind, key = request["type"], request["key"]
            _require(_tag(kind) and kind in self._routes, "unknown request route")
            _require(type(key) is str and key.startswith(kind + ":") and
                     _name(key[len(kind) + 1:]) and key not in keys,
                     "malformed or duplicate request key")
            keys.add(key)
            admitted.append((f"{self.revision}.{i}", request))
        if admitted:
            self.work = self.work.copy()
        for oid, request in admitted:
            self.work[oid] = {"id": oid, "state": "ready", "request": request,
                              "result_tag": self._routes[request["type"]]}

    def _new_receipt_digest(self, body):
        key = hashlib.sha256(body.encode()).hexdigest()
        _require(key not in self._receipt_digests,
                 "receipt already retained; inspect instead of resubmitting")
        return key

    def _receipt(self, operation, interpretation=None, *, attribution_only=False):
        """Validate attribution without evaluating a successor (returns live item for apply)."""
        _require(type(attribution_only) is bool, "attribution_only must be a boolean")
        self._require_untainted()
        op = operation.get("op")
        fields = {
            "resolve": {"outcome", "result"},
            "cat-observe": {"envelope_json"},
            "abandon": {"reason"},
            "decline": {"reason"},
        }
        _require(type(op) is str and op in fields, "not a receipt operation")
        _shape(operation, {"op", "run", "id", "receipt"} | fields[op])
        _require(type(operation["run"]) is type(self.run) and operation["run"] == self.run,
                 "receipt names a different run")
        oid = operation["id"]
        _require(_name(oid) and _name(operation["receipt"]), "occurrence and receipt required")
        item = self.work.get(oid)
        if op == "decline":
            # A semantic decision needs an admissible continuation, unlike
            # a receipt of already realized work.
            _require(self.fault is None and not self.disputes(),
                     "cannot decline work in a faulted or disputed continuation")
            _require(item is not None and item["state"] == "ready" and _name(operation["reason"]),
                     "decline requires ready (unclaimed) work and a reason")
            return item, False, "declined", {"reason": operation["reason"]}, None
        late = item is None
        if late:
            item = next((i for i in self.completed if i["id"] == oid), None)
        _require(item is not None and (late or item["state"] == "claimed"),
                 "receipt does not identify claimed work")
        _require(not late or item["outcome"] != "declined",
                 "declined work was never claimed, so it has no evidence")
        summary = None
        if op == "cat-observe":
            _require(_cat_request(item["request"]), "not a CAT Cafe obligation")
            if attribution_only:
                _cat_attribution(item, operation["envelope_json"])
                return None
            result, summary = cat_observation(item, operation["envelope_json"], interpretation)
            outcome = "observed"
        elif op == "resolve":
            _require(not _cat_request(item["request"]), "CAT Cafe results must use cat-observe")
            outcome = operation["outcome"]
            _require(type(outcome) is str and outcome in ("succeeded", "failed", "cancelled", "denied"),
                     "terminal outcome required")
            result = _clone_admitted(operation["result"])
        else:
            _require(not late and _name(operation["reason"]), "abandon requires claimed work and reason")
            outcome = "unresolved"
            retained = item.get("observations", [])
            result = {"reason": operation["reason"], "observations": [_full(o) for o in retained]}
            if any("summary" in o for o in retained):
                summary = {"reason": operation["reason"],
                           "observations": [_public(o) for o in retained]}
        return item, late, outcome, result, summary

    @_machine_access
    def receipt(self, operation, interpretation=None, *, attribution_only=False):
        """Validate attribution without evaluating a successor (returns unaliased copy)."""
        body, operation = _operation_snapshot(operation)
        self._new_receipt_digest(body)
        checked = self._receipt(operation, interpretation, attribution_only=attribution_only)
        if checked is None:
            return None
        item, late, outcome, result, summary = checked
        return _clone_admitted(item), late, outcome, _clone_admitted(result), _clone_admitted(summary)

    @_machine_access
    def apply(self, operation, rejection=None, interpretation=None):
        # Only the native runner advances in place. Python containers in the
        # candidate are replaced on write. Publish the entire admitted view
        # and receipt set together after all fallible projection has finished.
        candidate = copy.copy(self)
        candidate._fold_committed = False
        self._transitioning = True
        try:
            snapshot = candidate._apply(operation, rejection, interpretation)
            self.__dict__ = candidate.__dict__
            return snapshot
        except BaseException:
            if self.__dict__ is not candidate.__dict__:
                # The predecessor remains guarded until the native outcome is
                # known. An interruption after the swap leaves the whole
                # admitted successor (including its receipt identity) intact.
                if candidate._fold_committed:
                    self._tainted = True
                self._transitioning = False
            raise

    def _apply(self, operation, rejection, interpretation):
        body, operation = _operation_snapshot(operation)
        receipt_digest = None
        if interpretation is not None:
            _require(_exact_dict(interpretation), "recorded interpretation must be an object")
            _, interpretation = _canonical_snapshot(interpretation)
        op = operation.get("op")
        _require(type(op) is str, "unknown operation")
        _require((op == "cat-observe") == (interpretation is not None),
                 "CAT Cafe observations require a recorded interpretation")
        if interpretation is not None and "retained" in interpretation:
            _require(rejection is not None, "retained interpretation requires a rejection reason")
        if rejection is not None:
            _require(op in RECEIPTS, "rejection applies only to receipt operations")
            _validate_utf8_name(rejection, "invalid rejection reason")
        if op in ("event", "claim", "admit-scope"):
            _require(self.fault is None,
                     "run is faulted; only receipts for previously claimed work are admitted")
            _require(not self.disputes(),
                     "late evidence requires adjudication before admitting new work")
        if op == "event":
            _shape(operation, {"op", "tag", "data"})
            _require(not self.work and not self.view()["state"][self._complete],
                     "stimuli require quiescent incomplete computation")
            data = operation["data"]
            _require(isinstance(data, dict) and not _RESULT_FIELDS.intersection(data),
                     "stimulus cannot supply reserved result fields")
            _require(operation["tag"] in self._stimuli, "undeclared stimulus")
            self.revision += 1
            self._fold(operation["tag"], data)
        elif op == "claim":
            oid = operation.get("id")
            _require(_name(oid) and oid in self.work and
                     self.work[oid]["state"] == "ready", "obligation is not ready")
            item = self.work[oid]
            if _cat_request(item["request"]):
                _shape(operation, {"op", "id", "binding"})
                binding = operation["binding"]
                _validate_binding(binding)
                # The effect class is the operation's, never the caller's
                # choice: the status partition and authorization depend on it.
                _require(binding["effect"] == CAT_EFFECTS.get(item["request"]["operation"]),
                         "claim effect class differs from the CAT Cafe operation's")
                scope = binding["scope"]
                has_explicit = any(
                    _cat_request(other["request"]) and "scope" in other["request"]
                    for other in self.work.values()
                )
                _check_claim_scope(item["request"], scope, self.cat_scopes, has_explicit)
                if scope is not None and scope not in self.cat_scopes:
                    self.cat_scopes = [*self.cat_scopes, scope]
                item = {**item, "binding": binding}
            else:
                _shape(operation, {"op", "id"})
            self.revision += 1
            self.work = {**self.work, oid: {**item, "state": "claimed"}}
        elif op == "admit-scope":
            _shape(operation, {"op", "scope"})
            _validate_binding({"effect": "read", "scope": operation["scope"],
                               "authorization": None})
            _require(operation["scope"] not in self.cat_scopes, "scope already admitted")
            self.revision += 1
            self.cat_scopes = [*self.cat_scopes, operation["scope"]]
        elif op == "affirm":
            _shape(operation, {"op", "run", "late_revisions", "reason", "receipt"})
            _require(self.fault is None, "faulted continuation cannot be affirmed")
            _require(operation["run"] == self.run and _name(operation["reason"]) and
                     _name(operation["receipt"]), "affirmation requires run, reason and evidence")
            revisions = operation["late_revisions"]
            _require(isinstance(revisions, list) and revisions and
                     all(type(rev) is int for rev in revisions) and revisions == self.disputes(),
                     "affirmation must name exactly the current disputed revisions in order")
            self.revision += 1
            self.affirmations = [*self.affirmations, {**operation, "revision": self.revision}]
        elif op in RECEIPTS:
            receipt_digest = self._new_receipt_digest(body)
            item, late, outcome, result, summary = self._receipt(operation, interpretation)
            self.revision += 1
            record = {"receipt": operation["receipt"], "result": result}
            if summary is not None:
                record["summary"] = summary
            unknown = op == "cat-observe" and result["status"] == "effect_unknown"
            if rejection is not None and (late or unknown):
                # Retained without evaluation; keep the established reason visible.
                record["retained"] = rejection
            if late:
                # Unknown describes the outcome, not the information in
                # the receipt. It may contain a new job ID or capture.
                review = item["folded"]
                record["outcome"] = outcome
                record["class"] = self.classify(item, summary)
                record["revision"] = self.revision
                record["requires_review"] = review
                updated = {**item, "late_observations": [*item.get("late_observations", []), record]}
                self.completed = [updated if entry is item else entry for entry in self.completed]
                self.late = [*self.late, {"id": item["id"], "class": record["class"],
                                          "revision": self.revision, "requires_review": review,
                                          "outcome": outcome, "receipt": operation["receipt"]}]
            elif unknown:
                updated = {**item, "observations": [*item.get("observations", []), record]}
                self.work = {**self.work, item["id"]: updated}
            else:
                if rejection is not None and self.fault is None:
                    self.fault = {"revision": self.revision, "id": operation["id"],
                                  "error": rejection}
                self._finish(item, outcome, result, operation["receipt"], summary, rejection)
        else:
            raise ValueError("unknown operation")
        if receipt_digest is not None:
            self._receipt_digests = self._receipt_digests | {receipt_digest}
        return self.view()

    def finish(self, oid, outcome, result, receipt, summary=None, retained=None, *, run=None):
        """Resolve a reasoning claim for the observed run (None in simulation)."""
        _require(summary is None, "use cat-observe to derive a CAT Cafe summary")
        self.apply({"op": "resolve", "run": run, "id": oid, "outcome": outcome,
                    "result": result, "receipt": receipt}, rejection=retained)

    def _finish(self, item, outcome, result, receipt, summary, retained):
        self.work = self.work.copy()
        del self.work[item["id"]]
        entry = {**item, "state": "resolved", "outcome": outcome, "receipt": receipt,
                 "result": result, "folded": self.fault is None}
        if summary is not None:
            entry["summary"] = summary
        if retained is not None:
            entry["retained"] = retained
        self.completed = [*self.completed, entry]
        if self.fault is None:
            self._fold(item["result_tag"], {"outcome": outcome, "result": result,
                                            "receipt": receipt, "key": item["request"]["key"]},
                       max_depth=MAX_NESTING + _INTERNAL_RESULT_WRAPPER_DEPTH)


def _machine_field(name):
    def read(machine):
        state = machine._owner
        with state._lock:
            state._require_untainted()
            return _clone_admitted(getattr(state, name))
    return property(read)


class Machine:
    """A handle to one run. Shallow copies observe and advance the same owner."""
    __slots__ = ("_owner",)

    def __init__(self, program, run=None):
        self._owner = _MachineState(program, run)

    @property
    def run(self):
        return self._owner.run

    @property
    def revision(self):
        # Last published revision remains available to identify the predecessor
        # after a native fold invalidates the live continuation.
        with self._owner._lock:
            return self._owner.revision

    @property
    def program(self):
        return self._owner.program

    @property
    def runner(self):
        return self._owner.runner

    slots = _machine_field("slots")
    work = _machine_field("work")
    completed = _machine_field("completed")
    cat_scopes = _machine_field("cat_scopes")
    late = _machine_field("late")
    affirmations = _machine_field("affirmations")
    fault = _machine_field("fault")

    classify = staticmethod(_MachineState.classify)

    def disputes(self):
        return self._owner.disputes()

    def view(self):
        return self._owner.view()

    def show(self, oid):
        return self._owner.show(oid)

    def fold(self, event_tag, data):
        return self._owner.fold(event_tag, data)

    def receipt(self, operation, interpretation=None, *, attribution_only=False):
        return self._owner.receipt(operation, interpretation, attribution_only=attribution_only)

    def apply(self, operation, rejection=None, interpretation=None):
        return self._owner.apply(operation, rejection, interpretation)

    def finish(self, oid, outcome, result, receipt, summary=None, retained=None, *, run=None):
        return self._owner.finish(oid, outcome, result, receipt, summary, retained, run=run)


# --- SQLite run store, receipt custody & replay ---

def open_run(path):
    # mode=rw refuses to create a run on a misspelled path.
    snap = _snapshot_path(path, "run path is empty")
    db = sqlite3.connect(snap.absolute().as_uri() + "?mode=rw", uri=True, timeout=10)
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextlib.contextmanager
def _transaction(db, *, write=False):
    # BEGIN must succeed before this function owns anything it can roll back.
    # SQL COMMIT also settles a manual BEGIN on sqlite3 autocommit connections.
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def _initialize_db(db, machine):
    initial = machine.view()
    initial_digest = _state_digest(initial)
    _require(machine.revision == 0 and initial_digest == machine._owner._initial_digest,
             "initialize_db requires an unstepped initial machine")
    program_body = machine._owner._program_body
    with _transaction(db, write=True):
        db.execute(f"PRAGMA user_version = {STORE_VERSION}")
        db.execute("CREATE TABLE program (body TEXT NOT NULL, run TEXT, initial TEXT NOT NULL)")
        # Uniqueness is enforced on the body's digest: an index on the body
        # itself would store every retained receipt a second time.
        db.execute("CREATE TABLE receipts (id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL, "
                   "body TEXT NOT NULL)")
        db.execute("""CREATE TABLE journal (
            revision INTEGER PRIMARY KEY, operation TEXT, successor TEXT NOT NULL,
            receipt_id INTEGER UNIQUE REFERENCES receipts(id), rejection TEXT, interpretation TEXT,
            CHECK ((operation IS NULL) != (receipt_id IS NULL)),
            CHECK (rejection IS NULL OR receipt_id IS NOT NULL))""")
        db.execute("INSERT INTO program VALUES (?, ?, ?)",
                   (program_body, machine.run, initial_digest))
    return {**initial, "unassimilated": []}


def initialize(path, program):
    target = _snapshot_path(path, "run path is empty").absolute()
    machine = Machine(program, secrets.token_hex(16))
    # The public name appears only after SQLite commits and closes. Linking
    # cannot replace an existing run, and cleanup owns only this private tree.
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".gamelan-") as directory:
        staging = Path(directory) / "run.sqlite"
        staging.touch(mode=0o600, exist_ok=False)
        with contextlib.closing(open_run(staging)) as db:
            initial = _initialize_db(db, machine)
        os.link(staging, target)
    return initial


def _checked_receipt(body, expected_digest):
    _require(_is_utf8_str(body) and type(expected_digest) is str and
             hashlib.sha256(body.encode("utf-8")).hexdigest() == expected_digest,
             "receipt body digest mismatch")
    return body


def _raw_receipt(seq, body, checksum):
    # Earlier format-2 writers retained canonical JSON before VM admission.
    # If a number exceeds this host's integer conversion limit, retain its
    # exact JSON text and keep validating the rest of the document's syntax.
    use_text = False

    def integer(token):
        nonlocal use_text
        try:
            return int(token)
        except ValueError:
            use_text = True
            return None

    operation = _parse_json(_checked_receipt(body, checksum), integer, float)
    return {"id": seq, "operation_json": body} if use_text else {"id": seq, "operation": operation}


def _receipt_store(db):
    # Recovery must not need a compatible kernel or a replayable journal.
    _require(db.execute("PRAGMA user_version").fetchone()[0] == STORE_VERSION,
             "unsupported raw receipt store format")


def _reconstruct(db):
    _require(db.execute("PRAGMA user_version").fetchone()[0] == STORE_VERSION,
             "unsupported run store version; preserve the original journal")
    rows = db.execute("SELECT body, run, initial FROM program").fetchall()
    _require(len(rows) == 1, "invalid run program")
    program, run, initial = rows[0]
    machine = Machine(decode(program), run)
    _require(_state_digest(machine.view()) == initial,
             f"initial state no longer matches: another program, or a run of another Gamelan kernel than {VERSION}")
    for rev, operation, successor, rejection, receipt_id, checksum, interpretation in db.execute("""
            SELECT j.revision, COALESCE(j.operation, r.body), j.successor, j.rejection,
                   j.receipt_id, r.digest, j.interpretation
            FROM journal j LEFT JOIN receipts r ON j.receipt_id = r.id
            ORDER BY j.revision"""):
        _require(rev == machine.revision + 1 and operation is not None, "journal revision gap")
        parsed = decode(_checked_receipt(operation, checksum) if receipt_id is not None else operation)
        recorded = decode(interpretation) if interpretation is not None else None
        _require(_state_digest(machine.apply(parsed, rejection, recorded)) == successor,
                 "replay diverged at revision " + str(rev))
    return machine


def pending_receipts(db):
    """Read the format and queue from the same snapshot, with or without a caller transaction."""
    with contextlib.nullcontext() if db.in_transaction else _transaction(db):
        _receipt_store(db)
        return [_raw_receipt(seq, body, checksum)
                for seq, body, checksum in db.execute("""
            SELECT r.id, r.body, r.digest FROM receipts r LEFT JOIN journal j ON j.receipt_id = r.id
            WHERE j.receipt_id IS NULL ORDER BY r.id""")]


def _inspect_db(db, machine):
    pending = pending_receipts(db)
    view = machine.view()
    if pending:
        view["prior_status"] = view["status"]
        view["status"] = "observation_pending"
        view["blocked"] = view["blocked"] + view["ready"]
        view["ready"] = []
    return {**view, "unassimilated": [
        {"id": entry["id"], "operation": _receipt_summary(entry["operation"])
         if "operation" in entry else {"stored_body": _evidence_ref(entry["operation_json"])}}
        for entry in pending]}


def _show_db(db, oid=None, receipt_id=None):
    _require((oid is None) != (receipt_id is None), "name exactly one occurrence or receipt")
    with _transaction(db):
        if oid is not None:
            return _reconstruct(db).show(oid)
        _require(type(receipt_id) is int and 0 < receipt_id < 2**63, "invalid receipt id")
        _receipt_store(db)
        row = db.execute("SELECT body, digest FROM receipts WHERE id = ?", (receipt_id,)).fetchone()
        _require(row is not None, "unknown receipt")
        return _raw_receipt(receipt_id, *row)


def receipts(path):
    """Enumerate custody records without importing or replaying Gamelan."""
    db = open_run(path)
    try:
        with _transaction(db):
            _receipt_store(db)
            return {"receipts": [
                {"id": seq, "digest": checksum, "revision": rev}
                for seq, checksum, rev in db.execute("""
                    SELECT r.id, r.digest, j.revision FROM receipts r
                    LEFT JOIN journal j ON j.receipt_id = r.id ORDER BY r.id""")]}
    finally:
        db.close()


def _write_private(path, value):
    """Write evidence to a new owner-only file instead of the transcript."""
    target = _snapshot_path(path, "output path is empty").absolute()
    data = encode(value).encode()
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        try:
            f = os.fdopen(fd, "wb")
        except BaseException:
            os.close(fd)
            raise
        with f:
            f.write(data)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(target)
        raise
    return {"status": "written", "path": _safe_error_text(str(target)), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def stage(db, operation, revision, correlated=False, *, expected_run=None):
    """Commit attributable evidence. Supply a connection without an active transaction."""
    return _stage(db, _operation_snapshot(operation), revision, correlated, expected_run)


def _stage(db, snapshot, revision, correlated, expected_run):
    body, operation = snapshot
    _require(type(operation.get("op")) is str, "operation must be an object with a string op")
    _require(type(correlated) is bool, "correlated must be a boolean")
    with _transaction(db, write=True):
        machine = _reconstruct(db)
        _require(expected_run is None or (type(expected_run) is str and expected_run == machine.run),
                 "run identity changed")
        if correlated:
            _require(operation["op"] == "cat-observe", "not a correlated observation")
        else:
            _require(type(revision) is int and revision == machine.revision,
                     "stale revision; inspect and reconcile")
        # Decisions depend on the admitted predecessor. Serialize them
        # against pending receipts, including another decision about the
        # same occurrence. External observations may still arrive later.
        if operation["op"] in ("abandon", "decline"):
            _require(not pending_receipts(db), "assimilate retained receipts before decisions")
        machine._owner._receipt(operation, attribution_only=True)
        key = hashlib.sha256(body.encode()).hexdigest()
        _require(db.execute("SELECT 1 FROM receipts WHERE digest = ?", (key,)).fetchone() is None,
                 "receipt already retained; inspect instead of resubmitting")
        cursor = db.execute("INSERT INTO receipts(digest, body) VALUES (?, ?)", (key, body))
        receipt_id = cursor.lastrowid
    return receipt_id


def _snapshot_cat_module(cat_module):
    if isinstance(cat_module, (str, os.PathLike)):
        return str(_snapshot_path(cat_module, "CAT Cafe skill directory is empty").resolve())
    return cat_module


def _assimilate_db(db, retain_reason=None, receipt_id=None, *, cat_module=None, through=None):
    """Admit a complete successor or retain evidence against its predecessor.

    With `through` (or a retention), return in the transaction that
    journals that receipt: a later receipt, perhaps staged concurrently by
    another caller, is that caller's to assimilate, and nothing after our
    commit can report our receipt as unassimilated. A receipt that cannot be
    interpreted is named in the error: it may be blocking a later one.
    """
    cat_module = _snapshot_cat_module(cat_module)
    _require((retain_reason is None) == (receipt_id is None),
             "retention requires both a reason and the observed pending receipt id")
    if through is not None:
        _require(type(through) is int and 0 < through < 2**63, "invalid receipt id")
    if retain_reason is not None:
        _validate_utf8_name(retain_reason, "invalid retention reason or receipt id")
        _require(type(receipt_id) is int and 0 < receipt_id < 2**63,
                 "invalid retention reason or receipt id")
        _require(through is None or through == receipt_id,
                 "through must match receipt_id when retaining")
        through = receipt_id
    while True:
        with _transaction(db, write=True):
            machine = _reconstruct(db)
            queue = pending_receipts(db)
            # Ours may already be journaled (by another caller's pass): then
            # what remains belongs to other callers.
            if not queue or (through is not None and all(e["id"] != through for e in queue)):
                _require(retain_reason is None, "no pending receipt to retain")
                return _inspect_db(db, machine)
            entry = queue[0]
            if receipt_id is not None:
                _require(entry["id"] == receipt_id, "pending receipt changed; inspect again")
            _require("operation" in entry,
                     f"receipt {entry['id']} remains pending: stored number exceeds this host's "
                     "integer conversion limit; show the raw receipt")
            operation = entry["operation"]
            rejection = retain_reason
            retain_reason = receipt_id = None
            # A missing interpreter or a failed derivation leaves the
            # original receipt pending; no effect is repeated. Retention
            # without evaluation is explicit. Reuse the same interpretation
            # for the rejected-candidate path.
            item = machine.show(operation["id"]) if operation["op"] == "cat-observe" else None
            try:
                interpretation = _derive_interpretation(operation, item, cat_module, rejection)
            except Exception as exc:
                raise ValueError(f"receipt {entry['id']} remains pending: {_safe_error_text(exc)}") from exc
            if rejection is None:
                try:
                    successor = _state_digest(machine.apply(operation, interpretation=interpretation))
                except Exception as exc:
                    err_text = _safe_error_text(exc)
                    rejection = err_text if err_text.strip() else type(exc).__name__
            if rejection is not None:
                # Discard the mutated candidate. Record a non-assimilated
                # disposition against the last admitted projection.
                machine = _reconstruct(db)
                try:
                    successor = _state_digest(machine.apply(operation, rejection, interpretation))
                except Exception as exc:
                    raise ValueError(f"receipt {entry['id']} remains pending: {_safe_error_text(exc)}") from exc
            try:
                encoded_interp = _encode_admitted(interpretation) if interpretation is not None else None
                db.execute("""INSERT INTO journal(revision, successor, receipt_id, rejection, interpretation)
                              VALUES (?, ?, ?, ?, ?)""",
                           (machine.revision, successor, entry["id"], rejection, encoded_interp))
            except Exception as exc:
                raise ValueError(f"receipt {entry['id']} remains pending: {_safe_error_text(exc)}") from exc
            if entry["id"] == through:
                return _inspect_db(db, machine)


def _execute_db(db, operation=None, revision=None, *, correlated=False, expected_run=None, cat_module=None):
    _require(type(correlated) is bool, "correlated must be a boolean")
    if operation is not None:
        snapshot = _operation_snapshot(operation)
        encoded, operation = snapshot
    if operation is not None and type(operation.get("op")) is str and operation["op"] in RECEIPTS:
        receipt_id = _stage(db, snapshot, revision, correlated, expected_run)
        try:
            return _assimilate_db(db, cat_module=cat_module, through=receipt_id)
        except Exception as exc:
            return {"status": "observation_retained", "receipt_id": receipt_id,
                    "message": _safe_error_text(exc)}
    with _transaction(db, write=operation is not None):
        machine = _reconstruct(db)
        _require(expected_run is None or (type(expected_run) is str and expected_run == machine.run),
                 "run identity changed")
        if operation is None:
            return _inspect_db(db, machine)
        _require(not correlated, "not a correlated observation")
        _require(type(revision) is int and revision == machine.revision,
                 "stale revision; inspect and reconcile")
        _require(not pending_receipts(db), "assimilate retained receipts before new work")
        view = machine.apply(operation)
        db.execute("INSERT INTO journal(revision, operation, successor) VALUES (?, ?, ?)",
                   (machine.revision, encoded, _state_digest(view)))
        return _inspect_db(db, machine)


def stored(path, operation=None, revision=None, *, correlated=False, expected_run=None, cat_module=None):
    db = open_run(path)
    try:
        return _execute_db(db, operation, revision, correlated=correlated, expected_run=expected_run,
                           cat_module=cat_module)
    finally:
        db.close()


def assimilate(path, retain_reason=None, receipt_id=None, *, cat_module=None):
    db = open_run(path)
    try:
        return _assimilate_db(db, retain_reason, receipt_id, cat_module=cat_module)
    finally:
        db.close()


def show(path, oid=None, receipt_id=None):
    db = open_run(path)
    try:
        return _show_db(db, oid, receipt_id)
    finally:
        db.close()


# --- CAT Cafe dynamic loader, preparation & live dispatch ---

def load_cat_cafe(skill_dir):
    snap = _snapshot_path(skill_dir, "CAT Cafe skill directory is empty")
    path = snap.resolve() / "scripts" / "cat_cafe.py"
    _require(path.is_file(), "CAT Cafe operation script unavailable")
    source = path.read_bytes()
    checksum = hashlib.sha256(source).hexdigest()
    spec = importlib.util.spec_from_file_location("_gamelan_cat_cafe_" + checksum, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        # Execute the exact bytes whose implementation identity is retained.
        exec(compile(source, str(path), "exec"), module.__dict__)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    module.__gamelan_source_sha256__ = checksum
    return module


def _check_claim_scope(request, scope, cat_scopes, has_explicit_outstanding, *,
                       mismatch_message="CAT Cafe request scope differs from claim"):
    """Single owner of the four remote scope-admission rules shared by claim and dispatch."""
    intended = request.get("scope")
    if "scope" in request:
        _require(scope is not None and intended == scope, mismatch_message)
    if scope is not None:
        # Explicitly scoped work never establishes the default
        # through scheduling order. Before the first remote
        # claim in a mixed batch, the caller fixes the default.
        if not cat_scopes:
            _require(intended is None and not has_explicit_outstanding,
                     "admit the default CAT Cafe scope before explicitly scoped work")
        target = intended or (cat_scopes[0] if cat_scopes else scope)
        _require(scope == target,
                 "a request without a scope targets the run's first admitted "
                 "scope; name the intended scope in the request")
        _require(not cat_scopes or scope in cat_scopes,
                 "CAT Cafe scope is not admitted for this run; "
                 "admit it explicitly with admit-scope")


def prepare_cat_cafe(module, run, oid, request, authorization, *,
                     default_scope=None, cat_scopes=None, has_explicit_scope=False):
    """Establish everything decidable before the claim; nothing is sent here.

    A rejection here leaves the obligation ready: no claim, no ambiguity.
    """
    _validate_utf8_name(run, "CAT Cafe dispatch requires a nonblank run identity")
    _validate_utf8_name(oid, "invalid occurrence identity")
    _require(type(has_explicit_scope) is bool, "has_explicit_scope must be a boolean")
    _require(_exact_dict(request) and "operation" in request, "invalid CAT Cafe request")
    request = request.copy()
    operation = request["operation"]
    _require(_is_utf8_str(operation), "invalid CAT Cafe operation name")
    request_args = _clone_admitted(_cat_arguments(request))
    has_request_scope = "scope" in request
    request_scope_raw = request.get("scope")
    _require(not (default_scope is not None and cat_scopes is not None),
             "pass either cat_scopes or default_scope, not both")
    if cat_scopes is not None:
        _require(type(cat_scopes) is list, "invalid admitted CAT Cafe scopes")
        for admitted_scope in cat_scopes:
            _validate_scope(admitted_scope)
        admitted_scopes = _clone_admitted(cat_scopes)
    elif default_scope is not None:
        _validate_scope(default_scope)
        admitted_scopes = [_clone_admitted(default_scope)]
    elif has_explicit_scope:
        admitted_scopes = []
    else:
        admitted_scopes = None
    interpreter = _Interpreter.from_module(module)
    acquire = getattr(module, "acquire", None)
    mod_contract, source_sha = interpreter.contract, interpreter.source_sha
    _require(type(mod_contract) is str and mod_contract == INTERPRETATION_CONTRACT and
             _hex_digest(source_sha),
             "CAT Cafe interpreter is not compatible with this run")
    expected_effect = CAT_EFFECTS.get(operation)
    request_view = {"operation": operation}
    if has_request_scope and expected_effect is not None and expected_effect != "local":
        _validate_scope(request_scope_raw)
        request_view["scope"] = _clone_admitted(request_scope_raw)
    request_id = _prepared_request_id(request, request_args, request_view.get("scope"))
    auth_snapshot = None
    if authorization is not None and expected_effect in _EFFECTS:
        _admit_authorization(authorization)
        auth_snapshot = _clone_admitted(authorization)
    # Defects of the request itself recur on every attempt; say how to
    # close the occurrence. Environment and grant errors stay fixable.
    decline = "; the request itself is invalid, so decline the occurrence"
    try:
        described = module.describe(operation)
    except module.ContractError as exc:
        raise ValueError(_safe_error_text(exc) + decline) from exc
    _require(_exact_dict(described) and type(described.get("effect")) is str,
             "CAT Cafe returned an invalid operation description")
    effect = described["effect"]
    _require(effect == expected_effect,
             "CAT Cafe operation effect class differs from observation contract catalog")
    if has_request_scope and effect == "local":
        raise ValueError(
            "CAT Cafe request scope differs from client"
            + decline + " (a local operation has no remote scope)"
        )
    if effect != "local" and admitted_scopes is not None and not admitted_scopes:
        _require(not has_request_scope and not has_explicit_scope,
                 "admit the default CAT Cafe scope before explicitly scoped work")
    if effect == "local":
        client = None
        scope = None
    else:
        client = module.Client.from_env()
        _require(client is not None, "CAT Cafe client is unavailable")
        _, scope = _canonical_snapshot(module.scope_of(client))
        _validate_scope(scope)
    if admitted_scopes is not None:
        _check_claim_scope(
            request_view, scope, admitted_scopes, has_explicit_scope,
            mismatch_message="CAT Cafe request scope differs from client",
        )
    elif has_request_scope:
        _require(request_view["scope"] == scope, "CAT Cafe request scope differs from client")
    if effect in _EFFECTS and auth_snapshot is not None:
        _require(auth_snapshot["run"] == run and auth_snapshot["occurrence"] == oid,
                 "CAT Cafe effect authorization names a different run or occurrence")
        _require(auth_snapshot["operation"] == operation and auth_snapshot["scope"] == scope,
                 "CAT Cafe effect authorization does not match operation and scope")
    scope_fixed = effect == "local" or has_request_scope or bool(admitted_scopes)
    try:
        prepared = module.plan(operation, _clone_admitted(request_args), client)
    except module.ContractError as exc:
        msg = _safe_error_text(exc)
        if not scope_fixed and isinstance(exc, getattr(module, "ScopeError", ())):
            suffix = " with matching effect authorization" if effect in _EFFECTS else ""
            raise ValueError(
                "CAT Cafe rejected the request under the unbound ambient scope: "
                + msg + f"; select an admissible scope{suffix} and retry"
            ) from exc
        raise ValueError("CAT Cafe rejected the request: " + msg + decline) from exc
    grant = None
    if effect in _EFFECTS:
        if auth_snapshot is None:
            _admit_authorization(auth_snapshot)
        # CAT Cafe's own callback compares the effective arguments it will
        # send (e.g. the dry_run flag forced for backfill), not an inferred grant.
        expected_args = encode(auth_snapshot["arguments"])
        approved = False
        rejected = False

        def matches_grant(actual_operation, actual_scope, actual_args):
            nonlocal approved, rejected
            try:
                _require_admitted(actual_operation)
                _require_admitted(actual_scope)
                _require_admitted(actual_args, allow_float=True)
            except (ValueError, TypeError):
                rejected = True
                return False
            if type(actual_operation) is not str or actual_operation != operation or actual_scope != scope:
                rejected = True
                return False
            matched = encode(actual_args) == expected_args
            if matched:
                approved = True
            else:
                rejected = True
            return matched

        admitted = module.authorized(prepared, matches_grant)
        _require(approved and not rejected,
                 "CAT Cafe authorization did not verify effect grant callback")
        grant = digest(auth_snapshot)
    else:
        _require(authorization is None, "authorization not applicable to read/local operation")
        admitted = module.authorized(prepared, None)
    binding = {"effect": effect, "scope": _clone_admitted(scope), "authorization": grant,
               "interpreter_sha256": source_sha}
    _validate_binding(binding)
    _require(callable(acquire), "CAT Cafe acquisition is unavailable")
    _require(callable(interpreter.admit), "CAT Cafe observation interpreter is unavailable")
    prepared = _PreparedInvocation(module, acquire, interpreter, admitted, client, request_id, digest(binding))
    return prepared, client, binding


@dataclass(frozen=True, slots=True)
class _PreparedInvocation:
    module: object
    acquire: object
    interpreter: _Interpreter
    admitted: object
    client: object
    request_id: str
    binding_id: str


def _prepared_request_id(request, arguments, scope):
    return digest({"operation": request["operation"], "arguments": arguments, "scope": scope,
                   **{key: request[key] for key in ("type", "key") if key in request}})


def invoke_cat_cafe(module, request, prepared, client, binding):
    request, binding, arguments = _validate_cat_item({"request": request, "binding": binding})
    operation = request["operation"]
    scope = binding["scope"]
    expected_request = _prepared_request_id(request, arguments, request.get("scope"))
    _require(type(prepared) is _PreparedInvocation and prepared.module is module and
             prepared.client is client and prepared.request_id == expected_request and
             prepared.binding_id == digest(binding),
             "CAT Cafe preparation does not identify this request, client and binding")
    envelope_json = None
    try:
        raw_envelope = prepared.acquire(prepared.admitted, client)
        # CAT Cafe admits data to depth 256 before wrapping it in its response.
        # Preserve those bytes even if the semantic reader (depth 128) rejects them.
        _require_admitted(raw_envelope, allow_float=True, max_depth=256 + 1, external_int_limit=None)
        envelope_json = encode(raw_envelope)
        _attributed_envelope(operation, binding, envelope_json)
    except Exception:
        # Only an effect can have happened without an admissible response.
        # A failed read or local computation is a terminal observation.
        envelope_json = encode({
            "operation": operation,
            **({} if scope is None else {"scope": {k: v for k, v in scope.items() if k != "origin"}}),
            "status": "effect_unknown" if binding["effect"] in _EFFECTS else "failed",
            "error": "CAT Cafe did not return an admissible observation",
            **({"uninterpretable_envelope_json": envelope_json}
               if envelope_json is not None else {})})
    return envelope_json


def dispatch_cat_cafe(path, revision, oid, skill_dir, authorization=None):
    run_path = str(_snapshot_path(path, "run path is empty").absolute())
    _validate_utf8_name(oid, "invalid occurrence identity")
    view = stored(run_path)
    _validate_utf8_name(view.get("run"), "durable run dispatch requires a nonblank run identity")
    _require(type(revision) is int and view["revision"] == revision,
             "stale revision; inspect and reconcile")
    _require(view["status"] not in ("faulted", "observation_pending", "disputed"),
             "run cannot admit new claims; inspect and resolve the admission barrier")
    item = next((i for i in view["ready"] if i["id"] == oid), None)
    _require(item is not None and _cat_request(item["request"]),
             "CAT Cafe obligation is not ready")
    module = load_cat_cafe(skill_dir)
    has_explicit = any(
        _cat_request(other["request"]) and "scope" in other["request"]
        for other in (*view["ready"], *view["claimed"])
    )
    prepared, client, binding = prepare_cat_cafe(
        module, view["run"], oid, item["request"], authorization,
        cat_scopes=view["cat_scopes"], has_explicit_scope=has_explicit,
    )
    stored(run_path, {"op": "claim", "id": oid, "binding": binding}, revision,
           expected_run=view["run"])
    # No transaction is held across the call; the claim is already durable.
    envelope_json = invoke_cat_cafe(module, item["request"], prepared, client, binding)
    observation = {"op": "cat-observe", "run": view["run"], "id": oid,
                   "envelope_json": envelope_json,
                   "receipt": "cat-cafe-response:" + digest(envelope_json)}
    try:
        return stored(run_path, observation, correlated=True, cat_module=prepared.interpreter)
    except Exception as exc:
        # The operation must not be repeated merely because recording failed.
        return {"status": "observation_not_committed", "observation": observation,
                "message": _safe_error_text(exc)}


def simulate(program, trace, run=None, cat_module=None):
    """Offline: no network or credentials. CAT Cafe observations are
    interpreted by the CAT Cafe skill (cat_module, or the one installed
    beside this skill), as in a durable run."""
    _require(type(trace) is list, "trace must be a JSON array of operations")
    cat_module = _snapshot_cat_module(cat_module)
    db = sqlite3.connect(":memory:")
    try:
        _initialize_db(db, Machine(program, run))
        view = _execute_db(db)
        for operation in trace:
            _require(_exact_dict(operation), "operation must be an object")
            view = _execute_db(db, operation, view["revision"], cat_module=cat_module)
            _require(view.get("status") != "observation_retained",
                     f"simulation assimilation failed: {view.get('message')}")
        return view
    finally:
        db.close()


# --- CLI entrypoint & UTF-8 stream handling ---

class _StrictParser(argparse.ArgumentParser):
    """Disable short-option clustering and option prefix matching."""

    def _get_option_tuples(self, option_string):
        return []


class _StoreOnce(argparse.Action):
    """Reject repeated occurrences of single-valued options."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"argument {option_string}: may not be repeated")
        setattr(namespace, self.dest, values)


def main(argv=None):
    parser = _StrictParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_StrictParser)

    def add_sub(cmd):
        return sub.add_parser(cmd, allow_abbrev=False)

    add_sub("validate").add_argument("program")
    for cmd in ("simulate", "verify"):
        p = add_sub(cmd)
        p.add_argument("program")
        p.add_argument("trace")
        if cmd == "verify":
            p.add_argument("expected")
        p.add_argument("--cat-cafe-dir", action=_StoreOnce,
                       help="CAT Cafe skill directory interpreting observations (default: installed beside Gamelan)")
    p = add_sub("init")
    p.add_argument("run")
    p.add_argument("program")
    add_sub("inspect").add_argument("run")
    add_sub("receipts").add_argument("run")
    p = add_sub("assimilate")
    p.add_argument("run")
    p.add_argument("--retain-reason", action=_StoreOnce,
                   help="retain the named pending receipt without evaluating its successor")
    p.add_argument("--receipt-id", type=int, action=_StoreOnce, help="observed first pending receipt id")
    p.add_argument("--cat-cafe-dir", action=_StoreOnce, help="actual CAT Cafe skill directory for new interpretation")
    p = add_sub("show")
    p.add_argument("run")
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--id", action=_StoreOnce, help="occurrence whose full record to show")
    which.add_argument("--receipt", type=int, action=_StoreOnce, help="retained receipt to show")
    p.add_argument("--out", action=_StoreOnce, help="write to this new owner-only file instead of stdout")
    p = add_sub("apply")
    p.add_argument("run")
    p.add_argument("--revision", type=int, required=True, action=_StoreOnce)
    p.add_argument("operation")
    p.add_argument("--cat-cafe-dir", action=_StoreOnce, help="actual CAT Cafe skill directory for new interpretation")
    p = add_sub("cat-cafe")
    p.add_argument("run")
    p.add_argument("--revision", type=int, required=True, action=_StoreOnce)
    p.add_argument("--id", required=True, action=_StoreOnce)
    p.add_argument("--cat-cafe-dir", required=True, action=_StoreOnce)
    p.add_argument("--authorization", action=_StoreOnce,
                   help="path to an authorization JSON file for exactly this run, occurrence, scope and arguments")
    args = parser.parse_args(argv)
    try:
        if getattr(args, "cat_cafe_dir", None) is not None:
            _snapshot_path(args.cat_cafe_dir, "--cat-cafe-dir is empty")
        if args.command == "validate":
            machine = Machine(read(args.program))
            result = {"status": "structurally_valid", "program": digest(machine.program),
                      "kernel": VERSION, "assurance": "SDK shape and ownership; not a proof"}
        elif args.command in ("simulate", "verify"):
            result = simulate(read(args.program), read(args.trace), cat_module=args.cat_cafe_dir)
            if args.command == "verify":
                _require(_conforms(result, read(args.expected)), "trace expectation mismatch")
        elif args.command == "init":
            result = initialize(args.run, read(args.program))
        elif args.command == "inspect":
            result = stored(args.run)
        elif args.command == "receipts":
            result = receipts(args.run)
        elif args.command == "assimilate":
            result = assimilate(args.run, args.retain_reason, args.receipt_id,
                                cat_module=args.cat_cafe_dir)
        elif args.command == "show":
            out_path = _snapshot_path(args.out, "--out is empty") if args.out is not None else None
            result = show(args.run, args.id, args.receipt)
            if out_path is not None:
                result = _write_private(out_path, result)
        elif args.command == "cat-cafe":
            if args.authorization is not None:
                auth_path = _snapshot_path(args.authorization, "--authorization is empty")
                authorization = external_json(auth_path.read_text(encoding="utf-8"),
                                              max_depth=MAX_NESTING + 1)
                _require(type(authorization) is dict, "authorization must be an object")
                if set(authorization) == _AUTH_FIELDS:
                    _admit_authorization(authorization)
                else:
                    _require_admitted(authorization, allow_float=True)
            else:
                authorization = None
            result = dispatch_cat_cafe(args.run, args.revision, args.id,
                                       args.cat_cafe_dir, authorization)
        else:
            # Require an object even if JSON is null, so it cannot become inspect.
            operation = read(args.operation)
            _require(type(operation) is dict, "operation must be an object")
            result = stored(args.run, operation, args.revision, cat_module=args.cat_cafe_dir)
        code = 1 if result.get("status") in ("observation_not_committed", "observation_retained") else 0
    except Exception as exc:
        result, code = {"status": "error", "message": _safe_error_text(exc)}, 1
    offline = args.command in ("validate", "simulate", "verify")
    return _emit(encode(result), code, keep=result.get("status") == "observation_not_committed",
                 offline=offline)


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


def _compatible_frame(stream, frame):
    if _utf8_encoding(stream):
        return True
    encoding = getattr(stream, "encoding", None)
    if not isinstance(encoding, str) or _binary_stream(stream) is None:
        return False
    try:
        return frame.encode(encoding) == frame.encode("utf-8")
    except (LookupError, ValueError):
        return False


def _emit(text, code, keep=False, *, offline=False):
    """Report the operation status and preserve the recovery channel on delivery failure."""
    frame = text + "\n"
    try:
        if not _compatible_frame(sys.stdout, frame):
            raise ValueError("stdout encoding is not UTF-8")
        _write_frame(sys.stdout, frame)
    except (OSError, ValueError, AttributeError, TypeError):
        if keep:
            message = "result could not be written to stdout; it follows:\n" + text
        elif offline:
            message = "stdout unavailable; rerun the offline command with writable stdout"
            if code:
                message += "\n" + text
        else:
            message = "result could not be written to stdout; inspect the run"
        with contextlib.suppress(OSError, ValueError, AttributeError, TypeError):
            _write_frame(sys.stderr, message + "\n")
    return code


def _settle_streams():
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
        _settle_streams()
    sys.exit(exit_status)
