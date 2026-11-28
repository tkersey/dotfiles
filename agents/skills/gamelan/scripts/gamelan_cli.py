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
import sqlite3
import sys

VERSION = "0.0.11"
RESULT_FIELDS = {"key", "outcome", "result", "receipt"}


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


def validate_binding(binding):
    shape(binding, {"effect", "scope"})
    require(binding["effect"] in ("local", "read", "paid_or_compute", "write", "ongoing"),
            "unknown CAT Cafe effect class")
    if binding["effect"] == "local":
        require(binding["scope"] is None, "local operation has no remote scope")
    else:
        shape(binding["scope"], {"origin", "workspace", "project"})
        require(all(map(name, binding["scope"].values())), "incomplete CAT Cafe scope")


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
    if "data" in envelope:
        try:
            result["data"] = decode(encode(envelope["data"]))
            result["data_projected"] = True
        except ValueError:
            pass
        if isinstance(envelope["data"], dict):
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
    def __init__(self, program):
        shape(program, {"version", "transducers", "stimuli", "routes", "complete"})
        require(type(program["version"]) is int and program["version"] == 1,
                "unsupported program version")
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
        self.slots = set(slots)
        self.revision = 0
        self.work = {}
        self.completed = []
        self.view()

    def view(self):
        state = self.runner.get_state()
        done = state[self.program["complete"]]
        require(type(done) is bool, "completion slot ceased to be Boolean")
        require(set(state) == self.slots, "kernel changed declared slot set")
        keys = [item["request"]["key"] for item in self.work.values()]
        pending = self.runner.pending
        require(len(keys) == len(set(keys)) and sorted(keys) == sorted(pending),
                "kernel pending and outstanding obligations disagree")
        ready = [item for item in self.work.values() if item["state"] == "ready"]
        claimed = [item for item in self.work.values() if item["state"] == "claimed"]
        status = ("awaiting_effects" if self.work else
                  "complete" if done else "quiescent")
        return {"revision": self.revision, "status": status,
                "program": digest(self.program), "kernel": VERSION,
                "state": state, "ready": ready, "claimed": claimed,
                "completed": self.completed}

    def fold(self, event_tag, data):
        require(isinstance(data, dict) and not self.slots.intersection(data),
                "event must be an object without slot shadowing")
        require(self.runner.check_inbound(event_tag, data) is None,
                "inbound checks are not supported")
        result = self.runner.fold_event(event_tag, data)
        keys = {item["request"]["key"] for item in self.work.values()}
        for i, action in enumerate(result.requests):
            request = action.request
            require(action.action == "Dispatch" and isinstance(request, dict),
                    "unsupported checked or non-record request")
            if cat_request(request):
                shape(request, {"type", "key", "operation", "arguments_json"})
                require(name(request["operation"]) and
                        isinstance(request["arguments_json"], str) and
                        isinstance(external_json(request["arguments_json"]), dict),
                        "CAT Cafe request requires operation and JSON object arguments")
            else:
                require({"type", "key", "objective"} <= set(request) <=
                        {"type", "key", "objective", "input", "skill"},
                        "invalid intelligent-work request shape")
            kind, key = request["type"], request["key"]
            require(tag(kind) and kind in self.program["routes"], "unknown request route")
            require(isinstance(key, str) and key.startswith(kind + ":") and
                    name(key[len(kind) + 1:]) and key not in keys,
                    "malformed or duplicate request key")
            if not cat_request(request):
                require(name(request["objective"]) and
                        ("skill" not in request or name(request["skill"])),
                        "objective and optional skill must be nonempty strings")
            keys.add(key)
            oid = f"{self.revision}.{i}"
            self.work[oid] = {"id": oid, "state": "ready", "request": request,
                              "result_tag": self.program["routes"][kind]}

    def apply(self, operation):
        require(isinstance(operation, dict), "operation must be an object")
        op = operation.get("op")
        self.revision += 1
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
                validate_binding(operation["binding"])
                item["binding"] = operation["binding"]
            else:
                shape(operation, {"op", "id"})
            item["state"] = "claimed"
        elif op == "cat-observe":
            shape(operation, {"op", "id", "envelope_json", "receipt"})
            oid = operation["id"]
            require(name(oid) and oid in self.work and
                    self.work[oid]["state"] == "claimed" and
                    cat_request(self.work[oid]["request"]), "CAT Cafe obligation is not claimed")
            require(name(operation["receipt"]), "observation receipt required")
            item = self.work[oid]
            result = cat_observation(item, operation["envelope_json"])
            if result["status"] == "effect_unknown":
                item.setdefault("observations", []).append({
                    "receipt": operation["receipt"], "result": result,
                })
            else:
                self.finish(oid, "observed", result, operation["receipt"])
        elif op == "resolve":
            shape(operation, {"op", "id", "outcome", "result", "receipt"})
            oid = operation["id"]
            require(name(oid) and oid in self.work and
                    self.work[oid]["state"] == "claimed", "obligation is not claimed")
            require(operation["outcome"] in ("succeeded", "failed", "cancelled", "denied")
                    and name(operation["receipt"]), "terminal outcome and receipt required")
            require(not cat_request(self.work[oid]["request"]),
                    "CAT Cafe results must use cat-observe")
            self.finish(oid, operation["outcome"], operation["result"], operation["receipt"])
        else:
            raise ValueError("unknown operation")
        return self.view()

    def finish(self, oid, outcome, result, receipt):
        item = self.work.pop(oid)
        data = {"outcome": outcome, "result": result, "receipt": receipt,
                "key": item["request"]["key"]}
        self.completed.append({**item, "state": "resolved", "outcome": outcome,
                               "receipt": receipt, "result": result})
        self.fold(item["result_tag"], data)


