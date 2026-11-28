# /// script
# requires-python = ">=3.11"
# dependencies = ["gamelan==0.0.11"]
# ///
"""A local, externally driven Gamelan session. Never dispatches effects."""
import argparse
import hashlib
import importlib.metadata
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
            require({"type", "key", "objective"} <= set(request) <=
                    {"type", "key", "objective", "input", "skill"},
                    "invalid intelligent-work request shape")
            kind, key = request["type"], request["key"]
            require(tag(kind) and kind in self.program["routes"], "unknown request route")
            require(isinstance(key, str) and key.startswith(kind + ":") and
                    name(key[len(kind) + 1:]) and key not in keys,
                    "malformed or duplicate request key")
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
            shape(operation, {"op", "id"})
            oid = operation["id"]
            require(name(oid) and oid in self.work and
                    self.work[oid]["state"] == "ready", "obligation is not ready")
            self.work[oid]["state"] = "claimed"
        elif op == "resolve":
            shape(operation, {"op", "id", "outcome", "result", "receipt"})
            oid = operation["id"]
            require(name(oid) and oid in self.work and
                    self.work[oid]["state"] == "claimed", "obligation is not claimed")
            require(operation["outcome"] in ("succeeded", "failed", "cancelled", "denied")
                    and name(operation["receipt"]), "terminal outcome and receipt required")
            item = self.work.pop(oid)
            data = {k: operation[k] for k in ("outcome", "result", "receipt")}
            data["key"] = item["request"]["key"]
            self.completed.append({**item, "state": "resolved",
                                   "outcome": data["outcome"], "receipt": data["receipt"],
                                   "result": data["result"]})
            self.fold(item["result_tag"], data)
        else:
            raise ValueError("unknown operation")
        return self.view()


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


def stored(path, operation=None, revision=None):
    db = open_run(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE" if operation is not None else "BEGIN")
            machine = reconstruct(db)
            if operation is None:
                return machine.view()
            require(revision == machine.revision, "stale revision; inspect and reconcile")
            view = machine.apply(operation)
            db.execute("INSERT INTO journal VALUES (?, ?, ?)",
                       (machine.revision, encode(operation), digest(view)))
            return view
    finally:
        db.close()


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
        else:
            # Require an object even if JSON is null, so it cannot become inspect.
            operation = read(args.operation)
            require(isinstance(operation, dict), "operation must be an object")
            result = stored(args.run, operation, args.revision)
        print(encode(result))
        return 0
    except Exception as exc:
        print(encode({"status": "error", "message": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
