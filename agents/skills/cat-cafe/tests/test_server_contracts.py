"""Lifecycle admission and delivery contracts with inert collaborators."""
import contextlib
import dataclasses
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import server


class ServerContracts(unittest.TestCase):
    def test_install_grammar_and_delivery(self):
        parsed = server.parse_cli(["install", "--archive", "release"])
        self.assertEqual((parsed.command, parsed.archive), ("install", "release"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(server, "install", return_value=Path("/cache/bin")) as install:
            self.assertEqual(server.main(["install", "--archive", "release"]), 0)
        install.assert_called_once_with("release")
        self.assertEqual(json.loads(out.getvalue())["binary"], "/cache/bin")
        for argv in (["install", "--timeout", "1"], ["start", "--enable-providers", "--enable-providers"],
                     ["start", "--allow-online-rule-jobs", "--allow-online-rule-jobs"],
                     ["start", "--allow-online-rule-jobs=true"], ["start", "--allow-online-rule"],
                     ["status", "--allow-online-rule-jobs"],
                     ["reconcile"], ["reconcile", "--expected-record", "target"], ["reconcile", "--reason", "r"]):
            with self.subTest(argv=argv), contextlib.redirect_stdout(io.StringIO()) as out, \
                    contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as raised:
                server.main(argv)
            self.assertEqual(raised.exception.code, 2)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("usage:", err.getvalue())
        self.assertIsInstance(server.parse_cli(["reconcile", "--expected-record", "target", "--reason", "r"]),
                              server.ParsedCommand)

    def test_closed_help_stdout_delivers_the_complete_result_to_stderr(self):
        closed = io.StringIO()
        closed.close()
        err = io.StringIO()
        with contextlib.redirect_stdout(closed), contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            server.main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertTrue(err.getvalue().endswith(server.parse_cli(["--help"]).text + "\n"))

    def test_recovered_export_uses_exact_utf8_after_an_encoder_has_been_used(self):
        for encoding, priming in (("iso2022_jp", "あ"), ("utf-16", "")):
            with self.subTest(encoding=encoding):
                raw_out, raw_err = io.BytesIO(), io.BytesIO()
                with io.TextIOWrapper(raw_out, encoding=encoding) as out, io.TextIOWrapper(raw_err, encoding="utf-16") as err:
                    out.write(priming)
                    out.flush()
                    prefix = raw_out.getvalue()
                    export = "export LABEL=test" if priming else "export LABEL=café"
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                            patch.object(server, "env", return_value=export):
                        self.assertEqual(server.main(["env", "--data-dir", "/tmp"]), 1)
                    self.assertEqual(raw_out.getvalue()[len(prefix):], b"false\n")
                    self.assertTrue(raw_err.getvalue().decode("utf-8").endswith(export + "\n"))

    def test_user_tilde_and_archive_have_one_resolved_meaning(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack, patch.dict(os.environ, {"HOME": tmp}):
            stack.callback(os.chdir, Path.cwd())
            os.chdir(tmp)
            self.assertEqual(server._canonical_data_dir("~root/sub"), Path("~root/sub").resolve())
            self.assertEqual(server._resolve_explicit_archive("~root/a"), Path.cwd() / "~root" / "a")
            self.assertEqual(server._canonical_data_dir("~/sub"), Path(tmp, "sub").resolve())
            data = Path(tmp, "data")
            literal = Path("~", "release")
            literal.parent.mkdir()
            literal.write_bytes(b"verified archive path")
            expected = server._sha256(literal)
            def use_selected_archive(data, ports, archive, *args, **kwargs):
                # Exercise the same public installer path interpretation at its actual owner.
                with patch.object(server, "_verify_install", return_value=archive):
                    return server.install(archive)
            cache = Path(tmp, "cache")
            with patch.object(server, "_target", return_value=("linux", "amd64")), \
                    patch.dict(server._ARCHIVES, {("linux", "amd64"): expected}), \
                    patch.object(server, "_cache_home", return_value=cache), \
                    patch.object(server, "_validate_launch_environment"), \
                    patch.object(server, "_start_locked", side_effect=use_selected_archive):
                (cache / server.VERSION / "linux_amd64-verified").mkdir(parents=True)
                self.assertEqual(server.start(data, server.PORTS, "./~/release"), literal.absolute())

    def test_directory_alias_preserves_the_recorded_owner_digest_and_witness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            data = root / "Managed"
            data.mkdir()
            alias = root / "managed"
            if not alias.exists():
                alias.symlink_to(data, target_is_directory=True)
            domain = server.LinuxDomain("boot", "p", "n")
            process = {"pgid": 41, "boot": "boot", "start_ticks": "10", "exe": "/bin/c",
                       "command": ["/bin/c"], "cwd": str(data)}
            raw = {"data_dir": str(data), "pid": 41, "phase": "running", "generation": "g", "store_id": "s",
                   "process": process, "domain": domain.to_dict()}
            record = server.LaunchRecord.from_dict(alias, raw)
            self.assertEqual(record.data_dir, str(data))
            self.assertEqual(record.owner.data_dir, str(data))
            self.assertEqual(record.record_sha256, server._record_digest(raw))
            self.assertEqual(record.to_raw_dict(), raw)
            current = server.ProcessWitness.parse({**process, "cwd": str(alias)}, domain=domain, pid=41,
                                                  expected_cwd=str(data))
            self.assertTrue(record.witness.same_identity_as(current))
            self.assertTrue(server._matches_launch_witness(record, current, 41))
            different = root / "Other"
            different.mkdir()
            with self.assertRaises(server.ServerError):
                server.LaunchRecord.from_dict(different, raw)

    def test_metadata_requires_usable_fields_and_preserves_legacy_default(self):
        fields = dict(version="v", ports=server.Ports.require(server.PORTS), store_id="s", log="/log", binary="/bin/c")
        self.assertFalse(server.LaunchMetadata(**fields).provider_enabled)
        raw = {**fields, "ports": server.PORTS, "pid": 41, "data_dir": "/data"}
        self.assertEqual(server.LaunchMetadata.from_record(raw), server.LaunchMetadata(**fields))
        for change in ({"ports": server.PORTS.copy()}, {"binary": None}, {"binary": "relative"}, {"log": "a\x00b"},
                       {"provider_enabled": None}, {"store_id": "a\x00b"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                server.LaunchMetadata(**{**fields, **change})
        self.assertIsNone(server.LaunchMetadata.from_record({k: v for k, v in raw.items() if k != "binary"}))

    def test_generation_admission_uses_the_filesystem_encoding(self):
        def encode(value):
            return os.fspath(value).encode("ascii", "surrogateescape")
        with patch.object(server.os, "fsencode", side_effect=encode):
            with self.assertRaisesRegex(server.ServerError, "server.json"):
                server.LaunchRecord.from_dict("/data", {"data_dir": "/data", "generation": "café"})
            good = server.LaunchRecord.from_dict("/data", {"data_dir": "/data", "generation": "g\udcff"})
            self.assertEqual(good.generation, "g\udcff")

    def test_native_identity_ignores_retained_annotations(self):
        for domain, raw in ((server.LinuxDomain("b", "p", "n"), {"boot": "b", "start_ticks": "2", "pgid": 41,
                                  "exe": "/bin/c", "cwd": "/data", "command": ["/bin/c"]}),
                            (server.DarwinDomain("b"), {"pgid": 41, "started": "Thu Jan  1 00:00:00 2026",
                                                      "command": "/bin/c"})):
            with self.subTest(domain=domain):
                annotated = {**raw, "notes": {"v": [1]}}
                record = server.ProcessWitness.parse(annotated, domain=domain, pid=41, expected_cwd="/data")
                native = server.ProcessWitness.parse(raw, domain=domain, pid=41, expected_cwd="/data")
                self.assertTrue(record.same_identity_as(native))
                self.assertEqual(record.to_dict(), annotated)

    def test_strict_darwin_census_distinguishes_inconclusive_from_no_matches(self):
        with patch.object(server.sys, "platform", "darwin"), patch.object(server, "_darwin_process_environ", return_value=[]):
            for listing in ("", "  \n", " 1\n unknown\n", "1 41\n", "5000000000\n"):
                with self.subTest(listing=listing), patch.object(server, "_run_ps", return_value=subprocess.CompletedProcess([], 0, listing)), \
                        self.assertRaisesRegex(server.ServerError, "inspection failed"):
                    server._launch_token_carriers("launch", strict=True)
            with patch.object(server, "_run_ps", return_value=subprocess.CompletedProcess([], 0, " 0\n 1\n 41\n")):
                self.assertEqual(server._launch_token_carriers("launch", strict=True), [])

    def test_parsed_record_fields_and_digest_have_one_constructor(self):
        domain = server.LinuxDomain("b", "p", "n")
        raw = {"data_dir": "/data", "pid": None, "phase": "reserving", "store_id": "s", "generation": "g",
               "binary": "/cache/bin", "domain": domain.to_dict(), "ports": server.PORTS.copy(),
               "endpoint_directory": "/registry/endpoint-reservations/" + domain.network_key(), "notes": [1]}
        intent = server.LaunchRecord.from_dict("/data", raw)
        starting = intent.to_starting_no_pid()
        launched = starting.with_spawned_pid(41)
        incomplete = server.LaunchRecord.from_dict("/data", {"data_dir": "/data", "extension": []})
        for record in (intent, starting, launched, incomplete):
            with self.subTest(variant=type(record)):
                for prop, value in (("pid", 42), ("record_sha256", "0" * 64), ("data_dir", "/another")):
                    with self.assertRaises((TypeError, ValueError)):
                        dataclasses.replace(record, **{prop: value})
                self.assertEqual(record.record_sha256, server._record_digest(record.to_raw_dict()))
                with self.assertRaises(TypeError):
                    type(record)()
        self.assertEqual(intent.to_raw_dict(), raw)
        self.assertEqual(launched.raw["notes"], [1])

    def test_starting_evidence_and_enrichment_have_distinct_authority(self):
        domain = server.LinuxDomain("b", "p", "n")
        base = {"data_dir": "/data", "pid": None, "phase": "starting", "generation": "g", "binary": "/cache/bin",
                "domain": domain.to_dict(), "endpoint_directory": "/registry/endpoint-reservations/" + domain.network_key()}
        for missing in ("binary", "endpoint_directory"):
            with self.subTest(missing=missing):
                raw = {k: v for k, v in base.items() if k != missing}
                self.assertIsInstance(server.LaunchRecord.from_dict("/data", raw), server.LegacyIncompleteRecord)
        witness = server.LinuxWitness(41, server.LinuxGeneration("b", "2"), "/bin/c", "/data", ("/cache/bin",))
        with patch.object(server, "_same_domain", return_value=True), \
                patch.object(server, "_interrupted_launch_witness", return_value=(41, witness)), \
                patch.object(server, "_atomic_json") as write:
            incomplete = server.LaunchRecord.from_dict("/data", base)
            self.assertEqual(server._persist_witness(Path("/data"), incomplete), ("unknown", incomplete))
            write.assert_not_called()
            admitted = server.LaunchRecord.from_dict("/data", {**base, "store_id": "s"})
            observed, enriched = server._persist_witness(Path("/data"), admitted)
            self.assertEqual(observed, "owned")
            self.assertIsInstance(enriched, server.LaunchedRecord)
            self.assertEqual(enriched.witness, witness)
            write.assert_called_once_with(Path("/data/server.json"), enriched.to_raw_dict())

    def test_partial_linux_key_has_only_phase_appropriate_observations(self):
        domain = server.LinuxDomain("b", "p", "n")
        base = {"data_dir": "/data", "pid": 41, "domain": domain.to_dict(), "process": {"boot": "b", "start_ticks": "2"}}
        starting = server.LaunchRecord.from_dict("/data", {**base, "phase": "starting"})
        self.assertIsInstance(starting, server.LaunchedRecord)
        self.assertEqual(starting.witness, server.LinuxGeneration("b", "2"))
        with patch.object(server.sys, "platform", "linux"), patch.object(server, "_same_domain", return_value=True), \
                patch.object(server, "_observe_liveness", return_value="stopped"):
            for phase in ("running", "stopping"):
                record = server.LaunchRecord.from_dict("/data", {**base, "phase": phase})
                self.assertIsInstance(record, server.LegacyIncompleteRecord)
                self.assertEqual(server._ownership(record), ("unknown", record))
                self.assertEqual(record.observable_generation, starting.witness)
            historical = server.LaunchRecord.from_dict("/data", base)
            self.assertEqual(server._ownership(historical), ("stopped", historical))
            self.assertNotIn("phase", historical.to_raw_dict())

    def test_marked_records_retain_observable_generation_as_independent_veto(self):
        domain = server.LinuxDomain("b", "p", "n")
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp).resolve()
            raw = {"data_dir": str(data), "pid": 41, "phase": "stopping", "domain": domain.to_dict(),
                   "process": {"boot": "b", "start_ticks": "2"}, "unsettled": {"reason": "previous observation"}}
            server._atomic_json(data / "server.json", raw)
            record = server.read_state(data)
            with patch.object(server, "_recorded_process_running", return_value=True), \
                    patch.object(server, "_observe_liveness", return_value="running"), \
                    patch.object(server, "_in_process_domain", return_value=True), \
                    patch.object(server, "_retirement_archive") as archive:
                self.assertEqual(server._ownership(record), ("unknown", record))
                self.assertFalse(server._settlement_status(record)[0])
                with self.assertRaisesRegex(server.ServerError, "still observable"):
                    server.reconcile(data, "request", expected_record=record.record_sha256)
                archive.assert_not_called()
            self.assertEqual(server.read_state(data).to_raw_dict(), raw)

    def test_acquiring_process_ends_lease_and_inherited_copy_only_closes(self):
        for finisher in (11, 12):
            calls = []
            with self.subTest(finisher=finisher), patch.object(server.os, "getpid", side_effect=[11, finisher]), \
                    patch.object(server.os, "open", return_value=8), \
                    patch.object(server.fcntl, "flock", side_effect=lambda _, op: calls.append(op)), \
                    patch.object(server.os, "close", side_effect=lambda _: calls.append("close")):
                with server._locked(Path("/unused"), shared=True):
                    calls.append("request")
            self.assertEqual(calls, [server.fcntl.LOCK_SH, "request"] +
                             ([server.fcntl.LOCK_UN] if finisher == 11 else []) + ["close"])

    def test_grant_transmits_one_complete_generation_and_only_recognizes_helper_rejection(self):
        class Channel:
            def __init__(self, reply):
                self.sent = []
                self.reply = reply
            def sendall(self, data):
                self.sent.append(data)
            def settimeout(self, remaining):
                self.remaining = remaining
            def recv(self, n):
                self.count = n
                return self.reply
        for reply in (b"+", b"!", b"", b"?"):
            with self.subTest(reply=reply), patch.object(server.time, "monotonic", return_value=10):
                control = Channel(reply)
                if reply in (b"", b"?"):
                    with self.assertRaisesRegex(server.ServerError, "inconclusive"):
                        server._grant_launch(control, "c" * 32, 12)
                else:
                    self.assertEqual(server._grant_launch(control, "c" * 32, 12), reply == b"!")
                self.assertEqual(control.sent, [b"G" + b"c" * 32])
                self.assertEqual((control.remaining, control.count), (2, 1))

    def test_known_helper_rejection_completes_by_passive_wait(self):
        class Child:
            pid = 41
            returncode = None
            def wait(self, timeout):
                self.returncode = 126
                return self.returncode
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            root = Path(tmp).resolve()
            data = root / "data"
            stack.enter_context(patch.dict(os.environ, {"XDG_STATE_HOME": str(root / "state")}))
            stack.enter_context(patch.object(server, "_observation_domain", return_value=server.DarwinDomain("boot")))
            stack.enter_context(patch.object(server, "install", return_value=root / "release"))
            stack.enter_context(patch.object(server, "_port_free", return_value=True))
            spawn = stack.enter_context(patch.object(server.subprocess, "Popen", return_value=Child()))
            stack.enter_context(patch.object(server, "_signal_failed_start", side_effect=AssertionError("passive wait")))
            def reject(channel, generation, deadline):
                record = server.read_state(data)
                self.assertEqual((record.pid, record.generation), (41, generation))
                self.assertTrue(server._endpoints_reserved(record))
                return True
            stack.enter_context(patch.object(server, "_grant_launch", side_effect=reject))
            with self.assertRaisesRegex(server.ServerError, "executable could not start"):
                server.start(data, server.PORTS)
            self.assertNotIn(server._LAUNCH_ENV, spawn.call_args.kwargs["env"])
            self.assertIsNone(server.read_state(data))
            self.assertEqual(server.reservations()["reservations"], [])