def open_run(path):
    # mode=rw refuses to create a run on a misspelled path.
    return sqlite3.connect(Path(path).absolute().as_uri() + "?mode=rw", uri=True,
                           timeout=10)


def initialize(path, program):
    machine = Machine(program)
    initial = machine.view()
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    db = open_run(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE program (body TEXT NOT NULL, initial TEXT NOT NULL)")
            db.execute("CREATE TABLE journal (revision INTEGER PRIMARY KEY, operation TEXT NOT NULL, successor TEXT NOT NULL)")
            db.execute("INSERT INTO program VALUES (?, ?)", (encode(program), digest(initial)))
    finally:
        db.close()
    return initial


def reconstruct(db):
    rows = db.execute("SELECT body, initial FROM program").fetchall()
    require(len(rows) == 1, "invalid run program")
    program, initial = rows[0]
    machine = Machine(decode(program))
    require(digest(machine.view()) == initial, "initial state no longer matches")
    for rev, operation, successor in db.execute(
            "SELECT revision, operation, successor FROM journal ORDER BY revision"):
        require(rev == machine.revision + 1, "journal revision gap")
        require(digest(machine.apply(decode(operation))) == successor,
                "replay diverged at revision " + str(rev))
    return machine


def stored(path, operation=None, revision=None, *, correlated=False):
    db = open_run(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE" if operation is not None else "BEGIN")
            machine = reconstruct(db)
            if operation is None:
                return machine.view()
            if correlated:
                require(operation.get("op") == "cat-observe", "not a correlated observation")
            else:
                require(revision == machine.revision, "stale revision; inspect and reconcile")
            view = machine.apply(operation)
            db.execute("INSERT INTO journal VALUES (?, ?, ?)",
                       (machine.revision, encode(operation), digest(view)))
            return view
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


def prepare_cat_cafe(module, request, authorization):
    operation = request["operation"]
    args = external_json(request["arguments_json"])
    contract = module.describe(operation)
    module.validate(args, contract["arguments"])
    effect = contract["effect"]
    client = None if effect == "local" else module.Client.from_env()
    scope = None if client is None else {
        "origin": client.url.rstrip("/"), "workspace": client.workspace,
        "project": client.project,
    }
    binding = {"effect": effect, "scope": scope}
    validate_binding(binding)
    if effect not in ("local", "read"):
        shape(authorization, {"operation", "scope", "arguments"})
        require(authorization["operation"] == operation and authorization["scope"] == scope,
                "CAT Cafe effect authorization does not match operation and scope")
        # The native adapter forces dry_run for backfill. Compare the actual
        # effective arguments in its authorization callback, not an inferred grant.
        effective = args
        if operation == "rules.backfill":
            effective = {**args, "body": {**args["body"], "dry_run": False}}
        require(encode(authorization["arguments"]) == encode(effective),
                "CAT Cafe effect authorization does not match effective arguments")
    else:
        require(authorization is None, "authorization not applicable to read/local operation")

    def authorize(actual_operation, actual_scope, actual_args):
        return (effect not in ("local", "read") and authorization is not None and
                actual_operation == operation and
                actual_scope == {k: scope[k] for k in ("workspace", "project")} and
                encode(actual_args) == encode(authorization["arguments"]))

    return args, client, binding, authorize


def invoke_cat_cafe(module, request, prepared):
    args, client, binding, authorize = prepared
    operation = request["operation"]
    scope = binding["scope"]
    expected_scope = {} if scope is None else {
        "scope": {k: scope[k] for k in ("workspace", "project")}
    }
    try:
        envelope = module.execute(operation, args, client, authorize)
        envelope_json = encode(envelope)
        cat_observation({"request": request, "binding": binding}, envelope_json)
    except Exception:
        # An exception or unrecognized response after claim cannot establish
        # whether the external operation occurred. Do not retry it.
        envelope_json = encode({"operation": operation, **expected_scope,
                                "status": "effect_unknown",
                                "error": "CAT Cafe did not return an admissible observation"})
    return envelope_json


def dispatch_cat_cafe(path, revision, oid, skill_dir, authorization=None):
    view = stored(path)
    require(view["revision"] == revision, "stale revision; inspect and reconcile")
    item = next((i for i in view["ready"] if i["id"] == oid), None)
    require(item is not None and cat_request(item["request"]),
            "CAT Cafe obligation is not ready")
    module = load_cat_cafe(skill_dir)
    prepared = prepare_cat_cafe(module, item["request"], authorization)
    stored(path, {"op": "claim", "id": oid, "binding": prepared[2]}, revision)
    # No transaction is held across the call; the claim is already durable.
    envelope_json = invoke_cat_cafe(module, item["request"], prepared)
    observation = {"op": "cat-observe", "id": oid, "envelope_json": envelope_json,
                   "receipt": "cat-cafe-response:" + digest(envelope_json)}
    try:
        return stored(path, observation, correlated=True)
    except Exception as exc:
        # The operation must not be repeated merely because recording failed.
        return {"status": "observation_not_committed", "observation": observation,
                "message": str(exc)}


def simulate(program, trace):
    require(isinstance(trace, list), "trace must be a JSON array of operations")
    machine = Machine(program)
    for operation in trace:
        machine.apply(operation)
    return machine.view()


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
    p = sub.add_parser("apply")
    p.add_argument("run")
    p.add_argument("--revision", type=int, required=True)
    p.add_argument("operation")
    p = sub.add_parser("cat-cafe")
    p.add_argument("run")
    p.add_argument("--revision", type=int, required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--cat-cafe-dir", required=True)
    p.add_argument("--authorization", help="exact per-invocation effect authorization JSON")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            machine = Machine(read(args.program))
            result = {"status": "structurally_valid", "program": digest(machine.program),
                      "kernel": VERSION, "assurance": "SDK shape and ownership; not a proof"}
        elif args.command in ("simulate", "verify"):
            result = simulate(read(args.program), read(args.trace))
            if args.command == "verify":
                require(encode(result) == encode(read(args.expected)), "trace expectation mismatch")
        elif args.command == "init":
            result = initialize(args.run, read(args.program))
        elif args.command == "inspect":
            result = stored(args.run)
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
        return 1 if result.get("status") == "observation_not_committed" else 0
    except Exception as exc:
        print(encode({"status": "error", "message": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
