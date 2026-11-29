# /// script
# requires-python = ">=3.11"
# dependencies = ["gamelan==0.0.11"]
# ///
"""A durable Gamelan session with explicit CAT Cafe operation dispatch."""
import argparse
import base64
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys

VERSION = "0.0.11"
RESULT_FIELDS = {"key", "outcome", "result", "receipt"}
CAT_FORMS = ({"type", "key", "operation", "arguments"},
             {"type", "key", "operation", "arguments_json"})
EFFECTS = ("paid_or_compute", "write", "ongoing")
RECEIPTS = {"resolve", "cat-observe", "abandon", "decline"}
STORE_VERSION = 7


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def integer(text):
    value = int(text)
    require(-(2**63) <= value < 2**63, "integer outside signed 64-bit range")
    return value


def unsupported(text):
    raise ValueError("unsupported numeric value: " + text)


def decode(text):
    return json.loads(text, object_pairs_hook=unique, parse_int=integer,
                      parse_float=unsupported, parse_constant=unsupported)


def read(path):
    return decode(Path(path).read_text(encoding="utf-8"))


def shape(value, keys):
    require(isinstance(value, dict) and set(value) == set(keys),
            "expected object with fields: " + ", ".join(sorted(keys)))


def name(value):
    return isinstance(value, str) and bool(value.strip())


def tag(value):
    return name(value) and ":" not in value


def expanded(value):
    if isinstance(value, dict):
        require(value.get("op") != "Macro", "expand macros before admission")
        for v in value.values():
            expanded(v)
    elif isinstance(value, list):
        for v in value:
            expanded(v)


def external_json(text):
    value = json.loads(text, object_pairs_hook=unique, parse_constant=unsupported)
    encode(value)
    return value


def cat_request(request):
    return "operation" in request


def cat_arguments(request):
    """A record composes safely; JSON text carries fractional numbers."""
    if "arguments" in request:
        return request["arguments"]
    return external_json(request["arguments_json"])


def conforms(actual, expected):
    """Every field of expected is present in actual with a conforming value."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            k in actual and conforms(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return (isinstance(actual, list) and len(actual) == len(expected) and
                all(map(conforms, actual, expected)))
    return type(actual) is type(expected) and actual == expected


def validate_scope(scope):
    shape(scope, {"origin", "workspace", "project"})
    require(all(map(name, scope.values())), "incomplete CAT Cafe scope")


def validate_binding(binding):
    shape(binding, {"effect", "scope", "authorization"})
    effect = binding["effect"]
    require(effect in ("local", "read", *EFFECTS), "unknown CAT Cafe effect class")
    if effect == "local":
        require(binding["scope"] is None, "local operation has no remote scope")
    else:
        validate_scope(binding["scope"])
    grant = binding["authorization"]
    if effect in EFFECTS:
        require(isinstance(grant, str) and len(grant) == 64 and
                set(grant) <= set("0123456789abcdef"),
                "effect claim must record its authorization digest")
    else:
        require(grant is None, "read/local operation carries no authorization")


def cat_observation(item, envelope_json):
    require(isinstance(envelope_json, str), "CAT Cafe response must be JSON text")
    envelope = external_json(envelope_json)
    require(isinstance(envelope, dict) and
            envelope.get("operation") == item["request"]["operation"],
            "CAT Cafe operation mismatch")
    binding = item["binding"]
    scope = binding["scope"]
    expected_scope = None if scope is None else {
        k: scope[k] for k in ("workspace", "project")
    }
    require(envelope.get("scope") == expected_scope, "CAT Cafe response scope mismatch")
    status = envelope.get("status")
    require(status in ("ok", "partial", "pending", "unverified_measurement",
                       "inconclusive", "measurement_failed", "measurement_mismatch", "failed", "rejected",
                       "effect_unknown"), "unrecognized CAT Cafe result status")
    result = {"status": status, "envelope_json": envelope_json,
              "data_projected": False, "scope": scope}
    capture = envelope.get("capture")
    if "capture" in envelope:
        result["capture_verified"] = capture_integrity(envelope)
        if not result["capture_verified"]:
            # Retain the original envelope. Its claimed data cannot become
            # a positive domain observation when byte custody fails.
            result["status"] = ("effect_unknown" if binding["effect"] in EFFECTS else "failed")
            result["error"] = "CAT Cafe capture integrity mismatch"
            return result, cat_summary(result, envelope)
    if item["request"]["operation"] == "jobs.get" and status in (
            "pending", "unverified_measurement", "inconclusive", "measurement_failed",
            "measurement_mismatch", "ok"):
        require(isinstance(envelope.get("data"), dict) and
                envelope["data"].get("id") == cat_arguments(item["request"]).get("job_id"),
                "job response identity differs from request")
    if item["request"]["operation"] in ("jobs.submit", "jobs.get"):
        expected = cat_arguments(item["request"]).get("expected_revision_id")
        if expected is not None and status in (
                "pending", "unverified_measurement", "inconclusive", "measurement_failed", "ok"):
            require(isinstance(envelope.get("data"), dict) and
                    envelope["data"].get("revision_id") == expected,
                    "expected evaluator revision not established")
    if "data" in envelope:
        try:
            result["data"] = decode(encode(envelope["data"]))
            result["data_projected"] = True
        except ValueError:
            # One fractional field must not hide the whole structure.
            exact = exact_projection(envelope, envelope_json, result.get("capture_verified"))
            if exact is not None:
                result["data_exact"] = exact
        if isinstance(envelope["data"], dict) and status not in ("failed", "rejected"):
            for field in ("id", "next_cursor", "revision_id"):
                value = envelope["data"].get(field)
                if isinstance(value, str):
                    result[field] = value
    if "measurement_projection" in envelope:
        projection = envelope["measurement_projection"]
        reason = projection_rejection(status, projection, envelope,
                                      result.get("capture_verified"))
        if reason is None:
            result["measurement_projection"] = decode(encode(projection))
        else:
            result["projection_rejected"] = reason
    return result, cat_summary(result, envelope)


@dataclass(frozen=True)
class Lexeme:
    """A JSON number's literal text."""
    text: str


