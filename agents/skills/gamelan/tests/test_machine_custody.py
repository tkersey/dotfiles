import contextlib
import copy
import os
import hashlib
import io
import json
import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("machine_custody_cli", ROOT / "scripts/gamelan_cli.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class MachineCustodyTests(unittest.TestCase):
    def setUp(self):
        self.program = cli.read(ROOT / "assets/two-researchers.json")
        self.trace = cli.read(ROOT / "assets/two-researchers.trace.json")

    def claimed_run(self, path):
        run = cli.initialize(path, self.program)["run"]
        for revision, operation in enumerate(self.trace[:3]):
            cli.stored(path, operation, revision)
        return {**self.trace[3], "run": run}

    def test_direct_transitions_preserve_claims_revisions_and_disputes(self):
        machine = cli.Machine(self.program)
        machine.fold("Start", {})
        ready = machine.view()
        self.assertEqual(ready["revision"], 1)
        self.assertEqual([item["id"] for item in ready["ready"]], ["1.0", "1.1"])
        with self.assertRaisesRegex(ValueError, "claimed work"):
            machine.finish("1.0", "succeeded", {}, "first")
        self.assertEqual(machine.view(), ready)
        for claim in self.trace[1:3]:
            machine.apply(claim)
        first = self.trace[3]
        machine.finish(first["id"], first["outcome"], first["result"], first["receipt"])
        finished = machine.view()
        self.assertEqual(finished["revision"], 4)
        for call in (machine.receipt, machine.apply):
            with self.assertRaisesRegex(ValueError, "already retained"):
                call(dict(reversed(list(first.items()))))
        self.assertEqual(machine.view(), finished)

        late = {**first, "receipt": "second source"}
        disputed = machine.apply(late)
        self.assertEqual(disputed["disputes"], [5])
        with self.assertRaisesRegex(ValueError, "adjudication"):
            machine.fold("Start", {})
        with self.assertRaisesRegex(ValueError, "already retained"):
            machine.apply(late)
        self.assertEqual(machine.view(), disputed)

        # The second outstanding claim can still deliver and fold its result.
        other = self.trace[4]
        machine.finish(other["id"], other["outcome"], other["result"], other["receipt"])
        view = machine.view()
        self.assertEqual(view["revision"], 6)
        self.assertEqual(view["status"], "disputed")
        self.assertEqual(view["state"], {"successes": 2, "done": True})
        affirmed = machine.apply({"op": "affirm", "run": None, "late_revisions": [5],
                                  "reason": "independent corroboration", "receipt": "review"})
        self.assertEqual(affirmed["status"], "complete")

    def test_finish_names_the_observed_run(self):
        machine = cli.Machine(self.program, "first run")
        for operation in self.trace[:3]:
            claimed = machine.apply(operation)
        for kwargs in ({}, {"run": "another run"}):
            with self.assertRaisesRegex(ValueError, "different run"):
                machine.finish("1.0", "succeeded", {}, "receipt", **kwargs)
            self.assertEqual(machine.view(), claimed)
        machine.finish("1.0", "succeeded", {}, "receipt", run="first run")
        self.assertEqual(machine.view()["revision"], 4)

    def test_stored_body_is_the_attributed_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            operation = self.claimed_run(path)
            before = cli.encode(operation)
            check = cli._MachineState._receipt

            def attribute(machine, snapshot, *args, **kwargs):
                checked = check(machine, snapshot, *args, **kwargs)
                operation["result"]["finding"] = "later draft"
                return checked

            with contextlib.closing(cli.open_run(path)) as db:
                with patch.object(cli._MachineState, "_receipt", attribute):
                    receipt = cli.stage(db, operation, 3)
                self.assertEqual(db.execute("SELECT body FROM receipts WHERE id=?",
                                            (receipt,)).fetchone(), (before,))

    def test_shallow_handles_share_the_run_and_only_expose_detached_continuations(self):
        machine = cli.Machine(self.program, "recorded")
        peer = copy.copy(machine)
        native = peer.runner
        for name in ("run", "revision", "program", "runner", "slots", "work", "completed",
                     "cat_scopes", "late", "affirmations", "fault"):
            with self.subTest(name=name), self.assertRaises(AttributeError):
                setattr(peer, name, None)
        for op in self.trace[:3]:
            peer.apply(op)
        machine.work["1.0"]["request"].clear()
        machine.slots.clear()
        first = {**self.trace[3], "run": "recorded"}
        with self.assertRaisesRegex(ValueError, "different run"):
            peer.apply({**first, "run": "other"})
        machine.apply(first)
        machine.completed.clear()
        self.assertEqual(native.events_processed, 2)
        late = {**first, "receipt": "supplement"}
        disputed = peer.apply(late)
        peer.late[0]["requires_review"] = False
        peer.affirmations.append({"late_revisions": [5]})
        self.assertEqual(machine.view(), disputed)
        self.assertEqual(machine.disputes(), [5])
        self.assertEqual(peer.revision, machine.revision)
        with self.assertRaisesRegex(ValueError, "adjudication"):
            machine.fold("Start", {})
        with self.assertRaisesRegex(ValueError, "already retained"):
            machine.apply(late)
        approved = machine.apply({"op": "affirm", "run": "recorded", "late_revisions": [5],
                                  "reason": "reviewed", "receipt": "decision"})
        peer.affirmations[0]["late_revisions"].clear()
        self.assertEqual(peer.view(), approved)
        self.assertEqual(machine.disputes(), [])

    def test_initialize_publishes_a_closed_database_without_replacing_prior_custody(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            class InterruptedClose(sqlite3.Connection):
                def close(self):
                    super().close()
                    raise KeyboardInterrupt()

            def interrupted_close(staging):
                self.assertFalse(path.exists())
                return sqlite3.connect(staging, factory=InterruptedClose)

            with patch.object(cli, "open_run", side_effect=interrupted_close), self.assertRaises(KeyboardInterrupt):
                cli.initialize(path, self.program)
            self.assertEqual(list(path.parent.iterdir()), [])

            link = os.link
            def interrupted_response(staging, target):
                with contextlib.closing(cli.open_run(staging)) as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                link(staging, target)
                raise KeyboardInterrupt()

            with patch.object(cli.os, "link", side_effect=interrupted_response), self.assertRaises(KeyboardInterrupt):
                cli.initialize(path, self.program)
            initial = cli.stored(path)
            self.assertTrue(initial["run"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for rev, op in enumerate(self.trace[:3]):
                cli.stored(path, op, rev)
            receipt = {**self.trace[3], "run": initial["run"]}
            accepted = cli.stored(path, receipt, 3)
            with self.assertRaises(FileExistsError):
                cli.initialize(path, self.program)
            self.assertEqual(cli.stored(path), accepted)
            self.assertEqual(cli.show(path, receipt_id=1)["operation"], receipt)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_stage_commits_its_own_transaction_and_preserves_the_callers(self):
        modes = [{}, {"isolation_level": None}]
        if hasattr(sqlite3.Connection, "autocommit"):
            modes.extend([{"autocommit": True}, {"autocommit": False}])
        for mode in modes:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "run.sqlite"
                operation = self.claimed_run(path)
                with contextlib.closing(sqlite3.connect(path, **mode)) as db:
                    if db.in_transaction:
                        # autocommit=False opens a transaction even before the first statement.
                        db.execute("COMMIT")
                    receipt = cli.stage(db, operation, 3)
                    self.assertFalse(db.in_transaction)
                    with contextlib.closing(cli.open_run(path)) as reader:
                        self.assertEqual(cli.pending_receipts(reader),
                                         [{"id": receipt, "operation": operation}])
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE caller_note (body TEXT)")
                    db.execute("INSERT INTO caller_note VALUES ('draft')")
                    with self.assertRaises(sqlite3.OperationalError):
                        cli.stage(db, {**operation, "receipt": "another source"}, 3)
                    self.assertTrue(db.in_transaction)
                    self.assertEqual(db.execute("SELECT body FROM caller_note").fetchall(), [("draft",)])
                    db.execute("ROLLBACK")
                self.assertEqual(len(cli.receipts(path)["receipts"]), 1)

    def test_raw_pending_queue_checks_version_without_replay(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as db:
            cli._initialize_db(db, cli.Machine(self.program))
            with patch.object(cli, "_kernel", side_effect=AssertionError("unexpected replay")):
                self.assertEqual(cli.pending_receipts(db), [])
                db.execute("PRAGMA user_version=1")
                with self.assertRaisesRegex(ValueError, "raw receipt store format"):
                    cli.pending_receipts(db)
                self.assertFalse(db.in_transaction)

    def test_relative_paths_are_bound_at_entry(self):
        path = Path("case.sqlite")
        target = path.absolute()
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            other = Path(tmp) / "elsewhere"
            other.mkdir()
            real_open = cli.open_run

            def change_directory(staging):
                self.assertTrue(staging.is_absolute())
                os.chdir(other)
                return real_open(staging)

            with patch.object(cli, "open_run", side_effect=change_directory):
                view = cli.initialize(path, self.program)
            self.assertEqual(cli.stored(Path(tmp) / path), view)
            self.assertFalse((other / path).exists())

        with patch.object(cli.os, "open", return_value=10) as create, patch.object(cli.os, "fdopen"):
            written = cli._write_private(path, {"example": True})
            self.assertEqual(create.call_args.args[0], target)
            self.assertEqual(written["path"], str(target))
        with patch.object(cli.os, "open", return_value=10), patch.object(cli.os, "close"), \
                patch.object(cli.os, "fdopen", side_effect=OSError("fixture")), \
                patch.object(cli.os, "unlink") as remove:
            with self.assertRaisesRegex(OSError, "fixture"):
                cli._write_private(path, {"example": True})
            remove.assert_called_once_with(target)

    def test_read_historical_format_two_receipt_outside_vm_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            receipt = {**self.claimed_run(path), "result": {"score": 0.5}}
            body = json.dumps(receipt, sort_keys=True, separators=(",", ":"))
            with contextlib.closing(cli.open_run(path)) as db, db:
                row = db.execute("INSERT INTO receipts(digest, body) VALUES (?, ?)",
                                 (hashlib.sha256(body.encode()).hexdigest(), body))
                rid = row.lastrowid
            with patch.object(cli, "_kernel", side_effect=AssertionError("unexpected replay")):
                self.assertEqual(cli.show(path, receipt_id=rid), {"id": rid, "operation": receipt})
            with contextlib.closing(cli.open_run(path)) as db:
                self.assertEqual(cli.pending_receipts(db), [{"id": rid, "operation": receipt}])
            with self.assertRaises(ValueError):
                cli.decode(body)

    def test_raw_receipt_preserves_text_when_host_cannot_materialize_a_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            op = self.claimed_run(path)
            body = cli.encode({**op, "result": "large integer"}).replace('"large integer"', "9" * 641)
            with contextlib.closing(cli.open_run(path)) as db, db:
                row = db.execute("INSERT INTO receipts(digest, body) VALUES (?, ?)",
                                 (hashlib.sha256(body.encode()).hexdigest(), body))
                rid = row.lastrowid
            limit = cli.sys.get_int_max_str_digits()
            try:
                cli.sys.set_int_max_str_digits(640)
                self.assertEqual(cli.show(path, receipt_id=rid), {"id": rid, "operation_json": body})
                self.assertEqual(cli.stored(path)["status"], "observation_pending")
            finally:
                cli.sys.set_int_max_str_digits(limit)

    def test_utf8_fallback_and_offline_command_recovery(self):
        evidence = json.dumps({"status": "observation_not_committed", "receipt": "判定"}, ensure_ascii=False)
        for enc in ("utf-16", "ascii", "iso2022_jp"):
            raw = io.BytesIO()
            with io.TextIOWrapper(raw, encoding=enc) as err, patch.object(cli.sys, "stdout", None), \
                    patch.object(cli.sys, "stderr", err):
                self.assertEqual(cli._emit(evidence, 1, keep=True), 1)
                self.assertEqual(raw.getvalue().decode("utf-8").splitlines()[-1], evidence)
        # A stateful stdout may already be shifted away from its ASCII state.
        raw = io.BytesIO()
        with io.TextIOWrapper(raw, encoding="iso2022_jp") as out, patch.object(cli.sys, "stdout", out):
            out.write("判")
            out.flush()
            prefix = raw.getvalue()
            self.assertEqual(cli._emit('{"status":"ok"}', 0), 0)
            self.assertEqual(raw.getvalue()[len(prefix):], b'{"status":"ok"}\n')
        for cmd, args in (("validate", []), ("simulate", ["trace"]), ("verify", ["trace", "expected"])):
            err = io.StringIO()
            with patch.object(cli.sys, "stdout", None), patch.object(cli.sys, "stderr", err):
                self.assertEqual(cli.main([cmd, "absent-program.json", *args]), 1)
            self.assertIn("rerun", err.getvalue())
            self.assertIn("absent-program.json", json.loads(err.getvalue().splitlines()[-1])["message"])
            self.assertNotIn("inspect the run", err.getvalue())

    def test_program_and_runner_observations_belong_to_the_admitted_revision(self):
        machine = cli.Machine(self.program)
        first = machine.view()
        seen = machine.runner
        machine.program["stimuli"].append("Elsewhere")
        self.assertEqual(machine.view(), first)
        with self.assertRaisesRegex(ValueError, "undeclared stimulus"):
            machine.fold("Elsewhere", {})
        with self.assertRaises(AttributeError):
            seen.fold_event("Start", {})
        machine.fold("Start", {})
        self.assertEqual(seen.events_processed, 1)
        self.assertEqual(seen.event_log, ["Start"])
        self.assertEqual(set(seen.pending), {i["request"]["key"] for i in machine.view()["ready"]})

    def test_kernel_counter_distinguishes_pre_fold_and_post_fold_conversion(self):
        from gamelan import runner
        machine = cli.Machine(self.program)
        before = machine.view()
        seen = machine.runner
        with patch.object(runner.SessionRunner, "fold_event", side_effect=ValueError("input rejected")):
            with self.assertRaisesRegex(ValueError, "input rejected"):
                machine.fold("Start", {})
        self.assertEqual(machine.view(), before)
        self.assertEqual(seen.events_processed, 0)
        with patch.object(runner, "_to_fold_result", side_effect=RuntimeError("conversion interrupted")):
            with self.assertRaisesRegex(RuntimeError, "conversion interrupted"):
                machine.fold("Start", {})
        self.assertEqual(machine.revision, 0)
        for read in (machine.view, machine.disputes, seen.get_state, lambda: seen.event_log):
            with self.assertRaisesRegex(ValueError, "machine state is invalidated"):
                read()

    def test_interrupted_late_view_publishes_neither_dispute_nor_digest(self):
        machine = cli.Machine(self.program)
        for operation in self.trace[:4]:
            machine.apply(operation)
        before = machine.view()
        late = {**self.trace[3], "receipt": "supplement"}
        with patch.object(cli._MachineState, "view", side_effect=RuntimeError("view interrupted")):
            with self.assertRaisesRegex(RuntimeError, "view interrupted"):
                machine.apply(late)
        self.assertEqual(machine.view(), before)
        view = machine.apply(late)
        self.assertEqual(view["disputes"], [5])
        self.assertEqual(len(view["late_evidence"]), 1)
        with self.assertRaisesRegex(ValueError, "already retained"):
            machine.apply(late)

    def test_interrupt_at_publication_preserves_the_complete_disposition(self):
        class InterruptPublication(cli._MachineState):
            def __setattr__(self, name, value):
                if name == "__dict__" and live is not None and self is live._owner:
                    if timing == "before":
                        raise KeyboardInterrupt()
                    super().__setattr__(name, value)
                    raise KeyboardInterrupt()
                super().__setattr__(name, value)

        for timing in ("before", "after"):
            with self.subTest(timing=timing):
                live = None
                with patch.object(cli, "_MachineState", InterruptPublication):
                    live = cli.Machine(self.program)
                with self.assertRaises(KeyboardInterrupt):
                    live.apply(self.trace[0])
                if timing == "before":
                    self.assertEqual(live.revision, 0)
                    with self.assertRaisesRegex(ValueError, "invalidated"):
                        live.view()
                else:
                    self.assertEqual(live.view()["revision"], 1)
                    self.assertEqual(live.runner.events_processed, 1)
                    self.assertEqual(len(live.view()["ready"]), 2)
