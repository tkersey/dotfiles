#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Bounded CAT Cafe domain operations, shared by CLI and Gamelan."""
import argparse
import base64
import codecs
import contextlib
import calendar
import copy
import importlib.util
from decimal import Decimal, DecimalException
from fractions import Fraction
import hashlib
import http.client
import ipaddress
import io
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

__all__ = [
    # Constants
    "MAX_BYTES",
    "MAX_NESTING",
    "INTERPRETATION_CONTRACT",
    # Exceptions & Frozen Carrier Types
    "ContractError",
    "ScopeError",
    "RemoteError",
    "NotSent",
    "Capture",
    "Admitted",
    "Client",
    "NumericLexeme",
    "MetricObservation",
    "MeasurementProjection",
    # Public Domain & Observation Entrypoints
    "describe",
    "scope_of",
    "plan",
    "authorized",
    "acquire",
    "admit_observation",
    "send",
    "execute",
    "main",
]

MAX_BYTES = 16 * 1024 * 1024
MAX_NESTING = 256
INTERPRETATION_CONTRACT = "cat-cafe.observation/v22"

_CHUNK = 64 * 1024
_JSON_TOKENS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*("?)|[\[\]{}]', re.DOTALL)
_SURROGATES = re.compile('\\\\u[dD][89a-fA-F]|[\ud800-\udfff]')
_JSON_NUMBER_RE = re.compile(r"\A-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z", re.ASCII)
_HEX_LOWER = frozenset("0123456789abcdef")

# A remote HTTP error alone does not establish rollback or non-execution.
# Only an established pre-send failure is classified as rejected.


class ContractError(ValueError):
    pass


class ScopeError(ContractError):
    """The selected scope cannot realize an otherwise admissible request."""


class RemoteError(Exception):
    pass


class NotSent(RemoteError):
    """No request bytes reached the server: the connection was never established."""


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


def _valid_numeric_lexeme_text(text):
    if type(text) is not str or _JSON_NUMBER_RE.fullmatch(text) is None:
        return False
    if "." in text or "e" in text or "E" in text:
        return math.isfinite(float(text))
    return True


@dataclass(frozen=True, slots=True)
class NumericLexeme:
    text: str

    def __post_init__(self):
        if not _valid_numeric_lexeme_text(self.text):
            raise ValueError("invalid JSON numeric lexeme")

    def __bool__(self):
        # Match _decode()'s int/binary64 truthiness (0, -0, 0.0, -0.0, 0e0, and
        # binary64-underflowing decimals like 1e-325 are falsy; all other JSON
        # numbers are truthy, without hitting sys.int_max_str_digits).
        if not _valid_numeric_lexeme_text(self.text):
            raise ValueError("invalid JSON numeric lexeme")
        return float(self.text) != 0.0


def _check_nesting(text, limit=MAX_NESTING):
    """Enforce an iterative JSON container nesting bound before C/Python parsing."""
    depth = 0
    for match in _JSON_TOKENS.finditer(text):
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


def _admit_scalar(node, allow_lexeme):
    kind = type(node)
    if node is None or kind is bool or kind is int:
        return True
    if allow_lexeme and kind is NumericLexeme:
        if not _valid_numeric_lexeme_text(node.text):
            raise ValueError("invalid JSON numeric lexeme")
        return True
    if kind is float:
        if not math.isfinite(node):
            raise ValueError("Out of range float values are not JSON compliant")
        return True
    if kind is str:
        node.encode("utf-8")
        return True
    return False


def _admit_json(value, *, max_depth=MAX_NESTING, allow_lexeme=False, clone=True, normalize_floats=False):
    """Validate pure built-in JSON (plus NumericLexeme when allow_lexeme=True)
    within max_depth container levels without recursion.

    When clone=True, constructs and returns a fresh, deeply unaliased tree in
    the same single pass. Rejects circular references, subclasses, tuples,
    non-string dict keys, non-finite floats, and UTF-16 surrogates.
    """
    if type(allow_lexeme) is not bool:
        raise ContractError("allow_lexeme must be a boolean")
    if type(clone) is not bool:
        raise ContractError("clone must be a boolean")
    if max_depth is not None and (type(max_depth) is not int or max_depth < 0):
        raise ContractError("max_depth must be a nonnegative integer or None")
    if _admit_scalar(value, allow_lexeme):
        return float(value.text) if normalize_floats and type(value) is NumericLexeme else value
    kind = type(value)
    if kind not in (list, dict):
        raise TypeError(f"Object of type {kind.__name__} is not JSON serializable")
    if max_depth is not None and 1 > max_depth:
        raise ContractError(f"JSON nested deeper than {max_depth} levels")

    active = {id(value)}
    is_root_dict = kind is dict
    root = ({} if is_root_dict else []) if clone else value
    stack = [(id(value), root if clone else None,
              iter(value.items()) if is_root_dict else iter(value), is_root_dict, 1)]

    while stack:
        nid, target, iterator, is_dict, depth = stack[-1]
        try:
            entry = next(iterator)
        except StopIteration:
            stack.pop()
            active.remove(nid)
            continue
        except RuntimeError as exc:
            raise ContractError("JSON container changed during admission") from exc
        if is_dict:
            key, item = entry
            if type(key) is not str:
                raise TypeError("JSON object keys must be strings")
            key.encode("utf-8")
        else:
            key, item = None, entry

        if _admit_scalar(item, allow_lexeme):
            out = float(item.text) if normalize_floats and type(item) is NumericLexeme else item
        else:
            ikind = type(item)
            if ikind not in (list, dict):
                raise TypeError(f"Object of type {ikind.__name__} is not JSON serializable")
            next_depth = depth + 1
            if max_depth is not None and next_depth > max_depth:
                raise ContractError(f"JSON nested deeper than {max_depth} levels")
            child_id = id(item)
            if child_id in active:
                raise ValueError("Circular reference detected")
            active.add(child_id)
            child_dict = ikind is dict
            out = ({} if child_dict else []) if clone else None
            stack.append((child_id, out,
                          iter(item.items()) if child_dict else iter(item), child_dict, next_depth))
        if clone:
            if is_dict:
                target[key] = out
            else:
                target.append(out)
    return root


_JSON_ENCODER = json.JSONEncoder(ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _encoded_members(container):
    """Yield each member's punctuation and its unencoded child."""
    prefix = ""
    if isinstance(container, dict):
        for key, child in sorted(container.items()):
            if type(key) is not str:
                raise TypeError("JSON object keys must be strings")
            yield prefix + _JSON_ENCODER.encode(key) + ":", child
            prefix = ","
    else:
        for child in container:
            yield prefix, child
            prefix = ","


def _canonical(value):
    """Canonical UTF-8 JSON. Container depth consumes no Python call frames."""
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


def _parse_json(source, scalar, unique):
    """Let the stdlib read scalars at their original offsets. Stack only containers."""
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
            value = items if keys is None else unique(zip(keys, items))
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


def _decode(value, *, parse_int=None, parse_float=None, max_depth=MAX_NESTING):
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
        _check_nesting(value, max_depth)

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
                raise ContractError("duplicate JSON member: " + _safe_error_text(key))
            result[key] = item
        return result

    scalar = json.JSONDecoder(parse_int=parse_int, parse_float=finite, parse_constant=reject_constant).raw_decode
    decoded = _parse_json(value, scalar, unique)
    if _SURROGATES.search(value):
        _require_text(decoded)
    return decoded


def _request_target(path, query):
    return f"{path}?{urlencode(query)}" if query else path


def _check_request_budget(path, query, raw_body, *, project_segment=None):
    target = _request_target(path, query)
    body_len = len(raw_body) if raw_body is not None else 0
    size = len(target.encode("utf-8")) + body_len
    if size > MAX_BYTES:
        if project_segment is None or size - len(project_segment) + 1 > MAX_BYTES:
            raise ContractError("request exceeds byte budget for every project")
        raise ScopeError("request exceeds byte budget")
    return target


def _body_bytes(body):
    if body is None:
        return None
    raw = _canonical(body).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ContractError("request exceeds byte budget for every project")
    return raw


@dataclass(frozen=True, slots=True)
class Capture:
    raw: bytes
    complete: bool = True
    http_status: int | None = None
    _sha256: str = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        if type(self.raw) not in (bytes, bytearray):
            raise ContractError("capture payload must be bytes or bytearray")
        if len(self.raw) > MAX_BYTES:
            raise ContractError("capture exceeds byte budget")
        raw = bytes(self.raw)
        if len(raw) > MAX_BYTES:
            raise ContractError("capture exceeds byte budget")
        if type(self.complete) is not bool:
            raise ContractError("capture complete flag must be a boolean")
        if self.http_status is not None and type(self.http_status) is not int:
            raise ContractError("capture http_status must be an integer or null")
        object.__setattr__(self, "raw", raw)
        object.__setattr__(self, "_sha256", hashlib.sha256(raw).hexdigest())

    def evidence(self):
        raw = self.raw
        return {"encoding": "base64", "bytes": len(raw),
                "sha256": self._sha256,
                "complete": self.complete, "http_status": self.http_status,
                "body": base64.b64encode(raw).decode("ascii")}


@dataclass(frozen=True, slots=True)
class Admitted:
    # Supported callers cannot change the planned operation between
    # authorization and send. This is not a sandbox against Python code.
    snapshot: str
    _issued_snapshot: str | None = field(default=None, init=False, repr=False)


def _go_key_pattern(key):
    # encoding/json folds ASCII letters, long S and Kelvin sign.
    extra = {"s": "ſ", "k": "K"}
    return "".join(f"[{c}{c.upper()}{extra.get(c, '')}]"
                   if c.isalpha() else re.escape(c) for c in key)


def _body_name_schema(allowed, forbidden):
    names = [_go_key_pattern(key) for key in (*allowed, *forbidden)]
    unrestricted = {"not": {"pattern": r"^(?:" + "|".join(names) + r")(?![\s\S])"}}
    return {"anyOf": [{"enum": list(allowed)}, unrestricted]} if allowed else unrestricted


@dataclass(frozen=True, slots=True)
class _Operation:
    path: str
    fields: str = ""
    query: str = ""
    method: str = "GET"
    effect: str = "read"
    body: bool = False
    global_route: bool = False
    required: str = ""  # required query parameters
    collection: str = ""  # array, nullable_array, or a named array field
    # Catalog-owned Go encoding/json casefold body-key rules:
    forbidden_body_keys: tuple = ()    # tuple[(canonical_key, error_message), ...]
    required_body_fields: tuple = ()   # tuple[(canonical_key, JSON schema), ...]
    required_body_error: str = ""
    forced_body_flags: tuple = ()      # tuple[(canonical_key, forced_bool, error_message), ...]
    query_constraints: tuple = ()
    # An addressed read must echo its identity. Sparse write and collection
    # adapters may omit fields, but their explicit identities must agree.
    identity: tuple = ()
    row_parent: str = ""
    default_limit: int = 0
    result: str = "object"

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
        for name, constraint in self.query_constraints:
            properties[name].update(constraint)
        required = self.fields.split() + self.required.split()
        if self.body:
            body_schema = {"type": "object"}
            body_props = {}
            if self.required_body_fields:
                body_schema["required"] = [k for k, _ in self.required_body_fields]
                body_props.update((key, dict(constraint)) for key, constraint in self.required_body_fields)
            for k, flag, _ in self.forced_body_flags:
                body_props[k] = {"type": "boolean", "const": flag}
            if body_props:
                body_schema["properties"] = body_props
            if body_props or self.forbidden_body_keys:
                body_schema["propertyNames"] = _body_name_schema(body_props, [k for k, _ in self.forbidden_body_keys])
            if self.required_body_fields is _BACKFILL_REQUIRED_FIELDS:
                body_schema["patternProperties"] = {
                    "^" + _go_key_pattern("cursor") + r"(?![\s\S])": {
                        "type": ["string", "null"],
                        "description": "In sorted JSON key order, the last non-null cursor must be empty or a native trace cursor.",
                    }
                }
            properties["body"] = body_schema
            required.append("body")
        return {"type": "object", "properties": properties,
                "required": required, "additionalProperties": False}


_BACKFILL_REQUIRED_FIELDS = (
    ("from", {"type": "string", "format": "date-time"}),
    ("to", {"type": "string", "format": "date-time"}),
    ("limit", {"type": "integer", "minimum": 1, "maximum": 10000}),
)
_BACKFILL_REQUIRED_ERROR = "backfill requires explicit from, to and limit (integer 1..10000)"
_BACKFILL_DRY_RUN_ERROR = (
    "rules.preview is always a dry run and rules.backfill never is; "
    "omit dry_run or choose the operation that matches it"
)

_OPERATIONS = {
    "server.info": _Operation("/api/info", global_route=True),
    "projects.list": _Operation("/api/projects", global_route=True, collection="array"),
    "traces.search": _Operation("/traces", result="search", default_limit=20, query="start end limit cursor service_name service_namespace",
                                query_constraints=(("start", {"format": "date-time"}),
                                                   ("end", {"format": "date-time"}),
                                                   ("cursor", {"format": "cat-cafe-trace-cursor"}),
                                                   ("limit", {"minimum": 1, "maximum": 100}),
                                                   ("service_name", {"minLength": 1}),
                                                   ("service_namespace", {"minLength": 1}))),
    "traces.get": _Operation("/traces/{trace_id}/tree", "trace_id", result="tree"),
    "traces.node": _Operation("/traces/{trace_id}/nodes/{node_id}", "trace_id node_id", result="node"),
    "scores.list": _Operation("/traces/{trace_id}/scores", "trace_id", "limit", collection="array", row_parent="trace_id", default_limit=50,
                              query_constraints=(("limit", {"minimum": 1, "maximum": 200}),)),
    "scores.record": _Operation("/scores", method="POST", effect="write", body=True, result="score"),
    "evaluators.kinds": _Operation("/api/evaluator-kinds", global_route=True, collection="nullable_array"),
    "evaluators.list": _Operation("/evaluator-templates", collection="nullable_array"),
    "evaluators.get": _Operation("/evaluator-templates/{template_id}", "template_id", identity=("template_id", "id")),
    "evaluators.test": _Operation("/evaluator-templates/test", method="POST", effect="paid_or_compute", body=True, result="test"),
    "evaluators.publish": _Operation("/evaluator-templates", method="POST", effect="write", body=True, result="template"),
    "evaluators.revise": _Operation("/evaluator-templates/{template_id}", "template_id", method="PUT", effect="write", body=True, identity=("template_id", "id"), result="template"),
    "jobs.submit": _Operation(
        "/eval-jobs", method="POST", effect="paid_or_compute", body=True, result="job",
        forbidden_body_keys=(
            ("expected_revision_id", "expected_revision_id is a top-level wrapper postcondition, not a body field"),
        ),
    ),
    "jobs.get": _Operation("/eval-jobs/{job_id}", "job_id", result="job", identity=("job_id", "id")),
    "jobs.list": _Operation("/traces/{trace_id}/eval-jobs", "trace_id", "limit", collection="array", row_parent="trace_id", default_limit=200,
                            query_constraints=(("limit", {"minimum": 1, "maximum": 1000}),)),
    "jobs.replay": _Operation("/eval-jobs/{job_id}/replay", "job_id", method="POST", effect="paid_or_compute", result="job"),
    "datasets.list": _Operation("/datasets", collection="array"),
    "datasets.get": _Operation("/datasets/{dataset_id}", "dataset_id", identity=("dataset_id", "id")),
    "datasets.examples": _Operation("/datasets/{dataset_id}/examples", "dataset_id", "limit offset", collection="array", row_parent="dataset_id", default_limit=100,
                                    query_constraints=(("limit", {"minimum": 1, "maximum": 1000}),
                                                       ("offset", {"maximum": (1 << 63) - 1}))),
    "datasets.import": _Operation("/datasets/import", method="POST", effect="write", body=True, result="import"),
    "datasets.add": _Operation("/datasets/{dataset_id}/examples", "dataset_id", method="POST", effect="write", body=True, result="example"),
    "experiments.list": _Operation("/experiments", collection="experiments", default_limit=100),
    "experiments.get": _Operation("/experiments/{experiment_id}", "experiment_id", identity=("experiment_id", "experiment_id")),
    "experiments.runs": _Operation("/experiments/{experiment_id}/runs", "experiment_id", collection="runs", row_parent="experiment_id", default_limit=100),
    "experiments.evaluations": _Operation("/experiments/{experiment_id}/runs/{run_id}/evaluations", "experiment_id run_id", collection="nullable_array", row_parent="experiment_id"),
    "experiments.compare": _Operation("/experiments/compare", query="experiment_a experiment_b", required="experiment_a experiment_b", result="comparison"),
    "rules.list": _Operation("/online-eval-rules", collection="array"),
    "rules.get": _Operation("/online-eval-rules/{rule_id}", "rule_id", identity=("rule_id", "id")),
    "rules.create": _Operation("/online-eval-rules", method="POST", effect="ongoing", body=True, result="rule"),
    "rules.update": _Operation("/online-eval-rules/{rule_id}", "rule_id", method="PATCH", effect="ongoing", body=True, identity=("rule_id", "id"), result="rule"),
    "rules.preview": _Operation(
        "/online-eval-rules/{rule_id}/backfill", "rule_id", method="POST", body=True,
        result="backfill", required_body_fields=_BACKFILL_REQUIRED_FIELDS,
        required_body_error=_BACKFILL_REQUIRED_ERROR,
        forced_body_flags=(("dry_run", True, _BACKFILL_DRY_RUN_ERROR),),
    ),
    "rules.backfill": _Operation(
        "/online-eval-rules/{rule_id}/backfill", "rule_id", method="POST", effect="paid_or_compute", body=True,
        result="backfill", required_body_fields=_BACKFILL_REQUIRED_FIELDS,
        required_body_error=_BACKFILL_REQUIRED_ERROR,
        forced_body_flags=(("dry_run", False, _BACKFILL_DRY_RUN_ERROR),),
    ),
}

_MEASUREMENT = {
    "type": "object",
    "properties": {
        "status": {"enum": ["observed", "missing", "inconclusive", "failed", "withheld"]},
        "measurement_id": {"type": "string", "minLength": 1},
        "score": {"type": "string", "minLength": 1},
    },
    "required": ["status"], "additionalProperties": False,
    "oneOf": [
        {"properties": {"status": {"const": "observed"}}, "required": ["measurement_id", "score"]},
        {"properties": {"status": {"enum": ["missing", "inconclusive", "failed", "withheld"]}},
         "maxProperties": 1},
    ],
}

_LOCAL = {
    "compare.paired": {
        "type": "object",
        "properties": {
            "measurement_id": {"type": "string", "minLength": 1},
            "direction": {"enum": ["higher", "lower"]},
            "cases": {"type": "array", "items": {
                "type": "object",
                "properties": {"id": {"type": "string", "minLength": 1},
                               "baseline": _MEASUREMENT, "candidate": _MEASUREMENT},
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
_REVISION_POSTCONDITION = frozenset({"jobs.submit", "jobs.get"})
_MEASUREMENT_OPERATIONS = frozenset({"jobs.get", "jobs.submit", "jobs.replay", "evaluators.test"})
# Statuses _interpret() derives from a response: coverage, job progress and
# measurement. Each is a claim about that response and is checked against it.
_INTERPRETED = frozenset({"ok", "partial", "pending", "unverified_measurement",
                          "inconclusive", "measurement_failed"})
_EFFECTFUL_CLASSES = frozenset({"paid_or_compute", "write", "ongoing"})
_VALID_EFFECTS = _EFFECTFUL_CLASSES | frozenset({"read", "local"})
_ATTESTED_STATUSES = frozenset((*_INTERPRETED, "measurement_mismatch", "failed", "rejected", "effect_unknown"))
_METRIC_STATUSES = ("numeric", "categorical", "missing", "invalid", "withheld")
_PROJECTION_IDENTITY_KEYS = ("id", "trace_id", "span_id", "evaluator_template_id", "revision_id")


def _operation_name(name):
    return str.__str__(name) if issubclass(type(name), str) else None


def describe(name):
    name = _operation_name(name)
    if name is None:
        raise ContractError("unknown operation")
    if name in _LOCAL:
        return {"operation": name, "effect": "local", "arguments": copy.deepcopy(_LOCAL[name])}
    if name not in _OPERATIONS:
        raise ContractError("unknown operation")
    op = _OPERATIONS[name]
    schema = op.schema()
    if name in _REVISION_POSTCONDITION:
        # Client-side postcondition, not a server-side revision selector.
        schema["properties"]["expected_revision_id"] = {"type": "string", "minLength": 1}
    return {"operation": name, "effect": op.effect, "arguments": schema}


def _validate(value, schema):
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
                _validate(item, props[key])
    elif kind == "array":
        if type(value) is not list:
            raise ContractError("expected array")
        for item in value:
            _validate(item, schema["items"])
    elif kind == "string":
        if type(value) is not str or len(value) < schema.get("minLength", 0):
            raise ContractError("expected string")
        if not _is_utf8_str(value):
            raise ContractError("arguments must be valid Unicode text")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            raise ContractError("string does not match the required pattern")
        if schema.get("format") == "date-time":
            _validate_trace_time(value)
        elif schema.get("format") == "cat-cafe-trace-cursor":
            _validate_trace_cursor(value)
    elif kind == "integer":
        if type(value) is not int or value < schema.get("minimum", 0):
            raise ContractError("expected nonnegative integer")
        if "maximum" in schema and value > schema["maximum"]:
            raise ContractError(f"integer exceeds maximum {schema['maximum']}")


def _validate_trace_time(value):
    # Go parses fractional seconds to nanoseconds, truncating further digits.
    # Use the proleptic Gregorian year directly (the native parser admits year 0).
    match = re.fullmatch(
        r"([0-9]{4})-(0[1-9]|1[0-2])-([0-9]{2})T([0-9]|[01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])"
        r"(?:[.,]([0-9]+))?(?:Z|([+-])([01][0-9]|2[0-4]):([0-5][0-9]|60))", value)
    if match:
        year, month, day, hour, minute, second = map(int, match.groups()[:6])
        if 1 <= day <= calendar.monthrange(year, month)[1]:
            days = (year - 1970) * 365 + calendar.leapdays(1970, year) + day - 1
            days += sum(calendar.monthrange(year, m)[1] for m in range(1, month))
            stamp = ((days * 24 + hour) * 60 + minute) * 60 + second
            fraction, sign, zone_hour, zone_minute = match.groups()[6:]
            if sign:
                offset = (int(zone_hour) * 60 + int(zone_minute)) * 60
                stamp -= offset if sign == "+" else -offset
            return stamp * 1_000_000_000 + int((fraction or "")[:9].ljust(9, "0"))
    raise ContractError("time bound must be an RFC3339 timestamp")


def _validate_trace_cursor(value):
    # DecodePaginationCursor requires a nonzero int64 timestamp and either a
    # row identity or a boundary marker. An undecodable cursor restarts paging.
    if (not value or len(value) > MAX_BYTES or
            not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", value)):
        raise ContractError("invalid trace pagination cursor")
    unpadded = value.rstrip("=")
    padding = -len(unpadded) % 4
    if padding == 3 or len(value) > len(unpadded) + padding:
        raise ContractError("invalid trace pagination cursor")
    try:
        raw = base64.b64decode(unpadded + "=" * padding, altchars=b"-_", validate=True)
        data = _decode(raw)
        if _exact_dict(data):
            cursor = {"ts": 0, "tid": "", "b": False, "v": 1}
            for key, val in data.items():
                key = key.translate(_GO_FOLD)
                if key not in cursor or val is None:
                    continue
                if (type(val) is not type(cursor[key]) or
                        (type(val) is int and not -(1 << 63) <= val < (1 << 63))):
                    raise ContractError("invalid trace pagination cursor")
                cursor[key] = val
            if cursor["ts"] and bool(cursor["tid"]) != cursor["b"]:
                return cursor
    except (ValueError, TypeError, RecursionError):
        pass
    raise ContractError("invalid trace pagination cursor")


def _segment(value):
    if type(value) is not str or not value.strip() or value in {".", ".."} or any(c in value for c in "/\\\r\n"):
        raise ContractError("invalid path segment")
    try:
        return quote(value, safe="")
    except UnicodeEncodeError as exc:
        raise ContractError("invalid path segment") from exc


class _NoRedirect(HTTPRedirectHandler):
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


def _local_manager():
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


def _loopback_host(host):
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


@dataclass(frozen=True, slots=True)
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
        canonical_auth = "[" + ipaddress.IPv6Address(host).compressed + "]" if ":" in host else host
        if u.port is not None and u.port != {"http": 80, "https": 443}[u.scheme]:
            canonical_auth += f":{u.port}"
        if u.netloc != canonical_auth:
            raise ContractError(f"CAT_CAFE_URL must spell its origin canonically: {u.scheme}://{canonical_auth}")
        if type(self.token) is not str or any(not 0x21 <= ord(c) <= 0x7e for c in self.token):
            raise ContractError("CAT_CAFE_TOKEN must be visible ASCII without whitespace")
        if self.token and u.scheme != "https":
            raise ContractError("bearer credentials require HTTPS")
        # Header values are validated here, not by http.client mid-request,
        # so a malformed credential is a local rejection rather than an
        # apparently ambiguous effect. Check printable ASCII before _segment()
        # so lone UTF-16 surrogates (e.g. surrogateescape env vars) raise
        # ContractError rather than bare UnicodeEncodeError.
        for label, value in (("CAT_CAFE_WORKSPACE", self.workspace),
                             ("CAT_CAFE_PROJECT", self.project)):
            # Printable ASCII without edge whitespace: headers (Latin-1,
            # trimmed) and the path (UTF-8) must name the same scope.
            if (type(value) is not str or any(not 0x20 <= ord(c) <= 0x7e for c in value) or
                    value != value.strip()):
                raise ContractError(label + " must be printable ASCII without leading or trailing spaces")
        _segment(self.workspace)
        _segment(self.project)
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
                with _local_manager().managed_access(self.managed_data, self.url, self.store_id) as root:
                    object.__setattr__(self, "managed_data", str(root))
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
                stack.enter_context(_local_manager().managed_access(self.managed_data, self.url, self.store_id))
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
        data = _body_bytes(body)
        target = _check_request_budget(path, query, data)
        if data is not None:
            headers["Content-Type"] = "application/json"
        url = self.url.rstrip("/") + target

        def capture(response, status):
            # Read in chunks so a body interrupted by a timeout or reset keeps
            # the bytes already received. read1 returns what has arrived;
            # read(n) can buffer a partial chunk internally and lose it when
            # a stalled server times out.
            read1 = getattr(response, "read1", None)
            read = read1 or response.read
            chunks, size = [], 0
            try:
                while size <= MAX_BYTES:
                    chunk = read(min(_CHUNK, MAX_BYTES + 1 - size))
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
                # HTTPResponse.read1 can raise while discarding a chunk delimiter.
                # Only successful reads establish body bytes on this path.
                if read1 is None or not getattr(response, "chunked", False):
                    chunks.append(exc.partial)
                return Capture(b"".join(chunks)[:MAX_BYTES], False, status)
            except (OSError, ValueError, http.client.HTTPException):
                return Capture(b"".join(chunks)[:MAX_BYTES], False, status)

        try:
            handlers = [_NoRedirect()]
            if _loopback_host(urlsplit(self.url).hostname):
                handlers.append(ProxyHandler({}))
            with build_opener(*handlers).open(Request(url, data=data, headers=headers, method=method),
                                              timeout=self.timeout) as response:
                return capture(response, getattr(response, "status", None))
        except HTTPError as exc:
            with exc:
                return capture(exc, exc.code)
        except http.client.IncompleteRead:
            # Opening failed before a body stream was returned.
            return Capture(b"", False)
        except URLError as exc:
            # Refusal, name resolution and certificate verification all
            # precede the request line: nothing reached the server.
            if isinstance(exc.reason, (ConnectionRefusedError, socket.gaierror,
                                       ssl.SSLCertVerificationError)):
                raise NotSent("connection was not established") from exc
            raise RemoteError("transport or response decoding failed") from exc
        except (OSError, ValueError, http.client.HTTPException) as exc:
            raise RemoteError("transport or response decoding failed") from exc


def _decimal_score(text):
    # Bound both the literal and exponent before constructing the rational.
    if (type(text) is not str or len(text) > 128 or not re.fullmatch(
            r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?", text)):
        raise ContractError("score must be a bounded decimal string")
    return Fraction(text)


@dataclass(frozen=True, slots=True)
class MetricObservation:
    """Immutable typed observation of one metric in a measurement projection."""
    metric_name: str
    status: str  # "numeric" | "categorical" | "missing" | "invalid" | "withheld"
    score_type: str | None = None
    score_id: str | None = None
    decimal_text: str | None = None
    label: str | None = None
    reason: str | None = None
    original_status: str | None = None

    def __post_init__(self):
        if not _is_utf8_str(self.metric_name) or not self.metric_name.strip():
            raise ContractError("metric_name must be a nonblank UTF-8 string")
        if type(self.status) is not str or self.status not in _METRIC_STATUSES:
            raise ContractError("invalid metric observation status")
        for key in ("score_type", "score_id", "decimal_text", "label", "reason", "original_status"):
            val = getattr(self, key)
            if val is not None and not _is_utf8_str(val):
                raise ContractError(f"{key} must be a UTF-8 string")
        observed_kind = self.original_status if self.status == "withheld" else self.status
        if observed_kind == "categorical" and self.score_type not in (None, "categorical"):
            raise ContractError("categorical metric requires categorical score_type")
        if observed_kind == "numeric" and self.score_type not in (None, "binary", "continuous"):
            raise ContractError("numeric metric requires binary or continuous score_type")
        if self.status == "numeric":
            if self.score_type not in ("binary", "continuous"):
                raise ContractError("numeric metric requires binary or continuous score_type")
            if not _valid_numeric_lexeme_text(self.decimal_text):
                raise ContractError("numeric metric requires a valid decimal lexeme")
            score = _decimal_score(self.decimal_text)
            if self.score_type == "binary" and score not in (0, 1):
                raise ContractError("binary score is not zero or one")
        elif self.status == "categorical":
            if not _is_utf8_str(self.label) or not self.label.strip():
                raise ContractError("categorical metric requires a nonblank label")
        elif self.status == "invalid":
            if not _is_utf8_str(self.reason) or not self.reason.strip():
                raise ContractError("invalid metric requires a nonblank reason")
        elif self.status == "withheld":
            if type(self.original_status) is not str or self.original_status not in ("numeric", "categorical"):
                raise ContractError("withheld metric requires numeric or categorical original_status")
            if not _is_utf8_str(self.reason) or not self.reason.strip():
                raise ContractError("withheld metric requires a nonblank reason")

    def withhold(self, reason):
        if self.status not in ("numeric", "categorical") or type(reason) is not str or not reason.strip():
            raise ContractError("withholding requires an observed value and nonblank reason")
        try:
            reason.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ContractError("withholding reason must be valid Unicode text") from exc
        return MetricObservation(
            metric_name=self.metric_name,
            status="withheld",
            score_type=self.score_type,
            score_id=self.score_id,
            reason=reason,
            original_status=self.status,
        )

    def to_dict(self):
        """Return a fresh pure-JSON dict matching the cat-cafe.observation/v22 metric schema."""
        record = {}
        if self.score_type is not None:
            record["score_type"] = self.score_type
        if self.score_id is not None:
            record["score_id"] = self.score_id
        record["status"] = self.status
        if self.status == "numeric":
            record["value"] = {"kind": "decimal", "text": self.decimal_text}
        elif self.status == "categorical":
            record["label"] = self.label
        elif self.status == "invalid":
            record["reason"] = self.reason
        elif self.status == "withheld":
            record["original_status"] = self.original_status
            record["reason"] = self.reason
        return record


@dataclass(frozen=True, slots=True)
class MeasurementProjection:
    """Immutable typed measurement projection over a completed evaluator response."""
    contract: str
    source: str  # "capture" | "normalized"
    capture_sha256: str | None = None
    identity_fields: tuple = ()  # tuple[tuple[str, str], ...]
    metrics: tuple = ()          # tuple[MetricObservation, ...]
    issues: tuple = ()           # tuple[str, ...]
    rows: int = 0
    unidentified_rows: int = 0

    def __post_init__(self):
        if type(self.contract) is not str or self.contract != INTERPRETATION_CONTRACT:
            raise ContractError("projection requires the current interpretation contract")
        if type(self.source) is not str or self.source not in ("capture", "normalized"):
            raise ContractError("projection source must be 'capture' or 'normalized'")
        if self.source == "capture":
            if (not _is_utf8_str(self.capture_sha256) or len(self.capture_sha256) != 64 or
                    not set(self.capture_sha256) <= _HEX_LOWER):
                raise ContractError("capture projection requires 64-hex capture_sha256")
        elif self.capture_sha256 is not None:
            raise ContractError("normalized projection cannot carry capture_sha256")
        if type(self.identity_fields) is not tuple:
            raise ContractError("identity_fields must be a tuple")
        seen_id = set()
        for pair in self.identity_fields:
            if (type(pair) is not tuple or len(pair) != 2 or
                    type(pair[0]) is not str or pair[0] not in _PROJECTION_IDENTITY_KEYS or pair[0] in seen_id or
                    not _is_utf8_str(pair[1])):
                raise ContractError("invalid projection identity field")
            seen_id.add(pair[0])
        if type(self.metrics) is not tuple:
            raise ContractError("metrics must be a tuple")
        seen_metrics = set()
        for obs in self.metrics:
            if type(obs) is not MetricObservation or obs.metric_name in seen_metrics:
                raise ContractError("metrics must contain unique MetricObservation entries")
            seen_metrics.add(obs.metric_name)
        if type(self.issues) is not tuple or any(not _is_utf8_str(item) for item in self.issues):
            raise ContractError("issues must be a tuple of UTF-8 strings")
        if type(self.rows) is not int or self.rows < 0:
            raise ContractError("rows must be a nonnegative integer")
        if type(self.unidentified_rows) is not int or self.unidentified_rows < 0:
            raise ContractError("unidentified_rows must be a nonnegative integer")
        identified = self.rows - self.unidentified_rows
        extra_rows = identified - len(self.metrics)
        duplicated_metrics = sum(obs.status == "invalid" and obs.reason == "duplicate metric identity"
                                 for obs in self.metrics)
        if extra_rows < duplicated_metrics or bool(extra_rows) != bool(duplicated_metrics):
            raise ContractError("projection row counts are inconsistent")

    def withhold(self, withheld):
        """Return a new MeasurementProjection with specified observed metrics withheld."""
        if type(withheld) is not dict:
            raise ContractError("measurement_withhold must map metric names to reasons")
        by_name = {obs.metric_name: obs for obs in self.metrics}
        updates = {}
        for metric, reason in withheld.copy().items():
            if type(metric) is not str:
                raise ContractError("withholding requires an observed value and nonblank reason")
            obs = by_name.get(metric)
            if obs is None:
                raise ContractError("withholding requires an observed value and nonblank reason")
            updates[metric] = obs.withhold(reason)
        if not updates:
            return self
        new_metrics = tuple(updates.get(obs.metric_name, obs) for obs in self.metrics)
        return MeasurementProjection(
            contract=self.contract,
            source=self.source,
            capture_sha256=self.capture_sha256,
            identity_fields=self.identity_fields,
            metrics=new_metrics,
            issues=self.issues,
            rows=self.rows,
            unidentified_rows=self.unidentified_rows,
        )

    def to_dict(self):
        """Construct a fresh, deeply unaliased pure-JSON projection."""
        out = {
            "contract": self.contract,
            "source": self.source,
        }
        if self.capture_sha256 is not None:
            out["capture_sha256"] = self.capture_sha256
        for key, val in self.identity_fields:
            out[key] = val
        counts = {k: 0 for k in _METRIC_STATUSES}
        metrics_dict = {}
        for obs in self.metrics:
            counts[obs.status] += 1
            metrics_dict[obs.metric_name] = obs.to_dict()
        out["metrics"] = metrics_dict
        out["issues"] = list(self.issues)
        out["coverage"] = {
            "rows": self.rows,
            "unidentified_rows": self.unidentified_rows,
            "duplicate_rows": self.rows - self.unidentified_rows - len(self.metrics),
            "distinct_metrics": len(self.metrics),
            "counts": counts,
        }
        return out


def _require_projection_json(value, *, allow_lexeme=False):
    try:
        _admit_json(value, allow_lexeme=allow_lexeme, clone=False)
    except UnicodeEncodeError as exc:
        raise ContractError("invalid UTF-16 surrogate in JSON string") from exc
    except ContractError:
        raise
    except (ValueError, TypeError) as exc:
        raise ContractError(_safe_error_text(exc)) from exc


def _measurement_projection(name, value, capture, *, normalized_bytes=None):
    """Typed, unadjudicated scores from a completed native evaluator response.

    Retain original numeric kind and text. A string spelling a number is
    not a numeric measurement. No claim of property adequacy is made.
    Returns a frozen MeasurementProjection or None.
    """
    name = _operation_name(name)
    if name not in _MEASUREMENT_OPERATIONS:
        return None
    if capture is not None:
        if type(capture) is not Capture:
            raise ContractError("measurement capture must be a Capture with byte payload")
        if capture.complete is not True:
            raise ContractError("measurement capture is incomplete")
        if type(capture.http_status) is not int or not 200 <= capture.http_status < 300:
            raise ContractError("measurement capture requires a 2xx HTTP status")
        source = "capture"
        raw = capture.raw
    else:
        source = "normalized"
        if normalized_bytes is None:
            _require_projection_json(value)
            try:
                normalized_bytes = _normalized_bytes(value)
            except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
                raise ContractError(_safe_error_text(exc)) from exc
        raw = normalized_bytes
    # Reuse _decode()'s strict UTF-8, duplicate-member (with surrogate escaping),
    # and finite binary64 rules while keeping original numeric lexemes.
    try:
        exact = _decode(raw, parse_int=NumericLexeme, parse_float=NumericLexeme)
    except UnicodeEncodeError as exc:
        raise ContractError(_safe_error_text(exc)) from exc
    if not isinstance(exact, dict):
        raise ContractError("measurement response must be a JSON object")
    _require_projection_json(exact, allow_lexeme=True)
    if name.startswith("jobs.") and exact.get("status") != "completed":
        return None
    if name == "evaluators.test" and exact.get("error"):
        return None
    capture_sha256 = capture._sha256 if capture is not None else None
    identity_fields = tuple(
        (key, exact[key])
        for key in _PROJECTION_IDENTITY_KEYS
        if isinstance(exact.get(key), str)
    )
    rows = exact.get("scores")
    if rows is None:
        rows = []
    if type(rows) is not list:
        raise ContractError("scores must be an array or null")
    metrics_map = {}
    issues = []
    unidentified = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get("metric_name"), str) or not row["metric_name"].strip():
            issues.append(f"score {index} lacks metric identity")
            unidentified += 1
            continue
        metric = row["metric_name"]
        if metric in metrics_map:
            metrics_map[metric] = MetricObservation(
                metric_name=metric,
                status="invalid",
                reason="duplicate metric identity",
            )
            continue
        kind = row.get("score_type")
        score_type = kind if isinstance(kind, str) else None
        score_id = row.get("score_id") if isinstance(row.get("score_id"), str) else None
        score = row.get("score")
        if kind == "categorical":
            if isinstance(row.get("label"), str) and bool(row["label"].strip()) and score is None:
                obs = MetricObservation(
                    metric_name=metric, status="categorical",
                    score_type="categorical", score_id=score_id, label=row["label"],
                )
            else:
                obs = MetricObservation(
                    metric_name=metric, status="invalid",
                    score_type="categorical", score_id=score_id, reason="invalid categorical score",
                )
        elif kind not in ("binary", "continuous"):
            obs = MetricObservation(
                metric_name=metric, status="invalid",
                score_type=score_type, score_id=score_id, reason="unknown score type",
            )
        elif score is None:
            obs = MetricObservation(
                metric_name=metric, status="missing",
                score_type=kind, score_id=score_id,
            )
        elif type(score) is not NumericLexeme:
            obs = MetricObservation(
                metric_name=metric, status="invalid",
                score_type=kind, score_id=score_id, reason="score is not a JSON number",
            )
        else:
            try:
                obs = MetricObservation(
                    metric_name=metric, status="numeric",
                    score_type=kind, score_id=score_id, decimal_text=score.text,
                )
            except ContractError as exc:
                obs = MetricObservation(
                    metric_name=metric, status="invalid",
                    score_type=kind, score_id=score_id, reason=str(exc),
                )
        metrics_map[metric] = obs
    return MeasurementProjection(
        contract=INTERPRETATION_CONTRACT,
        source=source,
        capture_sha256=capture_sha256,
        identity_fields=identity_fields,
        metrics=tuple(metrics_map.values()),
        issues=tuple(issues),
        rows=len(rows),
        unidentified_rows=unidentified,
    )


def _verify_capture(capture, *, expected_data=None, check_data=False, preserve_decimals=False):
    """Single owner of HTTP capture admissibility for acquired and attested envelopes.

    Returns the verified capture, (JSON data, evidence for comparison) and error.
    """
    if type(check_data) is not bool:
        raise ContractError("check_data must be a boolean")
    try:
        if type(capture) is dict:
            capture = capture.copy()
        if not _exact_dict(capture):
            return None, None, "response is not admissible JSON/capture"
        encoding = capture.get("encoding")
        body = capture.get("body")
        sha = capture.get("sha256")
        if type(encoding) is not str or encoding != "base64" or type(body) is not str:
            return None, None, "response is not admissible JSON/capture"
        size = capture.get("bytes")
        if (type(size) is not int or not 0 <= size <= MAX_BYTES or
                len(body) != 4 * ((size + 2) // 3) or type(sha) is not str):
            return None, None, "response is not admissible JSON/capture"
        raw = base64.b64decode(body, validate=True)
        if len(raw) != size:
            return None, None, "response is not admissible JSON/capture"
        code = capture.get("http_status")
        verified = Capture(raw, capture.get("complete") is True, code if type(code) is int else None)
        if verified._sha256 != sha:
            return None, None, "response is not admissible JSON/capture"
        if type(code) is int and not 200 <= code < 300:
            return None, None, f"HTTP {code}"
        if not verified.complete:
            return None, None, "incomplete response capture"
        if type(code) is not int:
            return None, None, "response lacks HTTP status"
        wire = _decode(raw, parse_float=NumericLexeme if preserve_decimals else None)
        value = _admit_json(wire, allow_lexeme=preserve_decimals, clone=preserve_decimals,
                            normalize_floats=preserve_decimals)
        if check_data and _canonical(_admit_json(expected_data)) != _canonical(value):
            return None, None, "response capture differs from data"
    except (ValueError, TypeError, RecursionError, UnicodeError, KeyError):
        return None, None, "response is not admissible JSON/capture"
    return verified, (value, wire), None


def _format_int(n):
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


def _format_fraction(value):
    num = _format_int(value.numerator)
    return num if value.denominator == 1 else f"{num}/{_format_int(value.denominator)}"


def _paired(args):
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
        return _decimal_score(side["score"])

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
            row["delta"] = _format_fraction(delta)
            directed = delta if args["direction"] == "higher" else -delta
            disposition = "better" if directed > 0 else "worse" if directed < 0 else "equal"
        row["disposition"] = disposition
        counts[disposition] += 1
        rows.append(row)
    return {"measurement_id": identity, "direction": args["direction"],
            "total": len(seen), "comparable": len(deltas), "counts": counts,
            "mean_delta": _format_fraction(sum(deltas, Fraction()) / len(deltas)) if deltas else None,
            "rows": rows, "coverage": "supplied_cases_only", "arithmetic": "exact_rational"}


def _local(name, args):
    _validate(args, _LOCAL[name])
    if name == "compare.paired":
        return _paired(args)
    if name == "datasets.fingerprint":
        examples = args["examples"]
        return {"sha256": hashlib.sha256(_canonical(examples).encode("utf-8")).hexdigest(),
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


def _same_trace(requested, returned):
    if not _is_utf8_str(requested) or not _is_utf8_str(returned) or not returned.strip():
        return False
    if requested == returned:
        return True
    # TraceService.GetTraceTree accepts hex and dashes before normalization.
    if not re.fullmatch(r"[a-fA-F0-9-]+", requested) or not re.fullmatch(r"[a-fA-F0-9-]+", returned):
        return False
    identity = requested.replace("-", "").lower()
    return bool(identity) and identity == returned.replace("-", "").lower()


_GO_FOLD = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZſK", "abcdefghijklmnopqrstuvwxyzsk")


def _native_body(body, *, scalars=(), maps=(), structs=None, initial=None):
    """Fold native struct tags in outgoing canonical key order. Null leaves
    a scalar unchanged, clears pointers/maps, and repeated maps merge."""
    fields = dict(initial or {})
    if not _exact_dict(body):
        raise RemoteError("unrecognized request object")
    for key in sorted(body):
        field = key.translate(_GO_FOLD)
        value = body[key]
        if value is None and field in scalars:
            continue
        if structs and field in structs and value is not None:
            value = _native_body(value, **structs[field], initial=fields.get(field))
        elif field in maps and type(fields.get(field)) is dict and type(value) is dict:
            value = {**fields[field], **value}
        fields[field] = value
    return fields


def _scan_bounds(arguments, start_key, end_key):
    start = _validate_trace_time(arguments[start_key]) if start_key in arguments else None
    end = _validate_trace_time(arguments[end_key]) if end_key in arguments else None
    if start_key == "start" and start is None and end is not None:
        start = end - 900 * 1_000_000_000
    return start, end


def _managed_scan_restriction(arguments, start, end):
    if type(arguments.get("service_namespace")) is str and arguments["service_namespace"]:
        return "managed Badger does not filter by service_namespace"
    if any(t is not None and not 0 <= t < (1 << 63) for t in (start, end)):
        return "time window exceeds the managed Badger scan range"
    return None


def _coverage_limitation(name, arguments, scope):
    if name not in ("traces.search", "rules.preview", "rules.backfill") or not _exact_dict(arguments):
        return None
    managed = _exact_dict(scope) and _is_utf8_str(scope.get("store_id")) and bool(scope["store_id"])
    search = name == "traces.search"
    bounds = arguments if search else arguments.get("body")
    if not _exact_dict(bounds):
        return None
    try:
        start, end = _scan_bounds(bounds, "start" if search else "from", "end" if search else "to")
    except (ContractError, TypeError):
        # The historical date-only backfill observations describe the native
        # completion flags, without an exact dispatched timestamp interval.
        return None
    restrictions = []
    if not managed:
        restrictions.append("the page does not establish the trace backend or Tempo's effective end cutoff")
    restriction = _managed_scan_restriction(arguments, start, end)
    if restriction:
        restrictions.append(restriction if managed else "backend coverage is unverified: " + restriction)
    if search and type(arguments.get("service_name")) is str and arguments["service_name"]:
        restrictions.append("Badger indexes matching spans by span start, which can miss a service in the trace-start window")
    return " and ".join(restrictions) or None


def _check_field(row, field, expected, *, required=False):
    if field not in row:
        if required:
            raise RemoteError(f"response lacks requested {field}")
        return
    actual = row[field]
    # Python equates booleans with 0 and 1, including inside containers.
    # Go decodes interface-valued request numbers as binary64.
    pending = [(expected, actual)]
    while pending:
        left, right = pending.pop()
        if type(left) in (int, float) and type(right) in (int, float, NumericLexeme):
            try:
                observed = right.text if type(right) is NumericLexeme else str(right)
                if Decimal(str(float(left))) == Decimal(observed):
                    continue
            except (OverflowError, ValueError, DecimalException):
                pass
        elif type(left) is type(right):
            if type(left) is dict and left.keys() == right.keys():
                pending.extend((v, right[k]) for k, v in left.items())
                continue
            if type(left) is list and len(left) == len(right):
                pending.extend(zip(left, right))
                continue
            if type(left) in (str, bool, type(None)) and left == right:
                continue
        raise RemoteError(f"response {field} differs from request")


def _check_fields(row, body, fields):
    for field in fields.split():
        if field in body:
            _check_field(row, field, body[field])


def _subobject(row, field):
    child = row.get(field, {})
    if not _exact_dict(child):
        raise RemoteError(f"unrecognized response {field}")
    return child


def _check_submission_target(body, value):
    target = _native_body(body, scalars=("trace_id", "evaluator_template_id"))
    for field in ("trace_id", "span_id", "evaluator_template_id"):
        if field not in target and field != "span_id":
            continue
        expected = target.get(field)
        # A native job declaring its trace and template omits span_id for a
        # whole-trace job. A sparse status-only adapter conveys no target.
        if field not in value:
            if (field == "span_id" and expected is not None and
                    "trace_id" in value and "evaluator_template_id" in value):
                raise RemoteError("job response omits the requested span_id")
            continue
        actual = value[field]
        if (field in ("trace_id", "span_id") and _is_utf8_str(expected) and _is_utf8_str(actual)
                and re.fullmatch(r"[0-9A-Fa-f-]+", expected) and expected.lower() == actual.lower()):
            continue
        _check_field(value, field, expected)


def _check_recorded_score(body, value):
    req = _native_body(body, scalars=("trace_id", "source", "annotator_id", "metric_name", "score_type"),
                       maps=("metadata",))
    _check_fields(value, req, "trace_id source annotator_id metric_name score_type comment explanation metadata")
    _check_field(value, "span_id", req.get("span_id"), required=(
        req.get("span_id") is not None and {"trace_id", "metric_name", "score_type", "annotator_id"} <= value.keys()))
    label = req.get("label")
    score = req.get("score_value")
    kind = req.get("score_type", value.get("score_type"))
    if kind == "binary" and score is not None:
        if type(score) not in (bool, int, float):
            raise RemoteError("invalid binary score request")
        score = bool(score)
    elif kind == "continuous" and score is not None and type(score) not in (int, float):
        raise RemoteError("invalid continuous score request")
    elif kind == "categorical":
        if score is not None:
            if type(score) is not str:
                raise RemoteError("invalid categorical score request")
            label = score
        score = label
    if kind is not None or "score_value" in req:
        _check_field(value, "score_value", score)
    _check_field(value, "label", label)


_NATIVE_CONFIG = {"scalars": ("source", "check"), "maps": ("params",)}
_NATIVE_SELECTOR = {"scalars": ("root_only",), "maps": ("attributes",)}


def _evaluator_outputs(config):
    outputs = (config or {}).get("outputs")
    if outputs is None:
        return []
    if type(outputs) is not list:
        raise RemoteError("invalid evaluator output declaration")
    return [_native_body(output, scalars=("name", "score_type")) for output in outputs]


def _check_test_target(body, value):
    req = _native_body(body, scalars=("trace_id", "name", "score_type", "kind"), structs={"config": _NATIVE_CONFIG})
    _check_field(_subobject(value, "context"), "target", "span" if req.get("span_id") is not None else "trace")
    if not any(k in req for k in ("name", "config", "score_type", "kind")) or not value.get("scores"):
        return
    rows = _object_rows(value, "scores")
    outputs = _evaluator_outputs(req.get("config"))
    if (req.get("kind") or "llm_judge") == "llm_judge":
        outputs = [{"name": "score", **({"score_type": req["score_type"]} if req.get("score_type") else {})}]
    if outputs and len(rows) != len(outputs):
        raise RemoteError("evaluator result count differs from its declared outputs")
    for i, row in enumerate(rows):
        out = outputs[i] if outputs else {}
        if "name" in out:
            _check_field(row, "output", out["name"])
        _check_fields(row, out, "score_type")
        if out.get("labels") and "label" in row and row["label"] not in out["labels"]:
            raise RemoteError("evaluator result label differs from its declared output")
        output = out.get("name", row.get("output"))
        if len(rows) == 1 or type(output) is str:
            name = req.get("name") or "test"
            _check_field(row, "metric_name", name if len(rows) == 1 else name + "." + output)


def _check_template_config(req, value, create):
    config = req.get("config")
    if config is None:
        if not create or req.get("kind") == "llm_judge":
            _check_fields(value, req, "score_type")
        return
    outputs = _evaluator_outputs(config)
    if outputs and req.get("kind", value.get("kind")) != "llm_judge":
        _check_fields(value, outputs[0], "score_type")
    if "config" in value:
        actual = _subobject(value, "config")
        _check_fields(actual, config, "source check params")
        if outputs and "outputs" in actual:
            returned = _object_rows(actual, "outputs")
            if len(returned) != len(outputs):
                raise RemoteError("evaluator configuration changed its declared outputs")
            for declaration, row in zip(outputs, returned):
                _check_fields(row, declaration, "name score_type labels")


def _check_write_result(op, arguments, body, value):
    if op.result == "score":
        _check_recorded_score(body, value)
    elif op.result == "comparison":
        for side in ("experiment_a", "experiment_b"):
            _check_field(_subobject(value, side), "experiment_id", arguments.get(side))
    elif op.result == "example":
        example = _subobject(value, "example")
        _check_field(example, "dataset_id", arguments.get("dataset_id"))
        _check_field(_subobject(value, "dataset"), "id", arguments.get("dataset_id"))
        req = _native_body(body, maps=("input", "expected", "output", "metadata"))
        _check_fields(example, req, "input source_trace_id source_node_id")
        _check_field(example, "tags", req.get("tags") or [])
        _check_field(example, "metadata", req.get("metadata") or {})
        expected = req.get("expected")
        if expected is None:
            expected = req.get("output")
        if req.get("expected_tool_calls") is not None:
            if expected is not None and type(expected) is not dict:
                raise RemoteError("invalid expected example")
            expected = dict(expected or {})
            expected.setdefault("tool_calls", req["expected_tool_calls"])
        _check_field(example, "expected", expected)
    elif op.result == "import":
        req = _native_body(body, scalars=("name",), maps=("metadata",))
        dataset = _subobject(value, "dataset") if value.get("dataset") is not None else {}
        _check_fields(dataset, req, "name description")
        _check_field(dataset, "tags", req.get("tags") or [])
        _check_field(dataset, "metadata", req.get("metadata") or {})
        examples = req.get("examples") or []
        if type(examples) is not list:
            raise RemoteError("invalid dataset examples")
        count = sum(type(ex) is dict and type(ex.get("input")) is dict for ex in examples)
        if "examples_imported" in value and (type(value["examples_imported"]) is not int or value["examples_imported"] != count):
            raise RemoteError("response examples_imported differs from the number of admissible examples")
    elif op.result in ("rule", "template"):
        create = op.method == "POST"
        scalars = ("name", "target", "model", "template", "score_type", "kind", "created_by") if create else ()
        if op.result == "rule":
            req = _native_body(body, scalars=scalars + (("selector",) if create else ()),
                               structs={"selector": _NATIVE_SELECTOR})
        else:
            req = _native_body(body, scalars=scalars, structs={"config": _NATIVE_CONFIG})
            if not create:
                req.pop("kind", None)
        # Null update pointers preserve the existing resource.
        req = {k: v for k, v in req.items() if v is not None}
        if "is_active" in req and (not create or op.result == "rule") and type(req["is_active"]) is not bool:
            raise RemoteError("invalid requested is_active")
        if "description" in req and type(req["description"]) is str and not req["description"].strip():
            req["description"] = None
        if op.result == "rule":
            if create:
                req.setdefault("is_active", True)
                req.setdefault("sample_rate", 1)
            _check_fields(value, req, "name description target sample_rate evaluator_template_ids is_active")
            if (create or "selector" in req) and "selector" in value:
                # The native selector omits empty filters and root_only=false.
                selector = req.get("selector", {})
                actual = _subobject(value, "selector")
                for key, default in (("root_only", False), ("attributes", {}), ("span_names", []),
                                     ("services", []), ("operations", [])):
                    _check_field({key: actual.get(key, default)}, key, selector.get(key) or default)
        else:
            if create:
                req["kind"] = req.get("kind") or "llm_judge"
                req["is_active"] = True
                _check_fields(value, req, "kind created_by")
            _check_fields(value, req, "name description model template is_active")
            _check_template_config(req, value, create)


def _object_rows(row, key, *, nullable=False):
    rows = row.get(key, [])
    if nullable and rows is None:
        return ()
    if type(rows) is not list or any(not _exact_dict(item) for item in rows):
        raise RemoteError(f"unrecognized {key} rows")
    return rows


def _check_page_limit(op, arguments, rows):
    if op.default_limit and len(rows) > arguments.get("limit", op.default_limit):
        raise RemoteError("response exceeds the requested page size")


def _check_search_rows(op, arguments, rows):
    _check_page_limit(op, arguments, rows)
    start, end = _scan_bounds(arguments, "start", "end")
    cursor = _validate_trace_cursor(arguments["cursor"]) if "cursor" in arguments else None
    previous = None
    for row in rows:
        if not _exact_dict(row):
            raise RemoteError("unrecognized trace search row")
        if "startTimeUnixNano" not in row:
            previous = None
            continue
        text = row["startTimeUnixNano"]
        if type(text) is not str or not re.fullmatch(r"-?[0-9]{1,20}", text):
            raise RemoteError("invalid trace startTimeUnixNano")
        stamp = int(text)
        if (start is not None and stamp < start) or (end is not None and stamp > end):
            raise RemoteError("trace start lies outside the requested window")
        identity = row.get("traceID")
        if cursor and (stamp > cursor["ts"] or (stamp == cursor["ts"] and
                (cursor["b"] or (type(identity) is str and identity >= cursor["tid"])))):
            raise RemoteError("trace lies before the requested continuation")
        if previous and (stamp > previous[0] or (stamp == previous[0] and type(identity) is str
                and type(previous[1]) is str and identity >= previous[1])):
            raise RemoteError("trace search rows are out of order")
        previous = (stamp, identity)


def _interpret(name, value, arguments=None):
    name = _operation_name(name)
    if name not in _OPERATIONS and name not in _LOCAL:
        raise RemoteError("unknown operation")
    response_only = arguments is None
    if response_only:
        arguments = {}
    elif not _exact_dict(arguments):
        raise TypeError("arguments must be an object")
    if name in _LOCAL:
        try:
            args = _admit_json(arguments)
            if _canonical(_local(name, args)) != _canonical(value):
                raise RemoteError("response differs from the requested local calculation")
        except (ValueError, TypeError, RecursionError) as exc:
            raise RemoteError("invalid local calculation arguments") from exc
        return "ok"
    op = _OPERATIONS[name]
    try:
        # Standalone private shape checks can omit their operation arguments.
        body = ({} if response_only and op.result == "backfill" else
                _request_arguments(name, arguments, observation=True) or {})
        for field in op.fields.split():
            if field in arguments:
                _segment(arguments[field])
    except ContractError as exc:
        raise RemoteError(str(exc)) from exc
    if op.collection:
        if op.collection == "nullable_array" and value is None:
            return "ok"
        rows = (value if op.collection in ("array", "nullable_array") else
                value.get(op.collection) if _exact_dict(value) else None)
        if type(rows) is not list:
            raise RemoteError("unrecognized collection response")
        _check_page_limit(op, arguments, rows)
        if op.row_parent:
            for row in rows:
                if not _exact_dict(row):
                    raise RemoteError("unrecognized collection row")
                _check_field(row, op.row_parent, arguments[op.row_parent])
                if op.collection == "runs":
                    for evaluation in _object_rows(row, "evaluations", nullable=True):
                        _check_field(evaluation, "experiment_id", arguments["experiment_id"])
        return "ok"
    if not _exact_dict(value):
        raise RemoteError("unrecognized response shape")
    if op.identity:
        target, field = op.identity
        _check_field(value, field, arguments[target], required=op.method == "GET")
    _check_write_result(op, arguments, body, value)
    if op.result in ("tree", "node"):
        if not _same_trace(arguments.get("trace_id"), value.get("trace_id")):
            raise RemoteError("trace response identity differs from request")
    if op.result == "tree":
        for field in ("all_nodes", "root_nodes"):
            for node in _object_rows(value, field):
                _check_field(node, "trace_id", value["trace_id"])
    if op.result == "node":
        _check_field(value, "id", arguments["node_id"], required=True)
        parent = value.get("parent")
        if parent is not None and "parent_id" in value:
            _check_field(_subobject(value, "parent"), "id", value["parent_id"])
        for node in _object_rows(value, "children_full", nullable=True):
            _check_field(node, "parent_id", arguments["node_id"])
    if op.result == "search":
        if type(value.get("traces")) is not list or type(value.get("has_more")) is not bool:
            raise RemoteError("unrecognized trace search response")
        _check_search_rows(op, arguments, value["traces"])
        more = value["has_more"]
        cursor = value.get("next_cursor")
        if (cursor is not None and not _is_utf8_str(cursor)) or more != bool(cursor):
            raise RemoteError("inconsistent trace continuation")
        if any(type(value.get(k, False)) is not bool for k in ("truncated", "incomplete")):
            raise RemoteError("unrecognized coverage flags")
        return "partial" if more or value.get("truncated") or value.get("incomplete") else "ok"
    if op.result == "backfill":
        if any(type(value.get(k)) is not bool for k in ("complete", "incomplete")):
            raise RemoteError("unrecognized backfill response")
        cursor = value.get("next_cursor")
        if (cursor is not None and not _is_utf8_str(cursor)) or (value["complete"] and bool(cursor)):
            raise RemoteError("inconsistent backfill continuation")
        for field in ("traces_scanned", "traces_sampled_out", "traces_excluded", "traces_live",
                      "traces_unreadable", "jobs_scheduled", "jobs_existing"):
            if field in value and (type(value[field]) is not int or not 0 <= value[field] < (1 << 63)):
                raise RemoteError("unrecognized coverage flags")
        unreadable = value.get("traces_unreadable")
        return "partial" if not value["complete"] or value["incomplete"] or bool(unreadable) else "ok"
    if op.result == "test":
        _check_test_target(body, value)
        err_val = value.get("error")
        try:
            _admit_json(err_val, max_depth=MAX_NESTING - 1, allow_lexeme=True, clone=False)
        except (ContractError, ValueError, TypeError, UnicodeError) as exc:
            raise RemoteError("unrecognized evaluator error") from exc
        if err_val:
            return "measurement_failed"
        scores = value.get("scores")
        if scores is not None and type(scores) is not list:
            raise RemoteError("unrecognized evaluator scores")
        return "unverified_measurement" if scores else "inconclusive"
    if op.result == "job":
        if not _is_utf8_str(value.get("id")) or not value["id"].strip():
            raise RemoteError("unrecognized job response")
        if name == "jobs.submit":
            _check_submission_target(body, value)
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
    return "ok"


def _derive_status(name, value, arguments, *, coverage_limitation=None):
    """The status CAT Cafe derives from a response: its interpretation, then
    the expected-revision postcondition (a client-side check, so a response
    otherwise interpretable but for another revision is measurement_mismatch).
    The one derivation for acquired responses and attested envelopes alike."""
    name = _operation_name(name)
    status = _interpret(name, value, {} if arguments is None else arguments)
    if coverage_limitation and status == "ok":
        status = "partial"
    args = {} if arguments is None else arguments
    if not _exact_dict(args):
        raise TypeError("arguments must be an object")
    if "expected_revision_id" not in args:
        return status
    expected = args["expected_revision_id"]  # null included: present, of another type
    if name not in _REVISION_POSTCONDITION or type(expected) is not str or not expected.strip():
        # Arguments claimed by hand need not have met the operation schema.
        raise TypeError("expected_revision_id is a nonblank string postcondition of "
                        "jobs.submit and jobs.get only")
    if not _is_utf8_str(expected):
        raise TypeError("expected_revision_id must be valid Unicode text")
    actual = value.get("revision_id")
    try:
        _admit_json(actual, max_depth=MAX_NESTING - 1, allow_lexeme=True, clone=False)
    except (ContractError, ValueError, TypeError, UnicodeError) as exc:
        raise RemoteError("invalid revision_id encoding") from exc
    return "measurement_mismatch" if type(actual) is not str or actual != expected else status


def _enforce_body_rules(op, body, *, observation=False):
    """Enforce catalog-declared Go encoding/json casefold body-key rules."""
    if not (op.forbidden_body_keys or op.required_body_fields or op.forced_body_flags):
        return body
    if observation and op.result == "backfill":
        # Contract fixtures from before timestamped dispatch carry civil dates.
        # Interpret their flags while checking the same order and effect.
        for key in ("from", "to"):
            if type(body.get(key)) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", body[key]):
                body[key] += "T00:00:00Z"
    folded = {}
    for key in body:
        folded.setdefault(key.translate(_GO_FOLD), []).append(key)
    for forbidden_key, msg in op.forbidden_body_keys:
        if folded.get(forbidden_key.translate(_GO_FOLD)):
            raise ContractError(msg)
    if op.required_body_fields:
        for req_key, constraint in op.required_body_fields:
            matches = folded.get(req_key.translate(_GO_FOLD), ())
            if any(k != req_key for k in matches):
                raise ContractError(op.required_body_error)
            try:
                _validate(body.get(req_key), constraint)
            except ContractError as exc:
                raise ContractError(op.required_body_error) from exc
    if op.required_body_fields is _BACKFILL_REQUIRED_FIELDS:
        start, end = _validate_trace_time(body["from"]), _validate_trace_time(body["to"])
        if end <= start:
            raise ContractError("backfill to must be after from")
        if op.effect == "paid_or_compute" and (end < 0 or start < -(1 << 63) or end >= (1 << 63)):
            raise ContractError("trace backend cannot guarantee this paid backfill stays within the requested window")
        # Go decodes matching spellings in wire order. A JSON null leaves
        # its string field unchanged. Our canonical writer sorts the keys.
        cursor = ""
        for key in sorted(folded.get("cursor", ())):
            if body[key] is not None:
                if type(body[key]) is not str:
                    raise ContractError("invalid backfill cursor")
                cursor = body[key]
        if cursor:
            _validate_trace_cursor(cursor)
    for flag_key, forced, msg in op.forced_body_flags:
        matches = folded.get(flag_key.translate(_GO_FOLD), ())
        if any(k != flag_key for k in matches) or (flag_key in body and body[flag_key] is not forced):
            # Never silently reverse an explicit flag (true would become a
            # real, paid backfill), including case variants matched by Go JSON.
            raise ContractError(msg)
        body[flag_key] = forced
    return body


def _request_arguments(name, args, *, observation=False):
    op = _OPERATIONS[name]
    schema = describe(name)["arguments"]
    if op.body:
        schema["properties"]["body"] = {"type": "object"}
    if observation and name in _REVISION_POSTCONDITION:
        # _derive_status owns the expected-revision decision and diagnostics.
        schema["properties"]["expected_revision_id"] = {}
    if observation and op.body and "body" not in args and not op.fields:
        # A historical response-only adapter could omit the native body.
        schema["required"] = []
    try:
        _admit_json(args, clone=False)
        _validate(args, schema)
        for field in op.required.split():
            if not args[field].strip():
                raise ContractError(f"{field} must be a nonblank string")
        if not observation:
            _canonical(args).encode("utf-8")
            if "expected_revision_id" in args and not args["expected_revision_id"].strip():
                raise ContractError("expected_revision_id must be a nonblank string")
        if op.body and "body" in args:
            return _enforce_body_rules(op, dict(args["body"]), observation=observation)
    except ContractError:
        raise
    except UnicodeEncodeError as exc:
        raise ContractError("arguments must be valid Unicode text") from exc
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    return None


def _build_remote_plan(name, args, origin, scope):
    """Single canonical builder for remote plans, shared by plan() and authorized()."""
    name = _operation_name(name)
    if name not in _OPERATIONS:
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
    op = _OPERATIONS[name]
    body = _request_arguments(name, args)
    path = op.path.format(**{k: _segment(args[k]) for k in op.fields.split()})
    project_segment = None if op.global_route else _segment(scope["project"])
    if project_segment is not None:
        path = "/api/projects/" + project_segment + path
    query = {k: args[k] for k in op.query.split() if k in args}
    if "store_id" in scope and op.result in ("backfill", "search"):
        start, end = (_scan_bounds(args, "start", "end") if op.result == "search" else
                      _scan_bounds(body, "from", "to"))
        restriction = _managed_scan_restriction(args, start, end)
        if restriction:
            raise ScopeError(restriction)
    try:
        raw_body = _body_bytes(body)
    except RecursionError as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    _check_request_budget(path, query, raw_body, project_segment=project_segment)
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
        args = _admit_json(args)
    except ContractError:
        raise
    except UnicodeEncodeError as exc:
        raise ContractError("arguments must be valid Unicode text") from exc
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc
    if name in _LOCAL:
        try:
            planned = {"operation": name, "effect": "local", "effective": args, "data": _local(name, args)}
            _admit_json(planned["data"], clone=False)
            return _decode(_canonical(planned), max_depth=None)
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
    # Preserve separate snapshots of the computed body and effective arguments.
    try:
        return _decode(_canonical(planned), max_depth=None)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ContractError("arguments must be canonical JSON") from exc


def _validate_prepared(fixed, *, label="invalid prepared operation"):
    op_name = fixed.get("operation")
    effect = fixed.get("effect")
    if type(op_name) is str and op_name in _LOCAL:
        if set(fixed) != {"operation", "effect", "effective", "data"} or effect != "local":
            raise ContractError(label)
        args = fixed["effective"]
        _admit_json(args, clone=False)
        if _canonical(_local(op_name, args)) != _canonical(fixed["data"]):
            raise ContractError(f"{label}: does not match canonical plan")
        return op_name, effect
    expected_keys = {"operation", "effect", "method", "path", "origin",
                     "query", "body", "scope", "effective"}
    if set(fixed) != expected_keys:
        raise ContractError(label)
    rebuilt = _build_remote_plan(op_name, fixed["effective"],
                                 fixed["origin"], fixed["scope"])
    if _canonical(rebuilt) != _canonical(fixed):
        raise ContractError(f"{label}: does not match canonical plan")
    return op_name, effect


def authorized(prepared, authorize):
    """Return an immutable snapshot of the exact operation admitted by the host.

    The host's authorize(operation, scope, effective) sees the whole scope,
    origin included (scope_of): the target server is part of what it admits."""
    try:
        if not _exact_dict(prepared):
            raise ContractError("invalid prepared operation")
        fixed = _admit_json(prepared, max_depth=MAX_NESTING + 8)
        op_name, effect = _validate_prepared(fixed)
        snapshot = _canonical(fixed)
        snapshot.encode("utf-8")
        if effect not in {"local", "read"}:
            callback_scope = {"origin": fixed["origin"], **fixed["scope"]}
            scope_snapshot = _canonical(callback_scope)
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
            _admit_json(callback_scope, clone=False)
            _admit_json(fixed, max_depth=MAX_NESTING + 8, clone=False)
            unchanged = (_canonical(callback_scope) == scope_snapshot and
                         _canonical(fixed) == snapshot)
        except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
            raise ContractError("authorization callback changed admitted operation") from exc
        if not unchanged:
            raise ContractError("authorization callback changed admitted operation")
    admitted = Admitted(snapshot)
    object.__setattr__(admitted, "_issued_snapshot", snapshot)
    return admitted


def _decode_admitted(admitted):
    snap = admitted.snapshot
    if type(snap) is not str:
        raise ContractError("admitted operation snapshot must be a string")
    try:
        prepared = _decode(snap, max_depth=MAX_NESTING + 8)
        if not _exact_dict(prepared):
            raise ContractError("admitted operation must be an object")
        if admitted._issued_snapshot is snap:
            # authorized() validated this exact immutable snapshot before issuance.
            return prepared
        _admit_json(prepared, max_depth=MAX_NESTING + 8, clone=False)
        _, effect = _validate_prepared(prepared, label="invalid admitted operation")
        if effect in _EFFECTFUL_CLASSES:
            raise ContractError("effectful operation requires host-issued admission")
        if _canonical(prepared) != snap:
            raise ContractError("admitted operation is not valid canonical JSON")
    except ContractError:
        raise
    except (ValueError, TypeError, UnicodeError, RecursionError, KeyError) as exc:
        raise ContractError("admitted operation is not valid canonical JSON") from exc
    return prepared


def _normalized_bytes(value):
    raw = _canonical(value).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ContractError("normalized response exceeds byte budget")
    return raw


def _acquire_prepared(prepared, client):
    name = prepared["operation"]
    if prepared["effect"] == "local":
        try:
            raw = _normalized_bytes(prepared["data"])
        except ContractError as exc:
            return {"operation": name, "status": "failed", "error": str(exc)}, None
        return {"operation": name, "status": "acquired", "data": prepared["data"]}, raw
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
        return {**envelope, "status": refused, "error": "request not sent: " + _safe_error_text(exc)}, None
    except RemoteError as exc:
        return {**envelope, "status": unknown, "error": _safe_error_text(exc)}, None
    if type(received) is Capture:
        return {**envelope, "status": "acquired", "capture": received.evidence()}, None
    try:
        data = _admit_json(received)
        raw = _normalized_bytes(data)
    except ContractError as exc:
        return {**envelope, "status": unknown, "error": _safe_error_text(exc)}, None
    except (ValueError, TypeError, RuntimeError):
        return {**envelope, "status": unknown, "error": "response is not admissible JSON/capture"}, None
    return {**envelope, "status": "acquired", "data": data}, raw


def acquire(admitted, client):
    """Realize the admitted operation; return bounded evidence before interpretation."""
    if type(admitted) is not Admitted:
        raise ContractError("acquire requires an admitted operation")
    envelope, _ = _acquire_prepared(_decode_admitted(admitted), client)
    return envelope


def _admit_effect(effect, operation=None):
    if type(effect) is not str or effect not in _VALID_EFFECTS:
        label = _safe_error_text(effect) if type(effect) is str else type(effect).__name__
        raise ContractError(f"unrecognized effect class: {label!r}")
    op_name = _operation_name(operation)
    if op_name is not None:
        expected = (_OPERATIONS[op_name].effect if op_name in _OPERATIONS
                    else "local" if op_name in _LOCAL else None)
        if expected is not None and effect != expected:
            raise ContractError(
                f"effect class {effect!r} differs from catalog effect {expected!r} for {_safe_error_text(op_name)!r}")
    return effect


def _unknown_status(effect):
    return "effect_unknown" if _admit_effect(effect) in _EFFECTFUL_CLASSES else "failed"


@dataclass(frozen=True, slots=True)
class _EvaluatedObservation:
    """Single-pass evaluation result shared by admit_observation() and send()."""
    decision: dict
    observed_status: str | None = None
    observed_error: str | None = None
    has_decoded_data: bool = False
    decoded_data: object = None


def _finalize_projection(decision, name, data_val, verified_capture, envelope, *, proposed, withholding, normalized_bytes):
    """Build (or verify) a frozen MeasurementProjection once and attach to decision.

    Returns (ok, reason_if_inconsistent). When ok is False, the projection
    itself failed (status_inconsistent). When ok is True, withholding or
    proposed mismatch sets projection_rejected on decision without marking
    status_inconsistent.
    """
    try:
        projection = _measurement_projection(name, data_val, verified_capture, normalized_bytes=normalized_bytes)
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        return False, _safe_error_text(exc)[:256] or type(exc).__name__
    if projection is None:
        return False, "response does not carry completed measurements"
    try:
        if withholding:
            projection = projection.withhold(envelope["measurement_withhold"])
        projection_dict = projection.to_dict()
        if proposed:
            proposed_val = _admit_json(envelope["measurement_projection"])
            if _canonical(proposed_val) != _canonical(projection_dict):
                raise ContractError("supplied projection differs from canonical interpretation")
        decision["measurement_projection"] = projection_dict
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        decision["projection_rejected"] = _safe_error_text(exc)[:256] or type(exc).__name__
    return True, None


def _evaluate_observation(envelope, arguments, effect, *, normalized_bytes=None):
    """Single-pass canonical evaluator for acquired evidence and attested assertions.

    Preconditions: _admit_effect(effect), _exact_dict(envelope), and
    _admit_effect(effect, envelope.get("operation")) have already succeeded.
    Capture verification, JSON admission, status derivation, and measurement
    projection each execute at most once per call.
    """
    raw_op = envelope.get("operation")
    name = _operation_name(raw_op)
    raw_status = envelope.get("status")
    has_data = "data" in envelope
    data_val = envelope.get("data")
    has_capture = "capture" in envelope
    cap_val = envelope.get("capture")
    proposed = "measurement_projection" in envelope
    withholding = "measurement_withhold" in envelope
    known_op = name is not None and (name in _OPERATIONS or name in _LOCAL)
    unknown = _unknown_status(effect)
    acquired = type(raw_status) is str and raw_status == "acquired"
    decision = {"contract": INTERPRETATION_CONTRACT}

    def fail_inconsistent(reason, *, eligible_flag=False, has_decoded=False, decoded=None):
        out = {**decision, "status_inconsistent": True, "status_reason": reason}
        if proposed or withholding or eligible_flag:
            out["projection_rejected"] = reason
        if acquired:
            out["observed_status"] = unknown
            out["observed_error"] = reason
        return _EvaluatedObservation(
            decision=out, observed_status=unknown, observed_error=reason,
            has_decoded_data=has_decoded, decoded_data=decoded,
        )

    verified_capture = None
    derived_error = None
    # These acknowledgements compare values supplied to a native write. Use
    # the exact returned decimal for that relation and ordinary JSON for data.
    exact_write = name in _OPERATIONS and _OPERATIONS[name].result in ("score", "example", "import", "rule", "template")
    limitation = _coverage_limitation(name, arguments, envelope.get("scope"))
    if acquired:
        early_error = None
        payload = None
        if has_capture:
            verified_capture, payload, err = _verify_capture(
                cap_val, expected_data=data_val, check_data=has_data, preserve_decimals=exact_write,
            )
            if err is not None:
                early_error = err
            else:
                payload, wire = payload
        elif not has_data:
            early_error = "acquired response has no data"
        elif normalized_bytes is not None:
            payload = data_val
        else:
            try:
                payload = _admit_json(data_val, clone=True)
                normalized_bytes = _normalized_bytes(payload)
            except (ContractError, ValueError, UnicodeError, RecursionError, TypeError):
                early_error = "response is not admissible JSON/capture"
        if early_error is not None:
            decision["observed_status"] = unknown
            decision["observed_error"] = early_error
            if proposed or withholding:
                decision["projection_rejected"] = "operation or status carries no measurement"
            return _EvaluatedObservation(
                decision=decision, observed_status=unknown, observed_error=early_error,
            )
        try:
            status = _derive_status(raw_op, wire if has_capture else payload, arguments, coverage_limitation=limitation)
        except (RemoteError, TypeError, AttributeError, KeyError) as exc:
            err_text = _safe_error_text(exc)
            decision["observed_status"] = unknown
            decision["observed_error"] = err_text
            if not has_data:
                decision["data_from_capture"] = True
            if proposed or withholding:
                decision["projection_rejected"] = "operation or status carries no measurement"
            return _EvaluatedObservation(
                decision=decision, observed_status=unknown, observed_error=err_text,
                has_decoded_data=True, decoded_data=payload,
            )
        if status == "measurement_mismatch":
            derived_error = "expected evaluator revision not established"
    else:
        status = raw_status
        payload = data_val
        eligible_attested = (type(status) is str and status in ("unverified_measurement", "inconclusive") and
                             name in _MEASUREMENT_OPERATIONS)
        if type(status) is not str or status not in _ATTESTED_STATUSES:
            return fail_inconsistent("unrecognized observation status", eligible_flag=eligible_attested)
        if not known_op:
            return fail_inconsistent("unknown operation", eligible_flag=eligible_attested)
        if status == "failed" and effect in _EFFECTFUL_CLASSES:
            return fail_inconsistent("effectful operation does not report terminal failed", eligible_flag=eligible_attested)
        if status in ("rejected", "effect_unknown") and effect not in _EFFECTFUL_CLASSES:
            return fail_inconsistent(f"read or local operation does not report {status}", eligible_flag=eligible_attested)
        if status == "rejected" and (has_capture or has_data):
            # rejected establishes that nothing was sent; any response evidence
            # (a capture or response data) contradicts it.
            evidence = "HTTP capture" if has_capture else "response data"
            return fail_inconsistent(f"{evidence} does not establish effect non-execution", eligible_flag=eligible_attested)
        if status in (*_INTERPRETED, "measurement_mismatch"):
            # Require data before decoding capture so missing-data outcomes
            # never depend on ambient int_max_str_digits or stack depth.
            if not has_data:
                return fail_inconsistent(f"status {status} is not established by the response", eligible_flag=eligible_attested)
            if has_capture:
                verified_capture, payload, err = _verify_capture(
                    cap_val, expected_data=data_val, check_data=True, preserve_decimals=exact_write,
                )
                if err is not None:
                    return fail_inconsistent("positive status lacks a complete successful capture", eligible_flag=eligible_attested)
                payload, wire = payload
            else:
                try:
                    payload = _admit_json(data_val)
                    normalized_bytes = _normalized_bytes(payload)
                except (ContractError, ValueError, TypeError, RecursionError, UnicodeError):
                    return fail_inconsistent("response is not admissible JSON", eligible_flag=eligible_attested)
            try:
                derived = _derive_status(name, wire if has_capture else payload, arguments, coverage_limitation=limitation)
            except (KeyError, RemoteError, TypeError, AttributeError):
                derived = None
            if derived != status:
                reason = (f"status {status} is not established by the response ({derived})"
                          if derived else f"status {status} is not established by the response")
                return fail_inconsistent(reason, eligible_flag=eligible_attested)

    if status == "partial" and limitation:
        decision["coverage_limitation"] = limitation

    # Shared collection-encoding and measurement-projection tail.
    eligible = status in ("unverified_measurement", "inconclusive") and name in _MEASUREMENT_OPERATIONS
    if status == "ok" and name in _OPERATIONS and _OPERATIONS[name].collection in ("array", "nullable_array"):
        coll = _OPERATIONS[name].collection
        if type(payload) is list:
            decision["collection_encoding"] = "array"
        elif payload is None and coll == "nullable_array":
            decision["collection_encoding"] = "null"
        else:
            return fail_inconsistent(
                f"status {status} is not established by the response",
                eligible_flag=eligible, has_decoded=acquired, decoded=payload,
            )

    if not eligible:
        if proposed or withholding:
            decision["projection_rejected"] = "operation or status carries no measurement"
    else:
        ok, fail_reason = _finalize_projection(
            decision, name, payload, verified_capture, envelope,
            proposed=proposed, withholding=withholding, normalized_bytes=normalized_bytes,
        )
        if not ok:
            # v9 acquired invalid-projection downgrade: status_inconsistent=True,
            # observed_status=unknown, observed_error=fail_reason, NO data_from_capture.
            return fail_inconsistent(
                fail_reason, eligible_flag=True, has_decoded=acquired, decoded=payload,
            )

    if acquired:
        decision["observed_status"] = status
        if derived_error is not None:
            decision["observed_error"] = derived_error
        if not has_data:
            decision["data_from_capture"] = True
        return _EvaluatedObservation(
            decision=decision, observed_status=status, observed_error=derived_error,
            has_decoded_data=True, decoded_data=payload,
        )
    return _EvaluatedObservation(decision=decision)


def admit_observation(envelope, arguments, effect):
    """Canonical decision for acquired evidence or a caller-attested assertion.

    For acquired captures, retain only a decision to decode the captured
    data, not a second copy of the body. Generic decoding is deterministic.
    """
    _admit_effect(effect)
    if type(envelope) is dict:
        envelope = envelope.copy()
    if not _exact_dict(envelope):
        return {"contract": INTERPRETATION_CONTRACT, "status_inconsistent": True,
                "status_reason": "observation envelope must be an object"}
    _admit_effect(effect, envelope.get("operation"))
    if type(arguments) is dict:
        arguments = arguments.copy()
        if type(arguments.get("body")) is dict:
            arguments["body"] = arguments["body"].copy()
    for key in ("scope", "measurement_withhold"):
        if type(envelope.get(key)) is dict:
            envelope[key] = envelope[key].copy()
    return _evaluate_observation(envelope, arguments, effect).decision


def send(admitted, client):
    """Standalone composition: acquire, interpret, and present."""
    if type(admitted) is not Admitted:
        raise ContractError("send requires an admitted operation")
    prepared = _decode_admitted(admitted)
    acquired, normalized_bytes = _acquire_prepared(prepared, client)
    if prepared["effect"] == "local":
        # _validate_prepared established this exact deterministic calculation.
        return {**acquired, "status": "ok"} if acquired["status"] == "acquired" else acquired
    ev = _evaluate_observation(acquired, prepared["effective"], prepared["effect"],
                               normalized_bytes=normalized_bytes)
    result = dict(acquired)
    if acquired["status"] == "acquired":
        result.pop("error", None)
        result["status"] = ev.observed_status
        if ev.observed_error is not None:
            result["error"] = ev.observed_error
        if ev.has_decoded_data:
            result["data"] = ev.decoded_data
    elif ev.decision.get("status_inconsistent"):
        result["status"] = ev.observed_status
        result["error"] = ev.observed_error
    for key in ("measurement_projection", "projection_rejected", "collection_encoding", "coverage_limitation"):
        if key in ev.decision:
            result[key] = ev.decision[key]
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
    parser.add_argument("operation", choices=["list", "describe", *_OPERATIONS, *_LOCAL])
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
            result = ([describe(name) for name in (*_OPERATIONS, *_LOCAL)]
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
                args = _decode(raw)
            else:
                args = _decode("{}" if ns.args is None else ns.args)
            client = None if ns.operation in _LOCAL else Client.from_env()
            prepared = authorized(plan(ns.operation, args, client), lambda *_: ns.allow_effect)
    except (ContractError, OSError, ValueError, RecursionError) as exc:
        # Nothing executed: exit 2 even if the rejection cannot be written.
        return _emit(_canonical({"operation": ns.operation, "status": "rejected", "error": _safe_error_text(exc)}),
                     2, 2, f"{ns.operation} was rejected before execution; the rejection could not be written")
    if prepared is not None:
        result = send(prepared, client)
    code = 1 if isinstance(result, dict) and result.get("status") in {"failed", "rejected", "effect_unknown", "measurement_failed", "measurement_mismatch"} else 0
    # The operation already ran: never report it as rejected. A lost result
    # exits 1; treat a sent effect as ambiguous.
    try:
        rendered = _canonical(result)
    except RecursionError:
        effect = _OPERATIONS[ns.operation].effect if ns.operation in _OPERATIONS else "local"
        fallback = {
            "operation": ns.operation,
            **({"scope": result["scope"]} if isinstance(result, dict) and "scope" in result else {}),
            "status": _unknown_status(effect),
            "error": "response exceeds JSON encoding recursion limit",
            **({"capture": result["capture"]} if isinstance(result, dict) and "capture" in result else {}),
        }
        if isinstance(result, dict) and isinstance(result.get("data"), dict) and isinstance(result["data"].get("id"), str):
            fallback["id"] = result["data"]["id"]
        rendered = _canonical(fallback)
        code = 1
    return _emit(rendered, code, 1, f"{ns.operation} ran, but its result could not be written")


def _ascii_json_escape(match):
    cp = ord(match.group(0))
    if cp <= 0xFFFF:
        return f"\\u{cp:04x}"
    cp -= 0x10000
    return f"\\u{0xD800 | (cp >> 10):04x}\\u{0xDC00 | (cp & 0x3FF):04x}"


def _ascii_json(text):
    """Escape non-ASCII code points as RFC 8259 \\uXXXX without re-parsing JSON."""
    if text.isascii():
        return text
    return re.sub(r"[^\x00-\x7f]", _ascii_json_escape, text)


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


def _emit(text, code, lost, context):
    frame = text + "\n"
    try:
        if not _compatible_frame(sys.stdout, frame):
            raise ValueError("stdout encoding is not UTF-8")
        _write_frame(sys.stdout, frame)
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        header = f"{context}: {exc}; it follows:"
        with contextlib.suppress(OSError, ValueError, AttributeError, TypeError):
            if not _compatible_frame(sys.stderr, header + "\n" + frame):
                header = header.encode("ascii", "backslashreplace").decode("ascii")
                text = _ascii_json(text)
            _write_frame(sys.stderr, f"{header}\n{text}\n")
        return lost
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
