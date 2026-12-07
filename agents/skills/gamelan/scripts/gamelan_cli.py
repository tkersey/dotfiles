# /// script
# requires-python = ">=3.11"
# dependencies = ["gamelan==0.0.11"]
# ///
"""A durable Gamelan session with explicit CAT Cafe operation dispatch."""
import argparse
import base64
import contextlib
import copy
from dataclasses import dataclass
import hashlib
import importlib.metadata
import importlib.util
import ipaddress
import json
import math
import re
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from urllib.parse import urlsplit

VERSION = "0.0.11"
RESULT_FIELDS = {"key", "outcome", "result", "receipt"}
CAT_FORMS = ({"type", "key", "operation", "arguments"},
             {"type", "key", "operation", "arguments_json"})
EFFECTS = ("paid_or_compute", "write", "ongoing")
RECEIPTS = {"resolve", "cat-observe", "abandon", "decline"}
# Format 2: journal digests omit the view's observation contract. Format 1
# came only from pre-release builds; it is refused, never reinterpreted.
STORE_VERSION = 2
INTERPRETATION_CONTRACT = "cat-cafe.observation/v19"
# Statuses CAT Cafe derives from a response; its interpreter checks each.
INTERPRETED = ("ok", "partial", "pending", "unverified_measurement", "inconclusive",
               "measurement_failed")
# Failure statuses CAT Cafe reports only for one effect class: an unknown or
# refused (nothing sent) effect, versus a failed read or local computation.
EFFECT_ONLY = ("effect_unknown", "rejected")
NON_EFFECT_ONLY = ("failed",)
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


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def safe_error_text(value):
    return str(value).encode("utf-8", "backslashreplace").decode("utf-8")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + safe_error_text(key))
        result[key] = value
    return result