def lexical_json(source, *, keep_integers=True):
    """Parse JSON keeping every number outside the VM's domain as its text."""
    def whole(text):
        if keep_integers and -(2**63) <= int(text) < 2**63:
            return int(text)
        return Lexeme(text)
    return json.loads(source, object_pairs_hook=unique, parse_int=whole,
                      parse_float=Lexeme, parse_constant=unsupported)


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

        return decode(encode({"source": source, "value": walk(value, []), "numbers": numbers}))
    except (ValueError, RecursionError, KeyError, TypeError):
        return None


DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?")


def projection_rejection(status, projection, envelope, verified):
    """Why a measurement projection cannot be admitted, or None.

    CAT Cafe owns which rows are numeric, missing or invalid. Gamelan admits
    a projection only when every value it supplies is witnessed by the
    evidence it names; it can suppress a value, never fabricate one.
    """
    if status not in ("unverified_measurement", "inconclusive"):
        return "status carries no measurement"
    if not isinstance(projection, dict):
        return "projection is not an object"
    capture = envelope.get("capture")
    source = projection.get("source")
    try:
        if source == "capture":
            if not (verified is True and isinstance(capture, dict) and
                    capture.get("complete") is True and
                    projection.get("capture_sha256") == capture.get("sha256")):
                return "projection is not bound to a verified complete capture"
            text = base64.b64decode(capture["body"], validate=True)
        elif source == "normalized":
            if capture is not None:
                return "normalized projection although a capture is present"
            if "data" not in envelope:
                return "no data witnesses the projection"
            text = encode(envelope["data"])
        else:
            return "unknown projection source"
        decode(encode(projection))
        return unwitnessed(projection, lexical_json(text, keep_integers=False))
    except (ValueError, RecursionError, TypeError) as exc:
        return "projection cannot be checked: " + str(exc)[:128]


