#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Bounded CAT Cafe domain operations, shared by CLI and Gamelan."""
import argparse
import base64
import contextlib
import copy
import importlib.util
from fractions import Fraction
import hashlib
import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import socket
import ssl
import sys
from dataclasses import dataclass, field
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_BYTES = 16 * 1024 * 1024
MAX_NESTING = 256
CHUNK = 64 * 1024
JSON_TOKENS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*("?)|[\[\]{}]', re.DOTALL)
SURROGATES = re.compile('\\\\u[dD][89a-fA-F]|[\ud800-\udfff]')
# A remote HTTP error alone does not establish rollback or non-execution.
# Only an established pre-send failure is classified as rejected.


class ContractError(ValueError):
    pass


class RemoteError(Exception):
    pass


class NotSent(RemoteError):
    """No request bytes reached the server: the connection was never established."""


def safe_error_text(value):
    return str(value).encode("utf-8", "backslashreplace").decode("utf-8")


def check_nesting(text, limit=MAX_NESTING):
    """Enforce an iterative JSON container nesting bound before C/Python parsing."""
    depth = 0
    for match in JSON_TOKENS.finditer(text):
        token = match.group()
        if token[0] == '"':
            if not match.group(1):
                return
        elif token == "[" or token == "{":
            depth += 1
            if depth > limit:
                raise ContractError(f"JSON nested deeper than {limit} levels")
        elif token == "]" or token == "}":
            depth -= 1


def require_json_value(value, *, max_depth=MAX_NESTING, allow_lexeme=False):
    """Ensure value is a pure JSON tree (string dict keys, lists not tuples,
    finite numbers, valid UTF-8 strings without lone or paired surrogates,
    and bounded nesting checked without recursion)."""
    if type(allow_lexeme) is not bool:
        raise ContractError("allow_lexeme must be a boolean")
    active = set()
    stack = [(value, 0, False)]
    while stack:
        node, depth, leaving = stack.pop()
        if leaving:
            active.remove(node)
            continue
        kind = type(node)
        if node is None or kind is bool or kind is int:
            continue
        if allow_lexeme and kind is NumericLexeme:
            if not _valid_numeric_lexeme_text(node.text):
                raise ValueError("invalid JSON numeric lexeme")
            continue
        if kind is float:
            if not math.isfinite(node):
                raise ValueError("Out of range float values are not JSON compliant")
            continue
        if kind is str:
            node.encode("utf-8")
            continue
        if kind is list:
            next_depth = depth + 1
            if max_depth is not None and next_depth > max_depth:
                raise ContractError(f"JSON nested deeper than {max_depth} levels")
            nid = id(node)
            if nid in active:
                raise ValueError("Circular reference detected")
            active.add(nid)
            stack.append((nid, depth, True))
            for item in node:
                stack.append((item, next_depth, False))
            continue
        if kind is dict:
            next_depth = depth + 1
            if max_depth is not None and next_depth > max_depth:
                raise ContractError(f"JSON nested deeper than {max_depth} levels")
            nid = id(node)
            if nid in active:
                raise ValueError("Circular reference detected")
            active.add(nid)
            stack.append((nid, depth, True))
            for key, item in node.items():
                if type(key) is not str:
                    raise TypeError("JSON object keys must be strings")
                key.encode("utf-8")
                stack.append((item, next_depth, False))
            continue
        raise TypeError(f"Object of type {kind.__name__} is not JSON serializable")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _canonical_with_headroom(value, margin=8):
    """Encode value wrapped in nested dicts so both C and Python recursion stacks
    have headroom for response-envelope encoding on Python 3.10-3.14."""
    wrapped = value
    for _ in range(margin):
        wrapped = {"_": wrapped}
    encoded = canonical(wrapped)
    prefix = '{"_":' * margin
    suffix = "}" * margin
    if encoded.startswith(prefix) and encoded.endswith(suffix):
        return encoded[len(prefix):-len(suffix) if margin else None]
    return canonical(value)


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


def _require_text(value):
    """Admitted strings are Unicode text: unpaired or literal surrogates fail."""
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


def decode(value, *, parse_int=None, parse_float=None, max_depth=MAX_NESTING):
    if type(value) is bytes:
        # JSON is UTF-8: never sniff UTF-16/32 or skip a BOM (Gamelan's rule
        # too; standalone CAT Cafe bounds nesting at MAX_NESTING=256 and
        # Gamelan additionally enforces 128 levels and 640 integer digits).
        value = value.decode("utf-8")
    elif type(value) is bytearray:
        value = bytes(value).decode("utf-8")
    elif type(value) is not str:
        raise TypeError("JSON input must be str, bytes, or bytearray")
    if max_depth is not None:
        check_nesting(value, max_depth)
    def reject_constant(name):
        raise ContractError("nonfinite JSON number")
    def finite(text):
        number = float(text)
        if not math.isfinite(number):
            reject_constant(text)
        return number if parse_float is None else parse_float(text)
    def unique(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ContractError("duplicate JSON member: " + safe_error_text(key))
            result[key] = item
        return result
    decoded = json.loads(value, parse_constant=reject_constant, parse_float=finite,
                         parse_int=parse_int, object_pairs_hook=unique)
    if SURROGATES.search(value):
        _require_text(decoded)
    return decoded


def _probe_json_roundtrip(value, margin=32):
    """Verify value survives canonical encode/decode with real C and Python
    recursion headroom (via nested dict wrappers) and return an unaliased copy."""
    wrapped = value
    for _ in range(margin):
        wrapped = {"_": wrapped}
    decoded = decode(canonical(wrapped), max_depth=None)
    for _ in range(margin):
        decoded = decoded["_"]
    return decoded


def _request_target(path, query):
    return f"{path}?{urlencode(query)}" if query else path


def _check_request_budget(path, query, raw_body):
    target = _request_target(path, query)
    body_len = len(raw_body) if raw_body is not None else 0
    if len(target.encode("utf-8")) + body_len > MAX_BYTES:
        raise ContractError("request exceeds byte budget")
    return target


def body_bytes(body):
    if body is None:
        return None
    raw = canonical(body).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ContractError("request exceeds byte budget")
    return raw


@dataclass(frozen=True)
class Capture:
    raw: bytes
    complete: bool = True
    http_status: int | None = None

    def evidence(self):
        raw = self.raw
        if type(raw) is bytearray:
            raw = bytes(raw)
        elif type(raw) is not bytes:
            raise ContractError("capture payload must be bytes or bytearray")
        complete = self.complete
        http_status = self.http_status
        if type(complete) is not bool:
            raise ContractError("capture complete flag must be a boolean")
        if http_status is not None and type(http_status) is not int:
            raise ContractError("capture http_status must be an integer or null")
        return {"encoding": "base64", "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "complete": complete, "http_status": http_status,
                "body": base64.b64encode(raw).decode("ascii")}


@dataclass(frozen=True)
class Admitted:
    # Supported callers cannot change the planned operation between
    # authorization and send. This is not a sandbox against Python code.
    snapshot: str


@dataclass(frozen=True)
class Operation:
    path: str
    fields: str = ""
    query: str = ""
    method: str = "GET"
    effect: str = "read"
    body: bool = False
    global_route: bool = False
    required: str = ""  # required query parameters
    collection: str = ""  # array, nullable_array, or a named array field

    def schema(self):
        properties = {}
        for name in self.fields.split():
            properties[name] = {"type": "string", "minLength": 1}
        for name in self.query.split():
            properties[name] = ({"type": "integer", "minimum": 0}
                                if name in {"limit", "offset"}
                                else {"type": "string", "minLength": 1}
                                if name in self.required.split()
                                else {"type": "string"})
        required = self.fields.split() + self.required.split()
        if self.body:
            properties["body"] = {"type": "object"}
            required.append("body")
        return {"type": "object", "properties": properties,
                "required": required, "additionalProperties": False}


OPERATIONS = {
    "server.info": Operation("/api/info", global_route=True),
    "projects.list": Operation("/api/projects", global_route=True, collection="array"),
    "traces.search": Operation("/traces", query="start end limit cursor service_name service_namespace"),
    "traces.get": Operation("/traces/{trace_id}/tree", "trace_id"),
    "traces.node": Operation("/traces/{trace_id}/nodes/{node_id}", "trace_id node_id"),
    "scores.list": Operation("/traces/{trace_id}/scores", "trace_id", "limit", collection="array"),
    "scores.record": Operation("/scores", method="POST", effect="write", body=True),
    "evaluators.kinds": Operation("/api/evaluator-kinds", global_route=True),
    "evaluators.list": Operation("/evaluator-templates", collection="nullable_array"),
    "evaluators.get": Operation("/evaluator-templates/{template_id}", "template_id"),
    "evaluators.test": Operation("/evaluator-templates/test", method="POST", effect="paid_or_compute", body=True),
    "evaluators.publish": Operation("/evaluator-templates", method="POST", effect="write", body=True),
    "evaluators.revise": Operation("/evaluator-templates/{template_id}", "template_id", method="PUT", effect="write", body=True),
    "jobs.submit": Operation("/eval-jobs", method="POST", effect="paid_or_compute", body=True),
    "jobs.get": Operation("/eval-jobs/{job_id}", "job_id"),
    "jobs.list": Operation("/traces/{trace_id}/eval-jobs", "trace_id", "limit", collection="array"),
    "jobs.replay": Operation("/eval-jobs/{job_id}/replay", "job_id", method="POST", effect="paid_or_compute"),
    "datasets.list": Operation("/datasets", collection="array"),
    "datasets.get": Operation("/datasets/{dataset_id}", "dataset_id"),
    "datasets.examples": Operation("/datasets/{dataset_id}/examples", "dataset_id", "limit offset", collection="array"),
    "datasets.import": Operation("/datasets/import", method="POST", effect="write", body=True),
    "datasets.add": Operation("/datasets/{dataset_id}/examples", "dataset_id", method="POST", effect="write", body=True),
    "experiments.list": Operation("/experiments", collection="experiments"),
    "experiments.get": Operation("/experiments/{experiment_id}", "experiment_id"),
    "experiments.runs": Operation("/experiments/{experiment_id}/runs", "experiment_id", collection="runs"),
    "experiments.evaluations": Operation("/experiments/{experiment_id}/runs/{run_id}/evaluations", "experiment_id run_id", collection="nullable_array"),
    "experiments.compare": Operation("/experiments/compare", query="experiment_a experiment_b", required="experiment_a experiment_b"),
    "rules.list": Operation("/online-eval-rules", collection="array"),
    "rules.get": Operation("/online-eval-rules/{rule_id}", "rule_id"),
    "rules.create": Operation("/online-eval-rules", method="POST", effect="ongoing", body=True),
    "rules.update": Operation("/online-eval-rules/{rule_id}", "rule_id", method="PATCH", effect="ongoing", body=True),
    "rules.preview": Operation("/online-eval-rules/{rule_id}/backfill", "rule_id", method="POST", body=True),
    "rules.backfill": Operation("/online-eval-rules/{rule_id}/backfill", "rule_id", method="POST", effect="paid_or_compute", body=True),
}
MEASUREMENT = {
    "type": "object",
    "properties": {
        "status": {"enum": ["observed", "missing", "inconclusive", "failed", "withheld"]},
        "measurement_id": {"type": "string", "minLength": 1},
        "score": {"type": "string", "minLength": 1},
    },
    "required": ["status"], "additionalProperties": False,
}
LOCAL = {
    "compare.paired": {
        "type": "object",
        "properties": {
            "measurement_id": {"type": "string", "minLength": 1},
            "direction": {"enum": ["higher", "lower"]},
            "cases": {"type": "array", "items": {
                "type": "object",
                "properties": {"id": {"type": "string", "minLength": 1},
                               "baseline": MEASUREMENT, "candidate": MEASUREMENT},
                "required": ["id", "baseline", "candidate"],
                "additionalProperties": False,
            }},
        },
        "required": ["measurement_id", "direction", "cases"],
        "additionalProperties": False,
    },
    "datasets.fingerprint": {"type": "object", "properties": {"examples": {"type": "array", "items": {"type": "object"}}}, "required": ["examples"], "additionalProperties": False},
    "calibrate.binary": {"type": "object", "properties": {"cases": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string", "minLength": 1}, "reference": {"enum": ["pass", "fail"]}, "candidate": {"enum": ["pass", "fail", "inconclusive"]}}, "required": ["id", "reference", "candidate"], "additionalProperties": False}}}, "required": ["cases"], "additionalProperties": False},
}


# The operations whose responses carry the job's evaluator revision: the
# only ones taking expected_revision_id.
REVISION_POSTCONDITION = frozenset({"jobs.submit", "jobs.get"})


def _operation_name(name):
    return str.__str__(name) if issubclass(type(name), str) else None


def describe(name):
    name = _operation_name(name)
    if name is None:
        raise ContractError("unknown operation")
    if name in LOCAL:
        return {"operation": name, "effect": "local", "arguments": copy.deepcopy(LOCAL[name])}
    if name not in OPERATIONS:
        raise ContractError("unknown operation")
    op = OPERATIONS[name]
    schema = op.schema()
    if name in REVISION_POSTCONDITION:
        # Client-side postcondition, not a server-side revision selector.
        schema["properties"]["expected_revision_id"] = {"type": "string", "minLength": 1}
    return {"operation": name, "effect": op.effect, "arguments": schema}


def validate(value, schema):
    if "enum" in schema and not any(type(value) is type(opt) and value == opt for opt in schema["enum"]):
        raise ContractError("unexpected enum value")
    kind = schema.get("type")
    if kind == "object":
        if not _exact_dict(value):
            raise ContractError("expected object")
        props = schema.get("properties", {})
        if any(k not in value for k in schema.get("required", [])):
            raise ContractError("missing required argument")
        if schema.get("additionalProperties") is False and value.keys() - props.keys():
            raise ContractError("unknown argument")
        for key, item in value.items():
            if key in props:
                validate(item, props[key])
    elif kind == "array":
        if type(value) is not list:
            raise ContractError("expected array")
        for item in value:
            validate(item, schema["items"])
    elif kind == "string":
        if type(value) is not str or len(value) < schema.get("minLength", 0):
            raise ContractError("expected string")
        if not _is_utf8_str(value):
            raise ContractError("arguments must be valid Unicode text")
    elif kind == "integer":
        if type(value) is not int or value < schema.get("minimum", 0):
            raise ContractError("expected nonnegative integer")


def segment(value):
    if type(value) is not str or not value.strip() or value in {".", ".."} or any(c in value for c in "/\\\r\n"):
        raise ContractError("invalid path segment")
    try:
        return quote(value, safe="")
    except UnicodeEncodeError as exc:
        raise ContractError("invalid path segment") from exc


class NoRedirect(HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def scope_of(client):
    missing = object()
    url = getattr(client, "url", missing)
    workspace = getattr(client, "workspace", missing)
    project = getattr(client, "project", missing)
    store_id = getattr(client, "store_id", "")
    if type(url) is not str or type(workspace) is not str or type(project) is not str:
        raise ContractError("invalid client scope")
    if type(store_id) is not str:
        raise ContractError("invalid store identity in scope")
    origin = url[:-1] if url.endswith("/") else url
    scope = {"origin": origin, "workspace": workspace, "project": project}
    if store_id:
        scope["store_id"] = store_id
    return scope


_LOCAL_MANAGER = None


def local_manager():
    """The local server manager, loaded once per process (each client and
    request uses it)."""
    global _LOCAL_MANAGER
    if _LOCAL_MANAGER is None:
        path = Path(__file__).resolve().with_name("server.py")
        spec = importlib.util.spec_from_file_location("_cat_cafe_local_manager", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LOCAL_MANAGER = module
    return _LOCAL_MANAGER


def loopback_host(host):
    """Whether an accepted origin host names this machine's loopback, for the
    proxy bypass. Origin validation refuses the literal spellings this would
    not recognize (IPv4-mapped, non-canonical numeric, trailing dot); a DNS
    name that merely resolves to loopback is not loopback here."""
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class Client:
    url: str
    workspace: str
    project: str
    token: str = field(default="", repr=False)
    timeout: float = 30
    managed_data: str = ""
    store_id: str = ""

    def __post_init__(self):
        # urlsplit normalizes away certain controls, while urllib sends
        # the original URL. Reject ambiguous spellings before parsing.
        if type(self.url) is not str or any(
                ord(ch) <= 0x20 or ord(ch) == 0x7f or ch.isspace() for ch in self.url):
            raise ContractError("CAT_CAFE_URL must not contain whitespace or controls")
        try:
            u = urlsplit(self.url)
        except ValueError as exc:
            raise ContractError("CAT_CAFE_URL must be an HTTP(S) origin") from exc
        if (u.scheme not in {"http", "https"} or not u.hostname or
                u.username is not None or u.password is not None or
                u.query or u.fragment or u.path not in {"", "/"}):
            raise ContractError("CAT_CAFE_URL must be an HTTP(S) origin")
        try:
            # urlsplit defers port parsing, and an unencodable host fails at
            # name lookup: both are local errors, never ambiguous effects.
            if u.port == 0:
                raise ValueError("port must be nonzero")
            ascii_host = u.hostname.encode("idna").decode("ascii")
        except ValueError as exc:
            raise ContractError("CAT_CAFE_URL must be an HTTP(S) origin") from exc
        if not u.hostname.isascii():
            # Through a proxy the whole URL is the ASCII request line, so a
            # Unicode host fails before connecting. Require the IDNA form
            # rather than rewriting the origin that grants must name.
            raise ContractError("CAT_CAFE_URL host must use its ASCII (IDNA) form: " + ascii_host)
        if not self.url.startswith(u.scheme + "://"):
            # urlsplit lowercases the scheme; the origin identity keeps the
            # original spelling, so require the canonical one.
            raise ContractError("CAT_CAFE_URL scheme must be lowercase http or https")
        if self.url not in (u.scheme + "://" + u.netloc, u.scheme + "://" + u.netloc + "/"):
            raise ContractError("CAT_CAFE_URL must be an unambiguous origin without query or fragment")
        host = u.hostname
        # Accept DNS names and literal IP addresses, not percent escapes,
        # backslashes, or other characters with conflicting URL semantics.
        try:
            if ":" in host:
                if "%" in host or not u.netloc.startswith("["):
                    raise ValueError("ambiguous IPv6 literal")
                addr = ipaddress.IPv6Address(host)
                if addr.ipv4_mapped is not None:
                    # A second spelling of an IPv4 origin (and not loopback
                    # to ipaddress before Python 3.13): one spelling only.
                    raise ValueError("IPv4-mapped IPv6 literal")
                if addr.is_unspecified:
                    raise ValueError("unspecified IPv6 literal")
            else:
                # One spelling per origin, and every accepted loopback host
                # recognized as loopback (proxy bypass): a trailing dot leaves
                # an empty label, which fails the label check below, and a
                # numeric host must be a canonical dotted-quad literal.
                labels = host.split(".")
                if all(re.fullmatch(r"[0-9]+|0[xX][0-9a-fA-F]*", label) for label in labels):
                    if ipaddress.IPv4Address(host).is_unspecified:
                        raise ValueError("unspecified IPv4 literal")
                # Underscores are valid in DNS names and common in container
                # service names (cat_cafe); urllib and resolvers accept them.
                if any(not re.fullmatch(r"[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?", label)
                       for label in labels) or len(host.rstrip(".")) > 253 or host.endswith(".."):
                    raise ValueError("invalid hostname")
            # Validate the original authority spelling; use it unchanged
            # in the request and in every scope/authorization identity.
            authority = r"\[[0-9A-Fa-f:.]+\]" if ":" in host else r"[A-Za-z0-9_.-]+"
            if not re.fullmatch(authority + r"(?::[0-9]+)?", u.netloc):
                raise ValueError("invalid authority")
        except ValueError as exc:
            raise ContractError("CAT_CAFE_URL must have an unambiguous ASCII authority") from exc
        # One spelling per origin: the authority exactly as it serializes
        # (lowercase host, compressed IPv6, a decimal port without leading
        # zeros, the scheme's default port omitted).
        canonical = "[" + ipaddress.IPv6Address(host).compressed + "]" if ":" in host else host
        if u.port is not None and u.port != {"http": 80, "https": 443}[u.scheme]:
            canonical += f":{u.port}"
        if u.netloc != canonical:
            raise ContractError(f"CAT_CAFE_URL must spell its origin canonically: {u.scheme}://{canonical}")
        if type(self.token) is not str or any(not 0x21 <= ord(c) <= 0x7e for c in self.token):
            raise ContractError("CAT_CAFE_TOKEN must be visible ASCII without whitespace")
        if self.token and u.scheme != "https":
            raise ContractError("bearer credentials require HTTPS")
        # Header values are validated here, not by http.client mid-request,
        # so a malformed credential is a local rejection rather than an
        # apparently ambiguous effect. Check printable ASCII before segment()
        # so lone UTF-16 surrogates (e.g. surrogateescape env vars) raise
        # ContractError rather than bare UnicodeEncodeError.
        for label, value in (("CAT_CAFE_WORKSPACE", self.workspace),
                             ("CAT_CAFE_PROJECT", self.project)):
            # Printable ASCII without edge whitespace: headers (Latin-1,
            # trimmed) and the path (UTF-8) must name the same scope.
            if (type(value) is not str or any(not 0x20 <= ord(c) <= 0x7e for c in value) or
                    value != value.strip()):
                raise ContractError(label + " must be printable ASCII without leading or trailing spaces")
        segment(self.workspace)
        segment(self.project)
        if type(self.timeout) not in (int, float) or not 0 < self.timeout <= 120:
            raise ContractError("timeout must be in (0, 120] seconds")
        if type(self.managed_data) is not str or type(self.store_id) is not str:
            raise ContractError("managed data directory and store identity must be strings")
        if bool(self.managed_data) != bool(self.store_id):
            raise ContractError("managed data directory and store identity must be bound together")
        if self.managed_data:
            # Preliminary identity check, before a claim is admitted.
            # Realization rechecks under its own shared lifetime lease. Any
            # failure here is local: nothing has been sent.
            try:
                with local_manager().managed_access(self.managed_data, self.url, self.store_id):
                    pass
            except Exception as exc:
                raise ContractError("managed source not established: " + str(exc)) from exc

    @classmethod
    def from_env(cls):
        try:
            raw_timeout = os.getenv("CAT_CAFE_HTTP_TIMEOUT", "30")
            try:
                timeout = float(raw_timeout)
            except ValueError as exc:
                raise ContractError("CAT_CAFE_HTTP_TIMEOUT must be a number in (0, 120] seconds") from exc
            return cls(os.environ["CAT_CAFE_URL"], os.environ["CAT_CAFE_WORKSPACE"],
                       os.environ["CAT_CAFE_PROJECT"], os.getenv("CAT_CAFE_TOKEN", ""),
                       timeout,
                       os.getenv("CAT_CAFE_MANAGED_DATA", ""), os.getenv("CAT_CAFE_STORE_ID", ""))
        except KeyError as exc:
            raise ContractError("explicit CAT_CAFE_URL, CAT_CAFE_WORKSPACE and CAT_CAFE_PROJECT required") from exc

    def request(self, method, path, query, body):
        if not self.managed_data:
            return self._request(method, path, query, body)
        with contextlib.ExitStack() as stack:
            try:
                stack.enter_context(local_manager().managed_access(self.managed_data, self.url, self.store_id))
            except Exception as exc:
                # Every failure here precedes the request, whatever its type:
                # non-execution is established, never an ambiguous effect.
                raise NotSent("managed source not established: " + str(exc)) from exc
            # Shared locks permit overlapping domain requests, including
            # mutations. Only cooperating lifecycle changes must wait, and a
            # waiting change holds the gate, so later requests queue behind it.
            return self._request(method, path, query, body)

    def _request(self, method, path, query, body):
        headers = {"Accept": "application/json", "x-cat-cafe-workspace": self.workspace,
                   "x-cat-cafe-project": self.project}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        data = body_bytes(body)
        target = _check_request_budget(path, query, data)
        if data is not None:
            headers["Content-Type"] = "application/json"
        url = self.url.rstrip("/") + target
        def capture(response, status):
            # Read in chunks so a body interrupted by a timeout or reset keeps
            # the bytes already received. read1 returns what has arrived;
            # read(n) can buffer a partial chunk internally and lose it when
            # a stalled server times out.
            read = getattr(response, "read1", None) or response.read
            chunks, size = [], 0
            try:
                while size <= MAX_BYTES:
                    chunk = read(min(CHUNK, MAX_BYTES + 1 - size))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    size += len(chunk)
                raw = b"".join(chunks)
                remaining = getattr(response, "length", None)
                complete = len(raw) <= MAX_BYTES and not (
                    type(remaining) is int and remaining > 0)
                return Capture(raw[:MAX_BYTES], complete, status)
            except http.client.IncompleteRead as exc:
                return Capture((b"".join(chunks) + exc.partial)[:MAX_BYTES], False, status)
            except (OSError, ValueError, http.client.HTTPException):
                return Capture(b"".join(chunks)[:MAX_BYTES], False, status)
        try:
            handlers = [NoRedirect()]
            if loopback_host(urlsplit(self.url).hostname):
                handlers.append(ProxyHandler({}))
            with build_opener(*handlers).open(Request(url, data=data, headers=headers, method=method),
                                                 timeout=self.timeout) as response:
                return capture(response, getattr(response, "status", None))
        except HTTPError as exc:
            with exc:
                return capture(exc, exc.code)
        except http.client.IncompleteRead as exc:
            return Capture(exc.partial[:MAX_BYTES], False)
        except URLError as exc:
            # Refusal, name resolution and certificate verification all
            # precede the request line: nothing reached the server.
            if isinstance(exc.reason, (ConnectionRefusedError, socket.gaierror,
                                       ssl.SSLCertVerificationError)):
                raise NotSent("connection was not established") from exc
            raise RemoteError("transport or response decoding failed") from exc
        except (OSError, ValueError, http.client.HTTPException) as exc:
            raise RemoteError("transport or response decoding failed") from exc


def decimal_score(text):
    # Bound both the literal and exponent before constructing the rational.
    if (type(text) is not str or len(text) > 128 or not re.fullmatch(
            r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?", text)):
        raise ContractError("score must be a bounded decimal string")
    return Fraction(text)


INTERPRETATION_CONTRACT = "cat-cafe.observation/v19"
MEASUREMENT_OPERATIONS = frozenset({"jobs.get", "jobs.submit", "jobs.replay", "evaluators.test"})
# Statuses interpret() derives from a response: coverage, job progress and
# measurement. Each is a claim about that response and is checked against it.
INTERPRETED = frozenset({"ok", "partial", "pending", "unverified_measurement",
                         "inconclusive", "measurement_failed"})


_JSON_NUMBER_RE = re.compile(r"\A-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z", re.ASCII)


def _valid_numeric_lexeme_text(text):
    if type(text) is not str or _JSON_NUMBER_RE.fullmatch(text) is None:
        return False
    if "." in text or "e" in text or "E" in text:
        return math.isfinite(float(text))
    return True


@dataclass(frozen=True)
class NumericLexeme:
    text: str

    def __post_init__(self):
        if not _valid_numeric_lexeme_text(self.text):
            raise ValueError("invalid JSON numeric lexeme")

    def __bool__(self):
        # Match decode()'s int/binary64 truthiness (0, -0, 0.0, -0.0, 0e0, and
        # binary64-underflowing decimals like 1e-325 are falsy; all other JSON
        # numbers are truthy, without hitting sys.int_max_str_digits).
        if not _valid_numeric_lexeme_text(self.text):
            raise ValueError("invalid JSON numeric lexeme")
        return float(self.text) != 0.0


def _require_projection_json(value, *, allow_lexeme=False):
    try:
        require_json_value(value, allow_lexeme=allow_lexeme)
    except UnicodeEncodeError as exc:
        raise ContractError("invalid UTF-16 surrogate in JSON string") from exc
    except ContractError:
        raise
    except (ValueError, TypeError) as exc:
        raise ContractError(safe_error_text(exc)) from exc


def measurement_projection(name, value, capture):
    """Typed, unadjudicated scores from a completed native evaluator response.

    Retain original numeric kind and text. A string spelling a number is
    not a numeric measurement. No claim of property adequacy is made.
    """
    name = _operation_name(name)
    if name not in MEASUREMENT_OPERATIONS:
        return None
    if capture is not None:
        if type(capture) is not Capture:
            raise ContractError("measurement capture must be a Capture with byte payload")
        raw_obj = capture.raw
        if type(raw_obj) not in (bytes, bytearray):
            raise ContractError("measurement capture must be a Capture with byte payload")
        if capture.complete is not True:
            raise ContractError("measurement capture is incomplete")
        if type(capture.http_status) is not int or not 200 <= capture.http_status < 300:
            raise ContractError("measurement capture requires a 2xx HTTP status")
        source = "capture"
        raw = bytes(raw_obj) if type(raw_obj) is bytearray else raw_obj
    else:
        source = "normalized"
        _require_projection_json(value)
        try:
            raw = _canonical_with_headroom(value)
        except ContractError:
            raise
        except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
            raise ContractError(safe_error_text(exc)) from exc
    # Reuse decode()'s strict UTF-8, duplicate-member (with surrogate escaping),
    # and finite binary64 rules while keeping original numeric lexemes.
    try:
        exact = decode(raw, parse_int=NumericLexeme, parse_float=NumericLexeme)
    except UnicodeEncodeError as exc:
        raise ContractError(safe_error_text(exc)) from exc
    if not isinstance(exact, dict):
        raise ContractError("measurement response must be a JSON object")
    _require_projection_json(exact, allow_lexeme=True)
    if name.startswith("jobs.") and exact.get("status") != "completed":
        return None
    if name == "evaluators.test" and exact.get("error"):
        return None
    projection = {"contract": INTERPRETATION_CONTRACT, "source": source,
                  "metrics": {}, "issues": []}
    if capture is not None:
        projection["capture_sha256"] = hashlib.sha256(raw).hexdigest()
    for key in ("id", "trace_id", "span_id", "evaluator_template_id", "revision_id"):
        if isinstance(exact.get(key), str):
            projection[key] = exact[key]
    rows = exact.get("scores")
    if rows is None:
        rows = []
    if type(rows) is not list:
        raise ContractError("scores must be an array or null")
    unidentified = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get("metric_name"), str) or not row["metric_name"].strip():
            projection["issues"].append(f"score {index} lacks metric identity")
            unidentified += 1
            continue
        metric = row["metric_name"]
        if metric in projection["metrics"]:
            projection["metrics"][metric] = {"status": "invalid", "reason": "duplicate metric identity"}
            continue
        kind = row.get("score_type")
        record = {"status": "invalid"}
        if isinstance(kind, str):
            record["score_type"] = kind
        if isinstance(row.get("score_id"), str):
            record["score_id"] = row["score_id"]
        score = row.get("score")
        if kind == "categorical":
            if isinstance(row.get("label"), str) and bool(row["label"].strip()) and score is None:
                record.update(status="categorical", label=row["label"])
            else:
                record["reason"] = "invalid categorical score"
        elif kind not in ("binary", "continuous"):
            record["reason"] = "unknown score type"
        elif score is None:
            record["status"] = "missing"
        elif type(score) is not NumericLexeme:
            record["reason"] = "score is not a JSON number"
        else:
            try:
                numeric = decimal_score(score.text)
                if kind == "binary" and numeric not in (0, 1):
                    raise ContractError("binary score is not zero or one")
                record.update(status="numeric", value={"kind": "decimal", "text": score.text})
            except ContractError as exc:
                record["reason"] = str(exc)
        projection["metrics"][metric] = record
    projection["coverage"] = {"rows": len(rows), "unidentified_rows": unidentified,
                              "duplicate_rows": len(rows) - unidentified - len(projection["metrics"])}
    return measurement_coverage(projection)


def measurement_coverage(projection):
    copied = copy.deepcopy(projection)
    counts = {k: 0 for k in ("numeric", "categorical", "missing", "invalid", "withheld")}
    for record in copied["metrics"].values():
        counts[record["status"]] += 1
    copied["coverage"] = {**copied["coverage"],
                          "distinct_metrics": len(copied["metrics"]), "counts": counts}
    return copied


def select_measurements(projection, withheld):
    """Explicit selection over a complete canonical interpretation."""
    if type(withheld) is not dict:
        raise ContractError("measurement_withhold must map metric names to reasons")
    updates = {}
    for metric, reason in withheld.items():
        if type(metric) is not str:
            raise ContractError("withholding requires an observed value and nonblank reason")
        record = projection["metrics"].get(metric)
        if (record is None or record["status"] not in ("numeric", "categorical") or
                type(reason) is not str or not reason.strip()):
            raise ContractError("withholding requires an observed value and nonblank reason")
        try:
            reason.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ContractError("withholding reason must be valid Unicode text") from exc
        updates[metric] = {
            **{k: record[k] for k in ("score_type", "score_id") if k in record},
            "status": "withheld", "original_status": record["status"], "reason": reason,
        }
    return measurement_coverage({**projection, "metrics": {**projection["metrics"], **updates}})


def verify_capture(capture, *, expected_data=None, check_data=False):
    """Single owner of HTTP capture admissibility for acquired and attested envelopes.

    Returns (Capture, decoded_value, None) on success, or (None, None, reason).
    """
    if type(check_data) is not bool:
        raise ContractError("check_data must be a boolean")
    try:
        if not _exact_dict(capture):
            return None, None, "response is not admissible JSON/capture"
        encoding = capture.get("encoding")
        body = capture.get("body")
        sha = capture.get("sha256")
        if type(encoding) is not str or encoding != "base64" or type(body) is not str:
            return None, None, "response is not admissible JSON/capture"
        raw = base64.b64decode(body, validate=True)
        if (type(capture.get("bytes")) is not int or len(raw) != capture["bytes"] or
                type(sha) is not str or hashlib.sha256(raw).hexdigest() != sha):
            return None, None, "response is not admissible JSON/capture"
        code = capture.get("http_status")
        if type(code) is int and not 200 <= code < 300:
            return None, None, f"HTTP {code}"
        if capture.get("complete") is not True:
            return None, None, "incomplete response capture"
        if type(code) is not int:
            return None, None, "response lacks HTTP status"
        value = decode(raw)
        require_json_value(value)
        encoded = _canonical_with_headroom(value)
        encoded.encode("utf-8")
        if check_data:
            require_json_value(expected_data)
            if _canonical_with_headroom(expected_data) != encoded:
                return None, None, "response capture differs from data"
    except (ValueError, TypeError, RecursionError, UnicodeError, KeyError):
        return None, None, "response is not admissible JSON/capture"
    return Capture(raw, True, code), value, None


def admit_measurement(envelope, arguments=None, *, already_interpreted=False, _effect=None):
    """Canonical versioned interpretation of an attributable envelope.

    Capture custody and invocation correlation are checked by the caller.
    A supplied projection is only an assertion of the canonical result;
    never evaluate its arbitrary fields as measurements.
    """
    if type(already_interpreted) is not bool:
        raise ContractError("already_interpreted must be a boolean")
    result = {"contract": INTERPRETATION_CONTRACT}
    if not _exact_dict(envelope):
        return {**result, "status_inconsistent": True,
                "status_reason": "observation envelope must be an object"}
    status = envelope.get("status")
    name = _operation_name(envelope.get("operation"))
    has_data = "data" in envelope
    data_val = envelope.get("data")
    has_capture = "capture" in envelope
    cap_val = envelope.get("capture")
    proposed = "measurement_projection" in envelope
    withholding = "measurement_withhold" in envelope
    known_op = name is not None and (name in OPERATIONS or name in LOCAL)
    eligible = (type(status) is str and status in ("unverified_measurement", "inconclusive") and
                name in MEASUREMENT_OPERATIONS)

    def inconsistent(reason):
        return {**result, "status_inconsistent": True, "status_reason": reason,
                **({"projection_rejected": reason} if proposed or withholding or eligible else {})}

    if type(status) is not str or status not in ATTESTED_STATUSES:
        return inconsistent("unrecognized observation status")
    if not known_op and (not already_interpreted or status not in ("failed", "effect_unknown")):
        return inconsistent("unknown operation")
    if already_interpreted and status == "rejected":
        return inconsistent("acquired response does not establish effect non-execution")
    eff = (_effect if _effect is not None else
           OPERATIONS[name].effect if name in OPERATIONS else
           "local" if name in LOCAL else None)
    if eff is not None:
        if status == "failed" and eff in EFFECTFUL_CLASSES:
            return inconsistent("effectful operation does not report terminal failed")
        if status in ("rejected", "effect_unknown") and eff not in EFFECTFUL_CLASSES:
            return inconsistent(f"read or local operation does not report {status}")
    if status == "rejected" and (has_capture or has_data):
        # rejected establishes that nothing was sent; any response evidence
        # (a capture or response data) contradicts it.
        evidence = "HTTP capture" if has_capture else "response data"
        return inconsistent(f"{evidence} does not establish effect non-execution")

    verified_capture = None
    if status in (*INTERPRETED, "measurement_mismatch"):
        # Transport and operation interpretation must agree. HTTP success
        # is not evidence of complete population coverage. Require data before
        # decoding capture so missing-data outcomes never depend on ambient
        # int_max_str_digits or stack depth.
        if not has_data:
            return inconsistent(f"status {status} is not established by the response")
        if has_capture:
            verified_capture, _, err = verify_capture(
                cap_val,
                expected_data=data_val,
                check_data=True,
            )
            if err is not None:
                return inconsistent("positive status lacks a complete successful capture")
        if verified_capture is None:
            try:
                require_json_value(data_val)
                _canonical_with_headroom(data_val).encode("utf-8")
            except (ValueError, TypeError, RecursionError, UnicodeError):
                return inconsistent("response is not admissible JSON")
        # Every positive status (caller-attested or already_interpreted) must
        # match the status CAT Cafe derives from the response.
        try:
            derived = derive_status(name, data_val, arguments)
        except (KeyError, RemoteError, TypeError, AttributeError):
            derived = None
        if derived != status:
            reason = (f"status {status} is not established by the response ({derived})"
                      if derived else f"status {status} is not established by the response")
            return inconsistent(reason)
    if status == "ok" and name in OPERATIONS and OPERATIONS[name].collection in (
            "array", "nullable_array"):
        # The original data remains untouched. The interpretation establishes
        # the canonical collection value and its source encoding.
        coll = OPERATIONS[name].collection
        if type(data_val) is list:
            result["collection_encoding"] = "array"
        elif data_val is None and coll == "nullable_array":
            result["collection_encoding"] = "null"
        else:
            return inconsistent(f"status {status} is not established by the response")
    if not eligible:
        if proposed or withholding:
            result["projection_rejected"] = "operation or status carries no measurement"
        return result
    try:
        projection = measurement_projection(name, data_val, verified_capture)
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        return inconsistent(safe_error_text(exc)[:256] or type(exc).__name__)
    if projection is None:
        return inconsistent("response does not carry completed measurements")
    try:
        if withholding:
            projection = select_measurements(projection, envelope["measurement_withhold"])
        if proposed:
            proposed_val = envelope["measurement_projection"]
            require_json_value(proposed_val)
            if canonical(proposed_val) != canonical(projection):
                raise ContractError("supplied projection differs from canonical interpretation")
        return {**result, "measurement_projection": projection}
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        return {**result, "projection_rejected": safe_error_text(exc)[:256] or type(exc).__name__}


def format_int(n):
    """Exact base-10 integer formatting independent of sys.get_int_max_str_digits()."""
    if n == 0:
        return "0"
    sign = "-" if n < 0 else ""
    rem = -n if n < 0 else n
    base = 10**18
    parts = []
    while rem >= base:
        rem, chunk = divmod(rem, base)
        parts.append(f"{chunk:018d}")
    parts.append(str(rem))
    return sign + "".join(reversed(parts))


def format_fraction(value):
    num = format_int(value.numerator)
    return num if value.denominator == 1 else f"{num}/{format_int(value.denominator)}"


def paired(args):
    """Compare one attested measurement identity over an explicit population."""
    identity = args["measurement_id"]
    if not identity.strip():
        raise ContractError("measurement identity must not be blank")
    seen, rows, deltas = set(), [], []
    counts = {k: 0 for k in ("better", "worse", "equal", "unavailable", "incomparable")}

    def score(side):
        if side["status"] != "observed":
            if set(side) != {"status"}:
                raise ContractError("unobserved measurement cannot carry a score")
            return None
        if set(side) != {"status", "measurement_id", "score"} or not side["measurement_id"].strip():
            raise ContractError("observed measurement requires identity and score")
        text = side["score"]
        return decimal_score(text)

    for case in args["cases"]:
        cid = case["id"]
        if not cid.strip() or cid in seen:
            raise ContractError("case identities must be nonempty and unique")
        seen.add(cid)
        a, b = case["baseline"], case["candidate"]
        av, bv = score(a), score(b)
        row = {"id": cid, "baseline_status": a["status"], "candidate_status": b["status"]}
        if av is None or bv is None:
            disposition = "unavailable"
        elif a["measurement_id"] != identity or b["measurement_id"] != identity:
            disposition = "incomparable"
        else:
            delta = bv - av
            deltas.append(delta)
            row["delta"] = format_fraction(delta)
            directed = delta if args["direction"] == "higher" else -delta
            disposition = "better" if directed > 0 else "worse" if directed < 0 else "equal"
        row["disposition"] = disposition
        counts[disposition] += 1
        rows.append(row)
    return {"measurement_id": identity, "direction": args["direction"],
            "total": len(seen), "comparable": len(deltas), "counts": counts,
            "mean_delta": format_fraction(sum(deltas, Fraction()) / len(deltas)) if deltas else None,
            "rows": rows, "coverage": "supplied_cases_only", "arithmetic": "exact_rational"}


def local(name, args):
    if name == "compare.paired":
        return paired(args)
    if name == "datasets.fingerprint":
        examples = args["examples"]
        return {"sha256": hashlib.sha256(canonical(examples).encode("utf-8")).hexdigest(),
                "records": len(examples), "coverage": "supplied_examples_only",
                "encoding": "sorted-json-keys-utf8-v1", "order_sensitive": True}
    counts = {k: 0 for k in ("true_pass", "true_fail", "false_pass", "false_fail", "inconclusive")}
    seen = set()
    disagreements = []
    for case in args["cases"]:
        identity = case["id"]
        if not identity.strip() or identity in seen:
            raise ContractError("case identities must be nonempty and unique")
        seen.add(identity)
        ref, result = case["reference"], case["candidate"]
        if result == "inconclusive":
            key = "inconclusive"
        elif ref == result:
            key = "true_" + result
        else:
            key = "false_" + result
        counts[key] += 1
        if key.startswith("false_") or key == "inconclusive":
            disagreements.append({"id": identity, "outcome": key})
    return {"counts": counts, "total": len(seen), "disagreements": disagreements,
            "coverage": "supplied_cases_only"}


def interpret(name, value, arguments=None):
    name = _operation_name(name)
    if name not in OPERATIONS and name not in LOCAL:
        raise RemoteError("unknown operation")
    if arguments is None:
        arguments = {}
    elif not _exact_dict(arguments):
        raise TypeError("arguments must be an object")
    collection = OPERATIONS[name].collection if name in OPERATIONS else ""
    if collection in ("array", "nullable_array"):
        if type(value) is list or (collection == "nullable_array" and value is None):
            return "ok"
        raise RemoteError("unrecognized collection response")
    if collection:
        if _exact_dict(value) and type(value.get(collection)) is list:
            return "ok"
        raise RemoteError("unrecognized wrapped collection response")
    if value is None:
        raise RemoteError("response has no data")
    if name == "traces.get":
        if not _exact_dict(value) or not _is_utf8_str(value.get("trace_id")) or not value["trace_id"].strip():
            raise RemoteError("unrecognized trace response")
        if "trace_id" in arguments and (not _is_utf8_str(arguments["trace_id"]) or value["trace_id"] != arguments["trace_id"]):
            raise RemoteError("trace response identity differs from request")
    if name == "traces.node":
        if (not _exact_dict(value) or not _is_utf8_str(value.get("trace_id")) or
                not value["trace_id"].strip() or not _is_utf8_str(value.get("id")) or not value["id"].strip()):
            raise RemoteError("unrecognized trace node response")
        if "trace_id" in arguments and (not _is_utf8_str(arguments["trace_id"]) or value["trace_id"] != arguments["trace_id"]):
            raise RemoteError("trace response identity differs from request")
        if "node_id" in arguments and (not _is_utf8_str(arguments["node_id"]) or value["id"] != arguments["node_id"]):
            raise RemoteError("node response identity differs from request")
    if name == "traces.search":
        if not _exact_dict(value) or type(value.get("traces")) is not list or type(value.get("has_more")) is not bool:
            raise RemoteError("unrecognized trace search response")
        more = value["has_more"]
        cursor = value.get("next_cursor")
        if (cursor is not None and not _is_utf8_str(cursor)) or more != bool(cursor):
            raise RemoteError("inconsistent trace continuation")
        if any(type(value.get(k, False)) is not bool for k in ("truncated", "incomplete")):
            raise RemoteError("unrecognized coverage flags")
        return "partial" if more or value.get("truncated") or value.get("incomplete") else "ok"
    if name in {"rules.preview", "rules.backfill"}:
        if not _exact_dict(value) or any(type(value.get(k)) is not bool for k in ("complete", "incomplete")):
            raise RemoteError("unrecognized backfill response")
        cursor = value.get("next_cursor")
        if (cursor is not None and not _is_utf8_str(cursor)) or (value["complete"] and bool(cursor)):
            raise RemoteError("inconsistent backfill continuation")
        unreadable = value.get("traces_unreadable")
        if unreadable is not None and (type(unreadable) is not int or unreadable < 0):
            raise RemoteError("unrecognized coverage flags")
        return "partial" if not value["complete"] or value["incomplete"] or bool(unreadable) else "ok"
    if name == "evaluators.test":
        if not _exact_dict(value):
            raise RemoteError("unrecognized evaluator response")
        err_val = value.get("error")
        try:
            require_json_value(err_val, max_depth=MAX_NESTING - 1, allow_lexeme=True)
        except (ContractError, ValueError, TypeError, UnicodeError) as exc:
            raise RemoteError("unrecognized evaluator error") from exc
        if err_val:
            return "measurement_failed"
        scores = value.get("scores")
        if scores is not None and type(scores) is not list:
            raise RemoteError("unrecognized evaluator scores")
        return "unverified_measurement" if scores else "inconclusive"
    if name in {"jobs.submit", "jobs.get", "jobs.replay"}:
        if not _exact_dict(value) or not _is_utf8_str(value.get("id")) or not value["id"].strip():
            raise RemoteError("unrecognized job response")
        if name == "jobs.get" and "job_id" in arguments and (not _is_utf8_str(arguments["job_id"]) or value["id"] != arguments["job_id"]):
            raise RemoteError("job response identity differs from request")
        status = value.get("status")
        if not _is_utf8_str(status):
            raise RemoteError("unrecognized job status")
        if status in {"pending", "running"}:
            return "pending"
        if status == "completed":
            scores = value.get("scores")
            if scores is not None and type(scores) is not list:
                raise RemoteError("unrecognized evaluator scores")
            return "unverified_measurement" if scores else "inconclusive"
        if status in {"failed", "skipped"}:
            return "measurement_failed"
        raise RemoteError("unrecognized job status")
    # Generic operations acknowledge a response, not population coverage.
    if not (_exact_dict(value) or type(value) is list):
        raise RemoteError("unrecognized response shape")
    return "ok"


def _build_remote_plan(name, args, origin, scope):
    """Single canonical builder for remote plans, shared by plan() and authorized()."""
    name = _operation_name(name)
    if name not in OPERATIONS:
        raise ContractError("unknown operation")
    if (not _exact_dict(scope) or "origin" in scope or
            set(scope) not in ({"workspace", "project"}, {"workspace", "project", "store_id"})):
        raise ContractError("invalid operation scope")
    if "store_id" in scope:
        store_id = scope["store_id"]
        if type(store_id) is not str or not store_id.strip():
            raise ContractError("invalid store identity in scope")
        try:
            store_id.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ContractError("invalid store identity in scope") from exc
    if type(origin) is not str or origin != origin.rstrip("/"):
        raise ContractError("CAT_CAFE_URL must be a canonical bare origin")
    Client(url=origin, workspace=scope["workspace"], project=scope["project"])
    contract = describe(name)
    try:
        validate(args, contract["arguments"])
        require_json_value(args)
        canonical(args).encode("utf-8")
    except ContractError:
        raise
    except UnicodeEncodeError as exc:
        raise ContractError("arguments must be valid Unicode text") from exc
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    op = OPERATIONS[name]
    path = op.path.format(**{k: segment(args[k]) for k in op.fields.split()})
    if not op.global_route:
        path = "/api/projects/" + segment(scope["project"]) + path
    query = {k: args[k] for k in op.query.split() if k in args}
    for k in op.required.split():
        if not args[k].strip():
            raise ContractError(f"{k} must be a nonblank string")
    if "expected_revision_id" in args and not args["expected_revision_id"].strip():
        raise ContractError("expected_revision_id must be a nonblank string")
    body = dict(args["body"]) if op.body else None
    if name == "jobs.submit" and any(k.casefold() == "expected_revision_id" for k in body):
        raise ContractError("expected_revision_id is a top-level wrapper postcondition, not a body field")
    if name in {"rules.preview", "rules.backfill"}:
        if (any(k != canonical_key and k.casefold() == canonical_key
                for k in body for canonical_key in ("from", "to", "limit")) or
                type(body.get("from")) is not str or not body["from"].strip() or
                type(body.get("to")) is not str or not body["to"].strip() or
                type(body.get("limit")) is not int or not 1 <= body["limit"] <= 10000):
            raise ContractError("backfill requires explicit from, to and limit (integer 1..10000)")
        forced = name == "rules.preview"
        if (any(k != "dry_run" and k.casefold() == "dry_run" for k in body) or
                ("dry_run" in body and body["dry_run"] is not forced)):
            # Never silently reverse an explicit flag (true would become a
            # real, paid backfill), including case variants matched by Go JSON.
            raise ContractError("rules.preview is always a dry run and rules.backfill never is; "
                                "omit dry_run or choose the operation that matches it")
        body["dry_run"] = forced
    try:
        raw_body = body_bytes(body)
    except RecursionError as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    _check_request_budget(path, query, raw_body)
    return {"operation": name, "effect": op.effect, "method": op.method, "path": path,
            "origin": origin, "query": query, "body": body,
            "scope": dict(scope),
            "effective": {**args, **({"body": body} if op.body else {})}}


def plan(name, args, client=None):
    """Decide everything that does not require I/O. Never contacts the server.

    A ContractError here is a deterministic local rejection: nothing was sent.
    Local operations are computed here because they are pure.
    """
    contract = describe(name)
    name = contract["operation"]
    try:
        validate(args, contract["arguments"])
        require_json_value(args)
        canonical(args).encode("utf-8")
    except ContractError:
        raise
    except UnicodeEncodeError as exc:
        raise ContractError("arguments must be valid Unicode text") from exc
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    if name in LOCAL:
        try:
            planned = {"operation": name, "effect": "local", "data": local(name, args)}
            require_json_value(planned["data"])
            return _probe_json_roundtrip(planned, margin=32)
        except ContractError:
            raise
        except (ValueError, TypeError, RecursionError) as exc:
            raise ContractError("arguments must be canonical JSON") from exc
    if client is None:
        raise ContractError("remote operation requires an explicit client")
    raw_scope = scope_of(client)
    planned = _build_remote_plan(
        name, args, raw_scope["origin"],
        {k: v for k, v in raw_scope.items() if k != "origin"},
    )
    # Establish deterministic body encodability, byte budget, C/Python stack
    # headroom, and unaliased snapshots before the caller claims anything.
    try:
        return _probe_json_roundtrip(planned, margin=32)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc


def _validate_prepared(fixed, *, label="invalid prepared operation"):
    op_name = fixed.get("operation")
    effect = fixed.get("effect")
    if type(op_name) is str and op_name in LOCAL:
        if set(fixed) != {"operation", "effect", "data"} or effect != "local":
            raise ContractError(label)
        require_json_value(fixed["data"])
        return op_name, effect
    expected_keys = {"operation", "effect", "method", "path", "origin",
                     "query", "body", "scope", "effective"}
    if set(fixed) != expected_keys:
        raise ContractError(label)
    rebuilt = _build_remote_plan(op_name, fixed["effective"],
                                 fixed["origin"], fixed["scope"])
    if canonical(rebuilt) != canonical(fixed):
        raise ContractError(f"{label}: does not match canonical plan")
    return op_name, effect


def authorized(prepared, authorize):
    """Return an immutable snapshot of the exact operation admitted by the host.

    The host's authorize(operation, scope, effective) sees the whole scope,
    origin included (scope_of): the target server is part of what it admits."""
    try:
        if not _exact_dict(prepared):
            raise ContractError("invalid prepared operation")
        require_json_value(prepared, max_depth=MAX_NESTING + 8)
        fixed = _probe_json_roundtrip(prepared, margin=24)
        op_name, effect = _validate_prepared(fixed)
        snapshot = canonical(fixed)
        snapshot.encode("utf-8")
        if effect not in {"local", "read"}:
            callback_scope = {"origin": fixed["origin"], **fixed["scope"]}
            scope_snapshot = canonical(callback_scope)
    except ContractError:
        raise
    except UnicodeEncodeError as exc:
        raise ContractError("arguments must be valid Unicode text") from exc
    except (ValueError, TypeError, RecursionError, KeyError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    if effect not in {"local", "read"}:
        if not callable(authorize) or authorize(op_name, callback_scope,
                                                fixed["effective"]) is not True:
            raise ContractError("operation requires explicit effect authorization")
        try:
            require_json_value(callback_scope)
            require_json_value(fixed, max_depth=MAX_NESTING + 8)
            unchanged = (canonical(callback_scope) == scope_snapshot and
                         canonical(fixed) == snapshot)
        except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
            raise ContractError("authorization callback changed admitted operation") from exc
        if not unchanged:
            raise ContractError("authorization callback changed admitted operation")
    return Admitted(snapshot)


def _decode_admitted(admitted):
    snap = admitted.snapshot
    if type(snap) is not str:
        raise ContractError("admitted operation snapshot must be a string")
    try:
        prepared = decode(snap, max_depth=MAX_NESTING + 8)
        if not _exact_dict(prepared):
            raise ContractError("admitted operation must be an object")
        require_json_value(prepared, max_depth=MAX_NESTING + 8)
        _validate_prepared(prepared, label="invalid admitted operation")
        if canonical(prepared) != snap:
            raise ContractError("admitted operation is not valid canonical JSON")
    except ContractError:
        raise
    except (ValueError, TypeError, UnicodeError, RecursionError, KeyError) as exc:
        raise ContractError("admitted operation is not valid canonical JSON") from exc
    return prepared


def _acquire_prepared(prepared, client):
    name = prepared["operation"]
    if prepared["effect"] == "local":
        return {"operation": name, "status": "acquired", "data": prepared["data"]}
    scope = prepared["scope"]
    if client is None or scope_of(client) != {"origin": prepared["origin"], **scope}:
        raise ContractError("client differs from admitted origin or scope")
    read = prepared["effect"] == "read"
    unknown = "failed" if read else "effect_unknown"
    refused = "failed" if read else "rejected"
    envelope = {"operation": name, "scope": scope}
    try:
        received = client.request(prepared["method"], prepared["path"],
                                  prepared["query"], prepared["body"])
    except NotSent as exc:
        return {**envelope, "status": refused, "error": "request not sent: " + safe_error_text(exc)}
    except RemoteError as exc:
        return {**envelope, "status": unknown, "error": safe_error_text(exc)}
    if type(received) is Capture:
        return {**envelope, "status": "acquired", "capture": received.evidence()}
    return {**envelope, "status": "acquired", "data": received}


def acquire(admitted, client):
    """Realize the admitted operation; return bounded evidence before interpretation."""
    if type(admitted) is not Admitted:
        raise ContractError("acquire requires an admitted operation")
    return _acquire_prepared(_decode_admitted(admitted), client)


EFFECTFUL_CLASSES = frozenset({"paid_or_compute", "write", "ongoing"})
VALID_EFFECTS = EFFECTFUL_CLASSES | frozenset({"read", "local"})
ATTESTED_STATUSES = frozenset((*INTERPRETED, "measurement_mismatch", "failed", "rejected", "effect_unknown"))


def _admit_effect(effect, operation=None):
    if type(effect) is not str or effect not in VALID_EFFECTS:
        label = safe_error_text(effect) if type(effect) is str else type(effect).__name__
        raise ContractError(f"unrecognized effect class: {label!r}")
    op_name = _operation_name(operation)
    if op_name is not None:
        expected = (OPERATIONS[op_name].effect if op_name in OPERATIONS
                    else "local" if op_name in LOCAL else None)
        if expected is not None and effect != expected:
            raise ContractError(
                f"effect class {effect!r} differs from catalog effect {expected!r} for {safe_error_text(op_name)!r}")
    return effect


def _unknown_status(effect):
    return "effect_unknown" if _admit_effect(effect) in EFFECTFUL_CLASSES else "failed"


def _inconsistent_reason(decision):
    return decision.get("status_reason", decision.get("projection_rejected", "inconsistent observation"))


def interpret_acquired(envelope, arguments, effect):
    """The standalone CLI and Gamelan use the same response interpretation."""
    _admit_effect(effect)
    if not _exact_dict(envelope):
        raise ContractError("observation envelope must be an object")
    raw_op = envelope.get("operation")
    raw_status = envelope.get("status")
    _admit_effect(effect, raw_op)
    if type(raw_status) is not str or raw_status != "acquired":
        return dict(envelope)
    result = dict(envelope)
    result.pop("error", None)
    unknown = _unknown_status(effect)
    has_cap = "capture" in envelope
    has_data = "data" in envelope
    cap_val = envelope.get("capture")
    data_val = envelope.get("data")
    if has_cap:
        _, value, err = verify_capture(
            cap_val,
            expected_data=data_val,
            check_data=has_data,
        )
        if err is not None:
            return {**result, "status": unknown, "error": err}
    else:
        if not has_data:
            return {**result, "status": unknown, "error": "acquired response has no data"}
        value = data_val
        try:
            require_json_value(value)
            _canonical_with_headroom(value).encode("utf-8")
        except (ValueError, UnicodeError, RecursionError, TypeError):
            return {**result, "status": unknown, "error": "response is not admissible JSON/capture"}
    try:
        status = derive_status(raw_op, value, arguments)
    except (RemoteError, TypeError, AttributeError, KeyError) as exc:
        return {**result, "status": unknown, "error": safe_error_text(exc), "data": value}
    if status == "measurement_mismatch":
        return {**result, "status": status,
                "error": "expected evaluator revision not established", "data": value}
    return {**result, "status": status, "data": value}


def derive_status(name, value, arguments):
    """The status CAT Cafe derives from a response: its interpretation, then
    the expected-revision postcondition (a client-side check, so a response
    otherwise interpretable but for another revision is measurement_mismatch).
    The one derivation for acquired responses and attested envelopes alike."""
    name = _operation_name(name)
    status = interpret(name, value, arguments)
    args = {} if arguments is None else arguments
    if not _exact_dict(args):
        raise TypeError("arguments must be an object")
    if "expected_revision_id" not in args:
        return status
    expected = args["expected_revision_id"]  # null included: present, of another type
    if name not in REVISION_POSTCONDITION or type(expected) is not str or not expected.strip():
        # Arguments claimed by hand need not have met the operation schema.
        raise TypeError("expected_revision_id is a nonblank string postcondition of "
                        "jobs.submit and jobs.get only")
    if not _is_utf8_str(expected):
        raise TypeError("expected_revision_id must be valid Unicode text")
    actual = value.get("revision_id")
    try:
        require_json_value(actual, max_depth=MAX_NESTING - 1, allow_lexeme=True)
    except (ContractError, ValueError, TypeError, UnicodeError) as exc:
        raise RemoteError("invalid revision_id encoding") from exc
    return "measurement_mismatch" if type(actual) is not str or actual != expected else status


def admit_observation(envelope, arguments, effect):
    """Canonical decision for acquired evidence or a caller-attested assertion.

    For acquired captures, retain only a decision to decode the captured
    data, not a second copy of the body. Generic decoding is deterministic.
    """
    _admit_effect(effect)
    if not _exact_dict(envelope):
        return {"contract": INTERPRETATION_CONTRACT, "status_inconsistent": True,
                "status_reason": "observation envelope must be an object"}
    raw_op = envelope.get("operation")
    raw_status = envelope.get("status")
    has_data = "data" in envelope
    _admit_effect(effect, raw_op)
    acquired = type(raw_status) is str and raw_status == "acquired"
    observed = interpret_acquired(envelope, arguments, effect) if acquired else envelope
    decision = admit_measurement(observed, arguments, already_interpreted=acquired, _effect=effect)
    if acquired:
        if decision.get("status_inconsistent"):
            decision["observed_status"] = _unknown_status(effect)
            decision["observed_error"] = _inconsistent_reason(decision)
        else:
            decision["observed_status"] = observed["status"]
            if "error" in observed:
                decision["observed_error"] = observed["error"]
            if "data" in observed and not has_data:
                decision["data_from_capture"] = True
    return decision


def send(admitted, client):
    """Standalone composition: acquire, interpret, and present."""
    if type(admitted) is not Admitted:
        raise ContractError("send requires an admitted operation")
    prepared = _decode_admitted(admitted)
    acquired = _acquire_prepared(prepared, client)
    result = interpret_acquired(acquired, prepared.get("effective", {}), prepared["effect"])
    decision = admit_measurement(result, prepared.get("effective", {}),
                                 already_interpreted=acquired["status"] == "acquired")
    for key in ("measurement_projection", "projection_rejected", "collection_encoding"):
        if key in decision:
            result[key] = decision[key]
    if decision.get("status_inconsistent"):
        result["status"] = _unknown_status(prepared["effect"])
        result["error"] = _inconsistent_reason(decision)
    return result


def execute(name, args, client=None, authorize=None):
    return send(authorized(plan(name, args, client), authorize), client)


class _StrictParser(argparse.ArgumentParser):
    """Disable short-option clustering and option prefix matching."""

    def _get_option_tuples(self, option_string):
        return []


class _StoreOnce(argparse.Action):
    """Reject repeated occurrences of composite JSON argument options."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"argument {option_string}: may not be repeated")
        setattr(namespace, self.dest, values)


def main(argv=None):
    parser = _StrictParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("operation", choices=["list", "describe", *OPERATIONS, *LOCAL])
    parser.add_argument("subject", nargs="?", help="operation for describe")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--args", action=_StoreOnce, help="JSON argument object")
    group.add_argument("--args-file", action=_StoreOnce, help="JSON argument object in a file")
    parser.add_argument("--allow-effect", action="store_true", help="authorize this invocation only")
    ns = parser.parse_args(argv)
    # Only failures before anything executes are local rejections (exit 2).
    try:
        prepared = None
        if ns.operation in ("list", "describe"):
            if ns.operation == "list" and ns.subject is not None:
                raise ContractError("unexpected positional argument")
            if ns.args is not None or ns.args_file is not None or ns.allow_effect:
                raise ContractError(f"flags --args, --args-file, and --allow-effect are not valid for {ns.operation}")
            result = ([describe(name) for name in (*OPERATIONS, *LOCAL)]
                      if ns.operation == "list" else describe(ns.subject))
        else:
            if ns.subject is not None:
                raise ContractError("unexpected positional argument")
            op_effect = describe(ns.operation)["effect"]
            if ns.allow_effect and op_effect in ("local", "read"):
                raise ContractError(f"--allow-effect is not valid for {op_effect} operation {ns.operation}")
            if ns.args_file is not None:
                if not ns.args_file.strip():
                    raise ContractError("--args-file is empty")
                with open(ns.args_file, "rb") as f:
                    raw = f.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise ContractError("argument file exceeds byte budget")
                args = decode(raw)
            else:
                args = decode("{}" if ns.args is None else ns.args)
            client = None if ns.operation in LOCAL else Client.from_env()
            prepared = authorized(plan(ns.operation, args, client), lambda *_: ns.allow_effect)
    except (ContractError, OSError, ValueError, RecursionError) as exc:
        # Nothing executed: exit 2 even if the rejection cannot be written.
        return emit(canonical({"operation": ns.operation, "status": "rejected", "error": safe_error_text(exc)}),
                    2, 2, f"{ns.operation} was rejected before execution; the rejection could not be written")
    if prepared is not None:
        result = send(prepared, client)
    code = 1 if isinstance(result, dict) and result.get("status") in {"failed", "rejected", "effect_unknown", "measurement_failed", "measurement_mismatch"} else 0
    # The operation already ran: never report it as rejected. A lost result
    # exits 1; treat a sent effect as ambiguous.
    try:
        rendered = canonical(result)
    except RecursionError:
        effect = OPERATIONS[ns.operation].effect if ns.operation in OPERATIONS else "local"
        fallback = {
            "operation": ns.operation,
            **({"scope": result["scope"]} if isinstance(result, dict) and "scope" in result else {}),
            "status": _unknown_status(effect),
            "error": "response exceeds JSON encoding recursion limit",
            **({"capture": result["capture"]} if isinstance(result, dict) and "capture" in result else {}),
        }
        if isinstance(result, dict) and isinstance(result.get("data"), dict) and isinstance(result["data"].get("id"), str):
            fallback["id"] = result["data"]["id"]
        rendered = canonical(fallback)
        code = 1
    return emit(rendered, code, 1, f"{ns.operation} ran, but its result could not be written")


def _ascii_json_escape(match):
    cp = ord(match.group(0))
    if cp <= 0xFFFF:
        return f"\\u{cp:04x}"
    cp -= 0x10000
    return f"\\u{0xD800 | (cp >> 10):04x}\\u{0xDC00 | (cp & 0x3FF):04x}"


def ascii_json(text):
    """Escape non-ASCII code points as RFC 8259 \\uXXXX without re-parsing JSON."""
    if text.isascii():
        return text
    return re.sub(r"[^\x00-\x7f]", _ascii_json_escape, text)


def emit(text, code, lost, context):
    """Write one JSON result, returning code, or lost if stdout fails.

    stdout to a pipe is block-buffered: flush here, so a loss is known now;
    settle_streams keeps interpreter exit from replacing the status.
    """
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
    except (OSError, ValueError, AttributeError) as exc:  # closed, or no stdout at all
        # The result may be the only record of an effect (a job ID): keep it
        # on stderr; with stderr closed (None), print(file=None) would write
        # to stdout.
        if sys.stderr is not None:
            header = f"{context}: {exc}; it follows:"
            payload = text
            encoding = getattr(sys.stderr, "encoding", None)
            if encoding is not None and encoding != "":
                try:
                    if type(encoding) is not str:
                        raise ValueError("stderr encoding is not UTF-8")
                    if (header.encode(encoding, "strict") != header.encode("utf-8") or
                            payload.encode(encoding, "strict") != payload.encode("utf-8")):
                        raise ValueError("stderr encoding is not UTF-8")
                except (UnicodeEncodeError, LookupError, ValueError):
                    header = header.encode("ascii", "backslashreplace").decode("ascii")
                    payload = ascii_json(text)
            try:
                print(f"{header}\n{payload}", file=sys.stderr)
                sys.stderr.flush()
            except UnicodeEncodeError:
                with contextlib.suppress(OSError, ValueError, AttributeError):
                    safe_header = header.encode("ascii", "backslashreplace").decode("ascii")
                    print(f"{safe_header}\n{ascii_json(text)}", file=sys.stderr)
                    sys.stderr.flush()
            except (OSError, ValueError, AttributeError):
                pass
        return lost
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