# Every JSON document Gamelan admits (programs, operations, receipts, journal
# rows, envelopes, captures, arguments, authorization files) passes one
# structural rule, so whether it parses never depends on the interpreter, its
# settings or the current stack, and replay reaches what admission recorded:
# strict UTF-8, at most MAX_NESTING levels (checked without recursion), and
# integer literals of at most MAX_INTEGER_DIGITS digits, which int() accepts
# under every int_max_str_digits setting Python permits.
MAX_NESTING = 128
# Machine.finish() wraps already-admitted documents inside internal event dicts
# (+3 for cat-observe data_exact.value; +6 for abandon over retained effect_unknown).
INTERNAL_RESULT_WRAPPER_DEPTH = 6
AUTH_FIELDS = frozenset({"run", "occurrence", "operation", "scope", "arguments"})
MAX_INTEGER_DIGITS = 640
MAX_EXTERNAL_INT = 10**MAX_INTEGER_DIGITS
# Unrolled string pattern: constant-memory on multi-megabyte strings (an
# alternation inside the repeat keeps backtracking state per character). The
# closing quote is optional, so an unterminated string ends the scan instead
# of being rescanned from every escaped quote: linear on malformed input too.
JSON_TOKENS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*("?)|[\[\]{}]', re.DOTALL)
SURROGATES = re.compile('\\\\u[dD][89a-fA-F]|[\ud800-\udfff]')


def require_text(value):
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


def check_nesting(text, max_depth=MAX_NESTING):
    depth = 0
    for match in JSON_TOKENS.finditer(text):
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


def admit_json(source, *, parse_int, parse_float, max_depth=MAX_NESTING):
    if type(source) is bytes:
        source = source.decode("utf-8")  # strict; never sniff UTF-16/32
    elif type(source) is bytearray:
        source = bytes(source).decode("utf-8")
    elif type(source) is not str:
        raise TypeError("JSON input must be str, bytes, or bytearray")
    check_nesting(source, max_depth=max_depth)
    value = json.loads(source, object_pairs_hook=unique, parse_int=parse_int,
                       parse_float=parse_float, parse_constant=unsupported)
    if SURROGATES.search(source):
        require_text(value)  # escapes may pair validly; only then encodable
    return value


def bounded_int(text):
    if len(text.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise ValueError(f"integer literal longer than {MAX_INTEGER_DIGITS} digits")
    return int(text)


def integer(text):
    value = bounded_int(text)
    require(-(2**63) <= value < 2**63, "integer outside signed 64-bit range")
    return value


def unsupported(text):
    raise ValueError("unsupported numeric value: " + text)


def decode(text, *, max_depth=MAX_NESTING):
    return admit_json(text, parse_int=integer, parse_float=unsupported, max_depth=max_depth)


def require_admitted(value, *, allow_float=False, max_depth=MAX_NESTING):
    """Ensure value is a pure JSON tree within Gamelan's structural bounds.

    Rejects non-string dict keys, tuples, subclasses, cycles, lone or paired
    UTF-16 surrogates (which json.dumps(ensure_ascii=True) would fuse on
    decode), floats (unless allow_float), out-of-range integers, and nesting
    deeper than max_depth (default MAX_NESTING) without recursion.
    """
    require(type(allow_float) is bool, "allow_float must be a boolean")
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
                require(-MAX_EXTERNAL_INT < node < MAX_EXTERNAL_INT,
                        f"integer literal longer than {MAX_INTEGER_DIGITS} digits")
            else:
                require(-(2**63) <= node < 2**63, "integer outside signed 64-bit range")
            continue
        if kind is float:
            require(allow_float and math.isfinite(node), f"unsupported numeric value: {node}")
            continue
        if kind is str:
            node.encode("utf-8")
            continue
        if kind is list:
            next_depth = depth + 1
            require(next_depth <= max_depth, f"JSON nested deeper than {max_depth} levels")
            nid = id(node)
            require(nid not in active, "circular reference in JSON value")
            active.add(nid)
            stack.append((nid, depth, True))
            for item in node:
                stack.append((item, next_depth, False))
            continue
        if kind is dict:
            next_depth = depth + 1
            require(next_depth <= max_depth, f"JSON nested deeper than {max_depth} levels")
            nid = id(node)
            require(nid not in active, "circular reference in JSON value")
            active.add(nid)
            stack.append((nid, depth, True))
            for key, item in node.items():
                require(type(key) is str, "JSON object keys must be strings")
                key.encode("utf-8")
                stack.append((item, next_depth, False))
            continue
        raise ValueError(f"unsupported JSON value type: {kind.__name__}")


def encode_admitted(value, *, max_depth=MAX_NESTING):
    """Serialize only values decode() admits canonically, so every stored row replays."""
    require_admitted(value, max_depth=max_depth)
    text = encode(value)
    decode(text, max_depth=max_depth)
    return text


def read(path):
    return decode(Path(_fspath_name(path, "file path is empty")).read_text(encoding="utf-8"))


def shape(value, keys):
    require(_exact_dict(value) and set(value) == set(keys),
            "expected object with fields: " + ", ".join(sorted(keys)))


def name(value):
    return _is_utf8_str(value) and bool(value.strip())


def _fspath_name(path, message):
    try:
        raw = os.fspath(path)
    except TypeError as exc:
        raise ValueError(message) from exc
    require(type(raw) is str and bool(raw.strip()) and "\x00" not in raw, message)
    return raw


def tag(value):
    return name(value) and ":" not in value


def expanded(value):
    if type(value) is dict:
        require(value.get("op") != "Macro", "expand macros before admission")
        for v in value.values():
            expanded(v)
    elif type(value) is list:
        for v in value:
            expanded(v)


def validate_utf8_name(value, message):
    require(type(value) is str and bool(value.strip()), message)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(message) from exc
    return value


def admit_authorization(authorization):
    """Validate an effect authorization envelope, allowing one outer wrapper
    level so an admitted 128-level arguments_json value remains authorizable."""
    shape(authorization, AUTH_FIELDS)
    require_admitted(authorization, allow_float=True, max_depth=MAX_NESTING + 1)
    for key in AUTH_FIELDS:
        require_admitted(authorization[key], allow_float=True, max_depth=MAX_NESTING)


def external_json(text, *, max_depth=MAX_NESTING):
    value = admit_json(text, parse_int=bounded_int, parse_float=float, max_depth=max_depth)
    encode(value)
    return value


CAT_REQUEST_KEYS = frozenset({"type", "key", "operation", "scope", "arguments", "arguments_json"})


def cat_request(request):
    return _exact_dict(request) and "operation" in request


def cat_arguments(request):
    """A record composes safely; JSON text carries fractional numbers."""
    require(_exact_dict(request) and set(request) <= CAT_REQUEST_KEYS,
            "invalid CAT Cafe request shape")
    for meta_key in ("type", "key"):
        if meta_key in request:
            require(_is_utf8_str(request[meta_key]), f"invalid CAT Cafe request {meta_key}")
    has_record = "arguments" in request
    has_json = "arguments_json" in request
    require(has_record != has_json,
            "CAT Cafe request requires exactly one of arguments or arguments_json")
    if has_record:
        args = request["arguments"]
        require(_exact_dict(args), "CAT Cafe arguments must be an object")
        require_admitted(args, max_depth=MAX_NESTING - 1)
        return args
    raw = request["arguments_json"]
    require(type(raw) is str, "CAT Cafe arguments_json must be JSON text")
    args = external_json(raw)
    require(type(args) is dict, "CAT Cafe arguments_json must decode to an object")
    return args


def conforms(actual, expected):
    """Every field of expected is present in actual with a conforming value."""
    if type(expected) is dict:
        return type(actual) is dict and all(
            k in actual and conforms(actual[k], v) for k, v in expected.items())
    if type(expected) is list:
        return (type(actual) is list and len(actual) == len(expected) and
                all(map(conforms, actual, expected)))
    return type(actual) is type(expected) and actual == expected


def state_digest(view):
    """A journal digest attests the run's state. The observation contract is
    bound per observation instead (each retained interpretation records its
    own, and replay refuses another), so a run without CAT Cafe observations
    replays under a later contract. The kernel stays bound: it is fixed for a
    run."""
    return digest({k: v for k, v in view.items() if k != "observation_contract"})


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


def hex_digest(value, length=64):
    return type(value) is str and len(value) == length and set(value) <= set("0123456789abcdef")


def validate_canonical_origin(origin):
    """Require one canonical bare HTTP(S) origin spelling matching cat_cafe.scope_of()."""
    require(type(origin) is str and not any(
        ord(ch) <= 0x20 or ord(ch) == 0x7f or ch.isspace() for ch in origin),
        "CAT Cafe scope origin must not contain whitespace or controls")
    u = urlsplit(origin)
    require(u.scheme in {"http", "https"} and bool(u.hostname) and
            u.username is None and u.password is None and
            not u.query and not u.fragment and u.path == "",
            "CAT Cafe scope origin must be a bare HTTP(S) origin without trailing slash")
    require(u.port != 0, "CAT Cafe scope origin port must be nonzero")
    u.hostname.encode("idna").decode("ascii")
    require(u.hostname.isascii(), "CAT Cafe scope origin host must use ASCII (IDNA) form")
    require(origin == u.scheme + "://" + u.netloc, "CAT Cafe scope origin must be spelled canonically")
    host = u.hostname
    if ":" in host:
        require("%" not in host and u.netloc.startswith("["), "ambiguous IPv6 origin")
        addr = ipaddress.IPv6Address(host)
        require(addr.ipv4_mapped is None and not addr.is_unspecified, "invalid IPv6 origin")
        canonical = "[" + addr.compressed + "]"
    else:
        labels = host.split(".")
        if all(re.fullmatch(r"[0-9]+|0[xX][0-9a-fA-F]*", label) for label in labels):
            require(not ipaddress.IPv4Address(host).is_unspecified, "unspecified IPv4 origin")
        require(all(re.fullmatch(r"[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?", label)
                    for label in labels) and len(host) <= 253,
                "invalid CAT Cafe scope origin hostname")
        canonical = host
    if u.port is not None and u.port != {"http": 80, "https": 443}[u.scheme]:
        canonical += f":{u.port}"
    require(u.netloc == canonical, f"CAT Cafe scope origin must be spelled canonically: {u.scheme}://{canonical}")


def validate_scope(scope):
    require(_exact_dict(scope) and set(scope) in (
        {"origin", "workspace", "project"}, {"origin", "workspace", "project", "store_id"}),
        "invalid CAT Cafe scope")
    require(all(map(name, scope.values())), "incomplete CAT Cafe scope")
    validate_canonical_origin(scope["origin"])
    for field in ("workspace", "project"):
        val = scope[field]
        require(all(0x20 <= ord(c) <= 0x7e for c in val) and val == val.strip() and
                val not in {".", ".."} and not any(c in val for c in "/\\\r\n"),
                f"invalid CAT Cafe scope {field}")
    if "store_id" in scope:
        require(hex_digest(scope["store_id"], 32), "invalid managed store identity")


def validate_binding(binding):
    require(_exact_dict(binding) and set(binding) in (
        {"effect", "scope", "authorization"}, {"effect", "scope", "authorization", "interpreter_sha256"}),
        "invalid CAT Cafe binding")
    if "interpreter_sha256" in binding:
        require(hex_digest(binding["interpreter_sha256"]), "invalid interpreter identity")
    effect = binding["effect"]
    require(type(effect) is str and effect in ("local", "read", *EFFECTS), "unknown CAT Cafe effect class")
    if effect == "local":
        require(binding["scope"] is None, "local operation has no remote scope")
    else:
        validate_scope(binding["scope"])
    grant = binding["authorization"]
    if effect in EFFECTS:
        require(hex_digest(grant),
                "effect claim must record its authorization digest")
    else:
        require(grant is None, "read/local operation carries no authorization")


def _validate_cat_item(item):
    require(_exact_dict(item), "invalid CAT Cafe obligation")
    request = item.get("request")
    require(_exact_dict(request) and name(request.get("operation")),
            "invalid CAT Cafe request")
    binding = item.get("binding")
    validate_binding(binding)
    require(binding["effect"] == CAT_EFFECTS.get(request["operation"]),
            "CAT Cafe binding effect class differs from observation contract catalog")
    if "scope" in request:
        validate_scope(request["scope"])
        require(binding["scope"] is not None and request["scope"] == binding["scope"],
                "CAT Cafe request scope differs from claim")
    return request, binding


def cat_attribution(item, envelope_json):
    """Check the receipt identifies this invocation, without interpreting it."""
    request, binding = _validate_cat_item(item)
    require(type(envelope_json) is str, "CAT Cafe response must be JSON text")
    envelope = external_json(envelope_json)
    require(type(envelope) is dict and
            envelope.get("operation") == request["operation"],
            "CAT Cafe operation mismatch")
    scope = binding["scope"]
    expected_scope = None if scope is None else {
        k: v for k, v in scope.items() if k != "origin"
    }
    require(envelope.get("scope") == expected_scope, "CAT Cafe response scope mismatch")
    status = envelope.get("status")
    require(status in ("ok", "partial", "pending", "unverified_measurement",
                       "inconclusive", "measurement_failed", "measurement_mismatch", "failed", "rejected",
                       "effect_unknown", "acquired"), "unrecognized CAT Cafe result status")
    # CAT Cafe's dispatch contract partitions failure statuses by effect
    # class: an effect it cannot establish is effect_unknown (rejected when
    # nothing was sent), never failed, which is terminal only where nothing
    # can have happened.
    effectful = binding["effect"] in EFFECTS
    require(status not in (NON_EFFECT_ONLY if effectful else EFFECT_ONLY),
            f"CAT Cafe does not report {status} for "
            f"{'an effectful' if effectful else 'a read or local'} invocation")
    return envelope


def derive_interpretation(operation, item, cat_module=None, retain_reason=None):
    """Derive once, after custody. Replay consumes the recorded decision.

    The versioned contract decides compatibility. Source digests of the
    dispatching and interpreting implementations are provenance, not a gate:
    an edit that keeps the contract must not strand a pending receipt.
    """
    if retain_reason is not None:
        validate_utf8_name(retain_reason, "invalid retention reason")
    require(_exact_dict(operation) and type(operation.get("op")) is str,
            "operation must be an object with a string op")
    if operation["op"] != "cat-observe":
        return None
    text = operation.get("envelope_json")
    envelope = cat_attribution(item, text)
    request, binding = item["request"], item["binding"]
    decision = {"contract": INTERPRETATION_CONTRACT}
    measurement = (envelope["status"] in ("unverified_measurement", "inconclusive") or
                   "measurement_projection" in envelope or "measurement_withhold" in envelope)
    # CAT Cafe alone interprets every observation, whatever its status; Gamelan
    # decides only custody (a capture failing its digest) and explicit retention.
    pinned = binding.get("interpreter_sha256")
    if pinned is not None:
        decision["expected_interpreter_sha256"] = pinned
    if "capture" in envelope and not capture_integrity(envelope):
        # Match cat_observation(): custody failure takes precedence over retention.
        if measurement:
            decision["projection_rejected"] = "capture integrity mismatch"
    elif retain_reason is not None:
        decision["retained"] = "interpretation retained without evaluation: " + retain_reason
        if measurement:
            decision["projection_rejected"] = decision["retained"]
    else:
        request_args = copy.deepcopy(cat_arguments(request))
        # Resolve an explicitly supplied directory only after custody.
        # The automatic dispatch path already holds the loaded module.
        if cat_module is None:
            module = load_cat_cafe(Path(__file__).resolve().parents[2] / "cat-cafe")
        elif isinstance(cat_module, (str, os.PathLike)):
            module = load_cat_cafe(cat_module)
        else:
            module = cat_module
        mod_contract = getattr(module, "INTERPRETATION_CONTRACT", None)
        require(type(mod_contract) is str and mod_contract == INTERPRETATION_CONTRACT,
                "CAT Cafe interpretation contract is incompatible; receipt remains retained")
        actual = getattr(module, "__gamelan_source_sha256__", None)
        require(hex_digest(actual), "interpreter implementation identity is unavailable")
        # Enforce Gamelan's 128-level / 640-digit structural bound on acquired
        # complete 2xx captures lacking data before calling the interpreter, so
        # recorded decisions never depend on ambient int_max_str_digits or stack
        # depth. For attested non-acquired positive statuses lacking data,
        # cat-cafe.observation checks missing data before decoding captures.
        structural_error = None
        env_status = envelope["status"]
        if env_status == "acquired" and "capture" in envelope and "data" not in envelope:
            cap = envelope["capture"]
            code = cap.get("http_status")
            if cap.get("complete") is True and type(code) is int and 200 <= code < 300:
                try:
                    external_json(base64.b64decode(cap["body"], validate=True))
                except ValueError as exc:
                    msg = safe_error_text(exc)
                    if msg.startswith(("JSON nested deeper than ", "integer literal longer than ")):
                        structural_error = msg
        if structural_error is not None:
            reason = f"CAT Cafe data is not admissible: {structural_error}"
            effect = binding["effect"]
            decision = {
                "contract": INTERPRETATION_CONTRACT,
                "observed_status": "effect_unknown" if effect in EFFECTS else "failed",
                "observed_error": reason,
                **({"projection_rejected": "operation or status carries no measurement"}
                   if "measurement_projection" in envelope or "measurement_withhold" in envelope else {}),
            }
        else:
            raw_decision = module.admit_observation(
                copy.deepcopy(envelope),
                request_args,
                binding["effect"],
            )
            decision = decode(encode_admitted(raw_decision))
            require(type(decision) is dict and decision.get("contract") == INTERPRETATION_CONTRACT,
                    "CAT Cafe did not return the required interpretation contract")
            decision.pop("retained", None)
            decision["interpreter_sha256"] = actual
        if pinned is not None:
            decision["expected_interpreter_sha256"] = pinned
        else:
            decision.pop("expected_interpreter_sha256", None)
    return {**decision, "envelope_sha256": evidence_ref(text)["sha256"]}


def cat_observation(item, envelope_json, interpretation):
    envelope = cat_attribution(item, envelope_json)
    is_dict = _exact_dict(interpretation)
    recorded = interpretation.get("contract") if is_dict else None
    if type(recorded) is str and recorded != INTERPRETATION_CONTRACT:
        raise ValueError(f"observation interpreted under {recorded[:64]!r}; this version replays only "
                         f"{INTERPRETATION_CONTRACT}: preserve the run (receipts still reads its custody)")
    env_sha = interpretation.get("envelope_sha256") if is_dict else None
    require(is_dict and type(recorded) is str and recorded == INTERPRETATION_CONTRACT and
            type(env_sha) is str and env_sha == evidence_ref(envelope_json)["sha256"],
            "recorded interpretation does not identify the receipt")
    binding = item["binding"]
    status = envelope["status"]
    if "interpreter_sha256" in interpretation:
        require(hex_digest(interpretation["interpreter_sha256"]),
                "invalid recorded interpreter digest")
    pinned = binding.get("interpreter_sha256")
    if pinned is not None:
        require("expected_interpreter_sha256" in interpretation,
                "recorded interpretation omits pinned expected interpreter digest")
    if "expected_interpreter_sha256" in interpretation:
        require(hex_digest(interpretation["expected_interpreter_sha256"]),
                "invalid recorded expected interpreter digest")
        require(interpretation["expected_interpreter_sha256"] == pinned,
                "recorded expected interpreter digest differs from claim binding")
    result = {"status": status, "envelope_json": envelope_json,
              "data_projected": False, "scope": copy.deepcopy(binding["scope"]),
              "interpretation": {"contract": interpretation["contract"],
                                 "sha256": None,
                                 **{k: interpretation[k] for k in ("interpreter_sha256",
                                     "expected_interpreter_sha256")
                                    if k in interpretation}}}

    def finish(env_for_summary):
        require_admitted(interpretation)
        result["interpretation"]["sha256"] = digest(interpretation)
        return result, cat_summary(result, env_for_summary)

    if "projection_rejected" in interpretation:
        require(type(interpretation["projection_rejected"]) is str and
                bool(interpretation["projection_rejected"].strip()),
                "invalid projection_rejected marker")
        result["projection_rejected"] = interpretation["projection_rejected"]

    def failed_observation(reason):
        result["status"] = "effect_unknown" if binding["effect"] in EFFECTS else "failed"
        result["error"] = reason
        return finish(envelope)

    if "capture" in envelope:
        result["capture_verified"] = capture_integrity(envelope)

    def _complete_2xx_capture():
        cap = envelope.get("capture")
        code = cap.get("http_status") if type(cap) is dict else None
        return (result.get("capture_verified") is True and cap["complete"] is True and
                type(code) is int and 200 <= code < 300)

    if "retained" in interpretation:
        require(type(interpretation["retained"]) is str and bool(interpretation["retained"].strip()),
                "invalid retained interpretation marker")
    if "data_from_capture" in interpretation:
        require(type(interpretation["data_from_capture"]) is bool,
                "invalid data_from_capture marker")
    if "status_inconsistent" in interpretation:
        require(type(interpretation["status_inconsistent"]) is bool,
                "invalid status_inconsistent marker")
    if "status_reason" in interpretation:
        require(type(interpretation["status_reason"]) is str and
                bool(interpretation["status_reason"].strip()),
                "invalid status_reason marker")
        require(interpretation.get("status_inconsistent") is True,
                "status_reason requires status_inconsistent")
    if "collection_encoding" in interpretation:
        require(type(interpretation["collection_encoding"]) is str and
                interpretation["collection_encoding"] in ("null", "array"),
                "invalid collection_encoding marker")
    acquired = status == "acquired"
    if "data_from_capture" in interpretation:
        require(acquired, "data_from_capture requires an acquired observation")
        if interpretation["data_from_capture"] is True:
            require(_complete_2xx_capture(), "recorded data lacks a verified capture")
    corrupt_capture = result.get("capture_verified") is False
    unevaluated = corrupt_capture or "retained" in interpretation
    if acquired:
        if "observed_status" in interpretation or not unevaluated:
            require("observed_status" in interpretation, "invalid recorded observation status")
            status = interpretation["observed_status"]
            require(type(status) is str and
                    status in (*INTERPRETED, "measurement_mismatch", "failed", "rejected", "effect_unknown"),
                    "invalid recorded observation status")
        if "observed_error" in interpretation:
            require("observed_status" in interpretation, "observed_error requires observed_status")
            require(type(interpretation["observed_error"]) is str and
                    bool(interpretation["observed_error"].strip()),
                    "invalid observed_error marker")
            require(status not in INTERPRETED,
                    "interpreted positive status cannot carry observed_error")
    else:
        require("observed_status" not in interpretation and "observed_error" not in interpretation,
                "observed_status and observed_error require an acquired observation")
    has_data_source = "data" in envelope or (acquired and interpretation.get("data_from_capture") is True)
    inconsistent = interpretation.get("status_inconsistent") is True
    if "collection_encoding" in interpretation:
        require(not unevaluated and not inconsistent and status == "ok" and has_data_source,
                "collection_encoding requires an ok observation with data")
    if "measurement_projection" in interpretation:
        projection = interpretation["measurement_projection"]
        require(_exact_dict(projection) and type(projection.get("source")) is str and
                projection["source"] in ("capture", "normalized") and
                ("contract" not in projection or
                 (type(projection["contract"]) is str and projection["contract"] == INTERPRETATION_CONTRACT)),
                "invalid measurement projection")
        require("projection_rejected" not in interpretation,
                "measurement_projection conflicts with projection_rejected")
        require(not unevaluated and not inconsistent and
                status in ("unverified_measurement", "inconclusive") and has_data_source,
                "measurement_projection requires a completed measurement observation with data")
        if projection["source"] == "capture":
            require(_complete_2xx_capture() and
                    type(projection.get("capture_sha256")) is str and
                    projection["capture_sha256"] == envelope["capture"]["sha256"],
                    "capture measurement_projection requires matching verified complete 2xx capture")
        else:
            require("capture_sha256" not in projection,
                    "normalized measurement_projection cannot carry capture_sha256")
            require("capture" not in envelope,
                    "captured observation requires capture measurement_projection")
        require_admitted(projection)
    if corrupt_capture:
        require("retained" not in interpretation,
                "corrupt capture interpretation cannot carry retained marker")
    if unevaluated:
        require(not any(k in interpretation for k in (
            "data_from_capture", "status_inconsistent", "status_reason",
            "observed_status", "observed_error", "interpreter_sha256")),
            "unevaluated interpretation cannot carry evaluation markers")
        if corrupt_capture:
            return failed_observation("CAT Cafe capture integrity mismatch")
        # The status needed interpretation and was explicitly not evaluated:
        # any claimed status (ok, rejected, ...) is unverified.
        return failed_observation(interpretation["retained"])
    if acquired:
        effectful = binding["effect"] in EFFECTS
        if status == "rejected" or status in (NON_EFFECT_ONLY if effectful else EFFECT_ONLY):
            # The same partition as for envelopes, whichever interpreter
            # recorded the status; and a sent request never establishes
            # non-execution.
            return failed_observation(f"interpreter reported {status} for an acquired "
                                      f"{'effectful' if effectful else 'read or local'} response")
        result["status"] = status
        if "observed_error" in interpretation:
            result["error"] = interpretation["observed_error"]
    if inconsistent:
        return failed_observation(interpretation.get("status_reason") or
                                  interpretation.get("projection_rejected") or
                                  "CAT Cafe status is inconsistent with evidence")
    if status in (*INTERPRETED, "measurement_mismatch") and "capture" in envelope:
        require(_complete_2xx_capture(), "positive status lacks a verified complete 2xx capture")
    if status == "rejected":
        require("capture" not in envelope and "data" not in envelope,
                "rejected observation cannot carry response evidence")
    if status in (*INTERPRETED, "measurement_mismatch", "rejected"):
        require("interpreter_sha256" in interpretation,
                "recorded interpretation omits interpreter digest")
    if status in ("unverified_measurement", "inconclusive"):
        require("measurement_projection" in interpretation or "projection_rejected" in interpretation,
                "completed measurement observation requires measurement_projection or projection_rejected")
    if acquired and interpretation.get("data_from_capture") is True:
        try:
            data = external_json(base64.b64decode(envelope["capture"]["body"], validate=True))
        except ValueError as exc:
            # Deterministic for admission and replay; the capture is retained.
            return failed_observation(f"CAT Cafe data is not admissible: {safe_error_text(exc)}")
        envelope = {**envelope, "data": data}
    # Job identity and the expected-revision postcondition are part of the
    # status CAT Cafe derives (its contract), checked there for acquired and
    # attested envelopes alike, not mirrored here.
    if "data" in envelope:
        # One representation for all data. Do not duplicate the same large
        # integer-only tree under both data and data_exact.
        exact = exact_projection(envelope, envelope_json, result.get("capture_verified"))
        if exact is not None:
            encoding = interpretation.get("collection_encoding")
            if encoding is not None:
                # The recorded interpretation, not a guess from the
                # operation name, establishes this domain equivalence.
                require((encoding == "null" and exact["value"] is None and not exact["numbers"]) or
                        (encoding == "array" and type(exact["value"]) is list),
                        "collection interpretation differs from retained data")
                exact["collection_encoding"] = encoding
                if encoding == "null":
                    exact["value"] = []
            result["data_exact"] = exact
            result["data_projected"] = not exact["numbers"]
        else:
            require("collection_encoding" not in interpretation,
                    "collection interpretation differs from retained data")
            result["data_projection_rejected"] = "data cannot be projected; inspect retained envelope"
        if type(envelope["data"]) is dict and status not in ("failed", "rejected"):
            for field in ("id", "next_cursor", "revision_id"):
                value = envelope["data"].get(field)
                if type(value) is str:
                    result[field] = value
    if "measurement_projection" in interpretation:
        result["measurement_projection"] = copy.deepcopy(interpretation["measurement_projection"])
    if status in (*INTERPRETED, "measurement_mismatch"):
        require("data" in envelope, "positive status requires decoded response data")
        data_val = envelope["data"]
        if data_val is None:
            require(status == "ok" and interpretation.get("collection_encoding") == "null",
                    "null response data requires ok status with collection_encoding null")
        elif status == "ok":
            require(type(data_val) in (dict, list),
                    "positive status requires object or array response data")
        else:
            require(type(data_val) is dict,
                    "non-ok positive status requires object response data")
    return finish(envelope)


@dataclass(frozen=True)
class Lexeme:
    """A JSON number's literal text."""
    text: str


def lexical_json(source):
    """Parse JSON keeping every number outside the VM's domain as its text."""
    def whole(text):
        # Avoid converting arbitrarily large integer lexemes to Python ints.
        if len(text) <= 20 and -(2**63) <= int(text) < 2**63:
            return int(text)
        return Lexeme(text)
    return admit_json(source, parse_int=whole, parse_float=Lexeme)


def evidence_text(envelope, envelope_json, verified):
    """The data's own text: captured bytes when verified, else the envelope."""
    capture = envelope.get("capture")
    if verified is True and isinstance(capture, dict) and capture.get("complete") is True:
        return "capture", base64.b64decode(capture["body"], validate=True), False
    return "envelope", envelope_json, True


def exact_projection(envelope, envelope_json, verified):
    """Data with unrepresentable numbers as null, plus each one's path and text.

    Strings stay strings and original nulls are not listed, so no type is
    erased; ids, children and cursors stay visible to the program.
    """
    try:
        source, text, nested = evidence_text(envelope, envelope_json, verified)
        value = lexical_json(text)
        if nested:
            value = value["data"]
        numbers = []

        def walk(node, path):
            if isinstance(node, Lexeme):
                numbers.append({"path": path, "text": node.text})
                return None
            if isinstance(node, dict):
                return {k: walk(v, path + [k]) for k, v in node.items()}
            if isinstance(node, list):
                return [walk(v, path + [i]) for i, v in enumerate(node)]
            return node

        # Internal normalization of already admitted data: the wrapper adds a
        # level, so re-applying the admission bound would reject 128-level data.
        return json.loads(encode({"source": source, "value": walk(value, []), "numbers": numbers}))
    except (ValueError, KeyError, TypeError):
        # Includes data beyond MAX_NESTING; within it recursion cannot fail.
        return None


def capture_integrity(envelope):
    """Check captured bytes and their normalized data, not caller authenticity."""
    if not _exact_dict(envelope):
        return False
    capture = envelope.get("capture")
    if not _exact_dict(capture):
        return False
    try:
        enc = capture.get("encoding")
        body = capture.get("body")
        nbytes = capture.get("bytes")
        complete = capture.get("complete")
        sha = capture.get("sha256")
        if (type(enc) is not str or enc != "base64" or
                type(body) is not str or
                type(nbytes) is not int or
                type(complete) is not bool or
                type(sha) is not str):
            return False
        raw = base64.b64decode(body, validate=True)
        if len(raw) != nbytes or hashlib.sha256(raw).hexdigest() != sha:
            return False
        if "data" in envelope:
            # Canonical normalized comparison distinguishes bool/int and
            # int/float. Original numeric lexemes come from CAT Cafe's
            # typed projection, never this lossy equality test.
            if not complete:
                return False
            data_val = envelope["data"]
            require_admitted(data_val, allow_float=True)
            if encode(external_json(raw)) != encode(data_val):
                return False
        return True
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return False


def evidence_ref(text):
    raw = text.encode()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def cat_summary(result, envelope):
    """What the view shows of an observation; `show` returns the full result.

    Computed for each replayed admission. View and successor digest omit
    full CAT Cafe observation bodies; domain state and requests may still
    contain materialized evidence.
    """
    require(_exact_dict(result) and _exact_dict(envelope), "invalid CAT Cafe summary input")
    summary = {k: (copy.deepcopy(result[k]) if k == "scope" else result[k])
               for k in ("status", "data_projected", "scope", "id", "next_cursor", "revision_id")
               if k in result}
    summary["envelope"] = evidence_ref(result["envelope_json"])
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
    summary["interpretation"] = copy.deepcopy(result["interpretation"])
    if "data" in envelope:
        summary["data_sha256"] = digest(envelope["data"])
    error = (result["error"] if "error" in result
             else envelope.get("error") if envelope.get("status") not in ("acquired", *INTERPRETED)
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


def public(record):
    """A record as the view shows it: evidence summaries in place of results."""
    summary = record.get("summary")
    skip = {"summary", "observations", "late_observations"}
    if summary is not None:
        skip.add("result")
    out = {k: copy.deepcopy(v) for k, v in record.items() if k not in skip}
    if summary is not None:
        out["result"] = copy.deepcopy(summary)
    for key in ("observations", "late_observations"):
        if key in record:
            out[key] = [public(x) for x in record[key]]
    return out


def full(record):
    """A record with its complete results, as `show` returns it."""
    skip = {"summary", "observations", "late_observations"}
    out = {k: copy.deepcopy(v) for k, v in record.items() if k not in skip}
    for key in ("observations", "late_observations"):
        if key in record:
            out[key] = [full(x) for x in record[key]]
    return out


def receipt_summary(operation):
    if "envelope_json" not in operation:
        return operation
    out = {k: v for k, v in operation.items() if k != "envelope_json"}
    out["envelope"] = evidence_ref(operation["envelope_json"])
    return out


def _call_kernel(fn, *args, **kwargs):
    """Normalize PyO3 PanicException (a BaseException subclass in gamelan==0.0.11,
    e.g. i64::MIN / -1 overflow) to RuntimeError while propagating interrupts."""
    try:
        return fn(*args, **kwargs)
    except Exception:
        raise
    except BaseException as exc:
        if type(exc).__name__ == "PanicException" and type(exc).__module__ == "pyo3_runtime":
            raise RuntimeError(f"Gamelan kernel panic: {safe_error_text(exc)}") from exc
        raise


def kernel():
    require(importlib.metadata.version("gamelan") == VERSION,
            "Gamelan SDK version differs from the pinned version")
    from gamelan import SessionRunner, SessionConfig, load_transducer, validate
    return SessionRunner, SessionConfig, load_transducer, validate


class Machine:
    def __init__(self, program, run=None):
        shape(program, {"version", "transducers", "stimuli", "routes", "complete"})
        program = decode(encode_admitted(program))
        require(type(program["version"]) is int and program["version"] == 1,
                "unsupported program version")
        if run is not None:
            validate_utf8_name(run, "invalid run identity")
        stimuli, routes = program["stimuli"], program["routes"]
        require(isinstance(stimuli, list) and all(map(tag, stimuli)) and
                len(set(stimuli)) == len(stimuli), "invalid stimuli")
        require(isinstance(routes, dict) and all(map(tag, routes)) and
                all(map(tag, routes.values())) and
                len(set(routes.values())) == len(routes), "invalid routes")
        require(not set(stimuli).intersection(routes.values()),
                "stimulus and result tags must be disjoint")
        tds = program["transducers"]
        require(isinstance(tds, list) and tds, "no transducers")
        expanded(tds)
        Runner, Config, load, validate = kernel()
        loaded = [_call_kernel(load, encode(td)) for td in tds]
        errors = _call_kernel(validate, loaded)
        require(not errors, "SDK ownership/shape validation: " + repr(errors))
        slots = {}
        names = set()
        for td in tds:
            require(name(td["name"]) and td["name"] not in names,
                    "transducer names must be unique and nonempty")
            names.add(td["name"])
            for slot in td["slots"]:
                require(name(slot["name"]) and slot["name"] not in slots and
                        slot["name"] not in RESULT_FIELDS, "invalid or reserved slot")
                slots[slot["name"]] = slot["initial"]
            for rule in td["rules"]:
                require(rule["on"] in stimuli or rule["on"] in routes.values(),
                        "rule uses undeclared event tag")
        complete = program["complete"]
        require(isinstance(complete, str) and complete in slots and
                slots[complete].get("type") == "Bool", "completion slot must be Boolean")
        config = _call_kernel(Config, encode({
            "dispatch_rules": [{"request_type": k, "result_type": v}
                               for k, v in sorted(routes.items())],
            "outbound_checks": [], "inbound_checks": [],
        }))
        self.runner = _call_kernel(Runner, loaded, config)
        self.program = program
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
        self._fold_max_depth = MAX_NESTING
        self._fold_committed = False
        self._tainted = False
        self._initial_digest = state_digest(self.view())

    def _require_untainted(self):
        require(not self._tainted,
                "machine state is invalidated after a rejected post-fold transition; reconstruct from journal")

    def disputes(self):
        affirmed = {rev for decision in self.affirmations for rev in decision["late_revisions"]}
        return [entry["revision"] for entry in self.late
                if entry["requires_review"] and entry["revision"] not in affirmed]

    def view(self):
        self._require_untainted()
        state = _call_kernel(self.runner.get_state)
        require_admitted(state)
        done = state[self.program["complete"]]
        require(type(done) is bool, "completion slot ceased to be Boolean")
        require(set(state) == self.slots, "kernel changed declared slot set")
        keys = [item["request"]["key"] for item in self.work.values()]
        require(len(keys) == len(set(keys)), "duplicate outstanding obligation")
        if self.fault is None:
            pending = _call_kernel(lambda: self.runner.pending)
            require(sorted(keys) == sorted(pending),
                    "kernel pending and outstanding obligations disagree")
        available = [public(i) for i in self.work.values() if i["state"] == "ready"]
        disputed = self.disputes()
        ready, blocked = ([], available) if self.fault or disputed else (available, [])
        claimed = [public(i) for i in self.work.values() if i["state"] == "claimed"]
        status = ("faulted" if self.fault else "disputed" if disputed else
                  "awaiting_effects" if self.work else "complete" if done else "quiescent")
        return {"run": self.run, "revision": self.revision, "status": status,
                "program": digest(self.program), "kernel": VERSION,
                "observation_contract": INTERPRETATION_CONTRACT,
                "fault": copy.deepcopy(self.fault), "state": state, "ready": ready,
                "blocked": blocked, "claimed": claimed,
                "completed": [public(i) for i in self.completed],
                "late_evidence": copy.deepcopy(self.late), "disputes": disputed,
                "affirmations": copy.deepcopy(self.affirmations),
                "cat_scopes": copy.deepcopy(self.cat_scopes)}

    def show(self, oid):
        self._require_untainted()
        require(type(oid) is str, "occurrence id must be a string")
        item = self.work.get(oid) or next((i for i in self.completed if i["id"] == oid), None)
        require(item is not None, "unknown occurrence")
        return full(item)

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
        self._require_untainted()
        self._fold_committed = False
        require(type(data) is dict and not self.slots.intersection(data),
                "event must be an object without slot shadowing")
        max_depth = self._fold_max_depth
        data = decode(encode_admitted(data, max_depth=max_depth), max_depth=max_depth)
        require(_call_kernel(self.runner.check_inbound, event_tag, data) is None,
                "inbound checks are not supported")
        result = _call_kernel(self.runner.fold_event, event_tag, data)
        self._fold_committed = True
        try:
            require_admitted(_call_kernel(self.runner.get_state))
            keys = {item["request"]["key"] for item in self.work.values()}
            admitted = []
            for i, action in enumerate(result.requests):
                request = action.request
                require(action.action == "Dispatch" and type(request) is dict,
                        "unsupported checked or non-record request")
                require_admitted(request)
                if cat_request(request):
                    require(set(request) - {"scope"} in CAT_FORMS and name(request["operation"]) and
                            ("arguments" in request or
                             type(request["arguments_json"]) is str) and
                            type(cat_arguments(request)) is dict,
                            "CAT Cafe request requires type, key, operation and exactly "
                            "one of an arguments record or arguments_json object text")
                    if "scope" in request:
                        validate_scope(request["scope"])
                else:
                    require({"type", "key", "objective"} <= set(request) <=
                            {"type", "key", "objective", "input", "skill"},
                            "invalid intelligent-work request shape")
                    require(name(request["objective"]) and
                            ("skill" not in request or name(request["skill"])),
                            "objective and optional skill must be nonempty strings")
                kind, key = request["type"], request["key"]
                require(tag(kind) and kind in self.program["routes"], "unknown request route")
                require(type(key) is str and key.startswith(kind + ":") and
                        name(key[len(kind) + 1:]) and key not in keys,
                        "malformed or duplicate request key")
                keys.add(key)
                admitted.append((f"{self.revision}.{i}", request))
            # Admit the whole batch or none of it.
            for oid, request in admitted:
                self.work[oid] = {"id": oid, "state": "ready", "request": request,
                                  "result_tag": self.program["routes"][request["type"]]}
        except BaseException:
            self._tainted = True
            raise

    def _receipt(self, operation, interpretation=None, *, attribution_only=False):
        """Validate attribution without evaluating a successor (returns live item for apply)."""
        require(type(attribution_only) is bool, "attribution_only must be a boolean")
        self._require_untainted()
        require(_exact_dict(operation), "operation must be an object")
        require_admitted(operation)
        op = operation.get("op")
        fields = {
            "resolve": {"outcome", "result"},
            "cat-observe": {"envelope_json"},
            "abandon": {"reason"},
            "decline": {"reason"},
        }
        require(type(op) is str and op in fields, "not a receipt operation")
        shape(operation, {"op", "run", "id", "receipt"} | fields[op])
        require(type(operation["run"]) is type(self.run) and operation["run"] == self.run,
                "receipt names a different run")
        oid = operation["id"]
        require(name(oid) and name(operation["receipt"]), "occurrence and receipt required")
        item = self.work.get(oid)
        if op == "decline":
            # A semantic decision needs an admissible continuation, unlike
            # a receipt of already realized work.
            require(self.fault is None and not self.disputes(),
                    "cannot decline work in a faulted or disputed continuation")
            require(item is not None and item["state"] == "ready" and name(operation["reason"]),
                    "decline requires ready (unclaimed) work and a reason")
            return item, False, "declined", {"reason": operation["reason"]}, None
        late = item is None
        if late:
            item = next((i for i in self.completed if i["id"] == oid), None)
        require(item is not None and (late or item["state"] == "claimed"),
                "receipt does not identify claimed work")
        require(not late or item["outcome"] != "declined",
                "declined work was never claimed, so it has no evidence")
        summary = None
        if op == "cat-observe":
            require(cat_request(item["request"]), "not a CAT Cafe obligation")
            if attribution_only:
                cat_attribution(item, operation["envelope_json"])
                return
            result, summary = cat_observation(item, operation["envelope_json"], interpretation)
            outcome = "observed"
        elif op == "resolve":
            require(not cat_request(item["request"]), "CAT Cafe results must use cat-observe")
            outcome = operation["outcome"]
            require(type(outcome) is str and outcome in ("succeeded", "failed", "cancelled", "denied"),
                    "terminal outcome required")
            result = copy.deepcopy(operation["result"])
        else:
            require(not late and name(operation["reason"]), "abandon requires claimed work and reason")
            outcome = "unresolved"
            retained = item.get("observations", [])
            result = {"reason": operation["reason"], "observations": [full(o) for o in retained]}
            if any("summary" in o for o in retained):
                summary = {"reason": operation["reason"],
                           "observations": [public(o) for o in retained]}
        return item, late, outcome, result, summary

    def receipt(self, operation, interpretation=None, *, attribution_only=False):
        """Validate attribution without evaluating a successor."""
        checked = self._receipt(operation, interpretation, attribution_only=attribution_only)
        if checked is None:
            return None
        item, late, outcome, result, summary = checked
        return copy.deepcopy(item), late, outcome, result, summary

    def apply(self, operation, rejection=None, interpretation=None):
        self._require_untainted()
        self._fold_committed = False
        require(_exact_dict(operation), "operation must be an object")
        operation = decode(encode_admitted(operation))
        if interpretation is not None:
            require(_exact_dict(interpretation), "recorded interpretation must be an object")
            interpretation = decode(encode_admitted(interpretation))
        op = operation.get("op")
        require(type(op) is str, "unknown operation")
        require((op == "cat-observe") == (interpretation is not None),
                "CAT Cafe observations require a recorded interpretation")
        if interpretation is not None and "retained" in interpretation:
            require(rejection is not None, "retained interpretation requires a rejection reason")
        if rejection is not None:
            require(op in RECEIPTS, "rejection applies only to receipt operations")
            validate_utf8_name(rejection, "invalid rejection reason")
        if op in ("event", "claim", "admit-scope"):
            require(self.fault is None,
                    "run is faulted; only receipts for previously claimed work are admitted")
            require(not self.disputes(),
                    "late evidence requires adjudication before admitting new work")
        if op == "event":
            shape(operation, {"op", "tag", "data"})
            require(not self.work and not self.view()["state"][self.program["complete"]],
                    "stimuli require quiescent incomplete computation")
            data = operation["data"]
            require(isinstance(data, dict) and not RESULT_FIELDS.intersection(data),
                    "stimulus cannot supply reserved result fields")
            require(not self.slots.intersection(data),
                    "event must be an object without slot shadowing")
            require(operation["tag"] in self.program["stimuli"], "undeclared stimulus")
            require(_call_kernel(self.runner.check_inbound, operation["tag"], data) is None,
                    "inbound checks are not supported")
            prev_revision = self.revision
            self.revision = prev_revision + 1
            self._fold_committed = False
            try:
                self.fold(operation["tag"], data)
            except BaseException:
                if self._fold_committed:
                    self._tainted = True
                else:
                    self.revision = prev_revision
                raise
        elif op == "claim":
            oid = operation.get("id")
            require(name(oid) and oid in self.work and
                    self.work[oid]["state"] == "ready", "obligation is not ready")
            item = self.work[oid]
            if cat_request(item["request"]):
                shape(operation, {"op", "id", "binding"})
                binding = operation["binding"]
                validate_binding(binding)
                # The effect class is the operation's, never the caller's
                # choice: the status partition and authorization depend on it.
                require(binding["effect"] == CAT_EFFECTS.get(item["request"]["operation"]),
                        "claim effect class differs from the CAT Cafe operation's")
                scope = binding["scope"]
                has_explicit = any(
                    cat_request(other["request"]) and "scope" in other["request"]
                    for other in self.work.values()
                )
                _check_claim_scope(item["request"], scope, self.cat_scopes, has_explicit)
                if scope is not None and scope not in self.cat_scopes:
                    self.cat_scopes.append(scope)
                item["binding"] = binding
            else:
                shape(operation, {"op", "id"})
            self.revision += 1
            item["state"] = "claimed"
        elif op == "admit-scope":
            shape(operation, {"op", "scope"})
            validate_binding({"effect": "read", "scope": operation["scope"],
                              "authorization": None})
            require(operation["scope"] not in self.cat_scopes, "scope already admitted")
            self.revision += 1
            self.cat_scopes.append(operation["scope"])
        elif op == "affirm":
            shape(operation, {"op", "run", "late_revisions", "reason", "receipt"})
            require(self.fault is None, "faulted continuation cannot be affirmed")
            require(operation["run"] == self.run and name(operation["reason"]) and
                    name(operation["receipt"]), "affirmation requires run, reason and evidence")
            revisions = operation["late_revisions"]
            require(isinstance(revisions, list) and revisions and
                    all(type(rev) is int for rev in revisions) and revisions == self.disputes(),
                    "affirmation must name exactly the current disputed revisions in order")
            self.revision += 1
            self.affirmations.append({**operation, "revision": self.revision})
        elif op in RECEIPTS:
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
                item.setdefault("late_observations", []).append(record)
                self.late.append({"id": item["id"], "class": record["class"],
                                  "revision": self.revision, "requires_review": review,
                                  "outcome": outcome, "receipt": operation["receipt"]})
            elif unknown:
                item.setdefault("observations", []).append(record)
            else:
                prev_revision = self.revision - 1
                prev_fault = self.fault
                if rejection is not None and self.fault is None:
                    self.fault = {"revision": self.revision, "id": operation["id"],
                                  "error": rejection}
                self._fold_committed = False
                try:
                    # Retained without evaluation, it never folds (even in an
                    # already-faulted run): keep its own reason on its record.
                    self.finish(operation["id"], outcome, result, operation["receipt"], summary,
                                retained=rejection)
                except BaseException:
                    if self._fold_committed:
                        self._tainted = True
                    else:
                        self.revision = prev_revision
                        self.fault = prev_fault
                    raise
        else:
            raise ValueError("unknown operation")
        try:
            snapshot = self.view()
        except BaseException:
            if self._fold_committed:
                self._tainted = True
            raise
        self._fold_committed = False
        return snapshot

    def finish(self, oid, outcome, result, receipt, summary=None, retained=None):
        prev_work = dict(self.work)
        item = self.work.pop(oid)
        entry = {**item, "state": "resolved", "outcome": outcome, "receipt": receipt,
                 "result": result, "folded": self.fault is None}
        if summary is not None:
            entry["summary"] = summary
        if retained is not None:
            entry["retained"] = retained
        self.completed.append(entry)
        if self.fault is None:
            prev_depth = self._fold_max_depth
            self._fold_max_depth = MAX_NESTING + INTERNAL_RESULT_WRAPPER_DEPTH
            self._fold_committed = False
            try:
                self.fold(item["result_tag"], {"outcome": outcome, "result": result,
                                               "receipt": receipt,
                                               "key": item["request"]["key"]})
            except BaseException:
                if not self._fold_committed:
                    self.completed.pop()
                    self.work = prev_work
                raise
            finally:
                self._fold_max_depth = prev_depth


def open_run(path):
    # mode=rw refuses to create a run on a misspelled path.
    raw = _fspath_name(path, "run path is empty")
    db = sqlite3.connect(Path(raw).absolute().as_uri() + "?mode=rw", uri=True, timeout=10)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize_db(db, machine):
    initial = machine.view()
    initial_digest = state_digest(initial)
    require(machine.revision == 0 and initial_digest == machine._initial_digest,
            "initialize_db requires an unstepped initial machine")
    program_body = encode_admitted(machine.program)
    with db:
        db.execute("BEGIN IMMEDIATE")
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
    path = _fspath_name(path, "run path is empty")
    machine = Machine(program, secrets.token_hex(16))
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        db = open_run(path)
        try:
            return initialize_db(db, machine)
        finally:
            db.close()
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(path)
        raise


def checked_receipt(body, expected_digest):
    require(_is_utf8_str(body) and type(expected_digest) is str and
            hashlib.sha256(body.encode("utf-8")).hexdigest() == expected_digest,
            "receipt body digest mismatch")
    return decode(body)


def receipt_store(db):
    # Recovery must not need a compatible kernel or a replayable journal.
    require(db.execute("PRAGMA user_version").fetchone()[0] == STORE_VERSION,
            "unsupported raw receipt store format")


def reconstruct(db):
    require(db.execute("PRAGMA user_version").fetchone()[0] == STORE_VERSION,
            "unsupported run store version; preserve the original journal")
    rows = db.execute("SELECT body, run, initial FROM program").fetchall()
    require(len(rows) == 1, "invalid run program")
    program, run, initial = rows[0]
    machine = Machine(decode(program), run)
    require(state_digest(machine.view()) == initial,
            f"initial state no longer matches: another program, or a run of another Gamelan kernel than {VERSION}")
    for rev, operation, successor, rejection, receipt_id, checksum, interpretation in db.execute("""
            SELECT j.revision, COALESCE(j.operation, r.body), j.successor, j.rejection,
                   j.receipt_id, r.digest, j.interpretation
            FROM journal j LEFT JOIN receipts r ON j.receipt_id = r.id
            ORDER BY j.revision"""):
        require(rev == machine.revision + 1 and operation is not None, "journal revision gap")
        parsed = checked_receipt(operation, checksum) if receipt_id is not None else decode(operation)
        recorded = decode(interpretation) if interpretation is not None else None
        require(state_digest(machine.apply(parsed, rejection, recorded)) == successor,
                "replay diverged at revision " + str(rev))
    return machine


def pending_receipts(db):
    return [{"id": seq, "operation": checked_receipt(body, checksum)}
            for seq, body, checksum in db.execute("""
        SELECT r.id, r.body, r.digest FROM receipts r LEFT JOIN journal j ON j.receipt_id = r.id
        WHERE j.receipt_id IS NULL ORDER BY r.id""")]


def inspect_db(db, machine):
    pending = pending_receipts(db)
    view = machine.view()
    if pending:
        view["prior_status"] = view["status"]
        view["status"] = "observation_pending"
        view["blocked"] = view["blocked"] + view["ready"]
        view["ready"] = []
    return {**view, "unassimilated": [{"id": e["id"], "operation": receipt_summary(e["operation"])}
                                      for e in pending]}


def show_db(db, oid=None, receipt_id=None):
    require((oid is None) != (receipt_id is None), "name exactly one occurrence or receipt")
    with db:
        db.execute("BEGIN")
        if oid is not None:
            return reconstruct(db).show(oid)
        require(type(receipt_id) is int and 0 < receipt_id < 2**63, "invalid receipt id")
        receipt_store(db)
        row = db.execute("SELECT body, digest FROM receipts WHERE id = ?", (receipt_id,)).fetchone()
        require(row is not None, "unknown receipt")
        return {"id": receipt_id, "operation": checked_receipt(*row)}


def receipts(path):
    """Enumerate custody records without importing or replaying Gamelan."""
    db = open_run(path)
    try:
        with db:
            db.execute("BEGIN")
            receipt_store(db)
            return {"receipts": [
                {"id": seq, "digest": checksum, "revision": rev}
                for seq, checksum, rev in db.execute("""
                    SELECT r.id, r.digest, j.revision FROM receipts r
                    LEFT JOIN journal j ON j.receipt_id = r.id ORDER BY r.id""")]}
    finally:
        db.close()


def write_private(path, value):
    """Write evidence to a new owner-only file instead of the transcript."""
    path = _fspath_name(path, "output path is empty")
    data = encode(value).encode()
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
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
            os.unlink(path)
        raise
    return {"status": "written", "path": safe_error_text(str(Path(path).absolute())), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def stage(db, operation, revision, correlated=False, *, expected_run=None):
    """Commit attributable evidence before any attempt to assimilate it."""
    require(_exact_dict(operation) and type(operation.get("op")) is str,
            "operation must be an object with a string op")
    require(type(correlated) is bool, "correlated must be a boolean")
    with db:
        db.execute("BEGIN IMMEDIATE")
        machine = reconstruct(db)
        require(expected_run is None or (type(expected_run) is str and expected_run == machine.run),
                "run identity changed")
        if correlated:
            require(operation["op"] == "cat-observe", "not a correlated observation")
        else:
            require(type(revision) is int and revision == machine.revision,
                    "stale revision; inspect and reconcile")
        # Decisions depend on the admitted predecessor. Serialize them
        # against pending receipts, including another decision about the
        # same occurrence. External observations may still arrive later.
        if operation["op"] in ("abandon", "decline"):
            require(not pending_receipts(db), "assimilate retained receipts before decisions")
        machine.receipt(operation, attribution_only=True)
        body = encode_admitted(operation)
        key = hashlib.sha256(body.encode()).hexdigest()
        require(db.execute("SELECT 1 FROM receipts WHERE digest = ?", (key,)).fetchone() is None,
                "receipt already retained; inspect instead of resubmitting")
        cursor = db.execute("INSERT INTO receipts(digest, body) VALUES (?, ?)", (key, body))
        receipt_id = cursor.lastrowid
    return receipt_id


def _snapshot_cat_module(cat_module):
    if isinstance(cat_module, (str, os.PathLike)):
        return str(Path(_fspath_name(cat_module, "CAT Cafe skill directory is empty")).resolve())
    return cat_module


def assimilate_db(db, retain_reason=None, receipt_id=None, *, cat_module=None, through=None):
    """Admit a complete successor or retain evidence against its predecessor.

    With `through` (or a retention), return in the transaction that
    journals that receipt: a later receipt, perhaps staged concurrently by
    another caller, is that caller's to assimilate, and nothing after our
    commit can report our receipt as unassimilated. A receipt that cannot be
    interpreted is named in the error: it may be blocking a later one.
    """
    cat_module = _snapshot_cat_module(cat_module)
    require((retain_reason is None) == (receipt_id is None),
            "retention requires both a reason and the observed pending receipt id")
    if through is not None:
        require(type(through) is int and 0 < through < 2**63, "invalid receipt id")
    if retain_reason is not None:
        validate_utf8_name(retain_reason, "invalid retention reason or receipt id")
        require(type(receipt_id) is int and 0 < receipt_id < 2**63,
                "invalid retention reason or receipt id")
        require(through is None or through == receipt_id,
                "through must match receipt_id when retaining")
        through = receipt_id
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            machine = reconstruct(db)
            queue = pending_receipts(db)
            # Ours may already be journaled (by another caller's pass): then
            # what remains belongs to other callers.
            if not queue or (through is not None and all(e["id"] != through for e in queue)):
                require(retain_reason is None, "no pending receipt to retain")
                return inspect_db(db, machine)
            entry = queue[0]
            if receipt_id is not None:
                require(entry["id"] == receipt_id, "pending receipt changed; inspect again")
            operation = entry["operation"]
            rejection = retain_reason
            retain_reason = receipt_id = None
            # A missing interpreter or a failed derivation leaves the
            # original receipt pending; no effect is repeated. Retention
            # without evaluation is explicit. Reuse the same interpretation
            # for the rejected-candidate path.
            item = machine.show(operation["id"]) if operation["op"] == "cat-observe" else None
            try:
                interpretation = derive_interpretation(operation, item, cat_module, rejection)
            except Exception as exc:
                raise ValueError(f"receipt {entry['id']} remains pending: {safe_error_text(exc)}") from exc
            if rejection is None:
                try:
                    successor = state_digest(machine.apply(operation, interpretation=interpretation))
                except Exception as exc:
                    err_text = safe_error_text(exc)
                    rejection = err_text if err_text.strip() else type(exc).__name__
            if rejection is not None:
                # Discard the mutated candidate. Record a non-assimilated
                # disposition against the last admitted projection.
                machine = reconstruct(db)
                try:
                    successor = state_digest(machine.apply(operation, rejection, interpretation))
                except Exception as exc:
                    raise ValueError(f"receipt {entry['id']} remains pending: {safe_error_text(exc)}") from exc
            try:
                encoded_interp = encode_admitted(interpretation) if interpretation is not None else None
                db.execute("""INSERT INTO journal(revision, successor, receipt_id, rejection, interpretation)
                              VALUES (?, ?, ?, ?, ?)""",
                           (machine.revision, successor, entry["id"], rejection, encoded_interp))
            except Exception as exc:
                raise ValueError(f"receipt {entry['id']} remains pending: {safe_error_text(exc)}") from exc
            if entry["id"] == through:
                return inspect_db(db, machine)


def execute_db(db, operation=None, revision=None, *, correlated=False, expected_run=None, cat_module=None):
    require(type(correlated) is bool, "correlated must be a boolean")
    if operation is not None:
        require(_exact_dict(operation), "operation must be an object")
    if operation is not None and type(operation.get("op")) is str and operation["op"] in RECEIPTS:
        receipt_id = stage(db, operation, revision, correlated, expected_run=expected_run)
        try:
            return assimilate_db(db, cat_module=cat_module, through=receipt_id)
        except Exception as exc:
            return {"status": "observation_retained", "receipt_id": receipt_id,
                    "message": safe_error_text(exc)}
    with db:
        db.execute("BEGIN IMMEDIATE" if operation is not None else "BEGIN")
        machine = reconstruct(db)
        require(expected_run is None or (type(expected_run) is str and expected_run == machine.run),
                "run identity changed")
        if operation is None:
            return inspect_db(db, machine)
        require(not correlated, "not a correlated observation")
        require(type(revision) is int and revision == machine.revision,
                "stale revision; inspect and reconcile")
        require(not pending_receipts(db), "assimilate retained receipts before new work")
        encoded = encode_admitted(operation)
        view = machine.apply(decode(encoded))
        db.execute("INSERT INTO journal(revision, operation, successor) VALUES (?, ?, ?)",
                   (machine.revision, encoded, state_digest(view)))
        return inspect_db(db, machine)


def stored(path, operation=None, revision=None, *, correlated=False, expected_run=None, cat_module=None):
    db = open_run(path)
    try:
        return execute_db(db, operation, revision, correlated=correlated, expected_run=expected_run,
                          cat_module=cat_module)
    finally:
        db.close()


def assimilate(path, retain_reason=None, receipt_id=None, *, cat_module=None):
    db = open_run(path)
    try:
        return assimilate_db(db, retain_reason, receipt_id, cat_module=cat_module)
    finally:
        db.close()


def show(path, oid=None, receipt_id=None):
    db = open_run(path)
    try:
        return show_db(db, oid, receipt_id)
    finally:
        db.close()


def load_cat_cafe(skill_dir):
    skill_dir = _fspath_name(skill_dir, "CAT Cafe skill directory is empty")
    path = Path(skill_dir).resolve() / "scripts" / "cat_cafe.py"
    require(path.is_file(), "CAT Cafe operation script unavailable")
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
        require(scope is not None and intended == scope, mismatch_message)
    if scope is not None:
        # Explicitly scoped work never establishes the default
        # through scheduling order. Before the first remote
        # claim in a mixed batch, the caller fixes the default.
        if not cat_scopes:
            require(intended is None and not has_explicit_outstanding,
                    "admit the default CAT Cafe scope before explicitly scoped work")
        target = intended or (cat_scopes[0] if cat_scopes else scope)
        require(scope == target,
                "a request without a scope targets the run's first admitted "
                "scope; name the intended scope in the request")
        require(not cat_scopes or scope in cat_scopes,
                "CAT Cafe scope is not admitted for this run; "
                "admit it explicitly with admit-scope")


def prepare_cat_cafe(module, run, oid, request, authorization, *,
                     default_scope=None, cat_scopes=None, has_explicit_scope=False):
    """Establish everything decidable before the claim; nothing is sent here.

    A rejection here leaves the obligation ready: no claim, no ambiguity.
    """
    validate_utf8_name(run, "CAT Cafe dispatch requires a nonblank run identity")
    validate_utf8_name(oid, "invalid occurrence identity")
    require(type(has_explicit_scope) is bool, "has_explicit_scope must be a boolean")
    require(_exact_dict(request) and "operation" in request, "invalid CAT Cafe request")
    operation = request["operation"]
    require(_is_utf8_str(operation), "invalid CAT Cafe operation name")
    request_args = copy.deepcopy(cat_arguments(request))
    has_request_scope = "scope" in request
    request_scope_raw = request.get("scope")
    require(not (default_scope is not None and cat_scopes is not None),
            "pass either cat_scopes or default_scope, not both")
    if cat_scopes is not None:
        require(type(cat_scopes) is list, "invalid admitted CAT Cafe scopes")
        for admitted_scope in cat_scopes:
            validate_scope(admitted_scope)
        admitted_scopes = copy.deepcopy(cat_scopes)
    elif default_scope is not None:
        validate_scope(default_scope)
        admitted_scopes = [copy.deepcopy(default_scope)]
    elif has_explicit_scope:
        admitted_scopes = []
    else:
        admitted_scopes = None
    mod_contract = getattr(module, "INTERPRETATION_CONTRACT", None)
    source_sha = getattr(module, "__gamelan_source_sha256__", None)
    require(type(mod_contract) is str and mod_contract == INTERPRETATION_CONTRACT and
            hex_digest(source_sha),
            "CAT Cafe interpreter is not compatible with this run")
    expected_effect = CAT_EFFECTS.get(operation)
    request_view = {"operation": operation}
    if has_request_scope and expected_effect is not None and expected_effect != "local":
        validate_scope(request_scope_raw)
        request_view["scope"] = copy.deepcopy(request_scope_raw)
    auth_snapshot = None
    if authorization is not None and expected_effect in EFFECTS:
        admit_authorization(authorization)
        auth_snapshot = copy.deepcopy(authorization)
    # Defects of the request itself recur on every attempt; say how to
    # close the occurrence. Environment and grant errors stay fixable.
    decline = "; the request itself is invalid, so decline the occurrence"
    try:
        described = module.describe(operation)
    except module.ContractError as exc:
        raise ValueError(safe_error_text(exc) + decline) from exc
    require(_exact_dict(described) and type(described.get("effect")) is str,
            "CAT Cafe returned an invalid operation description")
    effect = described["effect"]
    require(effect == expected_effect,
            "CAT Cafe operation effect class differs from observation contract catalog")
    if has_request_scope and effect == "local":
        raise ValueError(
            "CAT Cafe request scope differs from client"
            + decline + " (a local operation has no remote scope)"
        )
    if effect != "local" and admitted_scopes is not None and not admitted_scopes:
        require(not has_request_scope and not has_explicit_scope,
                "admit the default CAT Cafe scope before explicitly scoped work")
    if effect == "local":
        client = None
        scope = None
    else:
        client = module.Client.from_env()
        require(client is not None, "CAT Cafe client is unavailable")
        scope = decode(encode_admitted(module.scope_of(client)))
        validate_scope(scope)
    if admitted_scopes is not None:
        _check_claim_scope(
            request_view, scope, admitted_scopes, has_explicit_scope,
            mismatch_message="CAT Cafe request scope differs from client",
        )
    elif has_request_scope:
        require(request_view["scope"] == scope, "CAT Cafe request scope differs from client")
    if effect in EFFECTS and auth_snapshot is not None:
        require(auth_snapshot["run"] == run and auth_snapshot["occurrence"] == oid,
                "CAT Cafe effect authorization names a different run or occurrence")
        require(auth_snapshot["operation"] == operation and auth_snapshot["scope"] == scope,
                "CAT Cafe effect authorization does not match operation and scope")
    scope_fixed = effect == "local" or has_request_scope or bool(admitted_scopes)
    try:
        prepared = module.plan(operation, copy.deepcopy(request_args), client)
    except module.ContractError as exc:
        msg = safe_error_text(exc)
        if not scope_fixed and msg == "request exceeds byte budget":
            suffix = " (and matching effect authorization)" if effect in EFFECTS else ""
            raise ValueError(
                "CAT Cafe rejected the request under the unbound ambient scope: "
                + msg + f"; admit or select a scope with a shorter CAT_CAFE_PROJECT{suffix} "
                "if the request fits within the byte budget"
            ) from exc
        raise ValueError("CAT Cafe rejected the request: " + msg + decline) from exc
    grant = None
    if effect in EFFECTS:
        if auth_snapshot is None:
            admit_authorization(auth_snapshot)
        # CAT Cafe's own callback compares the effective arguments it will
        # send (e.g. the dry_run flag forced for backfill), not an inferred grant.
        expected_args = encode(auth_snapshot["arguments"])
        approved = False
        rejected = False
        def matches_grant(actual_operation, actual_scope, actual_args):
            nonlocal approved, rejected
            try:
                require_admitted(actual_operation)
                require_admitted(actual_scope)
                require_admitted(actual_args, allow_float=True)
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
        require(approved and not rejected,
                "CAT Cafe authorization did not verify effect grant callback")
        grant = digest(auth_snapshot)
    else:
        require(authorization is None, "authorization not applicable to read/local operation")
        admitted = module.authorized(prepared, None)
    binding = {"effect": effect, "scope": copy.deepcopy(scope), "authorization": grant,
               "interpreter_sha256": source_sha}
    validate_binding(binding)
    return admitted, client, binding


def invoke_cat_cafe(module, request, prepared, client, binding):
    request, binding = _validate_cat_item({"request": request, "binding": binding})
    operation = request["operation"]
    binding = copy.deepcopy(binding)
    scope = binding["scope"]
    envelope_json = None
    try:
        raw_envelope = module.acquire(prepared, client)
        require_admitted(raw_envelope, allow_float=True)
        envelope_json = encode(raw_envelope)
        cat_attribution({"request": {"operation": operation}, "binding": binding}, envelope_json)
    except Exception:
        # Only an effect can have happened without an admissible response.
        # A failed read or local computation is a terminal observation.
        envelope_json = encode({
            "operation": operation,
            **({} if scope is None else {"scope": {k: v for k, v in scope.items() if k != "origin"}}),
            "status": "effect_unknown" if binding["effect"] in EFFECTS else "failed",
            "error": "CAT Cafe did not return an admissible observation",
            **({"uninterpretable_envelope_json": envelope_json}
               if envelope_json is not None else {})})
    return envelope_json


def dispatch_cat_cafe(path, revision, oid, skill_dir, authorization=None):
    path = str(Path(_fspath_name(path, "run path is empty")).absolute())
    validate_utf8_name(oid, "invalid occurrence identity")
    view = stored(path)
    validate_utf8_name(view.get("run"), "durable run dispatch requires a nonblank run identity")
    require(type(revision) is int and view["revision"] == revision,
            "stale revision; inspect and reconcile")
    require(view["status"] not in ("faulted", "observation_pending", "disputed"),
            "run cannot admit new claims; inspect and resolve the admission barrier")
    item = next((i for i in view["ready"] if i["id"] == oid), None)
    require(item is not None and cat_request(item["request"]),
            "CAT Cafe obligation is not ready")
    module = load_cat_cafe(skill_dir)
    has_explicit = any(
        cat_request(other["request"]) and "scope" in other["request"]
        for other in (*view["ready"], *view["claimed"])
    )
    prepared, client, binding = prepare_cat_cafe(
        module, view["run"], oid, item["request"], authorization,
        cat_scopes=view["cat_scopes"], has_explicit_scope=has_explicit,
    )
    stored(path, {"op": "claim", "id": oid, "binding": binding}, revision,
           expected_run=view["run"])
    # No transaction is held across the call; the claim is already durable.
    envelope_json = invoke_cat_cafe(module, item["request"], prepared, client, binding)
    observation = {"op": "cat-observe", "run": view["run"], "id": oid,
                   "envelope_json": envelope_json,
                   "receipt": "cat-cafe-response:" + digest(envelope_json)}
    try:
        return stored(path, observation, correlated=True, cat_module=module)
    except Exception as exc:
        # The operation must not be repeated merely because recording failed.
        return {"status": "observation_not_committed", "observation": observation,
                "message": safe_error_text(exc)}


def simulate(program, trace, run=None, cat_module=None):
    """Offline: no network or credentials. CAT Cafe observations are
    interpreted by the CAT Cafe skill (cat_module, or the one installed
    beside this skill), as in a durable run."""
    require(type(trace) is list, "trace must be a JSON array of operations")
    cat_module = _snapshot_cat_module(cat_module)
    db = sqlite3.connect(":memory:")
    try:
        initialize_db(db, Machine(program, run))
        view = execute_db(db)
        for operation in trace:
            require(_exact_dict(operation), "operation must be an object")
            view = execute_db(db, operation, view["revision"], cat_module=cat_module)
            require(view.get("status") != "observation_retained",
                    f"simulation assimilation failed: {view.get('message')}")
        return view
    finally:
        db.close()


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
            _fspath_name(args.cat_cafe_dir, "--cat-cafe-dir is empty")
        if args.command == "validate":
            machine = Machine(read(args.program))
            result = {"status": "structurally_valid", "program": digest(machine.program),
                      "kernel": VERSION, "assurance": "SDK shape and ownership; not a proof"}
        elif args.command in ("simulate", "verify"):
            result = simulate(read(args.program), read(args.trace), cat_module=args.cat_cafe_dir)
            if args.command == "verify":
                require(conforms(result, read(args.expected)), "trace expectation mismatch")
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
            if args.out is not None:
                _fspath_name(args.out, "--out is empty")
            result = show(args.run, args.id, args.receipt)
            if args.out is not None:
                result = write_private(args.out, result)
        elif args.command == "cat-cafe":
            if args.authorization is not None:
                _fspath_name(args.authorization, "--authorization is empty")
                authorization = external_json(Path(args.authorization).read_text(encoding="utf-8"),
                                              max_depth=MAX_NESTING + 1)
                require(type(authorization) is dict, "authorization must be an object")
                if set(authorization) == AUTH_FIELDS:
                    admit_authorization(authorization)
                else:
                    require_admitted(authorization, allow_float=True)
            else:
                authorization = None
            result = dispatch_cat_cafe(args.run, args.revision, args.id,
                                       args.cat_cafe_dir, authorization)
        else:
            # Require an object even if JSON is null, so it cannot become inspect.
            operation = read(args.operation)
            require(type(operation) is dict, "operation must be an object")
            result = stored(args.run, operation, args.revision, cat_module=args.cat_cafe_dir)
        code = 1 if result.get("status") in ("observation_not_committed", "observation_retained") else 0
    except Exception as exc:
        result, code = {"status": "error", "message": safe_error_text(exc)}, 1
    # Only an uncommitted observation exists nowhere else: a lost result of
    # any other command is recovered by inspecting the run.
    return emit(encode(result), code, keep=result.get("status") == "observation_not_committed")


def emit(text, code, keep=False):
    """Write the result; the exit status reflects the operation, not delivery
    (settle_streams keeps interpreter exit from replacing it)."""
    try:
        encoding = getattr(sys.stdout, "encoding", None)
        if encoding is not None and encoding != "":
            if type(encoding) is not str:
                raise ValueError(f"stdout encoding {encoding!r} is not UTF-8")
            line = text + "\n"
            try:
                if line.encode(encoding, "strict") != line.encode("utf-8"):
                    raise ValueError(f"stdout encoding {encoding!r} is not UTF-8")
            except LookupError as exc:
                raise ValueError(f"stdout encoding {encoding!r} is not UTF-8") from exc
        print(text)
        sys.stdout.flush()
    except (OSError, ValueError, AttributeError):
        # A closed pipe (or no stdout at all): the operation's outcome stands.
        # With stderr closed (None), print(file=None) would write to stdout.
        if sys.stderr is not None:
            with contextlib.suppress(OSError, ValueError, AttributeError):
                if keep:
                    print("result could not be written to stdout; it follows:", file=sys.stderr)
                    print(text, file=sys.stderr)
                else:
                    print("result could not be written to stdout; inspect the run", file=sys.stderr)
                sys.stderr.flush()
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