def unwitnessed(projection, evidence):
    if not isinstance(evidence, dict):
        return "evidence is not an object"
    for key in ("id", "trace_id", "span_id", "evaluator_template_id", "revision_id"):
        if key in projection and projection[key] != evidence.get(key):
            return key + " differs from the evidence"
    metrics = projection.get("metrics")
    if not isinstance(metrics, dict):
        return "metrics is not an object"
    rows = evidence.get("scores") if isinstance(evidence.get("scores"), list) else []
    for metric, record in metrics.items():
        if not isinstance(record, dict):
            return f"metric {metric} is not an object"
        status = record.get("status")
        if status not in ("numeric", "categorical"):
            if "value" in record or "label" in record:
                return f"metric {metric} supplies a value without a value status"
            continue
        matches = [r for r in rows if isinstance(r, dict) and r.get("metric_name") == metric]
        if len(matches) != 1:
            return f"metric {metric} is not uniquely witnessed"
        row = matches[0]
        if record.get("score_type") != row.get("score_type"):
            return f"metric {metric} score type differs from the evidence"
        if status == "categorical":
            if record.get("label") != row.get("label") or row.get("score") is not None:
                return f"metric {metric} label is not the evidence's"
            continue
        score = row.get("score")
        if not (isinstance(score, Lexeme) and
                record.get("value") == {"kind": "decimal", "text": score.text}):
            return f"metric {metric} value is not the evidence's number"
        # The same bounded grammar compare.paired accepts.
        if len(score.text) > 128 or not DECIMAL.fullmatch(score.text):
            return f"metric {metric} number is outside the bounded decimal grammar"
        if row.get("score_type") == "binary" and Decimal(score.text) not in (0, 1):
            return f"metric {metric} binary score is not zero or one"
    return None


def capture_integrity(envelope):
    """Check captured bytes and their normalized data, not caller authenticity."""
    capture = envelope.get("capture")
    if not isinstance(capture, dict):
        return False
    try:
        if (capture.get("encoding") != "base64" or
                not isinstance(capture.get("body"), str) or
                type(capture.get("bytes")) is not int or
                type(capture.get("complete")) is not bool):
            return False
        raw = base64.b64decode(capture["body"], validate=True)
        if len(raw) != capture["bytes"] or hashlib.sha256(raw).hexdigest() != capture.get("sha256"):
            return False
        if "data" in envelope:
            # Canonical normalized comparison distinguishes bool/int and
            # int/float. Original numeric lexemes come from CAT Cafe's
            # typed projection, never this lossy equality test.
            if not capture["complete"] or encode(external_json(raw)) != encode(envelope["data"]):
                return False
        return True
    except (ValueError, RecursionError, TypeError, UnicodeError):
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
    summary = {k: result[k] for k in ("status", "data_projected", "scope", "id", "next_cursor", "revision_id")
               if k in result}
    summary["envelope"] = evidence_ref(result["envelope_json"])
    if "capture_verified" in result:
        summary["capture_verified"] = result["capture_verified"]
    if "measurement_projection" in result:
        projection = result["measurement_projection"]
        summary["measurement_projection"] = {
            "source": projection.get("source"), "sha256": digest(projection)}
    if "projection_rejected" in result:
        summary["projection_rejected"] = result["projection_rejected"]
    if "data_exact" in result:
        summary["data_exact"] = {"source": result["data_exact"]["source"],
                                 "numbers": len(result["data_exact"]["numbers"])}
    if "data" in envelope:
        summary["data_sha256"] = digest(envelope["data"])
    error = result.get("error", envelope.get("error"))
    if isinstance(error, str):
        summary["error"] = error[:256]
    capture = envelope.get("capture")
    if isinstance(capture, dict):
        summary["capture"] = {
            k: capture[k] for k in ("bytes", "sha256", "complete", "http_status")
            if k in capture and (type(capture[k]) in (int, bool, type(None)) or
                                 (type(capture[k]) is str and len(capture[k]) <= 128))}
    return summary


def public(record):
    """A record as the view shows it: evidence summaries in place of results."""
    out = dict(record)
    summary = out.pop("summary", None)
    if summary is not None:
        out["result"] = summary
    for key in ("observations", "late_observations"):
        if key in out:
            out[key] = [public(x) for x in out[key]]
    return out


def full(record):
    """A record with its complete results, as `show` returns it."""
    out = {k: v for k, v in record.items() if k != "summary"}
    for key in ("observations", "late_observations"):
        if key in out:
            out[key] = [full(x) for x in out[key]]
    return out


def receipt_summary(operation):
    if "envelope_json" not in operation:
        return operation
    out = {k: v for k, v in operation.items() if k != "envelope_json"}
    out["envelope"] = evidence_ref(operation["envelope_json"])
    return out


def kernel():
    require(importlib.metadata.version("gamelan") == VERSION,
            "Gamelan SDK version differs from the pinned version")
    from gamelan import SessionRunner, SessionConfig, load_transducer, validate
    return SessionRunner, SessionConfig, load_transducer, validate


