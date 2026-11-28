# /// script
# requires-python = ">=3.11"
# dependencies = ["gamelan==0.0.11"]
# ///
"""A durable Gamelan session with explicit CAT Cafe operation dispatch."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys

VERSION = "0.0.11"
RESULT_FIELDS = {"key", "outcome", "result", "receipt"}
CAT_FORMS = ({"type", "key", "operation", "arguments"},
             {"type", "key", "operation", "arguments_json"})
EFFECTS = ("paid_or_compute", "write", "ongoing")
RECEIPTS = {"resolve", "cat-observe", "abandon"}
STORE_VERSION = 2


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


def validate_binding(binding):
    shape(binding, {"effect", "scope", "authorization"})
    effect = binding["effect"]
    require(effect in ("local", "read", *EFFECTS), "unknown CAT Cafe effect class")
    if effect == "local":
        require(binding["scope"] is None, "local operation has no remote scope")
    else:
        shape(binding["scope"], {"origin", "workspace", "project"})
        require(all(map(name, binding["scope"].values())), "incomplete CAT Cafe scope")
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
                       "inconclusive", "measurement_failed", "failed", "rejected",
                       "effect_unknown"), "unrecognized CAT Cafe result status")
    result = {"status": status, "envelope_json": envelope_json, "data_projected": False}
    if item["request"]["operation"] == "jobs.get" and status in (
            "pending", "unverified_measurement", "inconclusive", "measurement_failed", "ok"):
        require(isinstance(envelope.get("data"), dict) and
                envelope["data"].get("id") == cat_arguments(item["request"]).get("job_id"),
                "job response identity differs from request")
    if "data" in envelope:
        try:
            result["data"] = decode(encode(envelope["data"]))
            result["data_projected"] = True
        except ValueError:
            pass
        if isinstance(envelope["data"], dict) and status not in ("failed", "rejected"):
            for field in ("id", "next_cursor"):
                value = envelope["data"].get(field)
                if isinstance(value, str):
                    result[field] = value
    return result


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
        self.cat_scope = None
        # Set when the program cannot react to a real result. The result is
        # still recorded; the program admits no further stimuli or claims.
        self.fault = None
        self.view()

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
        available = [item for item in self.work.values() if item["state"] == "ready"]
        ready, blocked = ([], available) if self.fault else (available, [])
        claimed = [item for item in self.work.values() if item["state"] == "claimed"]
        status = ("faulted" if self.fault else "awaiting_effects" if self.work else
                  "complete" if done else "quiescent")
        return {"run": self.run, "revision": self.revision, "status": status,
                "program": digest(self.program), "kernel": VERSION,
                "fault": self.fault, "state": state, "ready": ready,
                "blocked": blocked, "claimed": claimed, "completed": self.completed,
                "cat_scope": self.cat_scope}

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
                require(set(request) in CAT_FORMS and name(request["operation"]) and
                        ("arguments" in request or
                         isinstance(request["arguments_json"], str)) and
                        isinstance(cat_arguments(request), dict),
                        "CAT Cafe request requires type, key, operation and exactly "
                        "one of an arguments record or arguments_json object text")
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
        }
        require(op in fields, "not a receipt operation")
        shape(operation, {"op", "run", "id", "receipt"} | fields[op])
        require(operation["run"] == self.run, "receipt names a different run")
        oid = operation["id"]
        require(name(oid) and name(operation["receipt"]), "occurrence and receipt required")
        item = self.work.get(oid)
        late = item is None
        if late:
            item = next((i for i in self.completed if i["id"] == oid), None)
        require(item is not None and (late or item["state"] == "claimed"),
                "receipt does not identify claimed work")
        if op == "cat-observe":
            require(cat_request(item["request"]), "not a CAT Cafe obligation")
            result = cat_observation(item, operation["envelope_json"])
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
            result = {"reason": operation["reason"], "observations": item.get("observations", [])}
        return item, late, outcome, result

    def apply(self, operation, rejection=None):
        require(isinstance(operation, dict), "operation must be an object")
        op = operation.get("op")
        self.revision += 1
        if op in ("event", "claim"):
            require(rejection is None and self.fault is None,
                    "run is faulted; only receipts for previously claimed work are admitted")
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
                if scope is not None:
                    require(self.cat_scope is None or self.cat_scope == scope,
                            "CAT Cafe scope differs from the run's bound scope")
                    self.cat_scope = scope
                item["binding"] = binding
            else:
                shape(operation, {"op", "id"})
            item["state"] = "claimed"
        elif op in RECEIPTS:
            item, late, outcome, result = self.receipt(operation)
            if late:
                item.setdefault("late_observations", []).append({
                    "outcome": outcome, "receipt": operation["receipt"], "result": result,
                })
            elif op == "cat-observe" and result["status"] == "effect_unknown":
                item.setdefault("observations", []).append({
                    "receipt": operation["receipt"], "result": result,
                })
            else:
                if rejection is not None and self.fault is None:
                    self.fault = {"revision": self.revision, "id": operation["id"],
                                  "error": rejection}
                self.finish(operation["id"], outcome, result, operation["receipt"])
        else:
            raise ValueError("unknown operation")
        return self.view()

    def finish(self, oid, outcome, result, receipt):
        item = self.work.pop(oid)
        entry = {**item, "state": "resolved", "outcome": outcome, "receipt": receipt,
                 "result": result, "folded": self.fault is None}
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
        db.execute("CREATE TABLE receipts (id INTEGER PRIMARY KEY, body TEXT UNIQUE NOT NULL)")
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


def reconstruct(db):
    require(db.execute("PRAGMA user_version").fetchone()[0] == STORE_VERSION,
            "unsupported run store version; preserve the original journal")
    rows = db.execute("SELECT body, run, initial FROM program").fetchall()
    require(len(rows) == 1, "invalid run program")
    program, run, initial = rows[0]
    machine = Machine(decode(program), run)
    require(digest(machine.view()) == initial, "initial state no longer matches")
    for rev, operation, successor, rejection in db.execute("""
            SELECT j.revision, COALESCE(j.operation, r.body), j.successor, j.rejection
            FROM journal j LEFT JOIN receipts r ON j.receipt_id = r.id
            ORDER BY j.revision"""):
        require(rev == machine.revision + 1 and operation is not None, "journal revision gap")
        require(digest(machine.apply(decode(operation), rejection)) == successor,
                "replay diverged at revision " + str(rev))
    return machine


def pending_receipts(db):
    return [{"id": seq, "operation": decode(body)} for seq, body in db.execute("""
        SELECT r.id, r.body FROM receipts r LEFT JOIN journal j ON j.receipt_id = r.id
        WHERE j.receipt_id IS NULL ORDER BY r.id""")]


def inspect_db(db, machine):
    pending = pending_receipts(db)
    view = machine.view()
    if pending:
        view["prior_status"] = view["status"]
        view["status"] = "observation_pending"
        view["blocked"] = view["blocked"] + view["ready"]
        view["ready"] = []
    return {**view, "unassimilated": pending}


def stage(db, operation, revision, correlated=False):
    """Commit attributable evidence before any attempt to assimilate it."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        machine = reconstruct(db)
        if correlated:
            require(operation.get("op") == "cat-observe", "not a correlated observation")
        else:
            require(revision == machine.revision, "stale revision; inspect and reconcile")
        # Abandon is a decision, not an observation. Do not let it race an
        # already retained result whose disposition has not yet been decided.
        if operation["op"] == "abandon":
            require(not pending_receipts(db), "assimilate retained receipts before abandonment")
        machine.receipt(operation)
        body = encode(operation)
        require(db.execute("SELECT 1 FROM receipts WHERE body = ?", (body,)).fetchone() is None,
                "receipt already retained; inspect instead of resubmitting")
        cursor = db.execute("INSERT INTO receipts(body) VALUES (?)", (body,))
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
    effect = module.describe(operation)["effect"]
    client = None if effect == "local" else module.Client.from_env()
    prepared = module.plan(operation, cat_arguments(request), client)
    scope = None if client is None else {
        "origin": client.url.rstrip("/"), "workspace": client.workspace,
        "project": client.project,
    }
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
    require(view["status"] not in ("faulted", "observation_pending"),
            "run cannot admit new claims; inspect and assimilate retained receipts")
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
    p = sub.add_parser("assimilate")
    p.add_argument("run")
    p.add_argument("--retain-reason", help="retain the named pending receipt without evaluating its successor")
    p.add_argument("--receipt-id", type=int, help="observed first pending receipt id")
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
        elif args.command == "assimilate":
            result = assimilate(args.run, args.retain_reason, args.receipt_id)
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