class Machine:
    def __init__(self, program, run=None):
        shape(program, {"version", "transducers", "stimuli", "routes", "complete"})
        require(type(program["version"]) is int and program["version"] == 1,
                "unsupported program version")
        require(run is None or name(run), "invalid run identity")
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
        loaded = [load(encode(td)) for td in tds]
        errors = validate(loaded)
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
        config = Config(encode({
            "dispatch_rules": [{"request_type": k, "result_type": v}
                               for k, v in sorted(routes.items())],
            "outbound_checks": [], "inbound_checks": [],
        }))
        self.runner = Runner(loaded, config)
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
        self.view()

    def disputes(self):
        affirmed = {rev for decision in self.affirmations for rev in decision["late_revisions"]}
        return [entry["revision"] for entry in self.late
                if entry["requires_review"] and entry["revision"] not in affirmed]

    def view(self):
        state = self.runner.get_state()
        done = state[self.program["complete"]]
        require(type(done) is bool, "completion slot ceased to be Boolean")
        require(set(state) == self.slots, "kernel changed declared slot set")
        keys = [item["request"]["key"] for item in self.work.values()]
        require(len(keys) == len(set(keys)), "duplicate outstanding obligation")
        if self.fault is None:
            require(sorted(keys) == sorted(self.runner.pending),
                    "kernel pending and outstanding obligations disagree")
        available = [public(i) for i in self.work.values() if i["state"] == "ready"]
        disputed = self.disputes()
        ready, blocked = ([], available) if self.fault or disputed else (available, [])
        claimed = [public(i) for i in self.work.values() if i["state"] == "claimed"]
        status = ("faulted" if self.fault else "disputed" if disputed else
                  "awaiting_effects" if self.work else "complete" if done else "quiescent")
        return {"run": self.run, "revision": self.revision, "status": status,
                "program": digest(self.program), "kernel": VERSION,
                "fault": self.fault, "state": state, "ready": ready,
                "blocked": blocked, "claimed": claimed,
                "completed": [public(i) for i in self.completed],
                "late_evidence": self.late, "disputes": disputed,
                "affirmations": self.affirmations, "cat_scopes": self.cat_scopes}

    def show(self, oid):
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
        require(isinstance(data, dict) and not self.slots.intersection(data),
                "event must be an object without slot shadowing")
        require(self.runner.check_inbound(event_tag, data) is None,
                "inbound checks are not supported")
        result = self.runner.fold_event(event_tag, data)
        keys = {item["request"]["key"] for item in self.work.values()}
        admitted = []
        for i, action in enumerate(result.requests):
            request = action.request
            require(action.action == "Dispatch" and isinstance(request, dict),
                    "unsupported checked or non-record request")
            if cat_request(request):
                require(set(request) - {"scope"} in CAT_FORMS and name(request["operation"]) and
                        ("arguments" in request or
                         isinstance(request["arguments_json"], str)) and
                        isinstance(cat_arguments(request), dict),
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
            require(isinstance(key, str) and key.startswith(kind + ":") and
                    name(key[len(kind) + 1:]) and key not in keys,
                    "malformed or duplicate request key")
            keys.add(key)
            admitted.append((f"{self.revision}.{i}", request))
        # Admit the whole batch or none of it.
        for oid, request in admitted:
            self.work[oid] = {"id": oid, "state": "ready", "request": request,
                              "result_tag": self.program["routes"][request["type"]]}

    def receipt(self, operation):
        """Validate attribution without evaluating a successor."""
        op = operation.get("op")
        fields = {
            "resolve": {"outcome", "result"},
            "cat-observe": {"envelope_json"},
            "abandon": {"reason"},
            "decline": {"reason"},
        }
        require(op in fields, "not a receipt operation")
        shape(operation, {"op", "run", "id", "receipt"} | fields[op])
        require(operation["run"] == self.run, "receipt names a different run")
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
            result, summary = cat_observation(item, operation["envelope_json"])
            require(result["status"] != "effect_unknown" or
                    item["binding"]["effect"] in EFFECTS,
                    "only a potentially effectful invocation can be effect_unknown")
            outcome = "observed"
        elif op == "resolve":
            require(not cat_request(item["request"]), "CAT Cafe results must use cat-observe")
            outcome = operation["outcome"]
            require(outcome in ("succeeded", "failed", "cancelled", "denied"),
                    "terminal outcome required")
            result = operation["result"]
        else:
            require(not late and name(operation["reason"]), "abandon requires claimed work and reason")
            outcome = "unresolved"
            retained = item.get("observations", [])
            result = {"reason": operation["reason"], "observations": [full(o) for o in retained]}
            if any("summary" in o for o in retained):
                summary = {"reason": operation["reason"],
                           "observations": [public(o) for o in retained]}
        return item, late, outcome, result, summary

    def apply(self, operation, rejection=None):
        require(isinstance(operation, dict), "operation must be an object")
        op = operation.get("op")
        self.revision += 1
        if op in ("event", "claim", "admit-scope"):
            require(rejection is None and self.fault is None,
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
            require(operation["tag"] in self.program["stimuli"], "undeclared stimulus")
            self.fold(operation["tag"], data)
        elif op == "claim":
            oid = operation.get("id")
            require(name(oid) and oid in self.work and
                    self.work[oid]["state"] == "ready", "obligation is not ready")
            item = self.work[oid]
            if cat_request(item["request"]):
                shape(operation, {"op", "id", "binding"})
                binding = operation["binding"]
                validate_binding(binding)
                scope = binding["scope"]
                intended = item["request"].get("scope")
                if intended is not None:
                    require(intended == scope, "CAT Cafe request scope differs from claim")
                if scope is not None:
                    # Explicitly scoped work never establishes the default
                    # through scheduling order. Before the first remote
                    # claim in a mixed batch, the caller fixes the default.
                    if not self.cat_scopes:
                        require(intended is None and not any(
                            cat_request(other["request"]) and "scope" in other["request"]
                            for other in self.work.values()),
                            "admit the default CAT Cafe scope before explicitly scoped work")
                    target = intended or (self.cat_scopes[0] if self.cat_scopes else scope)
                    require(scope == target,
                            "a request without a scope targets the run's first admitted "
                            "scope; name the intended scope in the request")
                    require(not self.cat_scopes or scope in self.cat_scopes,
                            "CAT Cafe scope is not admitted for this run; "
                            "admit it explicitly with admit-scope")
                    if scope not in self.cat_scopes:
                        self.cat_scopes.append(scope)
                item["binding"] = binding
            else:
                shape(operation, {"op", "id"})
            item["state"] = "claimed"
        elif op == "admit-scope":
            shape(operation, {"op", "scope"})
            validate_binding({"effect": "read", "scope": operation["scope"],
                              "authorization": None})
            require(operation["scope"] not in self.cat_scopes, "scope already admitted")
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
            self.affirmations.append({**operation, "revision": self.revision})
        elif op in RECEIPTS:
            item, late, outcome, result, summary = self.receipt(operation)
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
                if rejection is not None and self.fault is None:
                    self.fault = {"revision": self.revision, "id": operation["id"],
                                  "error": rejection}
                self.finish(operation["id"], outcome, result, operation["receipt"], summary)
        else:
            raise ValueError("unknown operation")
        return self.view()

    def finish(self, oid, outcome, result, receipt, summary=None):
        item = self.work.pop(oid)
        entry = {**item, "state": "resolved", "outcome": outcome, "receipt": receipt,
                 "result": result, "folded": self.fault is None}
        if summary is not None:
            entry["summary"] = summary
        self.completed.append(entry)
        if self.fault is None:
            self.fold(item["result_tag"], {"outcome": outcome, "result": result,
                                           "receipt": receipt,
                                           "key": item["request"]["key"]})


def open_run(path):
    # mode=rw refuses to create a run on a misspelled path.
    db = sqlite3.connect(Path(path).absolute().as_uri() + "?mode=rw", uri=True, timeout=10)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize_db(db, machine):
    initial = machine.view()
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
            receipt_id INTEGER UNIQUE REFERENCES receipts(id), rejection TEXT,
            CHECK ((operation IS NULL) != (receipt_id IS NULL)),
            CHECK (rejection IS NULL OR receipt_id IS NOT NULL))""")
        db.execute("INSERT INTO program VALUES (?, ?, ?)",
                   (encode(machine.program), machine.run, digest(initial)))
    return {**initial, "unassimilated": []}


def initialize(path, program):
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
        os.unlink(path)
        raise


def checked_receipt(body, expected_digest):
    require(isinstance(body, str) and hashlib.sha256(body.encode()).hexdigest() == expected_digest,
            "receipt body digest mismatch")
    return decode(body)


def receipt_store(db):
    # The raw receipt schema is stable across these versions; semantic
    # replay is not. Recovery must not need a compatible kernel.
    require(db.execute("PRAGMA user_version").fetchone()[0] in (3, 4, 5, 6, STORE_VERSION),
            "unsupported raw receipt store format")


def reconstruct(db):
    require(db.execute("PRAGMA user_version").fetchone()[0] == STORE_VERSION,
            "unsupported run store version; preserve the original journal")
    rows = db.execute("SELECT body, run, initial FROM program").fetchall()
    require(len(rows) == 1, "invalid run program")
    program, run, initial = rows[0]
    machine = Machine(decode(program), run)
    require(digest(machine.view()) == initial, "initial state no longer matches")
    for rev, operation, successor, rejection, receipt_id, checksum in db.execute("""
            SELECT j.revision, COALESCE(j.operation, r.body), j.successor, j.rejection,
                   j.receipt_id, r.digest
            FROM journal j LEFT JOIN receipts r ON j.receipt_id = r.id
            ORDER BY j.revision"""):
        require(rev == machine.revision + 1 and operation is not None, "journal revision gap")
        parsed = checked_receipt(operation, checksum) if receipt_id is not None else decode(operation)
        require(digest(machine.apply(parsed, rejection)) == successor,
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
    data = encode(value).encode()
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return {"status": "written", "path": str(Path(path).absolute()), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def stage(db, operation, revision, correlated=False):
    """Commit attributable evidence before any attempt to assimilate it."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        machine = reconstruct(db)
        if correlated:
            require(operation.get("op") == "cat-observe", "not a correlated observation")
        else:
            require(revision == machine.revision, "stale revision; inspect and reconcile")
        # Decisions depend on the admitted predecessor. Serialize them
        # against pending receipts, including another decision about the
        # same occurrence. External observations may still arrive later.
        if operation["op"] in ("abandon", "decline"):
            require(not pending_receipts(db), "assimilate retained receipts before decisions")
        machine.receipt(operation)
        body = encode(operation)
        key = hashlib.sha256(body.encode()).hexdigest()
        require(db.execute("SELECT 1 FROM receipts WHERE digest = ?", (key,)).fetchone() is None,
                "receipt already retained; inspect instead of resubmitting")
        cursor = db.execute("INSERT INTO receipts(digest, body) VALUES (?, ?)", (key, body))
        receipt_id = cursor.lastrowid
    return receipt_id


def assimilate_db(db, retain_reason=None, receipt_id=None):
    """Admit a complete successor or retain evidence against its predecessor."""
    require((retain_reason is None) == (receipt_id is None),
            "retention requires both a reason and the observed pending receipt id")
    if retain_reason is not None:
        require(name(retain_reason) and type(receipt_id) is int and receipt_id > 0,
                "invalid retention reason or receipt id")
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            machine = reconstruct(db)
            queue = pending_receipts(db)
            if not queue:
                require(retain_reason is None, "no pending receipt to retain")
                return inspect_db(db, machine)
            entry = queue[0]
            if receipt_id is not None:
                require(entry["id"] == receipt_id, "pending receipt changed; inspect again")
            operation = entry["operation"]
            rejection = retain_reason
            retain_reason = receipt_id = None
            if rejection is None:
                try:
                    successor = digest(machine.apply(operation))
                except Exception as exc:
                    rejection = str(exc) or type(exc).__name__
            if rejection is not None:
                # Discard the mutated candidate. Record a non-assimilated
                # disposition against the last admitted projection.
                machine = reconstruct(db)
                successor = digest(machine.apply(operation, rejection))
            db.execute("""INSERT INTO journal(revision, successor, receipt_id, rejection)
                          VALUES (?, ?, ?, ?)""",
                       (machine.revision, successor, entry["id"], rejection))


def execute_db(db, operation=None, revision=None, *, correlated=False, expected_run=None):
    if operation is not None:
        require(isinstance(operation, dict), "operation must be an object")
    if operation is not None and operation.get("op") in RECEIPTS:
        receipt_id = stage(db, operation, revision, correlated)
        try:
            return assimilate_db(db)
        except Exception as exc:
            return {"status": "observation_retained", "receipt_id": receipt_id,
                    "message": str(exc)}
    with db:
        db.execute("BEGIN IMMEDIATE" if operation is not None else "BEGIN")
        machine = reconstruct(db)
        if operation is None:
            return inspect_db(db, machine)
        require(not correlated, "not a correlated observation")
        require(expected_run is None or expected_run == machine.run, "run identity changed")
        require(revision == machine.revision, "stale revision; inspect and reconcile")
        require(not pending_receipts(db), "assimilate retained receipts before new work")
        view = machine.apply(operation)
        db.execute("INSERT INTO journal(revision, operation, successor) VALUES (?, ?, ?)",
                   (machine.revision, encode(operation), digest(view)))
        return inspect_db(db, machine)


def stored(path, operation=None, revision=None, *, correlated=False, expected_run=None):
    db = open_run(path)
    try:
        return execute_db(db, operation, revision, correlated=correlated, expected_run=expected_run)
    finally:
        db.close()


def assimilate(path, retain_reason=None, receipt_id=None):
    db = open_run(path)
    try:
        return assimilate_db(db, retain_reason, receipt_id)
    finally:
        db.close()


def show(path, oid=None, receipt_id=None):
    db = open_run(path)
    try:
        return show_db(db, oid, receipt_id)
    finally:
        db.close()


def load_cat_cafe(skill_dir):
    path = Path(skill_dir).resolve() / "scripts" / "cat_cafe.py"
    require(path.is_file(), "CAT Cafe operation script unavailable")
    spec = importlib.util.spec_from_file_location("_gamelan_cat_cafe", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def prepare_cat_cafe(module, run, oid, request, authorization):
    """Establish everything decidable before the claim; nothing is sent here.

    A rejection here leaves the obligation ready: no claim, no ambiguity.
    """
    operation = request["operation"]
    # Defects of the request itself recur on every attempt; say how to
    # close the occurrence. Environment and grant errors stay fixable.
    decline = "; the request itself is invalid, so decline the occurrence"
    try:
        effect = module.describe(operation)["effect"]
    except module.ContractError as exc:
        raise ValueError(str(exc) + decline) from exc
    client = None if effect == "local" else module.Client.from_env()
    try:
        prepared = module.plan(operation, cat_arguments(request), client)
    except module.ContractError as exc:
        raise ValueError("CAT Cafe rejected the request: " + str(exc) + decline) from exc
    scope = None if client is None else {
        "origin": client.url.rstrip("/"), "workspace": client.workspace,
        "project": client.project,
    }
    if "scope" in request:
        require(request["scope"] == scope, "CAT Cafe request scope differs from client" +
                (decline + " (a local operation has no remote scope)" if client is None else ""))
    grant = None
    if effect in EFFECTS:
        shape(authorization, {"run", "occurrence", "operation", "scope", "arguments"})
        require(authorization["run"] == run and authorization["occurrence"] == oid,
                "CAT Cafe effect authorization names a different run or occurrence")
        require(authorization["operation"] == operation and authorization["scope"] == scope,
                "CAT Cafe effect authorization does not match operation and scope")
        # CAT Cafe's own callback compares the effective arguments it will
        # send (e.g. the dry_run flag forced for backfill), not an inferred grant.
        admitted = module.authorized(prepared, lambda actual_operation, actual_scope, actual_args: (
            actual_operation == operation and
            actual_scope == {k: scope[k] for k in ("workspace", "project")} and
            encode(actual_args) == encode(authorization["arguments"])))
        grant = digest(authorization)
    else:
        require(authorization is None, "authorization not applicable to read/local operation")
        admitted = module.authorized(prepared, None)
    binding = {"effect": effect, "scope": scope, "authorization": grant}
    validate_binding(binding)
    return admitted, client, binding


def invoke_cat_cafe(module, request, prepared, client, binding):
    scope = binding["scope"]
    envelope_json = None
    try:
        envelope_json = encode(module.send(prepared, client))
        cat_observation({"request": request, "binding": binding}, envelope_json)
    except Exception:
        # Only an effect can have happened without an admissible response.
        # A failed read or local computation is a terminal observation.
        envelope_json = encode({
            "operation": request["operation"],
            **({} if scope is None else {"scope": {k: scope[k] for k in ("workspace", "project")}}),
            "status": "effect_unknown" if binding["effect"] in EFFECTS else "failed",
            "error": "CAT Cafe did not return an admissible observation",
            **({"uninterpretable_envelope_json": envelope_json}
               if envelope_json is not None else {})})
    return envelope_json


def dispatch_cat_cafe(path, revision, oid, skill_dir, authorization=None):
    view = stored(path)
    require(view["revision"] == revision, "stale revision; inspect and reconcile")
    require(view["status"] not in ("faulted", "observation_pending", "disputed"),
            "run cannot admit new claims; inspect and resolve the admission barrier")
    item = next((i for i in view["ready"] if i["id"] == oid), None)
    require(item is not None and cat_request(item["request"]),
            "CAT Cafe obligation is not ready")
    module = load_cat_cafe(skill_dir)
    prepared, client, binding = prepare_cat_cafe(module, view["run"], oid,
                                                 item["request"], authorization)
    stored(path, {"op": "claim", "id": oid, "binding": binding}, revision,
           expected_run=view["run"])
    # No transaction is held across the call; the claim is already durable.
    envelope_json = invoke_cat_cafe(module, item["request"], prepared, client, binding)
    observation = {"op": "cat-observe", "run": view["run"], "id": oid,
                   "envelope_json": envelope_json,
                   "receipt": "cat-cafe-response:" + digest(envelope_json)}
    try:
        return stored(path, observation, correlated=True)
    except Exception as exc:
        # The operation must not be repeated merely because recording failed.
        return {"status": "observation_not_committed", "observation": observation,
                "message": str(exc)}


def simulate(program, trace, run=None):
    require(isinstance(trace, list), "trace must be a JSON array of operations")
    db = sqlite3.connect(":memory:")
    try:
        initialize_db(db, Machine(program, run))
        view = execute_db(db)
        for operation in trace:
            require(isinstance(operation, dict), "operation must be an object")
            view = execute_db(db, operation, view["revision"])
            require(view.get("status") != "observation_retained", "simulation assimilation failed")
        return view
    finally:
        db.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate").add_argument("program")
    for cmd in ("simulate", "verify"):
        p = sub.add_parser(cmd)
        p.add_argument("program")
        p.add_argument("trace")
        if cmd == "verify":
            p.add_argument("expected")
    p = sub.add_parser("init")
    p.add_argument("run")
    p.add_argument("program")
    sub.add_parser("inspect").add_argument("run")
    sub.add_parser("receipts").add_argument("run")
    p = sub.add_parser("assimilate")
    p.add_argument("run")
    p.add_argument("--retain-reason", help="retain the named pending receipt without evaluating its successor")
    p.add_argument("--receipt-id", type=int, help="observed first pending receipt id")
    p = sub.add_parser("show")
    p.add_argument("run")
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--id", help="occurrence whose full record to show")
    which.add_argument("--receipt", type=int, help="retained receipt to show")
    p.add_argument("--out", help="write to this new owner-only file instead of stdout")
    p = sub.add_parser("apply")
    p.add_argument("run")
    p.add_argument("--revision", type=int, required=True)
    p.add_argument("operation")
    p = sub.add_parser("cat-cafe")
    p.add_argument("run")
    p.add_argument("--revision", type=int, required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--cat-cafe-dir", required=True)
    p.add_argument("--authorization",
                   help="authorization JSON for exactly this run, occurrence, scope and arguments")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            machine = Machine(read(args.program))
            result = {"status": "structurally_valid", "program": digest(machine.program),
                      "kernel": VERSION, "assurance": "SDK shape and ownership; not a proof"}
        elif args.command in ("simulate", "verify"):
            result = simulate(read(args.program), read(args.trace))
            if args.command == "verify":
                require(conforms(result, read(args.expected)), "trace expectation mismatch")
        elif args.command == "init":
            result = initialize(args.run, read(args.program))
        elif args.command == "inspect":
            result = stored(args.run)
        elif args.command == "receipts":
            result = receipts(args.run)
        elif args.command == "assimilate":
            result = assimilate(args.run, args.retain_reason, args.receipt_id)
        elif args.command == "show":
            result = show(args.run, args.id, args.receipt)
            if args.out:
                result = write_private(args.out, result)
        elif args.command == "cat-cafe":
            authorization = (external_json(Path(args.authorization).read_text(encoding="utf-8"))
                             if args.authorization else None)
            result = dispatch_cat_cafe(args.run, args.revision, args.id,
                                       args.cat_cafe_dir, authorization)
        else:
            # Require an object even if JSON is null, so it cannot become inspect.
            operation = read(args.operation)
            require(isinstance(operation, dict), "operation must be an object")
            result = stored(args.run, operation, args.revision)
        print(encode(result))
        return 1 if result.get("status") in ("observation_not_committed", "observation_retained") else 0
    except Exception as exc:
        print(encode({"status": "error", "message": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
