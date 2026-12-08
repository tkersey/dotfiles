"""Offline tests of the local server script, using a fake release archive."""
import contextlib
from collections import UserDict
import errno
import fcntl
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import threading
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import server
import cat_cafe

# Answers the two health probes on the endpoints the script assigns, and
# records the environment it was given.
FAKE_SERVER = """
import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path in ("/status", "/api/info") else 404)
        self.end_headers()
        self.wfile.write(b'{"version":"v0.11.0"}' if self.path == "/api/info" else b"{}")
    def log_message(self, *args):
        pass

def serve(endpoint):
    host, port = endpoint.rsplit(":", 1)
    ThreadingHTTPServer((host, int(port)), Handler).serve_forever()

with open(os.path.join(os.environ["DATA_DIR"], "env.json"), "w") as f:
    json.dump({k: v for k, v in os.environ.items() if k.startswith(("CAT_", "DATA_DIR", "TRACE_", "DB_", "OPENAI_", "ANTHROPIC_"))}, f)
# Markers in the data directory (the cwd) make a plugin child that ignores
# SIGTERM, a leader that ignores it, or a crash right after the plugin.
if os.path.exists("spawn-plugin"):
    import signal, subprocess, sys
    plugin = subprocess.Popen([sys.executable, "-c", "import signal, time; "
                               "signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(300)"])
    with open("plugin.pid.tmp", "w") as f:
        f.write(str(plugin.pid))
    os.replace("plugin.pid.tmp", "plugin.pid")
    if os.path.exists("crash-after-plugin"):
        os._exit(3)
    if os.path.exists("ignore-term"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
if os.path.exists("exit-late-on-term"):
    # Exits on its own a moment after SIGTERM, as a server mid-shutdown does.
    import signal
    signal.signal(signal.SIGTERM, lambda *_: threading.Timer(1.2, lambda: os._exit(0)).start())
threading.Thread(target=serve, args=(os.environ["CAT_HEALTH_ENDPOINT"],), daemon=True).start()
serve(os.environ["CAT_HTTP_ENDPOINT"])
"""


def _own(label):
    return lambda rec: (label, rec)


def _own_seq(*labels):
    it = iter(labels)
    return lambda rec: (next(it), rec)


def _persist_own(label):
    return lambda _data, rec: (label, rec)


def _rec(data, raw):
    return server.LaunchRecord.from_dict(data, raw)


def _reserve_rec(rec, **kwargs):
    return server._reserve_endpoints(rec.endpoint_directory, rec.owner, rec.ports, **kwargs)


def free_ports():
    sockets = [socket.socket() for _ in server.PORTS]
    try:
        for s in sockets:
            s.bind(("127.0.0.1", 0))
        return {label: s.getsockname()[1] for label, s in zip(server.PORTS, sockets)}
    finally:
        for s in sockets:
            s.close()


def fake_archive(path, extra=()):
    with tarfile.open(path, "w:gz") as tar:
        members = [("catcafe", f"#!{sys.executable}\n{FAKE_SERVER}".encode()),
                   ("catcafe-evaluator-python", b"#!/bin/sh\nexit 0\n"), *extra]
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # The manager canonicalizes data directories; on macOS the temporary
        # directory sits behind the /var -> /private/var symlink.
        root = Path(self.tmp.name).resolve()
        self.archive = root / "release.tar.gz"
        digest = fake_archive(self.archive, extra=[("../escape", b"no"), ("config/x.yaml", b"")])
        self.data = root / "data"
        self.patches = [patch.dict(os.environ, {"XDG_CACHE_HOME": str(root / "cache"),
                                               "XDG_STATE_HOME": str(root / "state")}),
                        patch.dict(server._ARCHIVES, {server._target(): digest})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        with contextlib.suppress(Exception):
            server.stop(self.data)
        # A failed test must not leak its server, or its handle, into the next
        # (the unreaped handle pins the group id, so the group signal is safe).
        for process in list(server._LAUNCHED.values()):
            with contextlib.suppress(OSError):
                os.killpg(process.pid, signal.SIGKILL)
            with contextlib.suppress(Exception):
                process.wait(timeout=5)
        server._LAUNCHED.clear()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_start_status_env_stop(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive, timeout=20)
        self.assertEqual(started["status"], "running")
        self.assertTrue(server._endpoints_reserved(server.read_state(self.data)))
        self.assertEqual(started["env"]["CAT_CAFE_URL"], f"http://127.0.0.1:{ports['http']}")
        self.assertEqual(started["env"]["CAT_CAFE_STORE_ID"], started["store_id"])
        self.assertEqual(started["env"]["CAT_CAFE_MANAGED_DATA"], str(self.data))
        self.assertEqual(started["env"]["CAT_CAFE_TOKEN"], "")
        self.assertEqual(started["env"]["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"],
                         f"http://127.0.0.1:{ports['otlp_http']}/v1/traces")
        # The unauthenticated server listens on loopback only.
        given = json.loads((self.data / "store" / "env.json").read_text())
        for key in ("CAT_HTTP_ENDPOINT", "CAT_OTLP_GRPC_ENDPOINT", "CAT_OTLP_HTTP_ENDPOINT",
                    "CAT_HEALTH_ENDPOINT"):
            self.assertTrue(given[key].startswith("127.0.0.1:"), key)
        self.assertEqual(given["DATA_DIR"], str(self.data / "store"))
        self.assertEqual(self.data.stat().st_mode & 0o777, 0o700)
        again = server.start(self.data, ports, self.archive)
        self.assertTrue(again["already_running"])
        self.assertEqual(again["pid"], started["pid"])
        self.assertEqual(server.status(self.data)["status"], "running")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 0)
        self.assertIn(f"export CAT_CAFE_URL=http://127.0.0.1:{ports['http']}", out.getvalue())
        # Repeated `eval "$(server.py env)"` does not grow NO_PROXY.
        with patch.dict(os.environ, {"NO_PROXY": started["env"]["NO_PROXY"]}):
            self.assertEqual(server.status(self.data)["env"]["NO_PROXY"], started["env"]["NO_PROXY"])
        # Exclusions set under either spelling reach both.
        with patch.dict(os.environ, {"no_proxy": "corp.example"}):
            os.environ.pop("NO_PROXY", None)
            exported = server.status(self.data)["env"]
            self.assertIn("corp.example", exported["NO_PROXY"].split(","))
            self.assertEqual(exported["NO_PROXY"], exported["no_proxy"])
        state = server.read_state(self.data)
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._endpoints_reserved(state))
        self.assertFalse(server._alive(started["pid"]))
        self.assertEqual(server.status(self.data)["status"], "unrecorded")
        self.assertTrue(server._port_free(ports["http"]))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 1)

    def test_only_named_members_are_installed(self):
        binary = server.install(self.archive)
        self.assertEqual(sorted(p.name for p in binary.parent.iterdir()),
                         ["catcafe", "catcafe-evaluator-python", "release.tar.gz"])
        self.assertFalse((Path(self.tmp.name) / "escape").exists())
        # A cached install is reused without the archive.
        self.assertEqual(server.install(), binary)

    def test_archive_with_another_digest_is_refused(self):
        other = Path(self.tmp.name) / "other.tar.gz"
        fake_archive(other, extra=[("README.md", b"changed")])
        with self.assertRaisesRegex(server.ServerError, "not the pinned"):
            server.install(other)
        self.assertFalse(any(p.is_dir() for p in (server._cache_home() / server.VERSION).iterdir()))

    def test_busy_port_is_refused_before_starting(self):
        ports = free_ports()
        with socket.socket() as held:
            held.bind(("127.0.0.1", ports["http"]))
            with self.assertRaisesRegex(server.ServerError, f"http={ports['http']}"):
                server.start(self.data, ports, self.archive)
        self.assertIsNone(server.read_state(self.data))

    def test_stale_state_never_signals_another_process(self):
        self.data.mkdir(mode=0o700)
        (self.data / "server.json").write_text(json.dumps({
            "pid": os.getpid(), "binary": "/nonexistent/catcafe", "ports": free_ports(),
            "version": server.VERSION, "data_dir": str(self.data), "log": "x"}))
        self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
        with patch.object(server, "_signal_owned", side_effect=AssertionError("wrong process")):
            with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                server.stop(self.data)
        self.assertIsNotNone(server.read_state(self.data))

    def test_cache_reuse_verifies_each_executable(self):
        binary = server.install(self.archive)
        binary.write_bytes(b"changed")
        with self.assertRaisesRegex(server.ServerError, "differs from pinned archive"):
            server.install()

    def test_local_profile_excludes_ambient_database_plugin_and_provider_authority(self):
        with patch.dict(os.environ, {"DB_DRIVER":"postgres","DB_DSN":"remote",
                                    "CAT_PLUGIN_DIR":"/unrelated","CAT_WASM_CACHE_DIR":"/unrelated",
                                    "OPENAI_API_KEY":"dummy","ANTHROPIC_API_KEY":"dummy",
                                    "CAT_ONLINE_EVALS":"true"}):
            ports = free_ports()
            result = server.start(self.data, ports, self.archive)
            given = json.loads((self.data / "store" / "env.json").read_text())
            self.assertEqual(given["DB_DRIVER"],"sqlite")
            self.assertEqual(given["DB_DSN"],str(self.data / "store/cat_cafe.db"))
            self.assertEqual(given["CAT_ONLINE_EVALS"],"false")
            self.assertNotIn("OPENAI_API_KEY",given)
            self.assertNotIn("ANTHROPIC_API_KEY",given)
            self.assertNotEqual(given["CAT_PLUGIN_DIR"],"/unrelated")
            self.assertFalse(result["provider_enabled"])

    def test_paid_start_requires_both_grants_before_admitting_credentials(self):
        ports = free_ports()
        base = ["start", "--data-dir", str(self.data), "--archive", str(self.archive)]
        for label, port in ports.items():
            base.extend(["--" + label.replace("_", "-") + "-port", str(port)])
        provider, rules = "--enable-providers", "--allow-online-rule-jobs"

        def start_cli(*flags):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = server.main([*base, *flags])
            return code, json.loads(out.getvalue())

        with patch.object(server, "_provider_credentials", side_effect=AssertionError("premature key lookup")):
            for flag in (provider, rules):
                code, failure = start_cli(flag)
                self.assertEqual(code, 1)
                self.assertIn(provider, failure["message"])
                self.assertIn(rules, failure["message"])
                self.assertFalse(self.data.exists())
        for bad in (None, 0, 1, "true"):
            with self.assertRaisesRegex(server.ServerError, "allow_online_rule_jobs must be a boolean"):
                server.start(self.data, ports, providers=True, allow_online_rule_jobs=bad)

        with patch.dict(os.environ, {"OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": ""}):
            code, failure = start_cli(provider, rules)
            self.assertEqual(code, 1)
            self.assertIn("credentials", failure["message"])
            self.assertFalse(self.data.exists())

        # This archive contains a local fixture that records its environment.
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture-judge-key", "ANTHROPIC_API_KEY": ""}):
            code, launched = start_cli(rules, provider)
            self.assertEqual(code, 0)
            self.assertTrue(launched["provider_enabled"])
            self.assertNotIn("fixture-judge-key", json.dumps(launched))
            given = json.loads((self.data / "store" / "env.json").read_text())
            self.assertEqual(given["OPENAI_API_KEY"], "fixture-judge-key")
            self.assertNotIn("ANTHROPIC_API_KEY", given)
            self.assertEqual(start_cli(provider)[0], 1)
            code, reused = start_cli(provider, rules)
            self.assertEqual(code, 0)
            self.assertTrue(reused["already_running"])
            self.assertEqual(reused["pid"], launched["pid"])

    def test_storage_identity_survives_restart_not_replacement(self):
        ports = free_ports()
        a = server.start(self.data, ports, self.archive)
        server.stop(self.data)
        b = server.start(self.data, ports, self.archive)
        self.assertEqual(a["store_id"], b["store_id"])
        self.assertEqual(server._managed_source(self.data,b["url"],a["store_id"]),a["store_id"])
        server.stop(self.data)
        other = self.data.parent / "other"
        c = server.start(other, ports, self.archive)
        try:
            self.assertNotEqual(a["store_id"], c["store_id"])
            with self.assertRaisesRegex(server.ServerError,"storage identity changed"):
                server._managed_source(other,c["url"],a["store_id"])
        finally:
            server.stop(other)

    def test_invalid_port_and_timeout_are_refused_before_launch(self):
        ports = free_ports()
        for bad, timeout in (({**ports,"http":0},60),
                             ({**ports,"http":ports["health"]},60),(ports,float("nan"))):
            with self.assertRaises(server.ServerError):
                server.start(self.data,bad,self.archive,timeout)
        self.assertFalse(self.data.exists())

    def test_concurrent_starts_share_one_owned_launch(self):
        ports = free_ports()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: server.start(self.data, ports, self.archive), range(2)))
        self.assertEqual(results[0]["pid"], results[1]["pid"])
        self.assertEqual(sum(bool(r.get("already_running")) for r in results), 1)
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_start_failure_terminates_its_own_child(self):
        ports = free_ports()
        with patch.object(server, "_healthy", return_value=False):
            with self.assertRaisesRegex(server.ServerError, "did not become healthy"):
                server.start(self.data, ports, self.archive, timeout=0.1)
        self.assertIsNone(server.read_state(self.data))
        self.assertTrue(server._port_free(ports["http"]))

    def test_concurrent_requests_hold_shared_realization_leases(self):
        started = server.start(self.data, free_ports(), self.archive)
        client = cat_cafe.Client(started["url"], "default", "default",
                                 managed_data=str(self.data), store_id=started["store_id"])
        entered = threading.Barrier(3)
        release = threading.Event()
        stopping = threading.Event()

        def hold(*args):
            entered.wait(timeout=10)
            if not release.wait(10):
                raise AssertionError("test failed to release request")
            return cat_cafe.Capture(b"{}", True, 200)

        def stop():
            stopping.set()
            return server.stop(self.data)

        # Use the actual manager/lock and block only at the HTTP boundary.
        # A lock held exclusively by either request fails the barrier.
        with patch.object(cat_cafe, "_local_manager", return_value=server), \
                patch.object(cat_cafe.Client, "_request", side_effect=hold), \
                ThreadPoolExecutor(max_workers=3) as pool:
            requests = [pool.submit(client.request, "POST", "/test", {}, {}) for _ in range(2)]
            try:
                entered.wait(timeout=10)
                with open(self.data / ".lifecycle.lock", "rb") as lock:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                shutdown = pool.submit(stop)
                self.assertTrue(stopping.wait(5))
                self.assertFalse(shutdown.done())
            finally:
                release.set()
            for request in requests:
                self.assertTrue(request.result(timeout=10).complete)
            self.assertEqual(shutdown.result(timeout=20)["status"], "stopped")

    def test_waiting_stop_is_not_starved_by_later_requests(self):
        # flock grants new shared locks while an exclusive request waits; the
        # gate makes a request that arrives after a waiting stop queue behind it.
        started = server.start(self.data, free_ports(), self.archive)
        client = cat_cafe.Client(started["url"], "default", "default",
                                 managed_data=str(self.data), store_id=started["store_id"])
        entered, release = threading.Event(), threading.Event()
        later_at_gate = threading.Event()
        original_locked = server._locked
        sent = []

        @contextlib.contextmanager
        def observe_gate(path, **kwargs):
            if path.name == ".lifecycle.gate" and threading.current_thread().name.startswith("later"):
                later_at_gate.set()
            with original_locked(path, **kwargs):
                yield

        def later_request():
            threading.current_thread().name = "later-request"
            return client.request("GET", "/b", {}, None)

        def hold(*args):
            sent.append(args)
            entered.set()
            if not release.wait(10):
                raise AssertionError("test failed to release request")
            return cat_cafe.Capture(b"{}", True, 200)

        def gate_held():
            with open(self.data / ".lifecycle.gate", "rb") as gate:
                try:
                    fcntl.flock(gate.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                fcntl.flock(gate.fileno(), fcntl.LOCK_UN)
                return False

        with patch.object(cat_cafe, "_local_manager", return_value=server), \
                patch.object(cat_cafe.Client, "_request", side_effect=hold), \
                patch.object(server, "_locked", side_effect=observe_gate), \
                ThreadPoolExecutor(max_workers=3) as pool:
            first = pool.submit(client.request, "GET", "/a", {}, None)
            try:
                self.assertTrue(entered.wait(10))
                shutdown = pool.submit(server.stop, self.data)
                deadline = time.monotonic() + 10
                while not gate_held():
                    self.assertLess(time.monotonic(), deadline, "stop never reached the gate")
                    time.sleep(0.01)
                later = pool.submit(later_request)
                self.assertTrue(later_at_gate.wait(5), "later request never attempted admission")
                self.assertFalse(later.done())
            finally:
                release.set()
            self.assertTrue(first.result(timeout=10).complete)
            self.assertEqual(shutdown.result(timeout=20)["status"], "stopped")
            # The later request ran only after the stop, so it was never sent.
            with self.assertRaises(cat_cafe.NotSent):
                later.result(timeout=10)
        self.assertEqual(len(sent), 1)

    def test_linux_identity_ignores_clock_derived_start_time(self):
        self.data.mkdir(mode=0o700)
        domain = server.LinuxDomain(boot="b1", pid_ns="p1", net_ns="n1")
        witness = {"pgid": 4242, "started": "Sun Nov 29 04:09:24 2026", "command": ["catcafe"],
                   "start_ticks": "33", "boot": "b1", "exe": "/x/catcafe", "cwd": str(self.data)}
        raw_record = {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "process": witness}
        record = server.LaunchRecord.from_dict(self.data, raw_record)
        stepped_linux = server.ProcessWitness.parse({**witness, "started": "Sun Nov 29 05:09:23 2026"},
                                                    domain=domain, pid=4242, expected_cwd=str(self.data))
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_observation_domain", return_value=domain), \
                patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("b1", "33")), \
                patch.object(server, "_process_liveness", return_value="running"), \
                patch.object(server, "_process_identity", return_value=stepped_linux):
            self.assertEqual(server._ownership(record)[0], "owned")
        darwin_rec = server.LaunchRecord.from_dict(self.data, {**raw_record, "domain": {"platform": "darwin", "boot": "boot-1"}})
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_observation_domain", return_value=server.DarwinDomain("boot-1")), \
                patch.object(server, "_process_liveness", return_value="running"), \
                patch.object(server, "_process_identity", return_value=stepped_linux):
            self.assertEqual(server._ownership(darwin_rec)[0], "unknown")

    def test_linux_reused_pid_is_an_established_exit_without_ownership_evidence(self):
        self.data.mkdir(mode=0o700)
        domain = server.LinuxDomain(boot="b1", pid_ns="p1", net_ns="n1")
        witness = {"pgid": 4242, "command": ["catcafe"], "start_ticks": "33",
                   "boot": "b1", "exe": "/x/catcafe", "cwd": str(self.data)}
        raw_record = {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "process": witness}
        record = server.LaunchRecord.from_dict(self.data, raw_record)
        server._atomic_json(self.data / "server.json", raw_record)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_observation_domain", return_value=domain), \
                patch.object(server, "_process_liveness", return_value="running"), \
                patch.object(server, "_process_identity", side_effect=PermissionError("exe/cwd inaccessible")) as identity, \
                patch.object(server, "_signal_owned") as signal_:
            with patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("b1", "99")):
                self.assertEqual(server._ownership(record)[0], "stopped")
                self.assertEqual(server.status(self.data)["status"], "stopped")
                self.assertEqual(server.stop(self.data)["status"], "stopped")
            identity.assert_not_called()
            signal_.assert_not_called()
            with patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("b1", "33")):
                self.assertEqual(server._ownership(record)[0], "unknown")
        self.assertIsNone(server.read_state(self.data))

    def test_linux_generation_observation_needs_neither_ps_nor_exe_cwd(self):
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "read_text", return_value="b1"), \
                patch.object(server, "_linux_stat",
                             return_value={"state": "S", "pgid": 4242, "start_ticks": "99"}), \
                patch.object(server, "_alive", return_value=True), \
                patch.object(server.os, "readlink", side_effect=PermissionError("not accessible")), \
                patch.object(server.subprocess, "run", side_effect=AssertionError("unnecessary ps")):
            self.assertEqual(server._linux_generation(4242), server.LinuxGeneration("b1", "99"))
            self.assertEqual(server._process_liveness(4242), "running")

    def test_foreign_pid_domain_does_not_authorize_exit_or_signal(self):
        self.data.mkdir(mode=0o700)
        domain = server.LinuxDomain(boot="b1", pid_ns="p1", net_ns="n1")
        other_pid_ns = server.LinuxDomain(boot="b1", pid_ns="p2", net_ns="n1")
        record = {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                  "process": {"boot": "b1", "start_ticks": "33"}}
        server._atomic_json(self.data / "server.json", record)
        with patch.object(server, "_observation_domain", return_value=other_pid_ns), \
                patch.object(server, "_process_liveness", side_effect=AssertionError("foreign PID")), \
                patch.object(server, "_signal_owned") as signal_:
            self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
            with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                server.stop(self.data)
            signal_.assert_not_called()
        self.assertEqual(server.read_state(self.data).to_raw_dict(), record)
        self.assertEqual(server._endpoint_directory(domain),
                         server._endpoint_directory(other_pid_ns))

    def test_two_directories_cannot_reserve_one_endpoint(self):
        ports = free_ports()
        other = self.data.parent / "other"
        other_ports = free_ports()
        other_ports["http"] = ports["http"]
        original_reserve = server._reserve_endpoints
        together = threading.Barrier(2)

        def reserve(*args, **kwargs):
            together.wait(timeout=10)
            return original_reserve(*args, **kwargs)

        def start_candidate(data, endpoints):
            try:
                return server.start(data, endpoints, self.archive)
            except server.ServerError as exc:
                return exc

        try:
            with patch.object(server, "_reserve_endpoints", side_effect=reserve), \
                    ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(start_candidate, self.data, ports)
                b = pool.submit(start_candidate, other, other_ports)
                results = [a.result(timeout=30), b.result(timeout=30)]
            winners = [r for r in results if isinstance(r, dict)]
            losers = [r for r in results if isinstance(r, server.ServerError)]
            self.assertEqual(len(winners), 1, results)
            self.assertEqual(len(losers), 1, results)
            self.assertIn("reserved by", str(losers[0]))
            winner = Path(winners[0]["data_dir"])
            loser = other if winner == self.data else self.data
            self.assertIsNone(server.read_state(loser))
            state = server.read_state(winner)
            self.assertTrue(server._endpoints_reserved(state))
            self.assertTrue(server._healthy(state))
            self.assertEqual(server.stop(winner)["status"], "stopped")
            self.assertFalse(server._endpoints_reserved(state))
            self.assertEqual(server.start(loser, ports, self.archive)["status"], "running")
        finally:
            server.stop(self.data)
            server.stop(other)

    def test_reservation_survives_listener_loss_and_failed_readiness(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        other = self.data.parent / "other"
        with patch.object(server, "_port_free", return_value=True), \
                patch.object(server.subprocess, "Popen") as spawn:
            with self.assertRaisesRegex(server.ServerError, "reserved by"):
                server.start(other, state.metadata.ports.to_dict(), self.archive)
            spawn.assert_not_called()
        self.assertTrue(server._endpoints_reserved(state))
        impostor = server.LaunchRecord.from_dict(other, {**state.to_raw_dict(), "data_dir": str(other),
                                                         "generation": "different"})
        with patch.object(server, "build_opener") as opener:
            self.assertFalse(server._healthy(impostor))
            opener.assert_not_called()
        server._release_endpoints(impostor)
        self.assertTrue(server._endpoints_reserved(state))
        self.assertEqual(server.status(self.data)["store_id"], started["store_id"])

    def test_interrupted_reservation_is_recoverable_but_launch_intent_is_unknown(self):
        self.data.mkdir(mode=0o700)
        domain = server._observation_domain()
        raw = {"pid": None, "phase": "reserving", "domain": domain.to_dict(),
               "data_dir": str(self.data), "ports": free_ports(), "generation": "g",
               "store_id": "s", "endpoint_directory": str(server._endpoint_directory(domain))}
        rec = server.LaunchRecord.from_dict(self.data, raw)
        self.assertIsInstance(rec, server.ReservingRecord)
        server._atomic_json(self.data / "server.json", raw)
        server._reserve_endpoints(rec.endpoint_directory, rec.owner, rec.ports)
        self.assertEqual(server.status(self.data)["status"], "stopped")
        server._atomic_json(self.data / "server.json", {**raw, "phase": "starting"})
        with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
            server.stop(self.data)
        self.assertTrue(server._endpoints_reserved(rec))
        server._atomic_json(self.data / "server.json", raw)
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._endpoints_reserved(rec))

    def test_busy_admission_does_not_signal_or_erase_and_gate_is_released(self):
        started = server.start(self.data, free_ports(), self.archive)
        record = server.read_state(self.data)
        with server._lifecycle_lock(self.data, shared=True):
            with patch.object(server, "_signal_owned") as signal_, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                result = server.main(["stop", "--data-dir", str(self.data), "--admission-timeout", "0"])
                self.assertEqual(result, 1)
                self.assertEqual(json.loads(output.getvalue())["status"], "busy")
                signal_.assert_not_called()
            self.assertEqual(server.read_state(self.data), record)
            self.assertTrue(server._endpoints_reserved(record))
            # The timed-out mutation must release the gate, not impede
            # another shared admission.
            with server._lifecycle_lock(self.data, shared=True, timeout=0):
                pass
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertEqual(started["status"], "running")

    def test_reservation_lock_timeout_is_busy_and_leaves_no_record(self):
        # Nothing was reserved: no second wait on the same lock, no record.
        with patch.object(server, "_reserve_endpoints", side_effect=server.Busy("endpoint registry busy")), \
                patch.object(server, "_release_endpoints") as release:
            with self.assertRaises(server.Busy):
                server.start(self.data, free_ports(), self.archive)
        release.assert_not_called()
        self.assertIsNone(server.read_state(self.data))

    def test_cleanup_failure_still_reports_the_launch_failure(self):
        cleanup = server.ServerError("endpoint reservation cleanup unavailable; retain launch record")
        with patch.object(server, "_port_free", return_value=False), \
                patch.object(server, "_release_endpoints", side_effect=cleanup):
            with self.assertRaises(server.ServerError) as caught:
                server.start(self.data, free_ports(), self.archive)
        self.assertIn("cleanup unavailable", str(caught.exception))
        self.assertIn("ports in use", str(caught.exception))
        self.assertIsNotNone(server.read_state(self.data))  # retained for reconciliation

    def test_lost_result_keeps_the_commands_exit_status(self):
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            done = subprocess.run([sys.executable, str(Path(server.__file__)), "status",
                                   "--data-dir", str(self.data)],
                                  stdout=write_end, stderr=subprocess.PIPE, text=True, timeout=60)
            # stdout and stderr both a closed pipe (`2>&1 | head`): exit's
            # flush of either must not replace the status with 120.
            both = subprocess.run([sys.executable, str(Path(server.__file__)), "status",
                                   "--data-dir", str(self.data)],
                                  stdout=write_end, stderr=write_end, timeout=60)
        finally:
            os.close(write_end)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stderr.split("it follows:\n", 1)[1])["status"], "unrecorded")
        self.assertNotIn("Exception ignored", done.stderr)
        self.assertEqual(both.returncode, 0)

    def test_launch_handles_never_outlive_their_child(self):
        # A reaped launch's PID may later belong to a host's own child: the
        # handle is held while the child lives (so subprocess's background
        # reaping cannot take it unseen) and dropped once it reaps the child.
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        self.assertEqual(list(server._LAUNCHED), [started["pid"]])
        # env's output is its product: losing it is a failure (exports on stderr).
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            done = subprocess.run([sys.executable, str(Path(server.__file__)), "env",
                                   "--data-dir", str(self.data)],
                                  stdout=write_end, stderr=subprocess.PIPE, text=True, timeout=60)
        finally:
            os.close(write_end)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("export CAT_CAFE_URL=", done.stderr)
        self.assertNotIn("Exception ignored", done.stderr)
        server.stop(self.data)
        self.assertEqual(server._LAUNCHED, {})
        with patch.object(server, "_healthy", return_value=False), self.assertRaises(server.ServerError):
            server.start(self.data, ports, self.archive, timeout=0.5)
        self.assertEqual(server._LAUNCHED, {})

    def test_stop_falls_back_when_the_kernel_refuses_pidfds(self):
        # Python exposes pidfd calls by build headers; an older kernel (ENOSYS)
        # or a seccomp profile (EPERM) refuses them at runtime.
        for code in (errno.ENOSYS, errno.EPERM):
            with self.subTest(errno=errno.errorcode[code]):
                server.start(self.data, free_ports(), self.archive)
                refused = OSError(code, os.strerror(code))
                with patch.object(os, "pidfd_open", side_effect=refused, create=True), \
                        patch.object(signal, "pidfd_send_signal", side_effect=refused, create=True):
                    self.assertEqual(server.stop(self.data)["status"], "stopped")
                self.assertEqual(server._LAUNCHED, {})

    def test_interrupted_spawn_keeps_the_uncertain_launch(self):
        # The executable may have started once its grant was attempted. The
        # durable PID and four reservations remain for exact-target retirement.
        ports = free_ports()
        child = SimpleNamespace(pid=4242, returncode=None)
        with patch.object(server.subprocess, "Popen", return_value=child), \
                patch.object(server, "_register_launched"), \
                patch.object(server, "_grant_launch", side_effect=TimeoutError("grant interrupted")):
            with self.assertRaisesRegex(server.ServerError, "interrupted while spawning"):
                server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        self.assertIsInstance(state, server.LaunchedRecord)
        self.assertEqual(state.pid, child.pid)
        self.assertTrue(server._endpoints_reserved(state))
        with patch.object(server, "_interrupted_launch_witness", return_value=None), \
                patch.object(server, "_carries_launch", return_value=False), \
                patch.object(server, "_launch_token_carriers", return_value=[]):
            record = server.status(self.data)["record_sha256"]
            self.assertEqual(record, state.record_sha256)
            server.reconcile(self.data, "established: the interrupted spawn left no process", expected_record=record)
        self.assertFalse(server._endpoints_reserved(state))
        # A failed fork or exec establishes non-launch: nothing is retained.
        with patch.object(server.subprocess, "Popen", side_effect=OSError(errno.ENOENT, "no binary")):
            with self.assertRaises(OSError):
                server.start(self.data, ports, self.archive)
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(server._endpoints_reserved(state))

    def written_pid(self, path, timeout=10):
        deadline = time.monotonic() + timeout
        while not path.exists():
            self.assertLess(time.monotonic(), deadline, f"{path.name} not written")
            time.sleep(0.02)
        pid = int(path.read_text())

        def kill_stray():
            # Only the stand-in plugin itself (it ignores SIGTERM), never a
            # process that later reused its PID.
            done = server._ps(pid, "command")
            if done.returncode == 0 and "time.sleep(300)" in done.stdout:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)
        self.addCleanup(kill_stray)
        return pid

    def gone(self, pid, timeout=10):
        # A killed orphan may linger as a zombie until its new parent reaps it.
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if server._process_liveness(pid) == "stopped":
                return True
            time.sleep(0.05)
        return False

    def test_stop_ends_the_servers_plugins_too(self):
        # A plugin ignoring SIGTERM, under a leader that exits on it or holds
        # out until SIGKILL: stop ends the whole group the launch owns.
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        for leader_ignores_term in (False, True):
            with self.subTest(leader_ignores_term=leader_ignores_term):
                if leader_ignores_term:
                    (self.data / "ignore-term").touch()
                (self.data / "plugin.pid").unlink(missing_ok=True)
                server.start(self.data, free_ports(), self.archive)
                plugin = self.written_pid(self.data / "plugin.pid")
                self.assertEqual(server.stop(self.data, timeout=1),
                                 {"status": "stopped", "data_dir": str(self.data)})
                self.assertTrue(self.gone(plugin), "plugin outlived its stopped server")

    def test_failed_start_ends_a_crashed_servers_plugin(self):
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        with self.assertRaisesRegex(server.ServerError, "exited with status 3"):
            server.start(self.data, free_ports(), self.archive)
        self.assertTrue(self.gone(self.written_pid(self.data / "plugin.pid")),
                        "plugin outlived its crashed server")

    def test_a_crashed_servers_plugin_is_ended_by_stop_and_by_the_next_start(self):
        # The leader dies on its own: stop, or the next start, still ends the
        # plugin it left, proven the launch's by its inherited generation.
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        for successor in ("stop", "start"):
            with self.subTest(successor=successor):
                (self.data / "plugin.pid").unlink(missing_ok=True)
                started = server.start(self.data, free_ports(), self.archive)
                plugin = self.written_pid(self.data / "plugin.pid")
                os.kill(started["pid"], signal.SIGKILL)
                # SIGKILL is asynchronous; mid-exit, ownership rightly refuses.
                self.assertTrue(self.gone(started["pid"]))
                if successor == "stop":
                    # Proven and killed, the group settles (its killed members,
                    # unreaped zombies included, count as exited): no archive.
                    self.assertEqual(server.stop(self.data), {"status": "stopped", "data_dir": str(self.data)})
                else:
                    (self.data / "spawn-plugin").unlink()
                    self.assertEqual(server.start(self.data, free_ports(), self.archive)["status"], "running")
                    server.stop(self.data)
                self.assertTrue(self.gone(plugin), f"plugin outlived its crashed server ({successor})")
                self.assertEqual(server._LAUNCHED, {})  # the dead leader was reaped too

    def test_a_group_without_the_launch_generation_is_left_alone(self):
        # Without the proof (the group id may have been reused), never signal.
        for carries in (False, True):
            generation = secrets.token_hex(16)
            env = {**os.environ, **({server._LAUNCH_ENV: generation} if carries else {})}
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                     env=env, start_new_session=True)
            self.addCleanup(child.wait)
            self.addCleanup(lambda child=child: child.poll() is None and child.kill())
            time.sleep(0.2)
            rec = server.LaunchRecord.from_dict(self.data, {"pid": child.pid, "data_dir": str(self.data),
                                                            "generation": generation,
                                                            "domain": server._observation_domain().to_dict()})
            server._settlement_status(rec, kill=True)
            with self.subTest(carries=carries):
                if carries:
                    self.assertEqual(child.wait(timeout=10), -signal.SIGKILL)
                else:
                    with self.assertRaises(subprocess.TimeoutExpired):  # it stays alive
                        child.wait(timeout=0.5)

    @unittest.skipUnless(sys.platform == "linux", "only Linux reads the executable from procfs")
    def test_stop_survives_a_deleted_cached_binary(self):
        # The kernel shows a deleted or replaced executable as "<path>
        # (deleted)" (the fake server is a script, so procfs is made to say so):
        # the running image and its generation are unchanged, so it is ours.
        started = server.start(self.data, free_ports(), self.archive)
        real = os.readlink
        for shown in ("{} (deleted)", "/moved/aside/catcafe"):
            def readlink(path, *args, **kwargs):
                target = real(path, *args, **kwargs)
                return shown.format(target) if str(path).endswith("/exe") else target
            with self.subTest(exe=shown), patch.object(server.os, "readlink", side_effect=readlink):
                self.assertEqual(server.status(self.data)["status"], "running")
        with patch.object(server.os, "readlink", side_effect=readlink):
            self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._alive(started["pid"]))

    @unittest.skipUnless(sys.platform == "linux", "only Linux records a generation before the full witness")
    def test_launch_interrupted_after_its_generation_stays_stoppable(self):
        # start was killed after recording only the child's generation: the
        # live process with that generation, this cwd and this command is it.
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        raw = state.to_raw_dict()
        partial = {**raw, "phase": "starting",
                   "process": {k: raw["process"][k] for k in ("boot", "start_ticks")}}
        server._atomic_json(self.data / "server.json", partial)
        self.assertEqual(server._ownership(server.read_state(self.data))[0], "owned")
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._alive(started["pid"]))

    def test_every_record_start_writes_resolves_to_its_launch(self):
        written = []
        real = server._atomic_json
        def capture(path, value):
            if path.name == "server.json":
                written.append(json.loads(json.dumps(value)))
            return real(path, value)
        with patch.object(server, "_atomic_json", side_effect=capture):
            started = server.start(self.data, free_ports(), self.archive)
        final = server.read_state(self.data)
        self.assertEqual(written[0]["phase"], "reserving")
        self.assertGreaterEqual(len(written), 4)
        for record in written[1:]:
            label = (record["phase"], record["pid"] is not None, tuple(sorted(record.get("process") or ())))
            with self.subTest(record=label):
                server._atomic_json(self.data / "server.json", record)
                state = server.read_state(self.data)
                obs, enriched = server._ownership(state)
                self.assertEqual(obs, "owned")
                self.assertEqual(enriched.pid, started["pid"])
        server._atomic_json(self.data / "server.json", final.to_raw_dict())
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_a_launch_interrupted_before_its_pid_is_recorded_is_stoppable(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data).to_raw_dict()
        server._atomic_json(self.data / "server.json", {
            **{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None})
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._alive(started["pid"]))

    def test_status_digest_names_the_record_on_disk(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data).to_raw_dict()
        server._atomic_json(self.data / "server.json", {
            **{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None})
        observed = server.status(self.data)
        self.assertEqual(observed["pid"], started["pid"])
        self.assertEqual(observed["record_sha256"], server.read_state(self.data).record_sha256)
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_popen_rejection_before_forking_is_non_launch(self):
        ports = free_ports()
        for error in (ValueError("embedded null byte"), TypeError("bad argument"),
                      subprocess.SubprocessError("rejected")):
            with self.subTest(error=type(error).__name__):
                with patch.object(server.subprocess, "Popen", side_effect=error):
                    with self.assertRaises(type(error)):
                        server.start(self.data, ports, self.archive)
                self.assertIsNone(server.read_state(self.data))

    def test_a_process_without_the_launch_token_is_not_the_launch(self):
        started = server.start(self.data, free_ports(), self.archive)
        raw = server.read_state(self.data).to_raw_dict()
        foreign = server.LaunchRecord.from_dict(self.data, {
            **{k: v for k, v in raw.items() if k != "process"}, "phase": "starting",
            "generation": secrets.token_hex(16)})
        self.assertNotEqual(server._ownership(foreign)[0], "owned")
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._alive(started["pid"]))

    def test_empty_data_dir_is_refused_not_defaulted(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(server.main(["stop", "--data-dir", ""]), 1)
        self.assertIn("--data-dir is empty", json.loads(out.getvalue())["message"])

    def test_shutdown_waits_through_an_unreadable_exit_window(self):
        # Mid-exit, the process may be visible but its identity unreadable;
        # the same generation (Linux) or start time (macOS) keeps stop waiting.
        # The server ignores SIGTERM, and its identity is unreadable for a
        # moment after the signal; stop then escalates to SIGKILL.
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        (self.data / "ignore-term").touch()
        server.start(self.data, free_ports(), self.archive)
        self.written_pid(self.data / "plugin.pid")
        signalled_at = []
        real_identity, real_signal = server._process_identity, server._signal_owned
        def signal_owned(state, sig):
            real_signal(state, sig)
            signalled_at.append(time.monotonic())
        def process_identity(pid):
            unreadable = signalled_at and time.monotonic() - signalled_at[0] < 0.5
            return None if unreadable else real_identity(pid)
        with patch.object(server, "_signal_owned", side_effect=signal_owned), \
                patch.object(server, "_process_identity", side_effect=process_identity):
            self.assertEqual(server.stop(self.data, timeout=1.5)["status"], "stopped")

    def test_escalation_waits_for_a_process_that_is_exiting(self):
        # SIGTERM's grace ends while the server is still exiting with its
        # identity unreadable: the SIGKILL attempt keeps observing instead of
        # aborting stop, and the process finishes exiting by itself.
        self.data.mkdir(mode=0o700)
        (self.data / "exit-late-on-term").touch()
        server.start(self.data, free_ports(), self.archive)
        signalled_at = []
        real_identity, real_signal = server._process_identity, server._signal_owned
        def signal_owned(state, sig):
            real_signal(state, sig)
            signalled_at.append(time.monotonic())
        def process_identity(pid):
            return None if signalled_at else real_identity(pid)
        with patch.object(server, "_signal_owned", side_effect=signal_owned), \
                patch.object(server, "_process_identity", side_effect=process_identity):
            self.assertEqual(server.stop(self.data, timeout=0.5)["status"], "stopped")

    def test_shutdown_ends_well_when_the_process_exits_between_observations(self):
        rec = server.LaunchRecord.from_dict(self.data, {"pid": 4242, "data_dir": str(self.data)})
        with patch.object(server, "_ownership", side_effect=_own_seq("unknown", "stopped", "stopped")), \
                patch.object(server, "_recorded_process_running", return_value=False):
            self.assertTrue(server._await_shutdown(rec, time.monotonic() + 5))

    def test_reconcile_refuses_while_the_recorded_process_runs(self):
        # Ownership unknown (e.g. identity unreadable), but the recorded
        # generation or start time is still at the PID: no retirement.
        server.start(self.data, free_ports(), self.archive)
        record = server.status(self.data)["record_sha256"]
        with patch.object(server, "_ours", return_value=False):
            with self.assertRaisesRegex(server.ServerError, "still observable"):
                server.reconcile(self.data, "operator believes it stopped", expected_record=record)
        self.assertIsNotNone(server.read_state(self.data))
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_env_stdout_carries_only_a_successful_export(self):
        # Enforced at the output: whatever path runs (a missing value, help,
        # an unknown flag, a failure with stderr closed), stdout is `false`.
        for argv in (["env", "--data-dir"], ["env", "--help"], ["env", "--bogus", "--help"],
                     ["--timeout", "env"], ["env", "--data-dir", str(self.data)]):
            out, err = io.StringIO(), io.StringIO()
            with self.subTest(argv=argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertNotEqual(server.main(argv), 0, argv)
            self.assertEqual(out.getvalue(), "false\n", argv)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(sys, "stderr", None):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 1)
        self.assertEqual(out.getvalue(), "false\n")

    def test_escalation_ends_quietly_when_the_process_just_exited(self):
        rec = server.LaunchRecord.from_dict(self.data, {"pid": 4242, "data_dir": str(self.data)})
        with patch.object(server, "_signal_owned", side_effect=server.ServerError("ownership changed")), \
                patch.object(server, "_ownership", side_effect=_own_seq("unknown", "stopped")), \
                patch.object(server, "_recorded_process_running", return_value=False):
            server._signal_if_owned(rec, signal.SIGKILL, time.monotonic() + 5)

    def test_a_signal_attempt_never_counts_an_unsent_signal(self):
        rec = server.LaunchRecord.from_dict(self.data, {"pid": 4242, "data_dir": str(self.data)})
        with patch.object(server, "_signal_owned", side_effect=server.ServerError("ownership changed")), \
                patch.object(server, "_ownership", side_effect=_own("unknown")), \
                patch.object(server, "_recorded_process_running", return_value=True):
            with self.assertRaisesRegex(server.ServerError, "SIGTERM not delivered before its deadline"):
                server._signal_if_owned(rec, signal.SIGTERM, time.monotonic() + 0.3)

    def test_an_unsettled_group_keeps_its_record(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        generation = server.read_state(self.data).generation
        os.kill(started["pid"], signal.SIGKILL)
        self.assertTrue(self.gone(started["pid"]))
        unproven = server.ServerError("process group inspection failed")
        with patch.object(server, "_group_members", side_effect=unproven):
            result = server.stop(self.data)
            self.assertEqual((result["status"], result["launch_group"]), ("stopped", "unsettled"))
            time.sleep(1.1)
            self.assertEqual(server.stop(self.data)["record_sha256"], result["record_sha256"])
            kept = server.read_state(self.data)
            self.assertEqual((kept.generation, kept.unsettled is not None), (generation, True))
            shown = server.status(self.data)
            self.assertEqual((shown["status"], shown["launch_group"], shown["record_sha256"]),
                             ("stopped", "unsettled", result["record_sha256"]))
            self.assertTrue(any(group["owner"]["generation"] == generation
                                for group in server.reservations()["reservations"]))
            with self.assertRaisesRegex(server.ServerError, "reconcile --expected-record " + result["record_sha256"]):
                server.start(self.data, free_ports(), self.archive)
            server.reconcile(self.data, "group ended", expected_record=result["record_sha256"])
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(any(group["owner"]["generation"] == generation
                             for group in server.reservations()["reservations"]))
        self.assertEqual(server.start(self.data, ports, self.archive)["status"], "running")

    def test_a_failed_stop_leaves_the_record_as_found(self):
        server.start(self.data, free_ports(), self.archive)
        raw = server.read_state(self.data).to_raw_dict()
        server._atomic_json(self.data / "server.json", {k: v for k, v in raw.items() if k != "phase"})
        found = (self.data / "server.json").read_bytes()
        with patch.object(server, "_signal_if_owned", side_effect=server.ServerError("SIGTERM not delivered")):
            with self.assertRaisesRegex(server.ServerError, "SIGTERM not delivered"):
                server.stop(self.data)
        self.assertEqual((self.data / "server.json").read_bytes(), found)
        self.assertEqual(server.status(self.data)["status"], "running")
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_stop_persists_re_derived_witness_before_signalling(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        raw = state.to_raw_dict()
        incomplete = {**{k: v for k, v in raw.items() if k != "process"}, "phase": "starting", "pid": None}
        server._atomic_json(self.data / "server.json", incomplete)
        with patch.object(server, "_atomic_json", side_effect=OSError("disk full")), \
                patch.object(server, "_signal_if_owned", side_effect=AssertionError("signalled before saving witness")):
            with self.assertRaises(OSError):
                server.stop(self.data, timeout=0.2)
        with patch.object(server, "_release_endpoints",
                          side_effect=server.ServerError("endpoint reservation cleanup unavailable; retain launch record")):
            with self.assertRaisesRegex(server.ServerError, "endpoint reservation cleanup unavailable"):
                server.stop(self.data)
        saved = server.read_state(self.data)
        self.assertIsInstance(saved, server.LaunchedRecord)
        self.assertEqual((saved.phase, saved.pid), ("starting", started["pid"]))
        self.assertIsInstance(saved.witness, server.ProcessWitness)
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(server._endpoints_reserved(state))

    def test_stop_interrupted_after_leader_exit_keeps_re_derived_witness(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        raw = state.to_raw_dict()
        incomplete = {**{k: v for k, v in raw.items() if k != "process"}, "phase": "starting", "pid": None}
        server._atomic_json(self.data / "server.json", incomplete)
        real_await = server._await_shutdown
        def interrupt_after_exit(current, deadline):
            real_await(current, deadline)
            raise KeyboardInterrupt
        with patch.object(server, "_await_shutdown", side_effect=interrupt_after_exit):
            with self.assertRaises(KeyboardInterrupt):
                server.stop(self.data)
        saved = server.read_state(self.data)
        self.assertIsInstance(saved, server.LaunchedRecord)
        self.assertEqual((saved.phase, saved.pid), ("starting", started["pid"]))
        self.assertIsInstance(saved.witness, server.ProcessWitness)
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(server._endpoints_reserved(state))

    def test_start_persists_re_derived_witness_when_unhealthy_or_mismatched(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        raw = server.read_state(self.data).to_raw_dict()
        incomplete = {**{k: v for k, v in raw.items() if k != "process"}, "phase": "starting", "pid": None}
        server._atomic_json(self.data / "server.json", incomplete)
        with patch.object(server, "_healthy", return_value=False):
            with self.assertRaisesRegex(server.ServerError, "unhealthy"):
                server.start(self.data, ports, self.archive)
        saved = server.read_state(self.data)
        self.assertIsInstance(saved, server.LaunchedRecord)
        self.assertEqual((saved.phase, saved.pid), ("starting", started["pid"]))
        self.assertIsInstance(saved.witness, server.ProcessWitness)
        server._atomic_json(self.data / "server.json", incomplete)
        with self.assertRaisesRegex(server.ServerError, "different configuration"):
            server.start(self.data, free_ports(), self.archive)
        saved = server.read_state(self.data)
        self.assertIsInstance(saved, server.LaunchedRecord)
        self.assertEqual((saved.phase, saved.pid), ("starting", started["pid"]))
        self.assertIsInstance(saved.witness, server.ProcessWitness)
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_failed_granted_start_still_settles_launch_group(self):
        ports = free_ports()
        seen = []
        class Child:
            pid = 4242
            returncode = None
            def poll(self):
                return self.returncode
            def wait(self, timeout):
                self.returncode = 1
                return self.returncode
        child = Child()
        def unsettled_group(record, *, kill=False):
            seen.append(record.pid)
            return False, False
        with patch.object(server.subprocess, "Popen", return_value=child) as spawn, \
                patch.object(server, "_grant_launch", return_value=False), \
                patch.object(server, "_linux_generation", return_value=None), \
                patch.object(server, "_observe_identity", side_effect=KeyboardInterrupt), \
                patch.object(server, "_signal_failed_start", return_value=True), \
                patch.object(server, "_settlement_status", side_effect=unsettled_group):
            with self.assertRaises(KeyboardInterrupt):
                server.start(self.data, ports, self.archive)
        spawn.assert_called_once()
        self.assertEqual(seen, [child.pid])
        saved = server.read_state(self.data)
        self.assertEqual(saved.pid, child.pid)
        self.assertIsNotNone(saved.unsettled)
        self.assertTrue(server._endpoints_reserved(saved))
        with patch.object(server, "_live_members", return_value=[]), \
                patch.object(server, "_launch_token_carriers", return_value=[]):
            self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_the_mark_is_one_predicate_and_ps_keeps_trailing_spaces(self):
        rec_bool = server.LaunchRecord.from_dict(self.data, {"data_dir": str(self.data), "unsettled": True})
        rec_dict = server.LaunchRecord.from_dict(self.data, {"data_dir": str(self.data),
                                                             "unsettled": {"reason": "r", "at": "t"}})
        self.assertIsNone(rec_bool.unsettled)
        self.assertIsNotNone(rec_dict.unsettled)
        shown = subprocess.CompletedProcess(["ps"], 0, stdout="  4242 Thu Jan  1 00:00:00 2026 /p/bin  \n", stderr="")
        with patch.object(server.sys, "platform", "darwin"), patch.object(server, "_alive", return_value=True), \
                patch.object(server, "_ps", return_value=shown):
            self.assertEqual(server._process_identity(4242).command, "/p/bin  ")

    def test_a_marked_record_without_its_witness_is_still_re_examined(self):
        started = server.start(self.data, free_ports(), self.archive)
        raw = server.read_state(self.data).to_raw_dict()
        os.kill(started["pid"], signal.SIGKILL)
        self.assertTrue(self.gone(started["pid"]))
        server._atomic_json(self.data / "server.json", {
            **{k: v for k, v in raw.items() if k != "process"}, "phase": "starting",
            "unsettled": {"reason": "launch group not established ended", "at": "20260101T000000Z"}})
        shown = server.status(self.data)
        self.assertEqual((shown["status"], shown["launch_group"]), ("stopped", "unsettled"))
        self.assertEqual(server.start(self.data, free_ports(), self.archive)["status"], "running")

    def test_a_failed_start_keeps_an_unsettled_record_until_it_settles(self):
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        try:
            with patch.object(server, "_settlement_status", return_value=(False, False)):
                with self.assertRaisesRegex(server.ServerError, r"(?s)exited with status 3.*unsettled.*"
                                                                r"reconcile --expected-record [0-9a-f]{64}"):
                    server.start(self.data, free_ports(), self.archive)
        finally:
            plugin = self.written_pid(self.data / "plugin.pid")
        shown = server.status(self.data)
        self.assertEqual((shown["status"], shown["launch_group"]), ("stopped", "unsettled"))
        (self.data / "spawn-plugin").unlink()
        (self.data / "crash-after-plugin").unlink()
        self.assertEqual(server.start(self.data, free_ports(), self.archive)["status"], "running")
        self.assertTrue(self.gone(plugin), "re-examination did not end the kept launch's plugin")
        server.stop(self.data)
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        real_atomic_json = server._atomic_json
        def atomic_json(path, value):
            if "unsettled" in value:
                raise OSError("disk full")
            return real_atomic_json(path, value)
        try:
            with patch.object(server, "_settlement_status", return_value=(False, False)), \
                    patch.object(server, "_atomic_json", side_effect=atomic_json):
                with self.assertRaisesRegex(server.ServerError,
                                            r"(?s)launch cleanup failed \(disk full\).*launch failed first"):
                    server.start(self.data, free_ports(), self.archive)
        finally:
            self.written_pid(self.data / "plugin.pid")
        self.assertIsNotNone(server.read_state(self.data))

    def test_one_data_directory_identity_however_spelled(self):
        # Every command and its record name the data directory one way,
        # whatever spelling --data-dir was given.
        def cli(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                server.main(list(argv))
            return json.loads(out.getvalue())
        started = server.start(self.data, free_ports(), self.archive)
        os.kill(started["pid"], signal.SIGKILL)
        self.assertTrue(self.gone(started["pid"]))
        alias = self.data.parent / "alias"
        os.symlink(self.data.parent, alias)
        with patch.object(server, "_group_members", side_effect=server.ServerError("inspection failed")):
            stopped = cli("stop", "--data-dir", str(alias / self.data.name))
        self.assertEqual((stopped["data_dir"], stopped["launch_group"]), (str(self.data), "unsettled"))
        # A ".." through a missing component names the same directory and record.
        shown = cli("status", "--data-dir", str(self.data.parent / "missing" / ".." / self.data.name))
        self.assertEqual((shown["data_dir"], shown["record_sha256"]), (str(self.data), stopped["record_sha256"]))

    def test_no_process_name_or_environment_breaks_an_observation(self):
        # This process's own name may be anything too (a host process loads
        # this module, or renames itself): the domain reads /proc/self/stat as bytes.
        stat = f"{os.getpid()} (we) \xff) S 1 1 1 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 7 0 0\n".encode("latin-1")
        def read_bytes(path):
            return stat if path.name == "stat" else b""
        def read_text(path):
            return stat.decode() if path.name == "stat" else "b1\n"  # strict, like the real one
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "read_bytes", read_bytes), \
                patch.object(server.Path, "read_text", read_text), \
                patch.object(server.os, "readlink", return_value="pid:[1]"):
            self.assertEqual(server._observation_domain().boot, "b1")
        # Another process's arguments or environment may hold any bytes: ps
        # (LC_ALL=C) escapes them, so a process and the host-wide scan still read.
        generation = "g" + os.urandom(8).hex()
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                                 env={**os.environ, server._LAUNCH_ENV: generation,
                                      "CAT_CAFE_TEST_BYTES": os.fsdecode(b"\xff\xfe")})
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        deadline = time.monotonic() + 10
        while not server._carries_launch(child.pid, generation):
            self.assertLess(time.monotonic(), deadline, "child environment never observed")
            time.sleep(0.05)
        self.assertIn(child.pid, server._launch_token_carriers(generation))

    def test_procfs_stat_parses_any_process_name(self):
        # A process may name itself anything, a ")" or undecodable bytes included.
        line = b"4242 (we) \xff) S 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 12345 0 0\n"
        with patch.object(server.Path, "read_bytes", return_value=line):
            self.assertEqual(server._linux_stat(4242),
                             {"state": "S", "pgid": 4242, "num_threads": 1, "start_ticks": "12345"})

    def test_an_unobservable_domain_is_not_a_settled_group(self):
        rec_live = server.LaunchRecord.from_dict(self.data, {"pid": 4242, "data_dir": str(self.data), "generation": "g"})
        with patch.object(server, "_same_domain", return_value=False):
            self.assertFalse(server._settlement_status(rec_live, kill=True)[0])
        dom = server._observation_domain()
        reserving = server.LaunchRecord.from_dict(self.data, {
            "phase": "reserving", "pid": None, "data_dir": str(self.data),
            "generation": "g", "store_id": "a" * 32, "domain": dom.to_dict(),
            "endpoint_directory": str(server._endpoint_directory(dom)),
            "ports": free_ports(),
        })
        self.assertIsInstance(reserving, server.ReservingRecord)
        self.assertTrue(server._settlement_status(reserving, kill=True)[0])
        nopid = server.LaunchRecord.from_dict(self.data, {"pid": None, "data_dir": str(self.data), "generation": "g"})
        self.assertFalse(server._settlement_status(nopid, kill=True)[0])

    def test_env_stdout_is_false_when_interrupted(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(server, "_dispatch", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 130)
        self.assertEqual(out.getvalue(), "false\n")
        self.assertIn("KeyboardInterrupt", err.getvalue())

    def test_group_settlement_decides_delete_or_archive(self):
        state = server.LaunchRecord.from_dict(self.data, {"pid": 4242, "data_dir": str(self.data),
                                                          "generation": "g",
                                                          "domain": server._observation_domain().to_dict()})
        with patch.object(server, "_same_domain", return_value=True):
            with patch.object(server, "_superseded", return_value=True), \
                    patch.object(server, "_group_members", side_effect=AssertionError("inspected members")):
                self.assertTrue(server._settlement_status(state, kill=True)[0])
            with patch.object(server, "_superseded", return_value=False), \
                    patch.object(server, "_signal_group", side_effect=AssertionError("group is unpinned")), \
                    patch.object(server, "_signal_launch_member", return_value=False) as kill_member:
                with patch.object(server, "_live_members", return_value=[]):
                    self.assertTrue(server._settlement_status(state, kill=True)[0])
                kill_member.assert_not_called()
                with patch.object(server, "_live_members", return_value=[1, 2]):
                    self.assertFalse(server._settlement_status(state, kill=True)[0])
                with patch.object(server, "_live_members", side_effect=server.ServerError("failed")):
                    self.assertFalse(server._settlement_status(state, kill=True)[0])
                with patch.object(server, "_live_members", side_effect=[[1, 2], []]):
                    self.assertEqual(server._settlement_status(state, kill=True), (True, False))
                kill_member.reset_mock()
                kill_member.return_value = True
                with patch.object(server, "_live_members", side_effect=[[1, 2], []]):
                    self.assertEqual(server._settlement_status(state, kill=True), (True, True))
                self.assertEqual([call.args for call in kill_member.call_args_list],
                                 [(state, 1, signal.SIGKILL), (state, 2, signal.SIGKILL)])
                with patch.object(server, "_live_members", return_value=[1]):
                    self.assertEqual(server._settlement_status(state, kill=True), (False, True))
        failed = subprocess.CompletedProcess(["ps"], 1, stdout="", stderr="denied")
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_darwin_process_environ", return_value=None):
            self.assertFalse(server._carries_launch(4242, "g"))
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "read_bytes", side_effect=PermissionError(errno.EACCES, "denied")):
            self.assertFalse(server._carries_launch(4242, "g"))
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(server.ServerError, "group inspection failed"):
                server._group_members(4242)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "iterdir", return_value=[Path("/proc/4242"), Path("/proc/4243")]):
            for error, skipped in ((FileNotFoundError(errno.ENOENT, "gone"), True),
                                   (PermissionError(errno.EACCES, "hidepid"), False),
                                   (OSError(errno.EIO, "io"), False)):
                with self.subTest(error=error), patch.object(server, "_linux_stat", side_effect=error):
                    if skipped:
                        self.assertEqual(server._group_members(4242), [])
                    else:
                        with self.assertRaisesRegex(server.ServerError, "group inspection failed"):
                            server._group_members(4242)

    def test_a_failed_inspection_during_shutdown_keeps_observing(self):
        rec = server.LaunchRecord.from_dict(self.data, {"pid": 4242, "data_dir": str(self.data)})
        with patch.object(server, "_ownership", side_effect=_own_seq("unknown", "stopped")), \
                patch.object(server, "_recorded_process_running", side_effect=OSError(errno.EAGAIN, "fork")):
            self.assertTrue(server._await_shutdown(rec, time.monotonic() + 5))

    def test_the_exported_url_is_the_one_accepted_spelling(self):
        for port, url in ((80, "http://127.0.0.1"), (8000, "http://127.0.0.1:8000")):
            ports = server.Ports.require({**free_ports(), "http": port})
            self.assertEqual(server._endpoints(ports)["url"], url)
            cat_cafe.Client(url, "w", "p")

    def test_stop_never_skips_sigterm_on_a_transient_identity_miss(self):
        # A /proc read or ps fork fails briefly while the server runs: the
        # attempt re-observes and delivers SIGTERM, not SIGKILL after grace.
        server.start(self.data, free_ports(), self.archive)
        real_ours, real_signal = server._ours, server._signal_owned
        calls, delivered = [0], []
        def ours(state):
            # stop's ownership check reads it; the first signal attempt and
            # its re-observation miss it.
            calls[0] += 1
            return False if calls[0] in (2, 3) else real_ours(state)
        def signal_owned(state, sig):
            real_signal(state, sig)
            delivered.append(sig)
        with patch.object(server, "_ours", side_effect=ours), \
                patch.object(server, "_signal_owned", side_effect=signal_owned):
            self.assertEqual(server.stop(self.data, timeout=5)["status"], "stopped")
        self.assertEqual((calls[0] >= 3, delivered), (True, [signal.SIGTERM]))

    def test_ps_escape_spells_a_path_as_ps_does(self):
        # Witnessed on macOS: vis(3) under LC_ALL=C.
        for raw, shown in ((b"caf\xc3\xa9", "cafM-CM-)"), (b"\xc3\x84", "M-CM^D"), (b"x\x01\x7fz", "x^A^?z"),
                           (b"a\nb\tc", "a\\012b\\011c"), (b"\xc2\xa0", "M-B\\240"), (b"\\w ~", "\\w ~")):
            with self.subTest(raw=raw):
                self.assertEqual(server._ps_escape(os.fsdecode(raw)), shown)

    def test_an_interrupted_launch_is_re_derived_from_a_non_ascii_install_path(self):
        cache = Path(self.tmp.name).resolve() / "cach\u00e9 \u4e2d \u00c4"
        with patch.dict(os.environ, {"XDG_CACHE_HOME": str(cache)}):
            ports = free_ports()
            started = server.start(self.data, ports, self.archive)
            state = server.read_state(self.data)
            self.assertIn("\u4e2d", state.binary)
            raw = state.to_raw_dict()
            server._atomic_json(self.data / "server.json", {
                **{k: v for k, v in raw.items() if k != "process"}, "phase": "starting", "pid": None})
            again = server.start(self.data, ports, self.archive)
            self.assertEqual((again["already_running"], again["pid"]), (True, started["pid"]))

    def test_start_completes_a_healthy_interrupted_launch(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        raw = server.read_state(self.data).to_raw_dict()
        server._atomic_json(self.data / "server.json", {
            **{k: v for k, v in raw.items() if k != "process"}, "phase": "starting", "pid": None})
        with patch.object(server, "_carries_launch", return_value=False):
            self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
        again = server.start(self.data, ports, self.archive)
        self.assertTrue(again["already_running"])
        self.assertEqual(again["pid"], started["pid"])
        recorded = server.read_state(self.data)
        self.assertEqual((recorded.phase, recorded.pid), ("running", started["pid"]))
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_env_usage_errors_are_found_by_parse_cli(self):
        for argv in (["--bogus", "env"], ["env", "--bogus"], ["--data-d", str(self.data), "env", "x"]):
            out = io.StringIO()
            with self.subTest(argv=argv), contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(server.main(argv), 2)
            self.assertEqual(out.getvalue(), "false\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                server.main(["status", "--bogus"])
        self.assertEqual(out.getvalue(), "")

    def test_parse_cli_uses_single_exact_grammar(self):
        for raw, expected_env in (
            (["--data-dir", "env", "start", "--http-port", "abc"], False),
            (["--enable-providers", "env", "--http-port", "abc"], True),
            (["--enable", "env", "--http-port", "abc"], True),
            (["--enable-p", "env", "--http-port", "abc"], True),
            (["--http-port", "abc", "--", "env"], True),
        ):
            with self.subTest(raw=raw):
                parsed = server.parse_cli(raw)
                self.assertIsInstance(parsed, server.ParseError)
                self.assertEqual(parsed.env_targeted, expected_env)
        ok = server.parse_cli(["--data-dir=env", "status"])
        self.assertIsInstance(ok, server.ParsedCommand)
        self.assertEqual((ok.command, ok.data_dir), ("status", "env"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["--enable-p", "env", "--http-port", "abc"]), 2)
        self.assertEqual(out.getvalue(), "false\n")

    @unittest.skipUnless(sys.platform == "darwin", "macOS identifies the process by its start time")
    def test_another_start_time_for_the_recorded_pid_means_stopped(self):
        server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        raw = state.to_raw_dict()
        other = server.LaunchRecord.from_dict(self.data, {
            **raw, "process": {**raw["process"], "started": "Thu Jan  1 00:00:00 1970"}})
        self.assertEqual(server._ownership(other)[0], "stopped")
        self.assertEqual(server._ownership(state)[0], "owned")
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_failed_cleanup_never_keeps_a_reaped_handle(self):
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        with patch.object(server, "_settlement_status", side_effect=RuntimeError("group probe failed")):
            with self.assertRaisesRegex(server.ServerError, "launch cleanup failed"):
                server.start(self.data, free_ports(), self.archive)
        self.assertEqual(server._LAUNCHED, {})
        self.written_pid(self.data / "plugin.pid")

    def test_env_usage_errors_still_fail_the_eval(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data), "--bogus"]), 2)
        self.assertEqual(out.getvalue(), "false\n")
        self.assertIn("unrecognized arguments", err.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                server.main(["start", "--data-dir", "env", "--http-port", "abc"])
        self.assertEqual(out.getvalue(), "")

    def test_log_tail_reads_only_the_end(self):
        log = self.data.parent / "big.log"
        log.write_text("".join(f"line {i}\n" for i in range(50000)))
        self.assertEqual(server._tail(log, 3), "line 49997\nline 49998\nline 49999")

    def test_malformed_ports_reserve_nothing(self):
        server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        self.assertTrue(server._endpoints_reserved(state))
        raw = state.to_raw_dict()
        for ports in (list(raw["ports"].values()), "8000", None, {},
                      {"http": raw["ports"]["http"]},
                      {k: raw["ports"]["http"] for k in server.PORTS}):
            with self.subTest(ports=ports):
                bad = server.LaunchRecord.from_dict(self.data, {**raw, "ports": ports})
                self.assertFalse(server._endpoints_reserved(bad))

    def test_stop_timeout_is_the_sigterm_grace(self):
        with patch.object(server, "stop", return_value={"status": "stopped"}) as stop, \
                contextlib.redirect_stdout(io.StringIO()):
            server.main(["stop", "--data-dir", str(self.data), "--timeout", "40"])
            server.main(["stop", "--data-dir", str(self.data)])
        self.assertEqual([c.args[1] for c in stop.call_args_list], [40, 15])
        with self.assertRaisesRegex(server.ServerError, "stop timeout"):
            server.stop(self.data, timeout=0)

    def test_records_are_published_durably(self):
        # A rename is durable only once its directory is fsynced.
        synced = []
        real = os.fsync
        def fsync(fd):
            synced.append(stat.S_ISDIR(os.fstat(fd).st_mode))
            return real(fd)
        self.data.mkdir(mode=0o700)
        with patch.object(server.os, "fsync", side_effect=fsync):
            server._atomic_json(self.data / "record.json", {"a": 1})
        self.assertEqual(synced, [False, True])
        record = server.LaunchRecord.from_dict(self.data, {"data_dir": str(self.data)})
        path = self.data / "server.json"
        server._atomic_json(path, record.to_raw_dict())
        with patch.object(server, "_sync_directory", side_effect=lambda _: self.assertFalse(path.exists())) as sync:
            server._settle_record(self.data, record, True)
            sync.assert_called_once_with(self.data)

    def test_record_projections_preserve_the_named_snapshot(self):
        raw = {"data_dir": str(self.data), "extension": [{"notes": ["first"]}],
               "unsettled": {"details": [{"step": "first"}]}}
        digest = server._record_digest(raw)
        record = server.LaunchRecord.from_dict(self.data, raw)
        raw["extension"][0]["notes"].clear()
        record.raw["extension"][0]["notes"].append("second")
        record.to_raw_dict()["extension"].clear()
        record.unsettled["details"][0]["step"] = "second"
        self.assertEqual(record.raw["extension"], [{"notes": ["first"]}])
        self.assertEqual(record.unsettled["details"], [{"step": "first"}])
        self.assertEqual(record.record_sha256, digest)
        self.assertEqual(server._record_digest(record.to_raw_dict()), digest)

    def test_witness_exact_json_and_independent_extensions(self):
        legacy_start = "Thu Jan  1 00:00:00 2026"
        for domain, raw in (
            (server.LinuxDomain("boot", "pid", "net"),
             {"boot": "boot", "start_ticks": "1", "exe": "/bin/c", "cwd": str(self.data),
              "pgid": 4242, "command": ["/bin/c"], "started": legacy_start}),
            (server.DarwinDomain("boot"), {"pgid": 4242, "command": "/bin/c", "started": legacy_start}),
        ):
            with self.subTest(domain=domain.platform):
                raw["notes"] = {"steps": [1]}
                witness = server.ProcessWitness.parse(raw, domain=domain, pid=4242, expected_cwd=str(self.data))
                self.assertEqual(witness.to_dict(), raw)
                raw["notes"]["steps"].append(2)
                witness.to_dict()["notes"].clear()
                self.assertEqual(witness.to_dict()["notes"], {"steps": [1]})
        with self.assertRaises(ValueError):
            server.DarwinWitness(4242, server.DarwinStartKey.parse(legacy_start), "/bin/c",
                                 extra_fields=(("command", "/bin/c"),))
        self.assertIsNone(server.ProcessWitness.parse(raw, domain=None, pid=4242))

    def test_legacy_darwin_retirement_keeps_exact_record_and_boot_uncertainty(self):
        original = {"data_dir": str(self.data), "domain": {"platform": "darwin"}, "pid": 4242,
                    "process": {"started": "Thu Jan  1 00:00:00 2026"}, "reconciled": None}
        self.data.mkdir(mode=0o700)
        server._atomic_json(self.data / "server.json", original)
        old_record = server.read_state(self.data)
        self.assertIsInstance(old_record, server.LegacyIncompleteRecord)
        self.assertIsNone(old_record.domain)
        boot_a, boot_b = server.DarwinDomain("boot-a"), server.DarwinDomain("boot-b")
        self.assertNotEqual(boot_a, boot_b)
        self.assertIsNone(server.ObservationDomain.parse(original["domain"]))
        current = server.LaunchRecord.from_dict(self.data, {**original, "domain": boot_a.to_dict()})
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_observation_domain", return_value=boot_a):
            self.assertTrue(server._same_process_domain(current))
            self.assertFalse(server._same_process_domain(old_record))
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_observation_domain", return_value=boot_b):
            self.assertFalse(server._same_process_domain(current))
        legacy_name = hashlib.sha256(json.dumps(original["domain"]).encode()).hexdigest()
        self.assertEqual(boot_a.network_key(), legacy_name)
        self.assertEqual(boot_b.network_key(), legacy_name)
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_darwin_pid_has_start", return_value=True):
            with self.assertRaisesRegex(server.ServerError, "still observable"):
                server.reconcile(self.data, "check historical record", expected_record=old_record.record_sha256)
        syncs = []
        real_sync = server._sync_directory
        def observe_sync(path):
            syncs.append((path, (self.data / "server.json").exists()))
            real_sync(path)
        first_archive = self.data / "server.json.reconciled-20260101T000000Z-existing"
        first_archive.write_bytes(b"earlier attestation")
        with patch.object(server, "_darwin_pid_has_start", return_value=False), \
                patch.object(server.time, "strftime", return_value="20260101T000000Z"), \
                patch.object(server.secrets, "token_hex", side_effect=["existing", "new"]), \
                patch.object(server, "_sync_directory", side_effect=observe_sync):
            result = server.reconcile(self.data, "retired historical record", expected_record=old_record.record_sha256)
        self.assertEqual(first_archive.read_bytes(), b"earlier attestation")
        archived = json.loads(Path(result["record"]).read_text())
        attestation = archived.pop("reconciled")
        archived["reconciled"] = attestation["previous_reconciled"]
        self.assertEqual(archived, original)
        self.assertEqual(server._record_digest(archived), attestation["record_sha256"])
        self.assertEqual(syncs[-2:], [(self.data, True), (self.data, False)])

    def test_legacy_settlement_uses_passive_observation(self):
        record = server.LaunchRecord.from_dict(self.data, {"data_dir": str(self.data),
            "pid": 4242, "phase": "historical", "domain": server.DarwinDomain("boot").to_dict(),
            "generation": "gen", "unsettled": {}})
        self.assertIsInstance(record, server.LegacyIncompleteRecord)
        with patch.object(server, "_settlement_status", return_value=(False, False)) as settle, \
                patch.object(server, "_in_process_domain", return_value=False):
            self.assertEqual(server._retire_launch(self.data, record, release=False)["launch_group"], "unsettled")
            settle.assert_called_once_with(record, kill=False)
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_live_members", return_value=[]), \
                patch.object(server, "_launch_token_carriers", return_value=[]):
            self.assertEqual(server._settlement_status(record), (True, False))

    def test_public_port_snapshot_uses_concrete_values(self):
        class PortMap(UserDict):
            reads = 0
            def __getitem__(self, key):
                self.reads += 1
                return super().__getitem__(key)
        class PortSubtype(server.Ports):
            def to_dict(self):
                raise AssertionError("subclass projection was consulted")
        values = free_ports()
        mapping = PortMap(values)
        started = server.start(self.data, mapping, self.archive)
        self.assertEqual(mapping.reads, 4)
        mapping.clear()
        subtype = PortSubtype(**values)
        self.assertIs(type(server.Ports.require(subtype)), server.Ports)
        again = server.start(self.data, subtype, self.archive)
        self.assertEqual((again["already_running"], again["pid"]), (True, started["pid"]))
        self.assertEqual(server.read_state(self.data).ports.to_dict(), values)

    def test_env_keeps_the_hosts_output_stream(self):
        out = io.StringIO()
        def observe(*args, **kwargs):
            self.assertIs(sys.stdout, out)
            return {"status": "running", "env": {"CAT_CAFE_URL": "http://127.0.0.1:8000"}}
        with contextlib.redirect_stdout(out), patch.object(server, "status", side_effect=observe):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 0)
        self.assertEqual(out.getvalue(), "export CAT_CAFE_URL=http://127.0.0.1:8000\n")

    def test_access_requires_an_intended_storage_identity(self):
        with patch.object(server, "_canonical_data_dir") as lookup:
            with self.assertRaisesRegex(server.ServerError, "storage identity is required"):
                with server.managed_access(self.data, "http://127.0.0.1:8000", None):
                    self.fail("scope entered")
            lookup.assert_not_called()

    def test_interrupted_start_publishes_known_pid_before_cleanup(self):
        child = SimpleNamespace(pid=4242, returncode=None)
        bind = server.StartingNoPidRecord.with_spawned_pid
        attempts = []
        def interrupted_once(record, pid):
            attempts.append(pid)
            if len(attempts) == 1:
                raise KeyboardInterrupt
            return bind(record, pid)
        def cleanup_failed(*args, **kwargs):
            self.assertEqual(server.read_state(self.data).pid, child.pid)
            raise OSError("cleanup unavailable")
        try:
            with patch.object(server, "install", return_value=Path("/bin/true")), \
                    patch.object(server, "_port_free", return_value=True), \
                    patch.object(server.subprocess, "Popen", return_value=child), \
                    patch.object(server.StartingNoPidRecord, "with_spawned_pid", interrupted_once), \
                    patch.object(server, "_register_launched"), \
                    patch.object(server, "_wait_launched", side_effect=cleanup_failed):
                with self.assertRaisesRegex(server.ServerError, "cleanup unavailable"):
                    server.start(self.data, server.PORTS)
            self.assertEqual(attempts, [child.pid, child.pid])
            self.assertEqual(server.read_state(self.data).pid, child.pid)
        finally:
            # Synthetic process handle. Finish this fixture without OS observation.
            (self.data / "server.json").unlink(missing_ok=True)

    def test_fork_starts_with_its_own_child_handle_registry(self):
        handle = object()
        parent_lock = server._child_lock()
        with patch.dict(server._LAUNCHED, {4242: handle}), patch.dict(server._REAPING, {id(handle): 1}):
            child = os.fork()
            if child == 0:
                fresh = server._child_lock() is not parent_lock and not server._LAUNCHED and not server._REAPING
                os._exit(0 if fresh else 1)
            _, status = os.waitpid(child, 0)
            self.assertEqual(os.waitstatus_to_exitcode(status), 0)
            self.assertIs(server._LAUNCHED[4242], handle)
            self.assertEqual(server._REAPING[id(handle)], 1)
            self.assertIs(server._child_lock(), parent_lock)

    def test_exited_launch_is_never_alive_again(self):
        # Reaped earlier by its own handle, the child is gone: a process that
        # later holds its PID is not the launch.
        child = subprocess.Popen(["sh", "-c", "exit 0"])
        child.wait()
        server._LAUNCHED[child.pid] = child
        self.addCleanup(server._LAUNCHED.pop, child.pid, None)
        with patch.object(server.os, "kill"):  # the PID now belongs to someone else
            self.assertFalse(server._alive(child.pid))
        self.assertNotIn(child.pid, server._LAUNCHED)

    def test_failed_start_signals_the_servers_process_group(self):
        # The server runs in its own session: cleanup signals the group, so a
        # plugin it spawned is not orphaned (the unreaped leader holds the pgid).
        signalled = []
        real = os.killpg
        def killpg(pgid, sig):
            signalled.append((pgid, sig))
            return real(pgid, sig)
        with patch.object(server, "_healthy", return_value=False), \
                patch.object(server.os, "killpg", side_effect=killpg):
            with self.assertRaises(server.ServerError):
                server.start(self.data, free_ports(), self.archive, timeout=0.5, exclusive_child_wait=True)
        self.assertEqual(signalled[0][1], signal.SIGTERM)
        self.assertEqual(server._LAUNCHED, {})

    def test_malformed_endpoint_directory_is_not_this_domain(self):
        state = _rec(self.data, {"data_dir": str(self.data), "domain": server._observation_domain().to_dict(),
                                 "endpoint_directory": 7})
        self.assertFalse(server._same_domain(state))

    def test_results_survive_an_absent_stdout(self):
        # stdout is None when fd 1 was closed at interpreter start.
        for emit, args in ((server._emit, ("{}", 0)), (cat_cafe._emit, ("{}", 0, 1, "ran"))):
            err = io.StringIO()
            with patch.object(sys, "stdout", None), patch.object(sys, "stderr", err):
                code = emit(*args)
            self.assertEqual(code, args[1] if emit is server._emit else 1)
            self.assertEqual(err.getvalue().splitlines()[-1], "{}")

    def test_unreapable_child_still_reports_the_launch_failure(self):
        # The child ignores SIGKILL past the wait (e.g. uninterruptible I/O):
        # cleanup fails, the record stays, and the original cause is kept.
        with contextlib.ExitStack() as stack:
            def unhealthy(state):
                # Scope both wait() and poll() to the launched child so cleanup's
                # pre-SIGKILL poll() cannot reap a fast SIGTERM exit mid-test.
                child = server._LAUNCHED[state.pid]
                stack.enter_context(patch.object(child, "wait",
                                                 side_effect=subprocess.TimeoutExpired("server", 10)))
                stack.enter_context(patch.object(child, "poll", return_value=None))
                raise RuntimeError("health probe failed")
            stack.enter_context(patch.object(server, "_healthy", side_effect=unhealthy))
            with self.assertRaises(server.ServerError) as caught:
                server.start(self.data, free_ports(), self.archive)
        self.assertIn("launch cleanup failed", str(caught.exception))
        self.assertIn("health probe failed", str(caught.exception))
        record = server.read_state(self.data)
        self.assertIsNotNone(record)
        # The unreaped child keeps its handle, so stop here still reaps it,
        # once its death (SIGKILL is asynchronous) can be established.
        self.assertIn(record.pid, server._LAUNCHED)
        self.assertTrue(self.gone(record.pid))
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertEqual(server._LAUNCHED, {})

    def test_existing_shared_data_directory_is_refused_unchanged(self):
        self.data.mkdir(mode=0o700)
        os.chmod(self.data, 0o755)
        with self.assertRaisesRegex(server.ServerError, "accessible to other users"):
            server.start(self.data, free_ports(), self.archive)
        self.assertEqual(self.data.stat().st_mode & 0o777, 0o755)
        self.assertEqual(list(self.data.iterdir()), [])

    def test_shutdown_waits_through_linux_exit_window(self):
        # A signalled Linux process drops exe/cmdline while procfs still says
        # running: the same generation is exiting, not an ownership change.
        state = _rec(self.data, {"pid": 4242, "data_dir": str(self.data),
                                 "domain": {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"},
                                 "process": {"boot": "b1", "start_ticks": "33"}})
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_same_domain", return_value=True), \
                patch.object(server, "_ownership", side_effect=_own_seq("owned", "unknown", "unknown", "stopped")), \
                patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("b1", "33")):
            self.assertTrue(server._await_shutdown(state, time.monotonic() + 5))
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_same_domain", return_value=True), \
                patch.object(server, "_ownership", side_effect=_own("unknown")), \
                patch.object(server, "_linux_generation", return_value=None):
            with self.assertRaisesRegex(server.ServerError, "unknown during shutdown"):
                server._await_shutdown(state, time.monotonic() + 5)

    def test_orphan_reservation_requires_exact_retirement_decision(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        os.kill(started["pid"], signal.SIGKILL)
        deadline = time.monotonic() + 10
        while server._alive(started["pid"]):
            self.assertLess(time.monotonic(), deadline, "server did not exit")
            time.sleep(0.05)
        # A missing directory is not proof of retirement. The operator
        # knows this particular launch exited, and must name its reservation.
        group, = server.reservations()["reservations"]
        shutil.rmtree(self.data)
        self.assertEqual(server.status(self.data)["status"], "unrecorded")
        with self.assertRaisesRegex(server.ServerError, "reserved by"):
            server.start(self.data, ports, self.archive)
        self.assertEqual(server.reservations()["reservations"], [group])
        self.assertIsNone(server.read_state(self.data))
        with patch.object(server, "_signal_owned") as signal_:
            with self.assertRaisesRegex(server.ServerError, "reservation changed"):
                server.reconcile(self.data, "old process exited", expected_reservation="0"*64)
            result = server.reconcile(self.data, "verified original process exited",
                                      expected_reservation=group["reservation_sha256"])
            signal_.assert_not_called()
        archived = json.loads(Path(result["record"]).read_text())
        self.assertEqual(archived["owner"], group["owner"])
        self.assertEqual(archived["ports"], group["ports"])
        self.assertEqual(archived["reconciled"]["reservation_sha256"], group["reservation_sha256"])
        self.assertEqual(server.reservations()["reservations"], [])
        self.assertEqual(server.start(self.data, ports, self.archive)["status"], "running")
        # A stale decision may not retire the replacement or its reservation.
        with self.assertRaisesRegex(server.ServerError, "launch record exists"):
            server.reconcile(self.data, "old process exited",
                             expected_reservation=group["reservation_sha256"])
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_invalid_record_representation_never_releases_reservation(self):
        domain = server._observation_domain()
        self.data.mkdir(mode=0o700)
        record = {"pid": None, "phase": "starting", "domain": domain.to_dict(), "data_dir": str(self.data),
                  "ports": free_ports(), "generation": "g", "store_id": "s",
                  "endpoint_directory": str(server._endpoint_directory(domain))}
        server._atomic_json(self.data / "server.json", record)
        _reserve_rec(_rec(self.data, record))
        path = self.data / "server.json"
        group, = server.reservations()["reservations"]
        other = self.data.parent / "other"
        try:
            for case in ("symlink", "directory", "invalid-json", "missing-generation"):
                path.unlink(missing_ok=True)
                if case == "symlink":
                    path.symlink_to(self.data / "absent")
                elif case == "directory":
                    path.mkdir()
                elif case == "invalid-json":
                    path.write_text('{"data_dir":')
                else:
                    server._atomic_json(path, {k:v for k,v in record.items() if k != "generation"})
                try:
                    with self.assertRaises((OSError, ValueError, server.ServerError)):
                        server.reconcile(self.data, "not an absence",
                                         expected_reservation=group["reservation_sha256"])
                    with self.assertRaisesRegex(server.ServerError, "reserved by"):
                        server.start(other, record["ports"], self.archive)
                    self.assertEqual(server.reservations()["reservations"], [group])
                finally:
                    if case == "directory":
                        path.rmdir()
                    else:
                        path.unlink()
        finally:
            server._atomic_json(path, record)
            server.reconcile(self.data, "synthetic launch never spawned",
                             expected_record=server._record_digest(record))

    def test_invalid_reservation_registry_is_not_an_empty_registry(self):
        directory = server._endpoint_directory(server._observation_domain())
        directory.mkdir(parents=True)
        path = directory / "owners.json"
        for case in ("symlink", "directory", "null", "malformed-owner"):
            if case == "symlink":
                path.symlink_to(directory / "missing")
            elif case == "directory":
                path.mkdir()
            elif case == "null":
                path.write_text("null")
            else:
                server._atomic_json(path, {"8000":{"data_dir":str(self.data)}})
            try:
                with self.assertRaises((OSError, ValueError, server.ServerError)):
                    server.reservations()
            finally:
                if case == "directory":
                    path.rmdir()
                else:
                    path.unlink()

    def test_shutdown_generation_check_never_inspects_foreign_pid(self):
        state = _rec(self.data, {"pid": 4242, "data_dir": str(self.data),
                                 "process": {"boot": "b1", "start_ticks": "33"}})
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_same_domain", return_value=False), \
                patch.object(server, "_ownership", side_effect=_own("unknown")), \
                patch.object(server, "_linux_generation") as generation:
            with self.assertRaisesRegex(server.ServerError, "unknown during shutdown"):
                server._await_shutdown(state, time.monotonic() + 5)
            generation.assert_not_called()

    def test_launch_is_recognized_from_another_state_root(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        # The record names its reservation root; the environment need not.
        with patch.dict(os.environ, {"XDG_STATE_HOME": str(self.data.parent / "elsewhere")}):
            self.assertEqual(server.status(self.data)["status"], "running")
            cat_cafe.Client(started["url"], "default", "default",
                            managed_data=str(self.data), store_id=started["store_id"])
            self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server._endpoints_reserved(state))
        altered = _rec(self.data, {**state.to_raw_dict(), "endpoint_directory": str(self.data.parent / "x")})
        self.assertIsNone(altered.endpoint_directory)
        self.assertFalse(server._same_domain(altered))
        with self.assertRaisesRegex(server.ServerError, "invalid reservation identity"):
            server._release_endpoints(altered)

    def test_reconcile_retires_an_uncertain_record_with_a_reason(self):
        ports = free_ports()
        server.start(self.data, ports, self.archive)
        with self.assertRaisesRegex(server.ServerError, "owned and running"):
            server.reconcile(self.data, "should refuse",
                             expected_record=server.status(self.data)["record_sha256"])
        self.assertEqual(server.status(self.data)["status"], "running")
        server.stop(self.data)
        # An interrupted launch (like an earlier boot's record) stays
        # uncertain and keeps its reservation until someone decides.
        domain = server._observation_domain()
        uncertain = {"pid": None, "phase": "starting", "domain": domain.to_dict(), "data_dir": str(self.data),
                     "ports": ports, "generation": "g", "store_id": "s",
                     "endpoint_directory": str(server._endpoint_directory(domain))}
        server._atomic_json(self.data / "server.json", uncertain)
        _reserve_rec(_rec(self.data, uncertain))
        self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
        with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
            server.start(self.data, ports, self.archive)
        with self.assertRaisesRegex(server.ServerError, "requires a reason"):
            server.reconcile(self.data, "  ")
        expected = server.status(self.data)["record_sha256"]
        with patch.object(server, "_signal_owned") as signal_, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(server.main(["reconcile", "--data-dir", str(self.data),
                                          "--expected-record", expected,
                                          "--reason", "host rebooted"]), 0)
            signal_.assert_not_called()
        result = json.loads(out.getvalue())
        self.assertEqual(result["status"], "reconciled")
        archived = json.loads(Path(result["record"]).read_text())
        self.assertEqual((archived["generation"], archived["reconciled"]["reason"]),
                         ("g", "host rebooted"))
        self.assertIsNone(server.read_state(self.data))
        self.assertEqual(archived["reconciled"]["record_sha256"], expected)
        self.assertEqual(server.reservations()["reservations"], [])
        self.assertEqual(server.start(self.data, ports, self.archive)["status"], "running")

    def test_reconcile_rejects_stale_record_and_known_generation(self):
        self.data.mkdir(mode=0o700)
        domain = server._observation_domain()
        a = {"pid": None, "phase": "starting", "data_dir": str(self.data),
             "domain": domain.to_dict(), "generation": "a", "store_id": "s"}
        server._atomic_json(self.data / "server.json", a)
        expected = server.status(self.data)["record_sha256"]
        b = {**a, "generation": "b", "pid": 4242,
             "domain": {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"},
             "process": {"boot": "b1", "start_ticks": "33"}}
        server._atomic_json(self.data / "server.json", b)
        with patch.object(server, "_ownership", side_effect=_own("unknown")), \
                patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_same_domain", return_value=True), \
                patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("b1", "33")), \
                patch.object(server, "_signal_owned") as signal_:
            with self.assertRaisesRegex(server.ServerError, "record changed"):
                server.reconcile(self.data, "A exited", expected_record=expected)
            with self.assertRaisesRegex(server.ServerError, "generation still observable"):
                server.reconcile(self.data, "B exited", expected_record=server._record_digest(b))
            signal_.assert_not_called()
        self.assertEqual(server.read_state(self.data).to_raw_dict(), b)
        self.assertEqual(list(self.data.glob("server.json.reconciled-*")), [])

    def test_incomplete_record_reconciliation_does_not_infer_reservation_owner(self):
        domain = server._observation_domain()
        self.data.mkdir(mode=0o700)
        state = {"pid": None, "phase": "starting", "domain": domain.to_dict(),
                 "data_dir": str(self.data), "ports": free_ports(), "generation": "g", "store_id": "s",
                 "endpoint_directory": str(server._endpoint_directory(domain))}
        rec = _rec(self.data, state)
        server._atomic_json(self.data / "server.json", state)
        _reserve_rec(rec)
        incomplete = {k: v for k, v in state.items() if k != "generation"}
        server._atomic_json(self.data / "server.json", incomplete)
        result = server.reconcile(self.data, "verified launch ended, record damaged",
                                  expected_record=server.status(self.data)["record_sha256"])
        self.assertTrue(result["reservations_retained"])
        self.assertTrue(server._endpoints_reserved(rec))
        self.assertEqual(server.status(self.data)["status"], "unrecorded")
        group, = server.reservations()["reservations"]
        server.reconcile(self.data, "verified original reservation retired",
                         expected_reservation=group["reservation_sha256"])
        self.assertFalse(server._endpoints_reserved(rec))

    def test_launch_retries_a_transiently_missing_witness(self):
        # Popen can return before Linux publishes the new argv; an empty first
        # read must not abort a healthy launch.
        original, calls = server._process_identity, []

        def flaky(pid):
            calls.append(pid)
            if len(calls) <= 2:
                retained = server.read_state(self.data)
                self.assertEqual(retained.pid, pid)
                self.assertEqual(retained.phase, "starting")
                self.assertNotIsInstance(retained.witness, server.ProcessWitness)
                self.assertFalse(server._ours(retained))
                if sys.platform == "linux" and retained.linux_generation is not None:
                    self.assertEqual(server._generation_relation(retained), "same")
                self.assertTrue(server._endpoints_reserved(retained))
                return None
            return original(pid)

        with patch.object(server, "_process_identity", side_effect=flaky):
            started = server.start(self.data, free_ports(), self.archive)
        self.assertEqual(started["status"], "running")
        self.assertGreaterEqual(len(calls), 3)
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_launch_without_a_witness_fails_within_its_budget(self):
        ports = free_ports()
        began = time.monotonic()
        with patch.object(server, "_process_identity", return_value=None), \
                patch.object(server, "_healthy", side_effect=AssertionError("unpublished launch")):
            with self.assertRaisesRegex(server.ServerError, "cannot establish identity"):
                server.start(self.data, ports, self.archive, timeout=0.5)
        self.assertLess(time.monotonic() - began, 10)
        self.assertIsNone(server.read_state(self.data))
        self.assertTrue(server._port_free(ports["http"]))
        self.assertEqual(server.reservations()["reservations"], [])

    def test_orphan_reconcile_for_unknown_path_creates_nothing(self):
        typo = self.data.parent / "typo" / "deeper"
        with self.assertRaisesRegex(server.ServerError, "reservation changed or unavailable"):
            server.reconcile(typo, "mistyped path", expected_reservation="0" * 64)
        self.assertFalse((self.data.parent / "typo").exists())

    def test_damaged_records_name_their_file(self):
        self.data.mkdir(mode=0o700)
        record = self.data / "server.json"
        for invalid in ('{"data_dir":', '{"value":1e400}', '{"value":0.5}',
                        '{"value":NaN}', '{"value":1,"value":2}'):
            record.write_text(invalid)
            for operation in (lambda: server.status(self.data), lambda: server.stop(self.data),
                              lambda: server.start(self.data, free_ports(), self.archive)):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record))):
                    operation()
        record.unlink()
        registry = server._endpoint_directory(server._observation_domain()) / "owners.json"
        registry.parent.mkdir(parents=True)
        registry.write_text('{"8000": {"data_dir": "/x"}}')
        with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
            server.reservations()
        registry.unlink()

    def test_process_witness_ignores_caller_timezone_and_locale(self):
        # macOS ps prints lstart in the caller's TZ and locale; the witness
        # must have one spelling or a later command cannot recognize it.
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            witnesses = []
            for extra in ({}, {"TZ": "America/New_York"}, {"TZ": "Asia/Tokyo", "LC_ALL": "ja_JP.UTF-8"},
                          {"LC_ALL": "fr_FR.UTF-8"}):
                with patch.dict(os.environ, extra):
                    witnesses.append(server._process_identity(child.pid))
            self.assertIsNotNone(witnesses[0])
            self.assertEqual(witnesses, [witnesses[0]] * len(witnesses))
        finally:
            child.kill()
            child.wait()
        server.start(self.data, free_ports(), self.archive)
        with patch.dict(os.environ, {"TZ": "Pacific/Auckland", "LC_ALL": "fr_FR.UTF-8"}):
            self.assertEqual(server.status(self.data)["status"], "running")
            self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_alive_keeps_our_childs_exit_status(self):
        # alive() reaps our own exited child (its Popen then sees ECHILD and
        # reports 0); the real code must survive for the launcher to report.
        child = subprocess.Popen(["sh", "-c", "exit 3"])
        server._LAUNCHED[child.pid] = child  # as start_locked registers its spawn
        self.addCleanup(server._LAUNCHED.pop, child.pid, None)
        deadline = time.monotonic() + 10
        while server._alive(child.pid):
            self.assertLess(time.monotonic(), deadline, "child did not exit")
            time.sleep(0.01)
        self.assertEqual(server._process_liveness(child.pid), "stopped")
        self.assertIsNotNone(child.poll())
        self.assertEqual(child.returncode, 3)

    def test_alive_never_reaps_a_host_processes_own_child(self):
        # server.py runs inside host processes (CAT Cafe clients, Gamelan); a
        # stale record PID equal to a host child must not consume its status.
        read_end, write_end = os.pipe()
        child = subprocess.Popen(["sh", "-c", "exit 3"], stdout=write_end)
        os.close(write_end)
        os.read(read_end, 1)  # EOF: the child has exited (a zombie until reaped)
        os.close(read_end)
        time.sleep(0.1)
        server._alive(child.pid)
        self.assertEqual(child.wait(timeout=10), 3)

    def test_port_probe_uses_the_conclusive_evidence_per_platform(self):
        outcomes = []

        class Probe:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def setsockopt(self, *args):
                pass

            def settimeout(self, *args):
                pass

            def bind(self, address):
                pass

            def connect(self, address):
                outcome = outcomes.pop(0)
                if outcome is not None:
                    raise outcome

        with patch.object(server.socket, "socket", side_effect=lambda *a: Probe()):
            # Linux: the SO_REUSEADDR bind is conclusive; a connect probe could
            # self-connect and leave TIME_WAIT that blocks the port.
            with patch.object(server.sys, "platform", "linux"):
                outcomes[:] = [AssertionError("no connect probe on Linux")]
                self.assertTrue(server._port_free(46882))
            with patch.object(server.sys, "platform", "darwin"):
                # macOS declines a self-connection with EINVAL: probe again.
                outcomes[:] = [OSError(errno.EINVAL, "Invalid argument"), ConnectionRefusedError()]
                self.assertTrue(server._port_free(57000))
                outcomes[:] = [None]  # something accepted the connection
                self.assertFalse(server._port_free(57000))
                outcomes[:] = [OSError(errno.EINVAL, "Invalid argument")] * 5
                self.assertFalse(server._port_free(57000))

    def test_port_held_by_a_wildcard_listener_is_not_free(self):
        # macOS lets an SO_REUSEADDR bind of 127.0.0.1 succeed beside 0.0.0.0.
        with socket.socket() as listener:
            listener.bind(("0.0.0.0", 0))
            listener.listen()
            port = listener.getsockname()[1]
            self.assertFalse(server._port_free(port))
        self.assertTrue(server._port_free(port))

    def test_startup_crash_reports_the_real_exit_status(self):
        crashing = self.archive.with_name("crashing.tar.gz")
        with tarfile.open(crashing, "w:gz") as tar:
            for name, body in (("catcafe", b"#!/bin/sh\nexit 3\n"),
                               ("catcafe-evaluator-python", b"#!/bin/sh\nexit 0\n")):
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(body), 0o755
                tar.addfile(info, io.BytesIO(body))
        digest = hashlib.sha256(crashing.read_bytes()).hexdigest()
        original = server._process_identity

        def after_exit(pid):
            # Make the identity read meet a child that liveness observation has
            # already reaped: the path on which the exit status used to be lost.
            while server._alive(pid):
                time.sleep(0.01)
            return original(pid)

        with patch.dict(server._ARCHIVES, {server._target(): digest}), \
                patch.object(server, "_process_identity", side_effect=after_exit):
            with self.assertRaisesRegex(server.ServerError, "exited with status 3"):
                server.start(self.data, free_ports(), crashing, timeout=10)
        self.assertIsNone(server.read_state(self.data))
        self.assertEqual(server.reservations()["reservations"], [])

    def test_env_failure_is_not_shell_code(self):
        absent = self.data.parent / "absent $(touch pwned)"
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(server.main(["env", "--data-dir", str(absent)]), 1)
        self.assertEqual(out.getvalue(), "false\n")
        failure = json.loads(err.getvalue())
        self.assertEqual(failure["status"], "error")
        self.assertIn("no running CAT Cafe server", failure["message"])
        # The documented recipe: the eval fails and executes none of the message.
        script = Path(server.__file__).resolve()
        recipe = f'eval "$("{sys.executable}" "{script}" env --data-dir "$1")"; echo "rc=$?"'
        done = subprocess.run(["bash", "-c", recipe, "bash", str(absent)], capture_output=True,
                              text=True, cwd=self.data.parent)
        self.assertEqual(done.stdout.strip().splitlines()[-1], "rc=1")
        self.assertFalse((self.data.parent / "pwned").exists())

    def test_damaged_store_identity_fails_closed_before_any_request(self):
        started = server.start(self.data, free_ports(), self.archive)
        client = cat_cafe.Client(started["url"], "default", "default",
                                 managed_data=str(self.data), store_id=started["store_id"])
        identity = self.data / "store" / "identity.json"
        original = identity.read_bytes()
        try:
            identity.write_text("[]")
            with self.assertRaisesRegex(server.ServerError, re.escape(str(identity))):
                server.status(self.data)
            identity.unlink()  # missing, not only malformed: the error names it too
            with self.assertRaisesRegex(server.ServerError, re.escape(str(identity))):
                server.status(self.data)
            identity.write_text('{"store_id": "not-hex"}')
            with self.assertRaisesRegex(server.ServerError, re.escape(str(identity))):
                server.status(self.data)
            identity.write_text("[]")
            with patch.object(cat_cafe, "_local_manager", return_value=server):
                with self.assertRaises(cat_cafe.ContractError):
                    cat_cafe.Client(started["url"], "default", "default",
                                    managed_data=str(self.data), store_id=started["store_id"])
                prepared = cat_cafe.authorized(cat_cafe.plan("evaluators.publish", {"body": {}}, client),
                                               lambda *_: True)
                with patch.object(cat_cafe.Client, "_request") as send:
                    self.assertEqual(cat_cafe.acquire(prepared, client)["status"], "rejected")
                    send.assert_not_called()
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 1)
            self.assertEqual(out.getvalue(), "false\n")
        finally:
            identity.write_bytes(original)
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_env_reports_unexpected_failures_as_false(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(server, "status", side_effect=AttributeError("boom")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 1)
        self.assertEqual(out.getvalue(), "false\n")
        self.assertIn("AttributeError: boom", json.loads(err.getvalue())["message"])
        # Every other command reports it as JSON on stdout, never a traceback.
        for command, target in (("status", "status"), ("stop", "stop"), ("start", "start"),
                                ("install", "install"), ("reconcile", "reconcile"), ("reservations", "reservations")):
            out = io.StringIO()
            with patch.object(server, target, side_effect=AttributeError("boom")), \
                    contextlib.redirect_stdout(out):
                argv = [command] if command in ("reservations", "install") else [command, "--data-dir", str(self.data)]
                if command == "reconcile":
                    argv.extend(["--reason", "retired", "--expected-record", "a" * 64])
                self.assertEqual(server.main(argv), 1, command)
            self.assertEqual(json.loads(out.getvalue()),
                             {"status": "error", "message": "unexpected AttributeError: boom"}, command)

    def test_reconcile_retires_records_with_malformed_domain_once(self):
        self.data.mkdir(mode=0o700)
        domain = server._observation_domain()
        valid = {"pid": None, "phase": "starting", "domain": domain.to_dict(), "data_dir": str(self.data),
                 "ports": free_ports(), "generation": "g", "store_id": "s",
                 "endpoint_directory": str(server._endpoint_directory(domain))}
        valid_rec = _rec(self.data, valid)
        _reserve_rec(valid_rec)
        for damaged in ({k: v for k, v in valid.items() if k != "domain"}, {**valid, "domain": "x"},
                        {**valid, "domain": {"platform": "elsewhere"}}):
            with self.subTest(domain=damaged.get("domain", "<missing>")):
                server._atomic_json(self.data / "server.json", damaged)
                before = set(self.data.glob("server.json.reconciled-*"))
                result = server.reconcile(self.data, "verified launch ended, record damaged",
                                          expected_record=server._record_digest(damaged))
                self.assertEqual(result["status"], "reconciled")
                self.assertTrue(result["reservations_retained"])
                self.assertEqual(len(set(self.data.glob("server.json.reconciled-*")) - before), 1)
                self.assertIsNone(server.read_state(self.data))
                self.assertTrue(server._endpoints_reserved(valid_rec))
        group, = server.reservations()["reservations"]
        server.reconcile(self.data, "verified original reservation retired",
                         expected_reservation=group["reservation_sha256"])
        self.assertFalse(server._endpoints_reserved(valid_rec))

    def test_stale_client_cannot_send_to_replacement_store(self):
        ports = free_ports()
        old = server.start(self.data, ports, self.archive)
        client = cat_cafe.Client(old["url"], "default", "default",
                                 managed_data=str(self.data), store_id=old["store_id"])
        prepared = cat_cafe.authorized(cat_cafe.plan("evaluators.publish", {"body":{}}, client),
                                       lambda *_: True)
        server.stop(self.data)
        other = self.data.parent / "other"
        replacement = server.start(other, ports, self.archive)
        try:
            self.assertNotEqual(old["store_id"], replacement["store_id"])
            with patch.object(cat_cafe.Client, "_request") as send:
                result = cat_cafe.acquire(prepared, client)
                self.assertEqual(result["status"], "rejected")
                send.assert_not_called()
        finally:
            server.stop(other)

    def test_unknown_process_observation_cannot_erase_record(self):
        self.data.mkdir(mode=0o700)
        record = {"pid": 4242, "data_dir": str(self.data), "domain": server._observation_domain().to_dict()}
        server._atomic_json(self.data / "server.json", record)
        with patch.object(server, "_alive", return_value=True), \
                patch.object(server, "_linux_stat", side_effect=PermissionError("unavailable")), \
                patch.object(server.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], 1, "", "unavailable")), \
                patch.object(server, "_signal_owned") as signal_:
            self.assertEqual(server._process_liveness(record["pid"]), "unknown")
            self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
            with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                server.stop(self.data)
            signal_.assert_not_called()
        self.assertEqual(server.read_state(self.data).to_raw_dict(), record)

    def test_zombie_and_exit_during_identity_are_stopped_not_unknown(self):
        self.data.mkdir(mode=0o700)
        domain = server._observation_domain()
        pid = 4242
        if isinstance(domain, server.LinuxDomain):
            witness = {"boot": domain.boot, "start_ticks": "33"}
        else:
            witness = {"pgid": pid, "started": "Thu Jan  1 00:00:00 2026", "command": "catcafe"}
        record = {"pid": pid, "data_dir": str(self.data), "domain": domain.to_dict(), "process": witness}
        rec = _rec(self.data, record)
        server._atomic_json(self.data / "server.json", record)
        def observe_ps(argv, **kwargs):
            output = f"{pid} {pid}\n" if "-A" in argv else "Z"
            return subprocess.CompletedProcess(argv, 0, output, "")

        with patch.object(server, "_alive", return_value=True), \
                patch.object(server, "_linux_stat",
                             side_effect=lambda p: {"state": "Z", "pgid": pid, "num_threads": 1, "start_ticks": "33"}
                             if p == pid else {"state": "S", "pgid": p, "num_threads": 1, "start_ticks": "1"}), \
                patch.object(server.subprocess, "run", side_effect=observe_ps), \
                patch.object(server, "_signal_owned") as signal_:
            self.assertEqual(server.status(self.data)["status"], "stopped")
            self.assertEqual(server.stop(self.data)["status"], "stopped")
            signal_.assert_not_called()
        self.assertIsNone(server.read_state(self.data))
        lgen = server.LinuxGeneration(domain.boot, "33") if isinstance(domain, server.LinuxDomain) else None
        with patch.object(server, "_process_liveness", side_effect=["running", "stopped"]), \
                patch.object(server, "_linux_generation", return_value=lgen), \
                patch.object(server, "_ours", return_value=False):
            self.assertEqual(server._ownership(rec)[0], "stopped")

    def test_generation_relation_rejects_inadmissible_witnesses_before_inference(self):
        self.data.mkdir(mode=0o700)
        domain = server.LinuxDomain("b1", "p1", "n1")
        record = {"pid": 4242, "phase": "starting", "data_dir": str(self.data),
                  "domain": domain.to_dict(), "generation": "launch", "store_id": "store",
                  "ports": free_ports(), "endpoint_directory": str(server._endpoint_directory(domain))}
        rec = _rec(self.data, record)
        valid = {"boot": "b1", "start_ticks": "33"}
        server._atomic_json(self.data / "server.json", record)
        _reserve_rec(rec)
        try:
            with patch.object(server.sys, "platform", "linux"), \
                    patch.object(server, "_observation_domain", return_value=domain), \
                    patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("b1", "33")) as observe, \
                    patch.object(server, "_process_liveness", return_value="running"), \
                    patch.object(server, "_signal_owned") as signal_:
                for invalid in (None, {}, {"boot": None, "start_ticks": "33"},
                                {"boot": "b1", "start_ticks": None}, {"boot": "b1", "start_ticks": 33},
                                {"boot": "b1", "start_ticks": True}, {"boot": "b1", "start_ticks": "-1"},
                                {"boot": "b1", "start_ticks": "033"}, {"boot": "b1", "start_ticks": "1e2"},
                                {"boot": "b1", "start_ticks": "٣٣"}, {"boot": "b2", "start_ticks": "33"},
                                {"boot": "b1", "start_ticks": str(2**64)}):
                    bad = {**record, "process": invalid}
                    bad_rec = _rec(self.data, bad)
                    server._atomic_json(self.data / "server.json", bad)
                    self.assertEqual(server._generation_relation(bad_rec), "unknown", invalid)
                    self.assertFalse(server._superseded(bad_rec))
                    self.assertFalse(server._same_linux_generation(bad_rec))
                    self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
                    with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                        server.stop(self.data)
                    self.assertEqual(server.read_state(self.data).to_raw_dict(), bad)
                    self.assertTrue(server._endpoints_reserved(rec))
                observe.assert_not_called()
                signal_.assert_not_called()
                good = {**record, "process": valid}
                good_rec = _rec(self.data, good)
                self.assertEqual(server._generation_relation(good_rec), "same")
                self.assertFalse(server._superseded(good_rec))
                self.assertTrue(server._same_linux_generation(good_rec))
                self.assertEqual(server._ownership(good_rec)[0], "unknown")  # no signalling witness
                for invalid in (None, ("b1", 33), ("b1", "033"), server.LinuxGeneration("b2", "99")):
                    observe.return_value = invalid
                    self.assertEqual(server._generation_relation(good_rec), "unknown")
                observe.return_value = server.LinuxGeneration("b1", "99")
                self.assertEqual(server._generation_relation(good_rec), "different")
                self.assertTrue(server._superseded(good_rec))
                self.assertFalse(server._same_linux_generation(good_rec))
                self.assertEqual(server._ownership(good_rec)[0], "stopped")
        finally:
            # These are synthetic records: no child has ever been spawned.
            server._release_endpoints(rec)
            (self.data / "server.json").unlink(missing_ok=True)

    def test_bare_spawn_pid_never_authorizes_exit_or_signal(self):
        self.data.mkdir(mode=0o700)
        domain = server._observation_domain()
        state = {"pid": 4242, "phase": "starting", "data_dir": str(self.data),
                 "domain": domain.to_dict(), "generation": "g", "store_id": "s",
                 "ports": free_ports(), "endpoint_directory": str(server._endpoint_directory(domain))}
        rec = _rec(self.data, state)
        server._atomic_json(self.data / "server.json", state)
        _reserve_rec(rec)
        try:
            with patch.object(server, "_process_liveness", return_value="stopped") as inspect, \
                    patch.object(server, "_signal_owned") as signal_:
                self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
                self.assertFalse(server._ours(rec))
                with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                    server.stop(self.data)
                with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                    server.start(self.data, state["ports"], self.archive)
                inspect.assert_not_called()
                signal_.assert_not_called()
            self.assertTrue(server._endpoints_reserved(rec))
            self.assertEqual(server.read_state(self.data).to_raw_dict(), state)
        finally:
            server.reconcile(self.data, "synthetic spawn record; no child exists",
                             expected_record=server._record_digest(state))

    def test_darwin_generation_helpers_refuse_foreign_domain_and_blank_started(self):
        foreign = {"pid": 4242, "data_dir": str(self.data),
                   "domain": {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"},
                   "process": {"pgid": 4242, "started": "Thu Jan 1 00:00:00 2026", "command": "/bin/catcafe"}}
        blank = {"pid": 4242, "data_dir": str(self.data),
                 "domain": {"platform": "darwin", "boot": "boot-1"},
                 "process": {"pgid": 4242, "started": "   ", "command": "/bin/catcafe"}}
        empty = {**blank, "process": {"pgid": 4242, "started": "", "command": "/bin/catcafe"}}
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_observation_domain", return_value=server.DarwinDomain("boot-1")), \
                patch.object(server, "_ps", side_effect=AssertionError("must not invoke ps")), \
                patch.object(server, "_process_identity", side_effect=AssertionError("must not inspect pid")):
            self.assertFalse(server._same_darwin_start(_rec(self.data, foreign)))
            self.assertFalse(server._superseded(_rec(self.data, foreign)))
            self.assertFalse(server._same_darwin_start(_rec(self.data, blank)))
            self.assertFalse(server._same_darwin_start(_rec(self.data, empty)))
            self.data.mkdir(mode=0o700)
            server._atomic_json(self.data / "server.json", foreign)
            res = server.reconcile(self.data, "foreign linux host record",
                                   expected_record=server._record_digest(foreign))
            self.assertEqual(res["status"], "reconciled")

    def test_empty_archive_flag_is_rejected(self):
        # Populate the verified cache first so install() cannot mask an empty archive via cache reuse.
        server.install(self.archive)
        for flag in ("", "   "):
            with self.subTest(archive=flag), self.assertRaisesRegex(server.ServerError, "--archive is empty"):
                server.install(flag)
            out = io.StringIO()
            with self.subTest(cli=flag), contextlib.redirect_stdout(out):
                self.assertEqual(server.main(["start", "--data-dir", str(self.data), "--archive", flag]), 1)
                self.assertEqual(json.loads(out.getvalue())["status"], "error")

    def test_damaged_registry_fails_closed_naming_file_while_running(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        registry = state.endpoint_directory / "owners.json"
        saved = registry.read_bytes()
        try:
            registry.write_text("{bad json")
            with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
                server._endpoints_reserved(state)
            with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
                server.status(self.data)
            with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
                server._managed_source(self.data, started["url"], started["store_id"], check_health=False)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(server.main(["status", "--data-dir", str(self.data)]), 1)
            body = json.loads(out.getvalue())
            self.assertEqual(body["status"], "error")
            self.assertIn(str(registry), body["message"])
            out_env, err_env = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out_env), contextlib.redirect_stderr(err_env):
                self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 1)
            self.assertEqual(out_env.getvalue().strip(), "false")
            self.assertIn(str(registry), err_env.getvalue())
        finally:
            registry.write_bytes(saved)
            server.stop(self.data)

    def test_healthy_treats_http_exception_as_unhealthy(self):
        import http.client
        server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        try:
            for exc in (http.client.BadStatusLine("bad"), http.client.IncompleteRead(b"partial")):
                class BrokenOpener:
                    def open(self, *_args, _exc=exc, **_kwargs):
                        raise _exc
                with self.subTest(exc=type(exc).__name__), \
                        patch.object(server, "build_opener", return_value=BrokenOpener()):
                    self.assertFalse(server._healthy(state))
        finally:
            server.stop(self.data)

    def test_damaged_owned_and_release_records_name_server_json(self):
        self.data.mkdir(mode=0o700)
        record_path = self.data / "server.json"
        domain = server._observation_domain()
        # Owned record missing ports / metadata fields must fail naming server.json, not bare KeyError/TypeError.
        ports = free_ports()
        for bad, check_start in (
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "phase": "running"}, True),
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "phase": "running", "ports": {}}, True),
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "phase": "running", "ports": None}, True),
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "phase": "running", "ports": ports}, False),
        ):
            server._atomic_json(record_path, bad)
            with self.subTest(bad=sorted(bad)), patch.object(server, "_ownership", side_effect=_own("owned")):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.status(self.data)
                if check_start:
                    with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                        server.start(self.data, ports, self.archive)
        # Exited record carrying endpoint_directory without store_id/generation must name server.json on release.
        ep_dir = server._endpoint_directory(domain)
        ep_dir.mkdir(parents=True, exist_ok=True)
        for incomplete in (
            {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
             "endpoint_directory": str(ep_dir), "phase": "running"},
            {"data_dir": str(self.data), "domain": None,
             "endpoint_directory": str(ep_dir), "phase": "running"},
            {"data_dir": str(self.data), "domain": ["bad"],
             "endpoint_directory": str(ep_dir), "phase": "running"},
        ):
            server._atomic_json(record_path, incomplete)
            with self.subTest(domain=incomplete["domain"]), \
                    patch.object(server, "_ownership", side_effect=_own("stopped")), \
                    patch.object(server, "_live_members", return_value=[]):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.stop(self.data)
        # Unsettled records lacking generation stay unsettled on stop() (never released/deleted),
        # while direct release_endpoints() still names server.json on invalid domain values.
        for bad_domain in (None, ["bad"]):
            marked_bad = {"data_dir": str(self.data), "domain": bad_domain,
                          "endpoint_directory": str(ep_dir), "unsettled": {"reason": "x", "at": "t"}}
            server._atomic_json(record_path, marked_bad)
            with self.subTest(unsettled_domain=bad_domain):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server._release_endpoints(_rec(self.data, marked_bad))
                res = server.stop(self.data)
                self.assertEqual(res.get("launch_group"), "unsettled")
                self.assertIsNotNone(server.read_state(self.data))

    def test_healthy_and_describe_reject_missing_or_null_version(self):
        class EmptyInfoResp:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *_):
                return False
            def read(self, _n=None):
                return b"{}"
        class EmptyInfoOpener:
            def open(self, *_args, **_kwargs):
                return EmptyInfoResp()
        self.data.mkdir(mode=0o700)
        record_path = self.data / "server.json"
        domain = server._observation_domain()
        ports = free_ports()
        base = {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(), "phase": "running",
                "ports": ports, "store_id": "a" * 32, "provider_enabled": False,
                "binary": "/bin/catcafe", "log": str(self.data / "server.log"), "generation": "g1",
                "endpoint_directory": str(server._endpoint_directory(domain))}
        for variant in (base, {**base, "version": None}, {**base, "version": ""}):
            server._atomic_json(record_path, variant)
            rec = _rec(self.data, variant)
            with self.subTest(version=variant.get("version", "<missing>")), \
                    patch.object(server, "_endpoints_reserved", return_value=True), \
                    patch.object(server, "build_opener", return_value=EmptyInfoOpener()), \
                    patch.object(server, "_ownership", side_effect=_own("owned")):
                self.assertFalse(server._healthy(rec))
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server._describe(rec)
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.status(self.data)
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.start(self.data, ports, self.archive)

    def test_retire_launch_skips_reaping_foreign_or_superseded_or_other_generation(self):
        self.data.mkdir(mode=0o700)
        class LiveHandle:
            returncode = None
            _cat_cafe_generation = "live-gen"
            def wait(self, timeout=None):
                raise AssertionError("must not wait on unrelated LAUNCHED handle")
        handle = LiveHandle()
        server._LAUNCHED[4242] = handle
        try:
            foreign = {"pid": 4242, "data_dir": str(self.data), "generation": "old-gen",
                       "domain": {"platform": "other"}, "unsettled": {"reason": "x", "at": "t"}}
            server._atomic_json(self.data / "server.json", foreign)
            server._retire_launch(self.data, _rec(self.data, foreign), release=False)
            self.assertIs(server._LAUNCHED.get(4242), handle)
            same = {"pid": 4242, "data_dir": str(self.data), "generation": "old-gen",
                    "domain": server._observation_domain().to_dict()}
            same_rec = _rec(self.data, same)
            server._atomic_json(self.data / "server.json", same)
            with patch.object(server, "_superseded", return_value=True):
                server._retire_launch(self.data, same_rec, release=False)
            self.assertIs(server._LAUNCHED.get(4242), handle)
            server._atomic_json(self.data / "server.json", same)
            with patch.object(server, "_superseded", return_value=False), \
                    patch.object(server, "_settlement_status", return_value=(True, False)):
                server._retire_launch(self.data, same_rec, release=False)
            self.assertIs(server._LAUNCHED.get(4242), handle)
        finally:
            server._LAUNCHED.pop(4242, None)

    def test_nondict_state_handled_without_attribute_error(self):
        self.data.mkdir(mode=0o700)
        for bad in (None, [], "x", ["endpoint_directory"]):
            with self.subTest(bad=bad):
                with self.assertRaises(server.ServerError):
                    server.LaunchRecord.from_dict(self.data, bad)
                (self.data / "server.json").write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaisesRegex(server.ServerError, r"server\.json"):
                    server.read_state(self.data)
        (self.data / "server.json").unlink(missing_ok=True)

    def test_launched_eviction_preserves_reused_pid_handle(self):
        replacement = object()
        class SwapOnWait:
            returncode = None
            _cat_cafe_generation = "old-gen"
            def wait(self, timeout=None):
                self.returncode = 0
                server._LAUNCHED[4242] = replacement
        class SwapOnPoll:
            def poll(self):
                server._LAUNCHED[4242] = replacement
                return 0
        try:
            server._LAUNCHED[4242] = SwapOnWait()
            server._reap_launched(4242, "old-gen")
            self.assertIs(server._LAUNCHED.get(4242), replacement)

            server._LAUNCHED[4242] = SwapOnPoll()
            self.assertFalse(server._alive(4242))
            self.assertIs(server._LAUNCHED.get(4242), replacement)

            class ExitedChild:
                pid = 4242
                returncode = 1
                def poll(self):
                    return 1
            def swap_handle(_pid):
                server._LAUNCHED[4242] = replacement
                return None
            ports = free_ports()
            with patch.object(server, "install", return_value=self.data / "bin" / "catcafe"), \
                    patch.object(server, "_port_free", return_value=True), \
                    patch.object(server.subprocess, "Popen", return_value=ExitedChild()), \
                    patch.object(server, "_grant_launch", return_value=False), \
                    patch.object(server, "_process_identity", side_effect=swap_handle), \
                    patch.object(server, "_retire_launch", return_value=None):
                with self.assertRaises(server.ServerError):
                    server.start(self.data, ports, self.archive, timeout=1)
            self.assertIs(server._LAUNCHED.get(4242), replacement)
        finally:
            server._LAUNCHED.pop(4242, None)

    def test_canonical_data_dir_rejects_empty_and_blank_paths(self):
        for bad in ("", "   ", Path("   ")):
            with self.subTest(bad=bad), self.assertRaisesRegex(server.ServerError, "--data-dir is empty"):
                server._canonical_data_dir(bad)

    def test_unsupported_platform_is_reported(self):
        with patch.object(server.sys, "platform", "win32"):
            with self.assertRaisesRegex(server.ServerError, "no pinned CAT Cafe release"):
                server._target()

    def test_epoch1_domain_reservation_nul_and_surrogate_boundaries(self):
        # 1. _parse_reservation_directory does not depend on ambient state_home() / Path.home() / symlink basename.
        domain = server._observation_domain()
        ep_dir = server._endpoint_directory(domain)
        renamed = ep_dir.parent.parent.parent / "custom-link-name" / "endpoint-reservations" / ep_dir.name
        with patch.object(server, "_state_home", side_effect=AssertionError("must not read ambient state_home")), \
                patch.object(server.Path, "home", side_effect=RuntimeError("no home")):
            self.assertEqual(server._parse_reservation_directory(domain, str(renamed)), renamed)
            rec_ren = _rec(self.data, {"data_dir": str(self.data), "domain": domain.to_dict(),
                                       "endpoint_directory": str(renamed), "generation": "g", "store_id": "s"})
            self.assertEqual(rec_ren.endpoint_directory, renamed)

        # 2. Embedded NUL bytes rejected cleanly (never bare ValueError).
        nul_ep = str(ep_dir).replace("endpoint-reservations", "x\x00y/endpoint-reservations")
        self.assertIsNone(server._parse_reservation_directory(domain, nul_ep))
        rec_nul = _rec(self.data, {"data_dir": str(self.data), "domain": domain.to_dict(),
                                   "endpoint_directory": nul_ep, "generation": "g", "store_id": "s"})
        self.assertIsNone(rec_nul.reservation_target)
        with self.assertRaises(server.ServerError):
            server._release_endpoints(rec_nul)
        with self.assertRaises(server.ServerError):
            server._canonical_data_dir("/tmp/bad\x00dir")
        with self.assertRaises(server.ServerError):
            server._nonblank_path("/tmp/bad\x00.tar.gz", "--archive")

        # 3. reconcile refuses live same-domain server even if endpoint_directory is malformed,
        #    and fails closed if observation_domain() raises.
        started = server.start(self.data, free_ports(), self.archive)
        try:
            live = server.read_state(self.data)
            live_raw = live.to_raw_dict()
            damaged = {**live_raw, "endpoint_directory": 7}
            server._atomic_json(self.data / "server.json", damaged)
            self.assertFalse(server._same_domain(_rec(self.data, damaged)))
            with self.assertRaisesRegex(server.ServerError, "still observable|owned and running"):
                server.reconcile(self.data, "attempt on live", expected_record=server._record_digest(damaged))
            self.assertIsNotNone(server.read_state(self.data))
            server._atomic_json(self.data / "server.json", live_raw)
            with patch.object(server, "_observation_domain", side_effect=server.ServerError("procfs mismatch")):
                with self.assertRaisesRegex(server.ServerError, "observation domain unavailable"):
                    server.reconcile(self.data, "attempt without domain",
                                     expected_record=live.record_sha256)
            self.assertIsNotNone(server.read_state(self.data))
        finally:
            server.stop(self.data)

        # 4. Lone UTF-16 surrogates in generation or binary never leak bare UnicodeEncodeError.
        self.assertEqual(server._launch_token_carriers("\ud800"), [])
        self.assertFalse(server._carries_launch(os.getpid(), "\ud800"))
        surrogate_gen = {"domain": domain.to_dict(), "phase": "starting", "pid": None,
                         "data_dir": str(self.data), "generation": "\ud800",
                         "binary": "/tmp/\ud800/catcafe"}
        with self.assertRaises(server.ServerError):
            _rec(self.data, surrogate_gen)
        surrogate_bin = _rec(self.data, {**surrogate_gen, "generation": "g-ok"})
        self.assertIsNone(server._interrupted_launch_witness(surrogate_bin))

        # 5. interrupted_launch_witness rejects empty or relative binary on macOS.
        darwin_wit = server.DarwinWitness(
            pgid=os.getpid(),
            start_key=server.DarwinStartKey.parse("Thu Jan 1 00:00:00 2026"),
            command="/usr/bin/python3 /tmp/relative/catcafe",
        )
        for bad_bin in ("", "   ", "relative/catcafe"):
            rec = _rec(self.data, {"domain": domain.to_dict(), "phase": "starting", "pid": os.getpid(),
                                   "data_dir": str(self.data), "generation": "g", "binary": bad_bin})
            with patch.object(server, "_process_identity", return_value=darwin_wit), \
                    patch.object(server, "_carries_launch", return_value=True):
                self.assertIsNone(server._interrupted_launch_witness(rec), repr(bad_bin))

        # 6. linux_stat preserves raw start_ticks without str(int(...)) normalization.
        fake_stat = b"4242 (catcafe) S 1 4242 " + b"0 " * 16 + b"033 0\n"
        with patch.object(server.Path, "read_bytes", return_value=fake_stat):
            self.assertEqual(server._linux_stat(4242)["start_ticks"], "033")

        # 7. cache_home expands ~ and both XDG_*_HOME reject blank/relative paths.
        with patch.dict(os.environ, {"XDG_CACHE_HOME": "~/mycache"}):
            self.assertEqual(server._cache_home(), (Path.home() / "mycache" / "cat-cafe-skill").resolve())
        for var in ("XDG_CACHE_HOME", "XDG_STATE_HOME"):
            fn = server._cache_home if var == "XDG_CACHE_HOME" else server._state_home
            for bad in ("   ", "relative/path", "/tmp/a\x00b"):
                with self.subTest(var=var, bad=bad), patch.object(server.os, "environ", {var: bad}):
                    with self.assertRaisesRegex(server.ServerError, var):
                        fn()

    def test_epoch1_env_encode_error_launched_ours_status_and_validation(self):
        # 1. env_boundary emits ASCII false on stdout and non-empty diagnostic on strict stderr on UnicodeEncodeError.
        ascii_out = io.TextIOWrapper(io.BytesIO(), encoding="ascii", errors="strict")
        ascii_err = io.TextIOWrapper(io.BytesIO(), encoding="ascii", errors="strict")
        started = server.start(self.data, free_ports(), self.archive)
        try:
            with patch.dict(os.environ, {"NO_PROXY": "caf\u00e9.local"}), \
                    contextlib.redirect_stdout(ascii_out), contextlib.redirect_stderr(ascii_err):
                rc = server.main(["env", "--data-dir", str(self.data)])
            ascii_out.flush()
            ascii_err.flush()
            self.assertEqual(rc, 1)
            self.assertEqual(ascii_out.buffer.getvalue(), b"false\n")
            self.assertIn("café.local".encode("utf-8"), ascii_err.buffer.getvalue())

            # 2. ours() rejects unsettled records even when phase == "running".
            live = server.read_state(self.data)
            live_raw = live.to_raw_dict()
            self.assertTrue(server._ours(live))
            self.assertFalse(server._ours(live.with_unsettled(reason="x", at="t")))

            # 3. managed_source() checks launch metadata and names server.json.
            bad_meta = {**live_raw, "log": ""}
            server._atomic_json(self.data / "server.json", bad_meta)
            with self.assertRaisesRegex(server.ServerError, "server\\.json"):
                server._managed_source(self.data, started["url"], check_health=False)
            server._atomic_json(self.data / "server.json", live_raw)

            # 4. start_locked() rejects already-running server with different version.
            old_ver = {**live_raw, "version": "v0.10.0"}
            server._atomic_json(self.data / "server.json", old_ver)
            with patch.object(server, "_healthy", return_value=True):
                with self.assertRaisesRegex(server.ServerError, "different configuration"):
                    server.start(self.data, live.metadata.ports.to_dict(), self.archive)
            server._atomic_json(self.data / "server.json", live_raw)

            # 5. status() fails closed on damaged store/identity.json even when healthy() is False or phase == starting.
            ident = self.data / "store" / "identity.json"
            orig_ident = ident.read_bytes()
            try:
                ident.write_text("{damaged")
                with patch.object(server, "_healthy", return_value=False):
                    with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                        server.status(self.data)
                server._atomic_json(self.data / "server.json", {**live_raw, "phase": "starting"})
                with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                    server.status(self.data)
            finally:
                ident.write_bytes(orig_ident)
                server._atomic_json(self.data / "server.json", live_raw)
        finally:
            server.stop(self.data)

        # 6. alive() never reports a live PID stopped based on an already-reaped LAUNCHED handle.
        class AlreadyReaped:
            returncode = 0
            _cat_cafe_generation = "gen-old"
            def poll(self):
                return 0
        try:
            with patch.object(server.os, "kill", return_value=None):
                server._LAUNCHED[4242] = AlreadyReaped()
                self.assertTrue(server._alive(4242))
                self.assertNotIn(4242, server._LAUNCHED)
                server._LAUNCHED[4242] = AlreadyReaped()
                self.assertTrue(server._alive(4242, generation="gen-other"))
                server._LAUNCHED[4242] = AlreadyReaped()
                self.assertFalse(server._alive(4242, generation="gen-old"))
                # Different generation is ignored without polling.
                class OtherGen:
                    returncode = None
                    _cat_cafe_generation = "gen-other"
                    def poll(self):
                        raise AssertionError("must not poll another generation")
                server._LAUNCHED[4242] = OtherGen()
                self.assertTrue(server._alive(4242, generation="gen-mine"))
        finally:
            server._LAUNCHED.pop(4242, None)

        # 7. reserve_endpoints() rejects a second launch for same data_dir or store_id on alternate ports.
        domain = server._observation_domain()
        ep = server._endpoint_directory(domain)
        r1 = _rec(self.data, {"domain": domain.to_dict(), "data_dir": str(self.data), "store_id": "a" * 32,
                              "generation": "g1", "ports": free_ports(), "endpoint_directory": str(ep)})
        r2 = _rec(self.data, {**r1.to_raw_dict(), "generation": "g2", "ports": free_ports()})
        _reserve_rec(r1)
        try:
            with self.assertRaisesRegex(server.ServerError, "reserved by"):
                _reserve_rec(r2)
        finally:
            server._release_endpoints(r1)

        # 8. Upfront validation: non-bool providers, blank archive, bool/non-numeric/huge timeouts, no mkdir on reconcile.
        absent = self.data.parent / "never-created"
        for bad_providers in ("false", 1, 0, None):
            with self.subTest(providers=bad_providers), self.assertRaisesRegex(server.ServerError, "boolean"):
                server.start(absent, free_ports(), self.archive, providers=bad_providers)
        with self.assertRaisesRegex(server.ServerError, "--archive is empty"):
            server.start(absent, free_ports(), archive="   ")
        self.assertFalse(absent.exists())
        for bad_t in (True, False, "5", None, 10**400, -1, 601, float("nan")):
            with self.subTest(timeout=bad_t):
                with self.assertRaises(server.ServerError):
                    server._admission_deadline(bad_t)
                with self.assertRaises(server.ServerError):
                    server.status(absent, admission_timeout=bad_t)
                with self.assertRaises(server.ServerError):
                    server.stop(absent, admission_timeout=bad_t)
        with self.assertRaises(server.ServerError):
            server.start(absent, free_ports(), self.archive, timeout=True)
        with self.assertRaises(server.ServerError):
            server.stop(absent, timeout=10**400)
        # reconcile validates admission_timeout before mkdir even for matching orphan reservation.
        orphan_dir = self.data.parent / "orphan-dir"
        r_orph = _rec(orphan_dir, {"domain": domain.to_dict(), "data_dir": str(orphan_dir), "store_id": "b" * 32,
                                   "generation": "go", "ports": free_ports(), "endpoint_directory": str(ep)})
        _reserve_rec(r_orph)
        try:
            group, = [g for g in server.reservations()["reservations"] if g["owner"]["generation"] == "go"]
            with self.assertRaises(server.ServerError):
                server.reconcile(orphan_dir, "ended", expected_reservation=group["reservation_sha256"],
                                 admission_timeout=-1)
            self.assertFalse(orphan_dir.exists())
        finally:
            server._release_endpoints(r_orph)

        # 9. Flat CLI rejects inapplicable flags per command (exit 2).
        for argv in (["stop", "--data-dir", str(self.data), "--expected-record", "0" * 64],
                     ["stop", "--http-port", "9000"],
                     ["status", "--enable-providers"],
                     ["reservations", "--data-dir", str(self.data)]):
            with self.subTest(argv=argv), contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    server.main(argv)
                self.assertEqual(cm.exception.code, 2)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["env", "--http-port", "9000"]), 2)
        self.assertEqual(out.getvalue(), "false\n")

    def test_epoch2_regressions(self):
        # 1. xdg_home rejects relative/blank/empty/NUL HOME fallback without writing to cwd.
        for bad_home in ("relative", "   ", "", "/bad\x00home"):
            with patch.object(server.os, "environ", {"HOME": bad_home}):
                with self.assertRaises(server.ServerError):
                    server._cache_home()
        with patch.object(server.os, "environ", {"HOME": "", "XDG_CACHE_HOME": "~/cache"}):
            with self.assertRaises(server.ServerError):
                server._cache_home()

        # 2. read_json_record escapes lone UTF-16 surrogates in duplicate member errors.
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        bad_rec = self.data / "dup.json"
        bad_rec.write_text('{"\\ud800":1,"\\ud800":2}', encoding="utf-8")
        with self.assertRaises(server.ServerError) as cm:
            server._read_json_record(bad_rec)
        str(cm.exception).encode("utf-8")
        bad_rec.unlink()

        # 3. Explicit --archive is validated even on warm cache and supports tilde expansion.
        server.install(self.archive)
        missing = Path(self.tmp.name) / "missing.tar.gz"
        with self.assertRaisesRegex(server.ServerError, "not a regular file"):
            server.install(missing)
        wrong = Path(self.tmp.name) / "wrong.tar.gz"
        fake_archive(wrong, extra=[("extra.txt", b"tampered")])
        with self.assertRaisesRegex(server.ServerError, "not the pinned"):
            server.install(wrong)
        with patch.object(server.os, "environ", {**os.environ, "HOME": str(self.archive.parent)}):
            self.assertTrue(server.install("~/" + self.archive.name).is_file())

        # 4. alive() / process_liveness / process_identity forward generation and guard REAPING TOCTOU.
        class TaggedUnreaped:
            pid = 4242
            returncode = None
            _cat_cafe_generation = "gen-a"
            def poll(self):
                raise AssertionError("cross-generation poll must not run")
        domain = server._observation_domain()
        ep = str(server._endpoint_directory(domain))
        other_state = _rec(self.data, {
            "pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
            "generation": "gen-b", "endpoint_directory": ep, "phase": "running",
            "process": ({"pgid": 4242, "boot": domain.boot, "start_ticks": "10",
                         "exe": "/bin/x", "cwd": str(self.data), "command": ["/bin/x"]}
                        if isinstance(domain, server.LinuxDomain) else
                        {"pgid": 4242, "started": "Thu Jan 1 00:00:00 2026", "command": "/bin/x"}),
        })
        try:
            server._LAUNCHED[4242] = TaggedUnreaped()
            with patch.object(server.os, "kill", return_value=None), \
                    patch.object(server, "_ps", return_value=subprocess.CompletedProcess([], 0, "S", "")), \
                    patch.object(server, "_linux_stat", side_effect=FileNotFoundError):
                self.assertTrue(server._alive(4242, "gen-b"))
                self.assertTrue(server._alive(4242, None))
                self.assertIn(4242, server._LAUNCHED)
                server._ours(other_state)
                self.assertIn(4242, server._LAUNCHED)
                server._superseded(other_state)
                self.assertIn(4242, server._LAUNCHED)
                # Active wait_launched (REAPING) skips poll() even for same-gen or bare alive().
                handle = server._LAUNCHED[4242]
                server._REAPING[id(handle)] = 1
                try:
                    self.assertTrue(server._alive(4242, "gen-a"))
                    self.assertTrue(server._alive(4242))
                finally:
                    server._REAPING.pop(id(handle), None)
        finally:
            server._LAUNCHED.pop(4242, None)

        # 5. interrupted_launch_witness rejects omitted/invalid pid and damaged/contradictory process fields.
        base_start = {"phase": "starting", "data_dir": str(self.data), "domain": domain.to_dict(),
                      "generation": "gen-int", "binary": "/bin/catcafe", "endpoint_directory": ep}
        with self.assertRaisesRegex(server.ServerError, "invalid lifecycle generation"):
            _rec(self.data, {**base_start, "pid": 4242, "generation": "   "})
        with patch.object(server, "_launch_token_carriers", side_effect=AssertionError("must not scan")), \
                patch.object(server, "_process_identity", side_effect=AssertionError("must not inspect")):
            boot_val = domain.boot if isinstance(domain, server.LinuxDomain) else "b"
            for bad in (base_start,
                        {**base_start, "pid": "bad"},
                        {**base_start, "pid": -5},
                        {**base_start, "pid": True},
                        {**base_start, "pid": 1},
                        {**base_start, "pid": None, "process": {}},
                        {**base_start, "pid": 4242, "process": "corrupt"},
                        {**base_start, "pid": 4242, "process": {"pgid": 9999, "boot": boot_val, "start_ticks": "1"}},
                        {**base_start, "pid": 4242, "unsettled": {"reason": "x"}}):
                self.assertIsNone(server._interrupted_launch_witness(_rec(self.data, bad)), bad)

        # 6. macOS superseded() requires admitted lstart and uses in_process_domain().
        darwin_raw = {"pid": 4242, "data_dir": str(self.data), "domain": {"platform": "darwin", "boot": "boot-1"},
                      "endpoint_directory": 7, "generation": "g1",
                      "process": {"pgid": 4242, "started": "Sun Dec  6 11:47:37 2026", "command": "/bin/c"}}
        darwin_state = _rec(self.data, darwin_raw)
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_observation_domain", return_value=server.DarwinDomain("boot-1")):
            same_wit = server.DarwinWitness(4242, server.DarwinStartKey.parse("Sun Dec 6 11:47:37 2026"), "/bin/c")
            diff_wit = server.DarwinWitness(4242, server.DarwinStartKey.parse("Mon Dec 7 00:00:00 2026"), "/bin/c")
            with patch.object(server, "_process_identity", return_value=same_wit):
                self.assertFalse(server._superseded(darwin_state))
                for bad_started in (" Sun Dec 6 11:47:37 2026", "2026-12-06T11:47:37Z", "not-a-date", "Thu Feb 30 00:00:00 2026"):
                    bad_st = _rec(self.data, {**darwin_raw, "process": {**darwin_raw["process"], "started": bad_started}})
                    self.assertFalse(server._superseded(bad_st), bad_started)
            with patch.object(server, "_process_identity", return_value=diff_wit):
                self.assertTrue(server._superseded(darwin_state))
            with patch.object(server, "_process_identity", return_value=None):
                self.assertFalse(server._superseded(darwin_state))

        # 7. Non-server existing directory gets no lock files on status/stop/reconcile/managed_access.
        unrelated = Path(self.tmp.name) / "unrelated"
        unrelated.mkdir(mode=0o700)
        self.assertEqual(server.status(unrelated)["status"], "unrecorded")
        self.assertEqual(server.stop(unrelated)["status"], "unrecorded")
        with self.assertRaisesRegex(server.ServerError, "launch record unavailable"):
            server.reconcile(unrelated, "typo", expected_record="0" * 64)
        with self.assertRaisesRegex(server.ServerError, "reservation changed or unavailable"):
            server.reconcile(unrelated, "typo", expected_reservation="0" * 64)
        with self.assertRaisesRegex(server.ServerError, "not established"):
            with server.managed_access(unrelated, "http://127.0.0.1:8000", "a" * 32):
                pass
        self.assertEqual(list(unrelated.iterdir()), [])

        # 8. Even with both opt-ins, reject missing or whitespace keys before creating a directory.
        fresh_dir = Path(self.tmp.name) / "no-creds"
        for env_patch in ({}, {"OPENAI_API_KEY": "   "}, {"OPENAI_API_KEY": "sk-ok", "ANTHROPIC_API_KEY": "\t"}):
            cleaned = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")}
            with patch.object(server.os, "environ", {**cleaned, **env_patch}):
                with self.assertRaises(server.ServerError):
                    server.start(fresh_dir, free_ports(), self.archive, providers=True,
                                 allow_online_rule_jobs=True)
            self.assertFalse(fresh_dir.exists())

        # 9. reconcile() refuses live token carriers even when leader is stopped/unsettled or non-starting,
        # and fails closed on strict ps/procfs errors; status() surfaces live carrier as unsettled.
        rec_dir = (Path(self.tmp.name) / "reconcile-live").resolve()
        rec_dir.mkdir(mode=0o700)
        rec = {"pid": 999999, "phase": "running", "data_dir": str(rec_dir), "domain": domain.to_dict(),
               "generation": "gen-plugin", "unsettled": {"reason": "test", "at": "20261206T000000Z"}}
        server._atomic_json(rec_dir / "server.json", rec)
        digest = server._record_digest(rec)
        with patch.object(server, "_carries_launch", return_value=False), \
                patch.object(server, "_launch_token_carriers", return_value=[100001]):
            with self.assertRaisesRegex(server.ServerError, "still observable"):
                server.reconcile(rec_dir, "still running plugin", expected_record=digest)
        rec_unmarked = {k: v for k, v in rec.items() if k != "unsettled"}
        server._atomic_json(rec_dir / "server.json", rec_unmarked)
        with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                patch.object(server, "_launch_token_carriers", return_value=[100001]):
            self.assertEqual(server.status(rec_dir).get("launch_group"), "unsettled")
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_run_ps", return_value=subprocess.CompletedProcess([], 1, "", "err")):
            self.assertEqual(server._launch_token_carriers("g"), [])
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server._launch_token_carriers("g", strict=True)
        def fail_env(pid, *, strict=False):
            if strict:
                raise server.ServerError("process inspection failed; retain record")
            return None
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_darwin_process_environ", side_effect=fail_env):
            self.assertFalse(server._carries_launch(4242, "g"))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server._carries_launch(4242, "g", strict=True)
        # Linux strict inspection propagates EIO (unlike ENOENT/EACCES) and retire_launch uses in_process_domain.
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_linux_stat", side_effect=OSError(errno.EIO, "io")):
            self.assertIsNone(server._linux_generation(4242))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server._linux_generation(4242, strict=True)
        waited = []
        class ReapMe:
            pid = 4242
            returncode = None
            _cat_cafe_generation = "g1"
            def wait(self, timeout=None):
                waited.append(timeout)
                self.returncode = 0
                return 0
        try:
            server._LAUNCHED[4242] = ReapMe()
            with patch.object(server, "_settlement_status", return_value=(True, False)), \
                    patch.object(server, "_superseded", return_value=False):
                server._retire_launch(rec_dir, _rec(rec_dir, {"pid": 4242, "data_dir": str(rec_dir),
                                                              "domain": domain.to_dict(), "endpoint_directory": 7,
                                                              "generation": "g1"}), release=False)
            self.assertEqual(waited, [5])
            self.assertNotIn(4242, server._LAUNCHED)
        finally:
            server._LAUNCHED.pop(4242, None)
        # signal_unreaped_group does not signal if handle already exited.
        class AlreadyDone:
            pid = 4242
            returncode = None
            def poll(self):
                self.returncode = 0
                return 0
        with patch.object(server, "_signal_group", side_effect=AssertionError("must not signal exited child")):
            self.assertFalse(server._signal_unreaped_group(AlreadyDone(), signal.SIGTERM))
        shutil.rmtree(rec_dir)

        # 10. start_locked() and managed_source() eagerly name damaged store/identity.json and avoid double probe.
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        try:
            live = server.read_state(self.data)
            live_raw = live.to_raw_dict()
            ident = self.data / "store" / "identity.json"
            orig_ident = ident.read_bytes()
            try:
                # Non-running owned phase still names damaged identity.json in start_locked and managed_source.
                server._atomic_json(self.data / "server.json", {**live_raw, "phase": "stopping"})
                ident.write_text("{damaged", encoding="utf-8")
                with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                    server.start(self.data, ports, self.archive)
                with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                    server._managed_source(self.data, started["url"], check_health=False)
                # Explicit wrong --archive fails even when server is already running.
                ident.write_bytes(orig_ident)
                server._atomic_json(self.data / "server.json", live_raw)
                with self.assertRaisesRegex(server.ServerError, "not the pinned"):
                    server.start(self.data, ports, wrong)
                # Promoting phase="starting" probes healthy() once without torn write on flap.
                server._atomic_json(self.data / "server.json", {**live_raw, "phase": "starting"})
                calls = []
                def probe_once(_st):
                    calls.append(1)
                    return len(calls) == 1
                with patch.object(server, "_healthy", side_effect=probe_once):
                    promoted = server.start(self.data, ports, self.archive)
                self.assertTrue(promoted["already_running"])
                self.assertEqual(len(calls), 1)
                self.assertEqual(server.read_state(self.data).phase, "running")
            finally:
                ident.write_bytes(orig_ident)
                server._atomic_json(self.data / "server.json", live_raw)
        finally:
            server.stop(self.data)

        # 11. reserve_endpoints honors admission_timeout=0 when registry .lock is held.
        ep_dir = server._endpoint_directory(domain)
        ep_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        holder = os.open(ep_dir / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
            t0 = time.monotonic()
            with self.assertRaises(server.Busy):
                server._reserve_endpoints(
                    ep_dir,
                    server.ReservationOwner(str(self.data), "g-busy", "c" * 32),
                    server.Ports.require(free_ports()),
                    admission_timeout=0)
            self.assertLess(time.monotonic() - t0, 5.0)
        finally:
            os.close(holder)

    def test_epoch3_regressions(self):
        domain = server._observation_domain()

        # 1. _settlement_status() and status() stay unsettled on detached generation carriers,
        # inspection errors, and unproven same-pgid members (even when superseded or pid=None).
        state_det = _rec(self.data, {"pid": 4242, "data_dir": str(self.data), "generation": "gen-detached",
                                     "domain": domain.to_dict(), "phase": "running"})
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=True), \
                patch.object(server, "_group_members", side_effect=AssertionError("must not read pgid")), \
                patch.object(server, "_launch_token_carriers", return_value=[55555]):
            self.assertFalse(server._settlement_status(state_det, kill=True)[0])
            self.assertFalse(server._settlement_status(state_det, kill=False)[0])
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", return_value=[]), \
                patch.object(server, "_launch_token_carriers", side_effect=server.ServerError("boom")):
            self.assertFalse(server._settlement_status(state_det, kill=True)[0])
            self.assertFalse(server._settlement_status(state_det, kill=False)[0])
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_launch_token_carriers", return_value=[55555]):
            self.assertFalse(server._settlement_status(_rec(self.data, {
                "pid": None, "data_dir": str(self.data), "generation": "gen-detached",
                "domain": domain.to_dict(), "phase": "starting",
                "unsettled": {"reason": "r", "at": "20261206T000000Z"},
            }), kill=True)[0])
        # Unmarked stopped record in status() reports launch_group: unsettled on scan error or unproven pgid member.
        st_dir = (Path(self.tmp.name) / "status-unsettled").resolve()
        st_dir.mkdir(mode=0o700)
        st_rec = {"pid": 999998, "phase": "running", "data_dir": str(st_dir),
                  "domain": domain.to_dict(), "generation": "gen-st"}
        server._atomic_json(st_dir / "server.json", st_rec)
        with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                patch.object(server, "_live_members", return_value=[]), \
                patch.object(server, "_launch_token_carriers", side_effect=server.ServerError("ps failed")):
            self.assertEqual(server.status(st_dir).get("launch_group"), "unsettled")
        with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", return_value=[999997]):
            self.assertEqual(server.status(st_dir).get("launch_group"), "unsettled")

        # 2. shutdown_observation() uses strict=True and returns "unwitnessed" on transient ps/procfs failures.
        d_state = _rec(self.data, {"pid": 4242, "data_dir": str(self.data), "domain": {"platform": "darwin", "boot": "boot-1"},
                                   "generation": "g",
                                   "process": {"pgid": 4242, "started": "Thu Jan  1 00:00:00 2026", "command": "/bin/c"}})
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_observation_domain", return_value=server.DarwinDomain("boot-1")), \
                patch.object(server, "_ownership", side_effect=_own("unknown")), \
                patch.object(server, "_run_ps", side_effect=OSError(errno.EAGAIN, "fork")):
            self.assertEqual(server._shutdown_observation(d_state), "unwitnessed")
        ldom = server.LinuxDomain("b1", "p1", "n1")
        l_state = _rec(self.data, {"pid": 4242, "data_dir": str(self.data), "domain": ldom.to_dict(),
                                   "generation": "g", "process": {"boot": "b1", "start_ticks": "42"}})
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_observation_domain", return_value=ldom), \
                patch.object(server, "_ownership", side_effect=_own("unknown")), \
                patch.object(server, "_linux_stat", side_effect=OSError(errno.EIO, "io")):
            self.assertEqual(server._shutdown_observation(l_state), "unwitnessed")

        # 3. Single-owner DarwinStartKey.parse(): rejects trailing newline, wrong weekday, and bad witnesses everywhere.
        self.assertEqual(server.DarwinStartKey.parse("Thu Jan  1 00:00:00 2026"),
                         server.DarwinStartKey("Thu Jan 1 00:00:00 2026"))
        for bad_ts in ("Thu Jan  1 00:00:00 2026\n", "Mon Jan 1 00:00:00 2026", "recorded start", "Feb 30 00:00:00 2026"):
            self.assertIsNone(server.DarwinStartKey.parse(bad_ts), repr(bad_ts))
            self.assertIsNone(server.ProcessWitness.parse(
                {"pgid": 4242, "started": bad_ts, "command": "/bin/c"},
                domain=server.DarwinDomain("boot-1"), pid=4242,
            ))
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_alive", return_value=True), \
                patch.object(server, "_run_ps", side_effect=OSError(errno.EAGAIN, "fork")):
            self.assertIsNone(server._process_identity(4242))

        # 4. strict=True forwarded to in_process_domain() and linux_generation() handles UnicodeDecodeError / bad key.
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_in_process_domain", side_effect=server.ServerError("domain err")) as ipd:
            with self.assertRaisesRegex(server.ServerError, "domain err"):
                server._generation_relation(l_state, strict=True)
            ipd.assert_called_once_with(l_state, strict=True)
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "_in_process_domain", side_effect=server.ServerError("domain err")) as ipd:
            with self.assertRaisesRegex(server.ServerError, "domain err"):
                server._same_darwin_start(d_state, strict=True)
            ipd.assert_called_once_with(d_state, strict=True)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_linux_stat", return_value={"state": "S", "pgid": 4242, "start_ticks": "00123"}), \
                patch.object(server.Path, "read_text", return_value="b1\n"):
            self.assertIsNone(server._linux_generation(4242))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server._linux_generation(4242, strict=True)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_linux_stat", return_value={"state": "S", "pgid": 4242, "start_ticks": "123"}), \
                patch.object(server.Path, "read_text", side_effect=UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")):
            self.assertIsNone(server._linux_generation(4242))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server._linux_generation(4242, strict=True)

        # 5. reconcile --expected-reservation refuses live generation token carriers.
        orph = (Path(self.tmp.name) / "orphan-live-carrier").resolve()
        orph.mkdir(mode=0o700)
        ep_dir = server._endpoint_directory(domain)
        orecord = _rec(orph, {"domain": domain.to_dict(), "data_dir": str(orph), "store_id": "d" * 32,
                              "generation": "gen-orphan-live", "ports": free_ports(),
                              "endpoint_directory": str(ep_dir)})
        _reserve_rec(orecord)
        try:
            group = next(g for g in server.reservations()["reservations"]
                         if g["owner"]["generation"] == "gen-orphan-live")
            with patch.object(server, "_launch_token_carriers", return_value=[77777]):
                with self.assertRaisesRegex(server.ServerError, "still observable"):
                    server.reconcile(orph, "ended", expected_reservation=group["reservation_sha256"])
            self.assertTrue(server._endpoints_reserved(orecord))
        finally:
            server._release_endpoints(orecord)

        # 6. macOS KERN_PROCARGS2 ignores argv and space-split unrelated env values, matches true envp only.
        if sys.platform == "darwin":
            gen_tok = f"e3tok-{secrets.token_hex(8)}"
            p_argv = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)", "", f"{server._LAUNCH_ENV}={gen_tok}"],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")},
            )
            p_other = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "NOTE": f"saw {server._LAUNCH_ENV}={gen_tok} stop"},
            )
            p_real = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), server._LAUNCH_ENV: gen_tok},
            )
            try:
                time.sleep(0.15)
                self.assertFalse(server._carries_launch(p_argv.pid, gen_tok))
                self.assertFalse(server._carries_launch(p_other.pid, gen_tok))
                self.assertTrue(server._carries_launch(p_real.pid, gen_tok))
                self.assertEqual(server._launch_token_carriers(gen_tok, strict=True), [p_real.pid])
            finally:
                for proc in (p_argv, p_other, p_real):
                    proc.kill()
                    proc.wait()

        # 7. REAPING refcount retains guard across overlapping waits and blocks signal_unreaped_group/child_exited.
        class DummyProc:
            pid = 42424
            returncode = None
            def poll(self):
                raise AssertionError("poll must not run while REAPING")
        dp = DummyProc()
        server._REAPING[id(dp)] = 2
        try:
            self.assertFalse(server._signal_unreaped_group(dp, signal.SIGKILL))
            self.assertFalse(server._child_exited(dp))
        finally:
            server._REAPING.pop(id(dp), None)

        # 8. --archive escapes lone surrogates and cold-cache install normalizes OSError to ServerError.
        with self.assertRaises(server.ServerError) as ctx:
            server._verify_explicit_archive(Path("/tmp/bad-\ud800.tar.gz"), "0" * 64, "a.tar.gz")
        str(ctx.exception).encode("utf-8")
        cold_cache = (Path(self.tmp.name) / "cold-cache").resolve()
        with patch.dict(os.environ, {"XDG_CACHE_HOME": str(cold_cache)}), \
                patch.object(server.shutil, "copyfile", side_effect=OSError(errno.EIO, "read error")):
            with self.assertRaisesRegex(server.ServerError, "cannot read --archive"):
                server.install(self.archive)
        cold_cache_dl = (Path(self.tmp.name) / "cold-cache-dl").resolve()
        def fake_gh(cmd, **kwargs):
            out_dir = Path(cmd[cmd.index("--dir") + 1])
            pat = cmd[cmd.index("--pattern") + 1]
            (out_dir / pat).write_bytes(b"x")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with patch.dict(os.environ, {"XDG_CACHE_HOME": str(cold_cache_dl)}), \
                patch.object(server.shutil, "which", return_value="/usr/bin/gh"), \
                patch.object(server.subprocess, "run", side_effect=fake_gh), \
                patch.object(server.shutil, "copyfile", side_effect=OSError(errno.EIO, "read error")):
            with self.assertRaisesRegex(server.ServerError, "cannot read archive "):
                server.install(None)

        # 9. start_locked runs owned_launch_integrity before config mismatch rejection.
        bad_own = (Path(self.tmp.name) / "bad-owners-mismatch").resolve()
        bad_own.mkdir(mode=0o700)
        (bad_own / "store").mkdir(mode=0o700)
        (bad_own / "store" / "identity.json").write_text("{corrupt")
        ports_a = free_ports()
        ports_b = free_ports()
        st_own = {"pid": 4242, "version": "v0.0.0-other", "phase": "running", "data_dir": str(bad_own),
                  "binary": "/bin/catcafe", "log": str(bad_own / "server.log"), "provider_enabled": False,
                  "domain": domain.to_dict(), "generation": "g-own", "store_id": "e" * 32,
                  "ports": ports_a, "endpoint_directory": str(ep_dir)}
        server._atomic_json(bad_own / "server.json", st_own)
        with patch.object(server, "_persist_witness", side_effect=_persist_own("owned")), \
                patch.object(server, "_endpoints_reserved", return_value=True):
            with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                server._start_locked(bad_own, server.Ports.require(ports_b), None, 1, False)

        # 10. healthy() catches RecursionError; read_json_record() bounds deep JSON naming the file.
        deep_rec = bad_own / "deep.json"
        deep_rec.write_text('{"a":' * (server._MAX_RECORD_NESTING + 5) + "1" + "}" * (server._MAX_RECORD_NESTING + 5))
        with self.assertRaisesRegex(server.ServerError, "deep\\.json"):
            server._read_json_record(deep_rec)
        class FakeResp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): return b"{}"
        class FakeOpener:
            def open(self, url, timeout=2): return FakeResp()
        healthy_rec = _rec(bad_own, {**st_own, "version": server.VERSION})
        with patch.object(server, "_same_domain", return_value=True), \
                patch.object(server, "_endpoints_reserved", return_value=True), \
                patch.object(server, "build_opener", return_value=FakeOpener()) as bo, \
                patch.object(server.json, "loads", side_effect=RecursionError("deep")) as jl:
            self.assertFalse(server._healthy(healthy_rec))
        self.assertEqual(bo.call_count, 1)
        self.assertEqual(jl.call_count, 1)

    def test_epoch4_regressions(self):
        import ctypes
        import struct
        domain = server._observation_domain()
        ep_dir = server._endpoint_directory(domain)

        # Helper building a realistic pointer-aligned macOS KERN_PROCARGS2 payload.
        align = ctypes.sizeof(ctypes.c_void_p)
        def build_procargs2(exec_path, argv, envp):
            pad_len = ((len(exec_path) + 1 + align - 1) & ~(align - 1)) - len(exec_path)
            parts = [struct.pack("i", len(argv)), exec_path, b"\0" * pad_len]
            for a in argv:
                parts.extend((a, b"\0"))
            for e in envp:
                parts.extend((e, b"\0"))
            return b"".join(parts)

        # 1. darwin_process_environ retries short buffers (rc=0, out_size == buf_len) and fails closed under strict=True.
        good_payload = build_procargs2(b"/usr/bin/python3", [b"python3", b"-c", b"x"],
                                       [b"PATH=/usr/bin", b"CAT_CAFE_SKILL_GENERATION=tok1"])
        calls = {"n": 0}
        def fake_sysctl_retry(mib, mib_len, buf, size_ptr, newp, newlen):
            sz = ctypes.cast(size_ptr, ctypes.POINTER(ctypes.c_size_t))
            if buf is None:
                sz[0] = 64
                return 0
            calls["n"] += 1
            if calls["n"] <= 2:
                # XNU returns 0 with out_size == buf_len on undersized buffers.
                return 0
            raw_dst = (ctypes.c_char * len(good_payload)).from_address(ctypes.addressof(buf))
            raw_dst[:] = good_payload
            sz[0] = len(good_payload)
            return 0
        with patch.object(server, "_HOST_IS_DARWIN", True), \
                patch.object(server, "_darwin_sysctl", return_value=fake_sysctl_retry):
            got = server._darwin_process_environ(4242, strict=True)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(got, [b"PATH=/usr/bin", b"CAT_CAFE_SKILL_GENERATION=tok1"])

        for label, bad_payload, fill_full in (
            ("short-rc0", b"", True),
            ("too-small-size", b"\x01\x00", False),
            ("zero-filled-exec", struct.pack("i", 1) + b"\0" * 16, False),
            ("bad-alignment-pad", struct.pack("i", 1) + b"/bin/a\0X" + b"a\0E=1\0", False),
            ("truncated-argv", struct.pack("i", 2) + b"/bin/sh\0" + b"sh\0unterminated", False),
            ("truncated-envp", build_procargs2(b"/bin/sh", [b"sh"], [b"A=1"])[:-1], False),
        ):
            def make_bad(payload=bad_payload, full=fill_full):
                def _fn(mib, mib_len, buf, size_ptr, newp, newlen):
                    sz = ctypes.cast(size_ptr, ctypes.POINTER(ctypes.c_size_t))
                    if buf is None:
                        sz[0] = 2 if label == "too-small-size" else max(len(payload), 64)
                        return 0
                    if full:
                        return 0
                    if payload:
                        dst = (ctypes.c_char * len(payload)).from_address(ctypes.addressof(buf))
                        dst[:] = payload
                    sz[0] = len(payload)
                    return 0
                return _fn
            with self.subTest(case=label), \
                    patch.object(server, "_HOST_IS_DARWIN", True), \
                    patch.object(server, "_darwin_sysctl", return_value=make_bad()):
                self.assertIsNone(server._darwin_process_environ(4242, strict=False))
                with self.assertRaisesRegex(server.ServerError, "process inspection failed"):
                    server._darwin_process_environ(4242, strict=True)

        # 2. Pointer-aligned argv preserves empty argv[0] = "" and empty envp entries don't stop scanning.
        for extra_len in range(align):
            ep = b"/bin/" + b"x" * (1 + extra_len)
            payload = build_procargs2(ep, [b"", b"-c", b"pass"],
                                      [b"CAT_CAFE_SKILL_GENERATION=first", b"", b"AFTER=1"])
            def make_ok(p=payload):
                def _fn(mib, mib_len, buf, size_ptr, newp, newlen):
                    sz = ctypes.cast(size_ptr, ctypes.POINTER(ctypes.c_size_t))
                    if buf is None:
                        sz[0] = len(p)
                        return 0
                    dst = (ctypes.c_char * len(p)).from_address(ctypes.addressof(buf))
                    dst[:] = p
                    sz[0] = len(p)
                    return 0
                return _fn
            with self.subTest(mod=extra_len), \
                    patch.object(server, "_HOST_IS_DARWIN", True), \
                    patch.object(server, "_darwin_sysctl", return_value=make_ok()):
                self.assertEqual(server._darwin_process_environ(4242, strict=True),
                                 [b"CAT_CAFE_SKILL_GENERATION=first", b"AFTER=1"])
        if sys.platform == "darwin":
            tok = f"e4empty-{secrets.token_hex(8)}"
            proc = subprocess.Popen(
                ["", "-c", "import time; time.sleep(5)"],
                executable=sys.executable,
                env={server._LAUNCH_ENV: tok, "PATH": os.environ.get("PATH", "/usr/bin:/bin")},
            )
            try:
                time.sleep(0.15)
                self.assertTrue(server._carries_launch(proc.pid, tok, strict=True))
                self.assertEqual(server._launch_token_carriers(tok, strict=True), [proc.pid])
            finally:
                proc.kill()
                proc.wait()

        # 3. start_locked() cleanup refuses to mark live leader unsettled while REAPING suppresses signalling.
        reap_dir = (Path(self.tmp.name) / "reap-race").resolve()
        reap_dir.mkdir(mode=0o700)
        class LiveReapingProc:
            pid = 42429
            returncode = None
            def poll(self):
                raise AssertionError("poll must not run during REAPING")
        fake_proc = LiveReapingProc()
        server._REAPING[id(fake_proc)] = 1
        try:
            with patch.object(server.subprocess, "Popen", return_value=fake_proc), \
                    patch.object(server, "_grant_launch", return_value=False), \
                    patch.object(server, "_observe_identity", side_effect=server.ServerError("boom")), \
                    patch.object(server, "_retire_launch", side_effect=AssertionError("must not retire live leader")):
                with self.assertRaisesRegex(server.ServerError, "exit not established"):
                    server._start_locked(reap_dir, server.Ports.require(free_ports()), self.archive, 1, False)
            retained = server.read_state(reap_dir)
            self.assertIsNotNone(retained)
            self.assertIsNone(retained.unsettled)
            self.assertIs(server._LAUNCHED.get(fake_proc.pid), fake_proc)
            server._release_endpoints(retained)
        finally:
            server._REAPING.pop(id(fake_proc), None)
            server._LAUNCHED.pop(fake_proc.pid, None)

        # 4 & 5. release_endpoints honors admission_timeout; stop/reconcile propagate Busy without stray archives;
        # reconcile --expected-record leaves zero .reconciled-* files on damaged owners.json or busy lock.
        rec_dir = (Path(self.tmp.name) / "rec-busy").resolve()
        rec_dir.mkdir(mode=0o700)
        rec_ports = free_ports()
        rec_state = {"pid": 999991, "version": server.VERSION, "binary": "/bin/catcafe",
                     "ports": rec_ports, "data_dir": str(rec_dir), "log": str(rec_dir / "server.log"),
                     "store_id": "f" * 32, "provider_enabled": False, "generation": "gen-rec-busy",
                     "domain": domain.to_dict(), "endpoint_directory": str(ep_dir), "phase": "running"}
        rec_obj = _rec(rec_dir, rec_state)
        _reserve_rec(rec_obj)
        server._atomic_json(rec_dir / "server.json", rec_state)
        rec_sha = rec_obj.record_sha256
        try:
            with server._locked(ep_dir / ".lock"):
                t0 = time.monotonic()
                with self.assertRaises(server.Busy):
                    server._release_endpoints(rec_obj, admission_timeout=0, busy_as_error=False)
                with self.assertRaises(server.ServerError) as cm_err:
                    server._release_endpoints(rec_obj, admission_timeout=0, busy_as_error=True)
                self.assertNotIsInstance(cm_err.exception, server.Busy)
                with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                        patch.object(server, "_live_members", return_value=[]), \
                        patch.object(server, "_launch_token_carriers", return_value=[]):
                    with self.assertRaises(server.Busy):
                        server.stop(rec_dir, admission_timeout=0)
                with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                        patch.object(server, "_carries_launch", return_value=False), \
                        patch.object(server, "_launch_token_carriers", return_value=[]):
                    with self.assertRaises(server.Busy):
                        server.reconcile(rec_dir, "ended", expected_record=rec_sha, admission_timeout=0)
                self.assertLess(time.monotonic() - t0, 5.0)
            self.assertEqual(list(rec_dir.glob("server.json.reconciled-*")), [])
            self.assertIsNotNone(server.read_state(rec_dir))
            owners_path = ep_dir / "owners.json"
            orig_owners = owners_path.read_bytes()
            try:
                owners_path.write_text("{corrupt")
                with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                        patch.object(server, "_carries_launch", return_value=False), \
                        patch.object(server, "_launch_token_carriers", return_value=[]):
                    with self.assertRaisesRegex(server.ServerError, "owners\\.json"):
                        server.reconcile(rec_dir, "ended", expected_record=rec_sha, admission_timeout=0)
                self.assertEqual(list(rec_dir.glob("server.json.reconciled-*")), [])
                self.assertIsNotNone(server.read_state(rec_dir))
            finally:
                owners_path.write_bytes(orig_owners)
        finally:
            server._release_endpoints(rec_obj)

        # 6. start_locked converts Busy -> ServerError after retiring a stopped predecessor, keeping fresh-dir Busy.
        fresh_dir = (Path(self.tmp.name) / "fresh-busy").resolve()
        fresh_dir.mkdir(mode=0o700)
        with patch.object(server, "install", side_effect=server.Busy("cache busy")):
            with self.assertRaises(server.Busy):
                server._start_locked(fresh_dir, server.Ports.require(free_ports()), self.archive, 1, False)
        for target_fn in ("install", "_reserve_endpoints"):
            pred_dir = (Path(self.tmp.name) / f"pred-busy-{target_fn}").resolve()
            pred_dir.mkdir(mode=0o700)
            pred_rec = {"pid": 999992, "phase": "running", "data_dir": str(pred_dir),
                        "domain": domain.to_dict(), "generation": f"g-{target_fn}"}
            server._atomic_json(pred_dir / "server.json", pred_rec)
            with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                    patch.object(server, "_retire_launch", return_value={}), \
                    patch.object(server, target_fn, side_effect=server.Busy("lock busy")):
                with self.assertRaises(server.ServerError) as cm_pred:
                    server._start_locked(pred_dir, server.Ports.require(free_ports()), self.archive, 1, False)
                self.assertNotIsInstance(cm_pred.exception, server.Busy)

        # 7. read_json_record names the file path on post-open fd OSError (fstat / dup / read).
        io_rec = fresh_dir / "fderr.json"
        io_rec.write_text("{}")
        with patch.object(server.os, "fstat", side_effect=OSError(errno.EIO, "fstat failed")):
            with self.assertRaisesRegex(server.ServerError, "fderr\\.json"):
                server._read_json_record(io_rec)
        with patch.object(server.os, "dup", side_effect=OSError(errno.EMFILE, "too many files")):
            with self.assertRaisesRegex(server.ServerError, "fderr\\.json"):
                server._read_json_record(io_rec)
        class FailingReader:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): raise OSError(errno.EIO, "read failed")
        def bad_fdopen(fd, *a, **kw):
            server.os.close(fd)
            return FailingReader()
        with patch.object(server.os, "fdopen", side_effect=bad_fdopen):
            with self.assertRaisesRegex(server.ServerError, "fderr\\.json"):
                server._read_json_record(io_rec)

        # 8. Single-owner ReservingRecord sum variant: unsettled beats reserving; malformed reserving is checked;
        # unsettled without generation remains unsettled.
        valid_reserving_raw = {"phase": "reserving", "pid": None, "data_dir": str(fresh_dir),
                               "generation": "g-res", "store_id": "a" * 32,
                               "endpoint_directory": str(ep_dir), "ports": free_ports(),
                               "domain": domain.to_dict()}
        valid_reserving = _rec(fresh_dir, valid_reserving_raw)
        self.assertIsInstance(valid_reserving, server.ReservingRecord)
        both = valid_reserving.with_unsettled(reason="x", at="20261206T000000Z")
        self.assertNotIsInstance(both, server.ReservingRecord)
        self.assertEqual(server._ownership(both)[0], "stopped")
        self.assertFalse(server._settlement_status(both, kill=False)[0])
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_launch_token_carriers", return_value=[88888]):
            self.assertFalse(server._settlement_status(both, kill=True)[0])
        malformed_reserving = _rec(fresh_dir, {**valid_reserving_raw, "pid": 4242})
        self.assertNotIsInstance(malformed_reserving, server.ReservingRecord)
        self.assertEqual(server._ownership(malformed_reserving)[0], "unknown")
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", return_value=[4242]), \
                patch.object(server, "_carries_launch", return_value=False):
            self.assertFalse(server._settlement_status(malformed_reserving, kill=False)[0])
            self.assertFalse(server._settlement_status(malformed_reserving, kill=True)[0])
        with self.assertRaises(server.ServerError):
            _rec(fresh_dir, {"pid": None, "data_dir": str(fresh_dir), "generation": "",
                             "unsettled": {"reason": "x", "at": "20261206T000000Z"}})
        self.assertFalse(server._settlement_status(_rec(fresh_dir, {
            "pid": None, "data_dir": str(fresh_dir), "unsettled": {"reason": "x", "at": "20261206T000000Z"},
        }), kill=True)[0])

        # 9. ServerError and Busy sanitize lone UTF-16 surrogates.
        for exc_cls in (server.ServerError, server.Busy):
            err = exc_cls("bad \ud800 segment")
            self.assertEqual(str(err), "bad \\ud800 segment")
            str(err).encode("utf-8")

    def test_epoch5_regressions(self):
        # 1. read_json_record wraps open-time OSError and UnicodeEncodeError as ServerError naming file.
        missing = self.data / "absent.json"
        self.assertIsNone(server._read_json_record(missing))
        target = self.data / "owners.json"
        for exc in (
            PermissionError(errno.EACCES, "Permission denied"),
            OSError(errno.ELOOP, "Too many levels of symbolic links"),
            NotADirectoryError(errno.ENOTDIR, "Not a directory"),
            OSError(errno.EIO, "I/O error"),
        ):
            with patch.object(server.os, "open", side_effect=exc):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(target))):
                    server._read_json_record(target)
        surrogate_path = Path("/nonexistent/\ud800/server.json")
        with self.assertRaisesRegex(server.ServerError, r"\\ud800/server\.json") as cm_sur:
            server._read_json_record(surrogate_path)
        str(cm_sur.exception).encode("utf-8")
        # Real dangling symlink fails closed with ServerError naming the symlink path.
        dangling = self.data / "dangling.json"
        dangling.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        dangling.parent.chmod(0o700)
        dangling.symlink_to(self.data / "nowhere")
        try:
            with self.assertRaisesRegex(server.ServerError, re.escape(str(dangling))):
                server._read_json_record(dangling)
        finally:
            dangling.unlink()

        # 2. reserve_endpoints validates owner/timeout before mkdir and wraps pre-write mkdir/.lock OSError,
        #    so start_locked unlinks transient phase='reserving' server.json without spurious cleanup error.
        domain = server._observation_domain()
        ep_dir = server._endpoint_directory(domain)
        bad_root = self.data.parent / "should-not-exist"
        bad_ep = bad_root / "endpoint-reservations" / domain.network_key()
        ports = free_ports()
        self.assertIsNone(server.ReservationOwner.from_record({"data_dir": str(self.data)}))
        self.assertFalse(bad_root.exists())
        valid_owner = server.ReservationOwner(str(self.data), "g1", "a" * 32)
        valid_ports = server.Ports.require(ports)
        with patch.object(Path, "mkdir", side_effect=AssertionError("must not call mkdir")):
            with self.assertRaisesRegex(server.ServerError, "admission timeout"):
                server._reserve_endpoints(bad_ep, valid_owner, valid_ports, admission_timeout=-1)
        self.assertFalse(bad_root.exists())
        # Pre-write owners.json ELOOP and .lock ELOOP both unlink reserving server.json cleanly.
        ep_dir.mkdir(parents=True, exist_ok=True)
        for bad_name in ("owners.json", ".lock"):
            bad_file = ep_dir / bad_name
            bad_file.unlink(missing_ok=True)
            bad_file.symlink_to(ep_dir / "missing-target")
            try:
                with self.assertRaises(server.ServerError) as cm_pre:
                    server.start(self.data, ports, self.archive)
                self.assertNotIn("launch cleanup failed", str(cm_pre.exception))
                self.assertIn(str(bad_file), str(cm_pre.exception))
                self.assertIsNone(server.read_state(self.data))
                self.assertEqual(server.status(self.data)["status"], "unrecorded")
            finally:
                bad_file.unlink(missing_ok=True)
        # Regular file occupying endpoint_directory also unlinks reserving server.json cleanly.
        if ep_dir.exists():
            shutil.rmtree(ep_dir)
        ep_dir.write_text("not a dir")
        try:
            with self.assertRaises(server.ServerError) as cm_dir:
                server.start(self.data, ports, self.archive)
            self.assertNotIn("launch cleanup failed", str(cm_dir.exception))
            self.assertIn(str(ep_dir), str(cm_dir.exception))
            self.assertIsNone(server.read_state(self.data))
        finally:
            ep_dir.unlink(missing_ok=True)
        # Write-phase atomic_json OSError remains unwrapped (so start_locked still runs release_endpoints).
        ep_dir.mkdir(parents=True, exist_ok=True)
        with patch.object(server, "_atomic_json", side_effect=OSError(errno.EIO, "sync failed")):
            with self.assertRaises(OSError):
                server._reserve_endpoints(ep_dir, valid_owner, valid_ports)

        # 3. store_identity() names the exact offending path when store, identity.json, or a member is a symlink.
        sym_dir = self.data.parent / "sym-store-case"
        sym_dir.mkdir()
        (sym_dir / "store").symlink_to(self.data.parent / "elsewhere")
        with self.assertRaisesRegex(server.ServerError, re.escape(str(sym_dir / "store"))):
            server._store_identity(sym_dir)
        (sym_dir / "store").unlink()
        (sym_dir / "store").mkdir()
        (sym_dir / "store" / "identity.json").symlink_to(self.data.parent / "other.json")
        with self.assertRaisesRegex(server.ServerError, re.escape(str(sym_dir / "store" / "identity.json"))):
            server._store_identity(sym_dir)
        (sym_dir / "store" / "identity.json").unlink()
        (sym_dir / "store" / "traces").symlink_to(self.data.parent / "other-traces")
        with self.assertRaisesRegex(server.ServerError, re.escape(str(sym_dir / "store" / "traces"))):
            server._store_identity(sym_dir, create=True)

        # 4. Unmarked records with valid pid but missing generation inspect domain and live_members;
        #    blank generation is rejected upfront by LaunchRecord.from_dict.
        with self.assertRaisesRegex(server.ServerError, "invalid lifecycle generation"):
            _rec(self.data, {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                             "generation": "   ", "phase": "running"})
        legacy = _rec(self.data, {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                                  "phase": "running"})
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", return_value=[4243]) as lm, \
                patch.object(server, "_signal_group", side_effect=AssertionError("must not signal")):
            self.assertFalse(server._settlement_status(legacy, kill=False)[0])
            self.assertFalse(server._settlement_status(legacy, kill=True)[0])
            self.assertGreaterEqual(lm.call_count, 2)
        with patch.object(server, "_in_process_domain", return_value=False):
            self.assertFalse(server._settlement_status(legacy, kill=False)[0])
            self.assertFalse(server._settlement_status(legacy, kill=True)[0])
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", side_effect=server.ServerError("ps failed")):
            self.assertFalse(server._settlement_status(legacy, kill=False)[0])
            self.assertFalse(server._settlement_status(legacy, kill=True)[0])
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", return_value=[]):
            self.assertTrue(server._settlement_status(legacy, kill=False)[0])
            self.assertTrue(server._settlement_status(legacy, kill=True)[0])

    def test_epoch6_regressions(self):
        # 1. Unmarked records without generation pass None (not _UNSET) to live_members(),
        #    leaving unrelated generation-tagged LAUNCHED handles unpolled and unevicted.
        domain = server._observation_domain()
        polled = []

        class TaggedHandle:
            pid = 4242
            returncode = None
            _cat_cafe_generation = "gen-other-launch"

            def poll(self):
                polled.append("polled")
                self.returncode = 0
                return 0

        legacy = _rec(self.data, {"pid": 4242, "data_dir": str(self.data),
                                  "domain": domain.to_dict(), "phase": "running"})
        with server._child_lock():
            prev = server._LAUNCHED.get(4242)
            server._LAUNCHED[4242] = TaggedHandle()
        try:
            def probe_only_kill(pid, sig):
                self.assertEqual(sig, 0)
                return None

            with patch.object(server, "_in_process_domain", return_value=True), \
                    patch.object(server, "_superseded", return_value=False), \
                    patch.object(server, "_group_members", return_value=[4242]), \
                    patch.object(server.os, "kill", side_effect=probe_only_kill):
                with patch.object(server, "_live_members", return_value=[4242]) as lm_spy:
                    self.assertFalse(server._settlement_status(legacy, kill=False)[0])
                    self.assertFalse(server._settlement_status(legacy, kill=True)[0])
                    self.assertEqual(lm_spy.call_args_list, [((4242, None), {}), ((4242, None), {})])
                with patch.object(server, "_linux_stat", return_value={"state": "S", "pgid": 4242, "start_ticks": "1"}), \
                        patch.object(server, "_ps", return_value=subprocess.CompletedProcess(["ps"], 0, "S\n", "")):
                    self.assertFalse(server._settlement_status(legacy, kill=False)[0])
                    self.assertFalse(server._settlement_status(legacy, kill=True)[0])
            self.assertEqual(polled, [])
            with server._child_lock():
                self.assertIn(4242, server._LAUNCHED)
        finally:
            with server._child_lock():
                if prev is None:
                    server._LAUNCHED.pop(4242, None)
                else:
                    server._LAUNCHED[4242] = prev

        # 2. reconcile --expected-record runs launch_token_carriers(gen, strict=True) even when
        #    in_process_domain() is False (pid_ns/net_ns mismatch or missing domain), without
        #    inspecting foreign numeric PIDs.
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        child_dom = server.LinuxDomain("b1", "pid:[100]", "net:[200]")
        ports = free_ports()
        ep_linux = server._endpoint_directory(child_dom)
        for label, cur_dom, rec_dom in (
            ("parent_pid_ns", server.LinuxDomain("b1", "pid:[1]", "net:[200]"), child_dom),
            ("other_net_ns", server.LinuxDomain("b1", "pid:[100]", "net:[999]"), child_dom),
            ("missing_domain", child_dom, None),
        ):
            rec = {"pid": 4242, "phase": "running", "data_dir": str(self.data),
                   "ports": ports, "generation": f"gen-{label}", "store_id": "a" * 32,
                   "endpoint_directory": str(ep_linux)}
            if rec_dom is not None:
                rec["domain"] = rec_dom.to_dict()
            server._atomic_json(self.data / "server.json", rec)
            reserve_rec = _rec(self.data, {**rec, "domain": child_dom.to_dict()})
            _reserve_rec(reserve_rec)
            try:
                with patch.object(server.sys, "platform", "linux"), \
                        patch.object(server, "_observation_domain", return_value=cur_dom), \
                        patch.object(server, "_recorded_process_running",
                                     side_effect=AssertionError("must not inspect foreign numeric PID")), \
                        patch.object(server, "_carries_launch",
                                     side_effect=AssertionError("must not inspect foreign numeric PID")), \
                        patch.object(server, "_launch_token_carriers", return_value=[9999]) as ltc:
                    with self.assertRaisesRegex(server.ServerError, "generation still observable"):
                        server.reconcile(self.data, "attempt while live",
                                         expected_record=server._record_digest(rec))
                    ltc.assert_called_once_with(f"gen-{label}", strict=True)
                self.assertIsNotNone(server.read_state(self.data))
                self.assertTrue(server._endpoints_reserved(reserve_rec))
                with patch.object(server.sys, "platform", "linux"), \
                        patch.object(server, "_observation_domain", return_value=cur_dom), \
                        patch.object(server, "_launch_token_carriers",
                                     side_effect=server.ServerError("process inspection failed")):
                    with self.assertRaisesRegex(server.ServerError, "process inspection failed"):
                        server.reconcile(self.data, "inspection broken",
                                         expected_record=server._record_digest(rec))
            finally:
                server._release_endpoints(reserve_rec)
                (self.data / "server.json").unlink(missing_ok=True)
        # Foreign record without generation still reconciles without scanning local token carriers.
        no_gen = {"pid": 4242, "phase": "running", "data_dir": str(self.data), "domain": child_dom.to_dict()}
        server._atomic_json(self.data / "server.json", no_gen)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_observation_domain", return_value=server.LinuxDomain("b1", "pid:[1]", "net:[200]")), \
                patch.object(server, "_launch_token_carriers",
                             side_effect=AssertionError("must not scan without generation")):
            done = server.reconcile(self.data, "no-gen foreign ended",
                                    expected_record=server._record_digest(no_gen))
            self.assertEqual(done["status"], "reconciled")

        # 3. Marked pre-reservation legacy records lacking generation re-examine live_members(pgid, None)
        #    and settle once empty (without signalling), while missing-pid or endpoint-bearing records stay unsettled.
        marked_legacy_raw = {"pid": 4242, "domain": domain.to_dict(), "data_dir": str(self.data), "phase": "running",
                             "unsettled": {"reason": "launch group not established ended", "at": "20261206T000000Z"}}
        marked_legacy = _rec(self.data, marked_legacy_raw)
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_signal_group", side_effect=AssertionError("must not signal")):
            with patch.object(server, "_live_members", return_value=[4243]) as lm_busy:
                self.assertFalse(server._settlement_status(marked_legacy, kill=True)[0])
                lm_busy.assert_called_once_with(4242, None)
            with patch.object(server, "_live_members", return_value=[]) as lm_done:
                self.assertTrue(server._settlement_status(marked_legacy, kill=True)[0])
                lm_done.assert_called_once_with(4242, None)
        marked_modern_damaged = _rec(self.data, {**marked_legacy_raw,
                                                 "endpoint_directory": str(server._endpoint_directory(domain))})
        with patch.object(server, "_live_members", side_effect=AssertionError("must stay unsettled")):
            self.assertFalse(server._settlement_status(marked_modern_damaged, kill=True)[0])
            self.assertFalse(server._settlement_status(_rec(self.data, {**marked_legacy_raw, "pid": None}), kill=True)[0])

    def test_epoch7_regressions(self):
        self.data.mkdir(mode=0o700, exist_ok=True)
        domain = server._observation_domain()
        key = domain.network_key()
        absent_ep = self.data.parent / "absent-state-root" / "endpoint-reservations" / key
        self.assertFalse(absent_ep.exists())
        record_path = self.data / "server.json"

        # 1. release_endpoints validates admission_timeout and reservation_owner even when endpoint_directory is absent,
        #    and stop() fails closed naming server.json without unlinking or marking damaged unmarked records.
        for label, bad_rec in (
            ("no_gen_unmarked", {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                                 "endpoint_directory": str(absent_ep), "phase": "running"}),
            ("no_store_unmarked", {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                                   "generation": "gen-ok", "endpoint_directory": str(absent_ep),
                                   "phase": "running"}),
            ("no_store_marked", {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                                 "generation": "gen-ok", "endpoint_directory": str(absent_ep),
                                 "phase": "running", "unsettled": {"reason": "x", "at": "t"}}),
        ):
            bad_obj = _rec(self.data, bad_rec)
            with self.subTest(variant=label):
                with self.assertRaisesRegex(server.ServerError, "invalid reservation identity"):
                    server._release_endpoints(bad_obj)
                with self.assertRaisesRegex(server.ServerError, "admission timeout"):
                    server._release_endpoints(bad_obj, admission_timeout=-1)
                server._atomic_json(record_path, bad_rec)
                with patch.object(server, "_ownership", side_effect=_own("stopped")), \
                        patch.object(server, "_live_members", return_value=[]), \
                        patch.object(server, "_launch_token_carriers", return_value=[]):
                    with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                        server.stop(self.data)
                self.assertEqual(server.read_state(self.data).to_raw_dict(), bad_rec)
        # Legacy record without endpoint_directory still rejects invalid admission_timeout.
        with self.assertRaisesRegex(server.ServerError, "admission timeout"):
            server._release_endpoints(_rec(self.data, {"pid": 4242, "data_dir": str(self.data)}),
                                      admission_timeout=-1)
        # Valid reserving/exited record with absent endpoint_directory still returns cleanly without mkdir.
        valid_absent = _rec(self.data, {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                                        "generation": "gen-ok", "store_id": "0" * 32,
                                        "endpoint_directory": str(absent_ep), "phase": "reserving"})
        self.assertIsNone(server._release_endpoints(valid_absent))
        self.assertFalse(absent_ep.exists())

        # 2. Unmarked endpoint_directory-bearing records lacking generation report unsettled in
        #    _settlement_status() and status().
        unmarked_modern_raw = {"pid": 4242, "data_dir": str(self.data), "domain": domain.to_dict(),
                               "endpoint_directory": str(absent_ep), "phase": "running"}
        unmarked_modern = _rec(self.data, unmarked_modern_raw)
        with patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_superseded", return_value=False), \
                patch.object(server, "_live_members", side_effect=AssertionError("must not claim settled")):
            self.assertFalse(server._settlement_status(unmarked_modern, kill=False)[0])
            self.assertFalse(server._settlement_status(unmarked_modern, kill=True)[0])
        server._atomic_json(record_path, unmarked_modern_raw)
        with patch.object(server, "_ownership", side_effect=_own("stopped")):
            st = server.status(self.data)
        self.assertEqual(st["status"], "stopped")
        self.assertEqual(st.get("launch_group"), "unsettled")
        record_path.unlink(missing_ok=True)

        # 3. reconcile --expected-record verifies Linux observation_domain (/proc PID namespace)
        #    before scanning launch_token_carriers when domain is missing, non-dict, or non-Linux.
        for label, bad_dom in (
            ("missing", None),
            ("list", ["bad"]),
            ("darwin", {"platform": "darwin"}),
        ):
            rec = {"pid": 4242, "data_dir": str(self.data), "generation": f"gen-{label}", "phase": "running"}
            if label != "missing":
                rec["domain"] = bad_dom
            server._atomic_json(record_path, rec)
            with self.subTest(domain=label), \
                    patch.object(server.sys, "platform", "linux"), \
                    patch.object(server, "_observation_domain",
                                 side_effect=server.ServerError("procfs does not describe this PID namespace")) as od, \
                    patch.object(server, "_launch_token_carriers",
                                 side_effect=AssertionError("must not scan foreign /proc")):
                with self.assertRaisesRegex(server.ServerError, "observation domain unavailable: procfs"):
                    server.reconcile(self.data, "foreign proc check",
                                     expected_record=server._record_digest(rec))
                od.assert_called_once()
            self.assertIsNotNone(server.read_state(self.data))
            record_path.unlink(missing_ok=True)

        # 4. parse_cli() does not misroute non-env syntax errors carrying literal "env" option values.
        for raw, expect_env in (
            (["reconcile", "--data-dir", "env", "--expected-record", "a", "--expected-reservation", "b"], False),
            (["start", "--data-dir", "env", "--timeout"], False),
            (["stop", "--data-dir", "env", "--admission-timeout"], False),
            (["env", "--timeout"], True),
            (["env", "--expected-record", "a", "--expected-reservation", "b"], True),
        ):
            with self.subTest(raw=raw):
                parsed = server.parse_cli(raw)
                self.assertIsInstance(parsed, server.ParseError)
                self.assertEqual(parsed.env_targeted, expect_env)
        for non_env in (
            ["reconcile", "--data-dir", "env", "--expected-record", "a", "--expected-reservation", "b"],
            ["start", "--data-dir", "env", "--timeout"],
        ):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    server.main(non_env)
            self.assertEqual(cm.exception.code, 2)
            self.assertEqual(out.getvalue(), "")
        for env_err in (
            ["env", "--timeout"],
            ["env", "--expected-record", "a", "--expected-reservation", "b"],
        ):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(server.main(env_err), 2)
            self.assertEqual(out.getvalue(), "false\n")


    def test_epoch8_regressions(self):
        # 1. Total pure single-owner parse_cli() handles store_true =value, unknown prefixes,
        #    --help/--he, invalid choices, and unknown pre-command flags without misrouting across env.
        for raw, expect_type, expect_env in (
            (["start", "--data-dir", "env", "--enable-providers=1"], server.ParseError, False),
            (["--enable=1", "start", "--data-dir", "env"], server.ParseError, False),
            (["reconcile", "--reason", "env", "--expected", "abc"], server.ParseError, False),
            (["reconcile", "--data-dir", "env", "--expected-r", "abc"], server.ParseError, False),
            (["start", "--data-dir", "env", "--otlp", "4317"], server.ParseError, False),
            (["start", "--data-dir", "env", "--a", "1"], server.ParseError, False),
            (["status", "--data-dir", "env", "--h"], server.ParseError, False),
            (["--h=1", "status", "--data-dir", "env"], server.ParseError, False),
            (["status", "--data-dir", "env", "--e"], server.ParseError, False),
            (["--enable-providers=1", "env"], server.ParseError, True),
            (["env", "--otlp", "4317"], server.ParseError, True),
            (["env", "--help"], server.HelpRequest, True),
            (["--help", "env"], server.HelpRequest, True),
            (["--he", "env", "status"], server.ParseError, True),
            (["--he", "status", "env"], server.ParseError, True),
            (["--he", "start", "--data-dir", "env"], server.ParseError, False),
            (["--datadir", "start", "env"], server.ParseError, True),
            (["-d", "status", "env"], server.ParseError, True),
            (["--data-dir", "env", "--help"], server.HelpRequest, False),
            (["bogus", "--data-dir", "env"], server.ParseError, False),
            (["--data-dir", "env", "--"], server.ParseError, False),
        ):
            with self.subTest(cmd_raw=raw):
                parsed = server.parse_cli(raw)
                self.assertIsInstance(parsed, expect_type)
                self.assertEqual(parsed.env_targeted, expect_env)

        for non_env_err in (
            ["start", "--data-dir", "env", "--enable-providers=1"],
            ["--enable=1", "start", "--data-dir", "env"],
            ["reconcile", "--reason", "env", "--expected", "abc"],
            ["start", "--data-dir", "env", "--otlp", "4317"],
            ["status", "--data-dir", "env", "--h"],
            ["--h=1", "status", "--data-dir", "env"],
            ["--he", "start", "--data-dir", "env"],
            ["bogus", "--data-dir", "env"],
            ["--data-dir", "env", "--"],
        ):
            with self.subTest(non_env_err=non_env_err):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        server.main(non_env_err)
                self.assertEqual(cm.exception.code, 2)
                self.assertEqual(out.getvalue(), "")

        for help_raw in (
            ["--data-dir", "env", "--help"],
            ["--data-dir", "env", "-h"],
        ):
            with self.subTest(help_raw=help_raw):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        server.main(help_raw)
                self.assertEqual(cm.exception.code, 0)
                self.assertIn("usage:", out.getvalue())

        for env_err in (
            ["--he", "env", "status"],
            ["--he", "status", "env"],
            ["--he", "env"],
            ["--datadir", "start", "env"],
            ["-d", "status", "env"],
            ["--enable-providers=1", "env"],
            ["env", "--otlp", "4317"],
            ["env", "--help"],
            ["--help", "env"],
            ["--data-dir", "env"],
            ["--timeout", "env"],
        ):
            with self.subTest(env_err=env_err):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(server.main(env_err), 2)
                self.assertEqual(out.getvalue(), "false\n")

        # 2. reserve_endpoints() forbids same-owner port accumulation and cross-owner generation reuse,
        #    while preserving idempotent re-reservation on identical ports.
        domain = server._observation_domain()
        ep = server._endpoint_directory(domain)
        p1 = free_ports()
        p2 = free_ports()
        while set(p2.values()) == set(p1.values()):
            p2 = free_ports()
        r1 = _rec(self.data, {"domain": domain.to_dict(), "endpoint_directory": str(ep), "data_dir": str(self.data),
                              "store_id": "a" * 32, "generation": "gen-e8-unique", "ports": p1})
        r_same_diff_ports = _rec(self.data, {**r1.to_raw_dict(), "ports": p2})
        other_e8 = self.data.parent / "other-e8"
        r_other_same_gen = _rec(other_e8, {"domain": domain.to_dict(), "endpoint_directory": str(ep),
                                           "data_dir": str(other_e8),
                                           "store_id": "b" * 32, "generation": "gen-e8-unique", "ports": p2})
        _reserve_rec(r1)
        try:
            _reserve_rec(r1)  # idempotent on exact same 4 ports
            with self.assertRaisesRegex(server.ServerError, "different ports"):
                _reserve_rec(r_same_diff_ports)
            with self.assertRaisesRegex(server.ServerError, "launch generation.*reserved by"):
                _reserve_rec(r_other_same_gen)
            self.assertEqual(len(server._endpoint_records(ep)), len(server.PORTS))
        finally:
            server._release_endpoints(r1)

        # 3. start() validates XDG_CACHE_HOME / XDG_STATE_HOME / target() / observation_domain()
        #    before creating a fresh data dir or retiring a stopped predecessor, without blocking
        #    idempotent re-start of an already-owned launch under ambient XDG changes.
        for env_var in ("XDG_STATE_HOME", "XDG_CACHE_HOME"):
            fresh = self.data.parent / f"fresh-bad-{env_var.lower()}"
            with patch.dict(os.environ, {env_var: "relative/path"}):
                with self.assertRaisesRegex(server.ServerError, f"{env_var} must be an absolute path"):
                    server.start(fresh, free_ports(), self.archive)
            self.assertFalse(fresh.exists())
        pred = self.data.parent / "pred-bad-xdg"
        pred.mkdir(mode=0o700)
        rec = {"pid": 999999, "phase": "running", "data_dir": str(pred.resolve()),
               "domain": domain.to_dict(), "generation": "gen-pred-e8", "store_id": "c" * 32,
               "ports": free_ports(), "endpoint_directory": str(ep), "version": server.VERSION}
        server._atomic_json(pred / "server.json", rec)
        with patch.dict(os.environ, {"XDG_STATE_HOME": "relative/state"}), \
                patch.object(server, "_persist_witness", side_effect=_persist_own("stopped")), \
                patch.object(server, "_retire_launch", side_effect=AssertionError("must not retire")), \
                patch.object(server, "install", side_effect=AssertionError("must not install")):
            with self.assertRaisesRegex(server.ServerError, "XDG_STATE_HOME must be an absolute path"):
                server.start(pred, free_ports(), self.archive)
        self.assertIsNotNone(server.read_state(pred))
        # Already-owned launch returns already_running even with invalid ambient XDG_STATE_HOME/XDG_CACHE_HOME.
        owned_ports = free_ports()
        started = server.start(self.data, owned_ports, self.archive)
        try:
            with patch.dict(os.environ, {"XDG_STATE_HOME": "relative/state",
                                         "XDG_CACHE_HOME": "relative/cache"}):
                again = server.start(self.data, owned_ports, self.archive)
            self.assertTrue(again["already_running"])
            self.assertEqual(again["store_id"], started["store_id"])
        finally:
            server.stop(self.data)

    def test_epoch9_regressions(self):
        # 1. Single-owner parse_cli() handles space-in-token rules, multi-char single-dash
        #    unknown options, actual exit-0 help outcomes, and mixed-arity/unknown consumed-env errors.
        for raw, expect_cmd in (
            (["--data-dir", "--foo bar", "status"], "status"),
            (["--data-dir", "--foo bar", "env"], "env"),
            (["--data-dir", "- ", "status"], "status"),
            (["--reason", "--foo bar", "--expected-record", "0" * 64, "reconcile"], "reconcile"),
        ):
            with self.subTest(cmd_raw=raw):
                parsed = server.parse_cli(raw)
                self.assertIsInstance(parsed, server.ParsedCommand)
                self.assertEqual(parsed.command, expect_cmd)
        for raw, expect_type, expect_env in (
            (["-foo bar", "env"], server.ParseError, False),
            (["-foo bar", "status"], server.ParseError, False),
            (["--unknown=a b", "status"], server.ParseError, False),
            (["-data-dir", "start", "env"], server.ParseError, True),
            (["-data-dir", "status", "env"], server.ParseError, True),
            (["-h", "status"], server.HelpRequest, False),
        ):
            with self.subTest(cmd_raw=raw):
                parsed = server.parse_cli(raw)
                self.assertIsInstance(parsed, expect_type)
                self.assertEqual(parsed.env_targeted, expect_env)

        for non_env_err in (
            ["--foo bar", "--data-dir", "env"],
            ["-foo bar", "--data-dir", "env"],
            ["--foo=bar baz", "--data-dir", "env"],
            ["-foo=bar baz", "--data-dir", "env"],
            ["-foo bar", "env"],
            ["--unknown=a b", "env"],
            ["--reason", "--foo bar", "reconcile", "env"],
            ["--reason", "- ", "reconcile", "env"],
            ["--data-dir", "env", "--"],
            ["status", "--timeout", "env"],
        ):
            with self.subTest(non_env_err=non_env_err):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        server.main(non_env_err)
                self.assertEqual(cm.exception.code, 2)
                self.assertEqual(out.getvalue(), "")

        for help_raw in (
            ["--data-dir", "env", "--help"],
            ["--data-dir", "env", "-h"],
            ["--data-dir", "env", "--unknown", "--help"],
        ):
            with self.subTest(help_raw=help_raw):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        server.main(help_raw)
                self.assertEqual(cm.exception.code, 0)
                self.assertIn("usage:", out.getvalue())

        # _StrictParser disables -h* short-option clustering across all Python versions:
        # -hx is an unknown option (routes through env_boundary -> false), while '-h ' has a space (positional).
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["--data-dir", "env", "-hx"]), 2)
        self.assertEqual(out.getvalue(), "false\n")
        out_sp = io.StringIO()
        with contextlib.redirect_stdout(out_sp), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm_sp:
                server.main(["--data-dir", "env", "-h "])
        self.assertEqual(cm_sp.exception.code, 2)
        self.assertEqual(out_sp.getvalue(), "")

        for env_err in (
            ["-data-dir", "/tmp/cat-cafe", "env"],
            ["-admission-timeout", "5", "env"],
            ["-timeout", "5", "env"],
            ["-vd", "/tmp/cat-cafe", "env"],
            ["-h", "-data-dir", "/tmp/cat-cafe", "env"],
            ["-data-dir", "status", "env"],
            ["-http-port", "8000", "env"],
            ["-health-port", "13133", "env"],
            ["--data-dir", "env", "--help=1"],
            ["--help=1", "--data-dir", "env"],
            ["--data-dir", "env", "--hel=1"],
            ["--data-dir", "env", "-h=1"],
            ["--data-dir", "env", "-h="],
            ["--timeout", "env", "--help"],
            ["--admission-timeout", "env", "--help"],
            ["--http-port", "env", "-h"],
            ["--help", "--admission-timeout", "env"],
            ["--timeout", "env", "--"],
            ["--admission-timeout", "env", "--"],
            ["--expected", "env", "--help"],
            ["--data-dir", "env", "--timeout", "bad", "--help"],
            ["--data-dir", "env", "--enable-providers=1", "--help"],
            ["--data-dir", "env", "--expected-record", "a", "--expected-reservation", "b", "--help"],
            ["--data-dir", "env", "--data-dir", "-h"],
            ["--data-dir", "env", "--admisson-timeout", "5"],
            ["--admisson-timeout", "5", "--data-dir", "env"],
            ["--he", "13133", "--data-dir", "env"],
            ["--e", "foo", "--data-dir", "env"],
            ["--data-dir", "env", "-x", "foo"],
            ["-x", "foo", "--data-dir", "env"],
        ):
            with self.subTest(env_err=env_err):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(server.main(env_err), 2)
                self.assertEqual(out.getvalue(), "false\n")

        # 2. valid_digest() requires exact built-in str.
        class EvilEqStr(str):
            def __eq__(self, other):
                return True
            def __ne__(self, other):
                return False

        self.assertTrue(server._valid_digest("0" * 64))
        self.assertFalse(server._valid_digest(EvilEqStr("0" * 64)))

        # 3. LaunchRecord.from_dict() and ReservationOwner.from_dict() reject non-dict and dict-subclass states.
        class DictSub(dict):
            pass

        for bad_state in (None, [], "bad", DictSub()):
            with self.assertRaises(server.ServerError):
                server.LaunchRecord.from_dict(self.data, bad_state)
            self.assertIsNone(server.ReservationOwner.from_dict(bad_state))

    def test_epoch10_regressions(self):
        from unittest import mock

        class EvilEqStr(str):
            def __eq__(self, other):
                return True
            def __ne__(self, other):
                return False
            def rstrip(self, chars=None):
                return self

        class GhostKey(str):
            def __eq__(self, other):
                return False
            def __ne__(self, other):
                return True
            def __hash__(self):
                return str.__hash__(self)

        class SelfStripStr(str):
            def strip(self, chars=None):
                return "nonblank"

        class FakeSplitLstart(str):
            def split(self, sep=None, maxsplit=-1):
                return ["Mon", "Jan", "1", "00:00:00", "2024"]

        class EvilFloat(float):
            def __lt__(self, other):
                return False
            def __le__(self, other):
                return True
            def __gt__(self, other):
                return True
            def __ge__(self, other):
                return True

        class DictSub(dict):
            pass

        # 1. CLI _command_candidates / main parity on ambiguous long prefixes,
        #    non-long-prefix -h clusters, and CPython 3.13+ single-dash '-=...' space tokens.
        for amb_raw in (
            ["--help", "--a", "env"],
            ["-h", "--a", "env"],
            ["--help", "--expected", "env"],
            ["-h", "--expected", "env"],
            ["--a", "env", "--"],
            ["--expected", "env", "--"],
        ):
            with self.subTest(amb_raw=amb_raw):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(server.main(amb_raw), 2)
                self.assertEqual(out.getvalue(), "false\n")

        # With allow_abbrev=False, "--a" is an unknown flag so "--a env status" routes through
        # env_boundary(); an exact numeric flag before "env status" stays outside env_boundary().
        out_amb = io.StringIO()
        with contextlib.redirect_stdout(out_amb), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["--a", "env", "status"]), 2)
        self.assertEqual(out_amb.getvalue(), "false\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                server.main(["--timeout", "env", "status"])
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(out.getvalue(), "")

        # With single-owner parse_cli, unknown single-dash -hx branches 0/1 like any other unknown flag,
        # while '-h ' and '-=a b' (space-bearing unknown tokens) are deterministic positionals on all Pythons.
        parsed_hx = server.parse_cli(["-hx", "status", "env"])
        self.assertIsInstance(parsed_hx, server.ParseError)
        self.assertTrue(parsed_hx.env_targeted)
        out_hx = io.StringIO()
        with contextlib.redirect_stdout(out_hx), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["-hx", "status", "env"]), 2)
        self.assertEqual(out_hx.getvalue(), "false\n")
        parsed_hsp = server.parse_cli(["-h ", "status", "env"])
        self.assertIsInstance(parsed_hsp, server.ParseError)
        self.assertFalse(parsed_hsp.env_targeted)
        out_hsp = io.StringIO()
        with contextlib.redirect_stdout(out_hsp), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm_hsp:
                server.main(["-h ", "status", "env"])
        self.assertEqual(cm_hsp.exception.code, 2)
        self.assertEqual(out_hsp.getvalue(), "")

        # Single-dash '-=a b' containing spaces is deterministically a positional (non-option) across Py 3.10-3.14.
        for raw_eq, expect_code in ((["-=a b", "env"], 2), (["-h", "-=a b", "env"], 0),
                                    (["--data-dir", "env", "-=a b"], 2)):
            with self.subTest(raw_eq=raw_eq):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm_eq:
                        server.main(raw_eq)
                self.assertEqual(cm_eq.exception.code, expect_code)
                if expect_code == 2:
                    self.assertEqual(out.getvalue(), "")
        for raw_eq in (["-=a b", "env"], ["-=a b", "status"]):
            parsed_eq = server.parse_cli(raw_eq)
            self.assertIsInstance(parsed_eq, server.ParseError)
            self.assertFalse(parsed_eq.env_targeted)

        # 2. Reservation validators enforce exact built-in dict/str types, exact keys, and single read.
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            live_dom = server._observation_domain()
            ep_dir = td_path / "endpoint-reservations" / live_dom.network_key()
            ports_a = {"http": 43001, "otlp_grpc": 43002, "otlp_http": 43003, "health": 43004}
            victim_dir = td_path / "victim"
            victim = {
                "data_dir": str(victim_dir),
                "generation": "gen-victim",
                "store_id": "a" * 32,
                "domain": live_dom.to_dict(),
                "endpoint_directory": str(ep_dir),
                "ports": ports_a,
            }
            victim_rec = _rec(victim_dir, victim)
            _reserve_rec(victim_rec)
            impostor = {
                **victim,
                "data_dir": EvilEqStr(str(td_path / "attacker")),
                "generation": EvilEqStr("gen-atk"),
                "store_id": EvilEqStr("b" * 32),
            }
            self.assertIsNone(server.ReservationOwner.from_dict({k: impostor[k] for k in ("data_dir", "generation", "store_id")}))
            self.assertIsNone(server.Ports.from_mapping(DictSub(ports_a)))
            with self.assertRaises(server.ServerError):
                server.LaunchRecord.from_dict(victim_dir, impostor)
            ghost_state = {GhostKey("endpoint_directory"): str(ep_dir), "data_dir": victim["data_dir"]}
            with self.assertRaises(server.ServerError):
                server.LaunchRecord.from_dict(victim_dir, ghost_state)
            self.assertTrue(server._endpoints_reserved(victim_rec))
            server._release_endpoints(victim_rec)
            self.assertFalse(server._endpoints_reserved(victim_rec))

        # 3. managed_source rejects non-str/subclass url and expected and multi-slash URLs.
        with tempfile.TemporaryDirectory() as td:
            data = Path(td).resolve()
            fake_state = _rec(data, {
                "pid": 4242,
                "phase": "running",
                "version": server.VERSION,
                "log": str(data / "server.log"),
                "binary": "/bin/catcafe",
                "provider_enabled": False,
                "domain": server._observation_domain().to_dict(),
                "data_dir": str(data),
                "store_id": "a" * 32,
                "ports": {"http": 43101, "otlp_grpc": 43102, "otlp_http": 43103, "health": 43104},
            })
            with (
                mock.patch.object(server, "read_state", return_value=fake_state),
                mock.patch.object(server, "_ours", return_value=True),
                mock.patch.object(server, "_owned_launch_integrity", return_value=(True, "a" * 32)),
            ):
                self.assertEqual(server._managed_source(data, "http://127.0.0.1:43101", "a" * 32, check_health=False), "a" * 32)
                self.assertEqual(server._managed_source(data, "http://127.0.0.1:43101/", "a" * 32, check_health=False), "a" * 32)
                for bad_url in (None, 123, "http://127.0.0.1:43101///", EvilEqStr("http://127.0.0.1:9999")):
                    with self.assertRaises(server.ServerError):
                        server._managed_source(data, bad_url, "a" * 32, check_health=False)
                for bad_exp in (123, EvilEqStr("b" * 32)):
                    with self.assertRaises(server.ServerError):
                        server._managed_source(data, "http://127.0.0.1:43101", bad_exp, check_health=False)

        # 4. reconcile rejects str-subclass whitespace and lone-surrogate reasons.
        for bad_reason in (SelfStripStr("   "), "\ud800", "bad \udcff"):
            with self.assertRaisesRegex(server.ServerError, "reconcile requires a reason"):
                server.reconcile("/tmp/unused", bad_reason, expected_record="0" * 64)

        # 5. LinuxGeneration.parse, DarwinStartKey.parse, _validate_timeout, ObservationDomain.parse, ProcessWitness.parse reject subclasses.
        self.assertIsNone(server.LinuxGeneration.parse(EvilEqStr("boot"), "1"))
        self.assertIsNone(server.LinuxGeneration.parse("boot", EvilEqStr("1")))
        self.assertIsNone(server.DarwinStartKey.parse(FakeSplitLstart("Mon Feb 31 00:00:00 2024")))
        with self.assertRaises(server.ServerError):
            server._validate_timeout(EvilFloat(-999.0), "timeout")
        self.assertIsNone(server.ObservationDomain.parse({"platform": EvilEqStr("other")}))
        with self.assertRaises(server.ServerError):
            server.LaunchRecord.from_dict(self.data, {"data_dir": str(self.data),
                                                      "domain": {"platform": EvilEqStr("other")}})
        ts = "Thu Jan  1 00:00:00 1970"
        self.assertIsNone(server.ProcessWitness.parse(
            {"pgid": True, "started": ts, "command": "/bin/c"},
            domain=server.DarwinDomain("boot-1"), pid=1,
        ))

    def test_epoch11_regressions(self):
        class StrSub(str):
            def strip(self, *args):
                return "nonblank"

        class DictSub(dict):
            pass

        class KeySub(str):
            pass

        class FlipPath:
            def __init__(self, values):
                self._values = list(values)
                self.calls = 0

            def __fspath__(self):
                self.calls += 1
                return self._values[min(self.calls - 1, len(self._values) - 1)]

        class BadPath:
            def __fspath__(self):
                return 123

        # 1. reconcile() verifies Linux observation_domain() when domain has platform=='linux' and non-str member.
        self.data.mkdir(mode=0o700)
        for bad_domain in (
            {"platform": "linux", "boot": None, "pid_ns": "p", "net_ns": "n"},
            {"platform": "linux", "boot": 123, "pid_ns": "p", "net_ns": "n"},
            {"platform": "linux", "boot": "b", "pid_ns": None, "net_ns": "n"},
            {"platform": "linux", "boot": "b", "pid_ns": "p", "net_ns": "n", "extra": True},
            {"platform": "linux", "boot": "", "pid_ns": "p", "net_ns": "n"},
        ):
            rec = {"pid": None, "phase": "starting", "data_dir": str(self.data),
                   "generation": "gen-e11", "domain": bad_domain}
            server._atomic_json(self.data / "server.json", rec)
            with (
                patch.object(server.sys, "platform", "linux"),
                patch.object(server, "_observation_domain",
                             side_effect=server.ServerError("foreign procfs")) as od,
                patch.object(server, "_launch_token_carriers",
                             side_effect=AssertionError("must not scan foreign procfs")),
            ):
                with self.assertRaisesRegex(server.ServerError, "observation domain unavailable"):
                    server.reconcile(self.data, "verified dead",
                                     expected_record=server._record_digest(rec))
                od.assert_called_once()
        (self.data / "server.json").unlink(missing_ok=True)

        # 2. Linux process_liveness() treats multi-threaded zombie leader (num_threads > 1) as running.
        mt_stat = b"4242 (catcafe) Z 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 2 0 12345 0 0\n"
        st_stat = b"4242 (catcafe) Z 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 12345 0 0\n"
        neg_stat = b"4242 (catcafe) Z 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 -1 0 12345 0 0\n"
        with patch.object(server.Path, "read_bytes", return_value=mt_stat):
            self.assertEqual(server._linux_stat(4242)["num_threads"], 2)
        with patch.object(server.Path, "read_bytes", return_value=neg_stat):
            with self.assertRaises(ValueError):
                server._linux_stat(4242)
        with patch.object(server.sys, "platform", "linux"), patch.object(server, "_alive", return_value=True):
            with patch.object(server.Path, "read_bytes", return_value=mt_stat):
                self.assertEqual(server._process_liveness(4242), "running")
            with patch.object(server.Path, "read_bytes", return_value=st_stat):
                self.assertEqual(server._process_liveness(4242), "stopped")
            with patch.object(server, "_linux_stat",
                              return_value={"state": "Z", "pgid": 4242, "start_ticks": "12345"}):
                self.assertEqual(server._process_liveness(4242), "unknown")

        # 3. ObservationDomain.parse() and LaunchRecord.from_dict() reject untyped/non-str/blank domains
        #    and darwin+pid_ns aliasing, while Linux network_key() ignores pid_ns.
        self.assertEqual(
            server.LinuxDomain("b", "p1", "n").network_key(),
            server.LinuxDomain("b", "p2", "n").network_key(),
        )
        for bad_dom in ({}, {"platform": 1}, {"platform": "   "}, {"platform": "darwin", "pid_ns": "p"},
                        {"platform": "darwin", "pid_ns": None}, {"platform": "linux", "pid_ns": None}):
            self.assertIsNone(server.ObservationDomain.parse(bad_dom), repr(bad_dom))
            ep = str(self.data / "endpoint-reservations" / server.DarwinDomain("boot-1").network_key())
            rec_bad = _rec(self.data, {"data_dir": str(self.data), "domain": bad_dom, "endpoint_directory": ep,
                                       "generation": "g", "store_id": "a" * 32})
            self.assertIsNone(rec_bad.domain)
            self.assertIsNone(rec_bad.reservation_target)
            with self.assertRaisesRegex(server.ServerError, "invalid reservation identity"):
                server._release_endpoints(rec_bad)

        # 4. _exact_dict(), ReservationOwner.from_dict(), and ObservationDomain.parse() reject paired UTF-16 surrogates
        #    while preserving lone POSIX surrogateescape low surrogates.
        self.assertFalse(server._exact_dict({"\ud800\udc00": 1}))
        self.assertTrue(server._exact_dict({"ok": 1}))
        base_owner = {"data_dir": str(self.data), "generation": "gen-1", "store_id": "a" * 32}
        self.assertIsNotNone(server.ReservationOwner.from_dict(base_owner))
        self.assertIsNone(server.ReservationOwner.from_dict({**base_owner, "generation": "\ud800\udc00"}))
        self.assertIsNone(server.ReservationOwner.from_dict({**base_owner, "data_dir": "/tmp/\ud800\udc00"}))
        self.assertIsNotNone(server.ReservationOwner.from_dict({**base_owner, "data_dir": "/tmp/\udcff"}))
        self.assertIsNone(server.ObservationDomain.parse(
            {"platform": "linux", "boot": "\ud800\udc00", "pid_ns": "p1", "net_ns": "n1"}
        ))

        # 5. nonblank_path() calls os.fspath() once, requires exact str, wraps TypeError, and returns snapshot.
        fp = FlipPath(["/tmp/first", "   ", "/tmp/evil\x00"])
        self.assertEqual(server._nonblank_path(fp, "--data-dir"), "/tmp/first")
        self.assertEqual(fp.calls, 1)
        fp_dir = FlipPath([str(self.data), "/tmp/other"])
        self.assertEqual(server._canonical_data_dir(fp_dir), self.data.resolve())
        self.assertEqual(fp_dir.calls, 1)
        fp_arch = FlipPath(["/tmp/arch.tar.gz", "/tmp/other.tar.gz"])
        self.assertEqual(server._resolve_explicit_archive(fp_arch), Path("/tmp/arch.tar.gz"))
        self.assertEqual(fp_arch.calls, 1)
        for bad_path in (StrSub("   "), StrSub("/tmp/ok"), BadPath(), 123, b"/tmp/bytes"):
            with self.assertRaises(server.ServerError):
                server._nonblank_path(bad_path, "--archive")

        # 6. Single-boundary LaunchRecord.from_dict() rejects non-dict, dict-subclass, and key-subclass inputs.
        marked_sub = DictSub({"data_dir": str(self.data), "pid": None, "unsettled": {"reason": "x", "at": "t"}})
        marked_key = {KeySub("unsettled"): {"reason": "x", "at": "t"}, "data_dir": str(self.data), "pid": None}
        for bad_state in (None, "nope", [], marked_sub, marked_key):
            with self.assertRaises(server.ServerError):
                server.LaunchRecord.from_dict(self.data, bad_state)

    def test_epoch12_regressions(self):
        # 1. ObservationDomain.parse() requires exact platform keys and trimmed non-empty values.
        live_linux = {"platform": "linux", "boot": "boot-1", "pid_ns": "pid:[1]", "net_ns": "net:[2]"}
        live_linux_dom = server.ObservationDomain.parse(live_linux)
        self.assertEqual(live_linux_dom, server.LinuxDomain("boot-1", "pid:[1]", "net:[2]"))
        self.assertEqual(server.ObservationDomain.parse({"platform": "darwin", "boot": "boot-1"}),
                         server.DarwinDomain("boot-1"))
        for bad_dom in (
            {"platform": "linux", "boot": "boot-1", "net_ns": "net:[2]"},
            {"platform": "linux", "boot": "boot-1", "pid_ns": " pid:[1] ", "net_ns": "net:[2]"},
            {"platform": "linux", "boot": "boot-1", "pid_ns": "pid:[1]", "net_ns": "net:[2]", "extra": "x"},
            {"platform": "linux"},
            {"platform": "darwin", "extra": "x"},
            {"platform": "freebsd"},
        ):
            self.assertIsNone(server.ObservationDomain.parse(bad_dom), repr(bad_dom))
        # Incomplete Linux domain omitting pid_ns must NOT alias live owners.json on reconcile.
        self.data.mkdir(mode=0o700, exist_ok=True)
        ep_linux = server._endpoint_directory(live_linux_dom)
        live_state = {
            "pid": 4242, "phase": "running", "domain": live_linux,
            "data_dir": str(self.data), "generation": "gen-live", "store_id": "a" * 32,
            "endpoint_directory": str(ep_linux), "ports": free_ports(),
            "process": {"pgid": 4242, "boot": "boot-1", "start_ticks": "999"},
        }
        live_rec = _rec(self.data, live_state)
        _reserve_rec(live_rec)
        try:
            incomplete = {**live_state, "domain": {"platform": "linux", "boot": "boot-1", "net_ns": "net:[2]"}}
            server._atomic_json(self.data / "server.json", incomplete)
            with patch.object(server.sys, "platform", "linux"), \
                    patch.object(server, "_observation_domain", return_value=live_linux_dom), \
                    patch.object(server, "_launch_token_carriers", return_value=[]):
                rec = server.reconcile(self.data, "incomplete domain test",
                                       expected_record=server._record_digest(incomplete))
            self.assertEqual(rec["status"], "reconciled")
            self.assertTrue(rec["reservations_retained"])
            self.assertTrue(server._endpoints_reserved(live_rec))
        finally:
            server._release_endpoints(live_rec)

        # 2. emit() enforces UTF-8 byte identity on env exports, including latin-1, lossy error
        #    handlers, utf-8-sig BOM, and utf-16, and writes clean ASCII `false\n` fallback.
        sample_status = {
            "status": "running",
            "env": {
                "CAT_CAFE_URL": "http://127.0.0.1:8000",
                "CAT_CAFE_MANAGED_DATA": "/tmp/caf\u00e9/cat-cafe",
            },
        }
        for enc, errs in (
            ("iso8859-1", "strict"),
            ("ascii", "replace"),
            ("ascii", "ignore"),
            ("ascii", "backslashreplace"),
            ("utf-8-sig", "strict"),
            ("utf-16", "strict"),
        ):
            with self.subTest(enc=enc, errs=errs):
                raw_out = io.BytesIO()
                raw_err = io.BytesIO()
                out_w = io.TextIOWrapper(raw_out, encoding=enc, errors=errs)
                err_w = io.TextIOWrapper(raw_err, encoding=enc, errors="strict")
                with patch.object(server, "status", return_value=sample_status), \
                        contextlib.redirect_stdout(out_w), contextlib.redirect_stderr(err_w):
                    rc = server.main(["env", "--data-dir", str(self.data)])
                self.assertEqual(rc, 1)
                self.assertEqual(raw_out.getvalue(), b"false\n")
                self.assertTrue(raw_err.getvalue())
        # env_boundary error path on utf-8-sig also emits BOM-free ASCII `false\n`.
        raw_bom_out, raw_bom_err = io.BytesIO(), io.BytesIO()
        bom_out = io.TextIOWrapper(raw_bom_out, encoding="utf-8-sig", errors="strict")
        bom_err = io.TextIOWrapper(raw_bom_err, encoding="utf-8", errors="strict")
        with contextlib.redirect_stdout(bom_out), contextlib.redirect_stderr(bom_err):
            rc_help = server.main(["env", "--help"])
        self.assertEqual(rc_help, 2)
        self.assertEqual(raw_bom_out.getvalue(), b"false\n")

        # 3. build_parser() disables allow_abbrev so truncated --en* cannot opt into --enable-providers.
        for short_flag in ("--en", "--ena", "--enable", "--enable-provider"):
            with self.subTest(short_flag=short_flag), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    server.main(["start", short_flag])
                self.assertEqual(cm.exception.code, 2)

        # 4. env_boundary() catches flags invalidly consuming `env` even with trailing positionals.
        for raw_trail in (
            ["--help", "--timeout", "env", "extra"],
            ["-h", "--http-port", "env", "extra"],
            ["--help", "--admission-timeout", "env", "extra"],
            ["--help", "--timeout", "env", "--", "extra"],
            ["--timeout", "env", "extra"],
            ["--timeout", "env", "--", "extra"],
            ["--help", "--a", "env", "extra"],
            ["--a", "env", "extra"],
            ["-http-port", "--a", "env", "-1"],
            ["--data-dir", "env", "--hel"],
        ):
            with self.subTest(raw_trail=raw_trail):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(server.main(raw_trail), 2)
                self.assertEqual(out.getvalue(), "false\n")
        for raw_non_env in (
            ["status", "--timeout", "env", "extra"],
            ["bogus", "--timeout", "env", "extra"],
            ["--data-dir", "env", "foo"],
        ):
            with self.subTest(raw_non_env=raw_non_env):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        server.main(raw_non_env)
                self.assertEqual(cm.exception.code, 2)
                self.assertEqual(out.getvalue(), "")

        # 5. LaunchRecord.from_dict() enforces exact dict before touching __contains__ or on-disk files.
        class ContainsSpy(dict):
            called = False
            def __contains__(self, key):
                self.called = True
                return super().__contains__(key)
        sentinel = self.data / "server.json"
        sentinel.write_text('{"keep":1}', encoding="utf-8")
        try:
            spy = ContainsSpy({"data_dir": str(self.data), "endpoint_directory": "/tmp/x"})
            for bad_st in (None, 123, True, spy):
                with self.assertRaises(server.ServerError):
                    server.LaunchRecord.from_dict(self.data, bad_st)
            self.assertFalse(spy.called)
            self.assertTrue(sentinel.exists())
        finally:
            sentinel.unlink(missing_ok=True)

        # 6. ReservingRecord admission rejects bad endpoint_directory/domain.
        bad_res = _rec(self.data, {
            "phase": "reserving", "pid": None, "data_dir": str(self.data),
            "generation": "g-bad", "store_id": "a" * 32,
            "endpoint_directory": None, "ports": free_ports(),
            "domain": {"platform": "linux", "boot": "foreign"},
        })
        self.assertNotIsInstance(bad_res, server.ReservingRecord)
        self.assertFalse(server._settlement_status(bad_res, kill=False)[0])
        self.assertFalse(server._settlement_status(bad_res, kill=True)[0])

        # 7. Leading ./~ does not expand ~ or bypass HOME/absolute-XDG guards.
        with patch.object(server.os, "environ", {"HOME": "", "XDG_STATE_HOME": "./~/x"}):
            with self.assertRaises(server.ServerError):
                server._state_home()
        with patch.object(server.os, "environ", {"HOME": "/home/u", "XDG_STATE_HOME": "./~/x"}):
            with self.assertRaises(server.ServerError):
                server._state_home()
        with patch.object(server.os, "environ", {"HOME": ""}):
            self.assertEqual(server._canonical_data_dir("./~/x"), Path("./~/x").resolve())
            self.assertEqual(server._resolve_explicit_archive("./~/a.tar.gz"), Path.cwd() / "~" / "a.tar.gz")

        # 8. start() / start_locked() snapshot mutable ports dict into frozen Ports across blocking I/O.
        p_mut = free_ports()
        orig_http = p_mut["http"]
        captured_states = []
        def mutate_on_env(*args, **kwargs):
            p_mut["http"] = orig_http + 100
            return {}
        def stop_at_reserve(_ep, _owner, ports_obj, **kwargs):
            captured_states.append(ports_obj.to_dict())
            raise server.ServerError("stop probe")
        with patch.object(server, "install", return_value=Path("/bin/true")), \
                patch.object(server, "_local_environment", side_effect=mutate_on_env), \
                patch.object(server, "_reserve_endpoints", side_effect=stop_at_reserve):
            with self.assertRaisesRegex(server.ServerError, "stop probe"):
                server.start(self.data, p_mut)
        self.assertEqual(captured_states[0]["http"], orig_http)

        # 9 & 10. fsencode parity in token scanners (strict=True raises on non-fsencodeable) and owner check.
        self.assertEqual(server._launch_token_carriers("\ud800", strict=False), [])
        self.assertFalse(server._carries_launch(os.getpid(), "\ud800", strict=False))
        with self.assertRaises(server.ServerError):
            server._launch_token_carriers("\ud800", strict=True)
        with self.assertRaises(server.ServerError):
            server._carries_launch(os.getpid(), "\ud800", strict=True)
        tok_sur = server._launch_token_bytes("gen-\udcff", strict=True)
        self.assertEqual(tok_sur, os.fsencode(f"{server._LAUNCH_ENV}=gen-\udcff"))
        owner_ok = {"data_dir": "/tmp/\udcff", "generation": "gen-\udcff", "store_id": "a" * 32}
        self.assertIsNotNone(server.ReservationOwner.from_dict(owner_ok))
        for bad_sur in ("\ud800", "\udc00", "\udc7f"):
            self.assertIsNone(server.ReservationOwner.from_dict({**owner_ok, "data_dir": f"/tmp/{bad_sur}"}))
            self.assertIsNone(server.ReservationOwner.from_dict({**owner_ok, "generation": f"g-{bad_sur}"}))

        # 11. LinuxGeneration.parse, LaunchRecord.from_dict, and ProcessWitness.parse reject NUL/paired surrogates/bad domain.
        self.assertIsNone(server.LinuxGeneration.parse("b\x00c", "1"))
        self.assertIsNone(server.LinuxGeneration.parse("\ud800\udc00", "1"))
        bad_gen_state = {
            "pid": 4242, "data_dir": "/tmp/d",
            "domain": {"platform": "linux", "boot": "b", "pid_ns": None, "net_ns": "n"},
            "process": {"pgid": 4242, "boot": "b", "start_ticks": "1", "exe": "/bin/x", "cwd": "/tmp/d", "command": ["/bin/x"]},
        }
        bad_gen_rec = _rec("/tmp/d", bad_gen_state)
        self.assertIsInstance(bad_gen_rec, server.LegacyIncompleteRecord)
        self.assertIsNone(bad_gen_rec.domain)
        self.assertIsNone(bad_gen_rec.observable_generation)
        self.assertIsNone(server.ProcessWitness.parse(
            {"pgid": 4242, "started": "Thu Jan  1 00:00:00 1970", "command": "/bin/\ud800\udc00"},
            domain=server.DarwinDomain("boot-1"), pid=4242,
        ))
        self.assertIsNone(server.ProcessWitness.parse(
            {"pgid": 4242, "started": "Thu Jan  1 00:00:00 1970", "command": "/bin/a\x00b"},
            domain=server.DarwinDomain("boot-1"), pid=4242,
        ))

    def test_epoch13_regressions(self):
        # 1. read_state() rejects NUL and non-surrogateescape lone surrogates naming server.json,
        #    while preserving valid surrogateescape (U+DC80..U+DCFF) and valid UTF-8 tokens.
        for bad_gen in ("gen\x00bad", " \x00 ", "gen\ud800", "gen\udc00", "gen\udc7f", "gen\udd00"):
            d = (Path(self.tmp.name) / f"badgen-{abs(hash(bad_gen))}").resolve()
            d.mkdir(parents=True, exist_ok=True, mode=0o700)
            (d / "server.json").write_text(json.dumps({"data_dir": str(d), "generation": bad_gen}), encoding="utf-8")
            with self.assertRaisesRegex(server.ServerError, "server\\.json"):
                server.read_state(d)
        self.assertTrue(server._valid_generation("gen-\udcff"))
        self.assertTrue(server._valid_generation("gen-caf\u00e9"))
        self.assertFalse(server._valid_generation("   "))
        self.assertIsNone(server._launch_token_bytes("   ", strict=False))
        with self.assertRaises(server.ServerError):
            server._launch_token_bytes("   ", strict=True)

        # 2. ReservationOwner.from_dict() rejects syntactically non-canonical absolute data_dir spellings.
        base_owner = {"data_dir": "/tmp/foo", "generation": "gen-1", "store_id": "a" * 32}
        self.assertIsNotNone(server.ReservationOwner.from_dict(base_owner))
        for non_canon in ("/tmp/foo/", "/tmp//foo", "/tmp/./foo", "/tmp/a/../foo", "//tmp/foo", "///tmp/foo", "/tmp/foo/.."):
            with self.subTest(non_canon=non_canon):
                self.assertIsNone(server.ReservationOwner.from_dict({**base_owner, "data_dir": non_canon}))

        # 3. Unified settlement fails closed on non-reserving PID-less/malformed records;
        #    start_locked() pre-spawn cleanup releases endpoints and deletes server.json cleanly.
        dom = server._observation_domain()
        ep_dir = str(server._endpoint_directory(dom))
        for phase in ("starting", "running", "stopping", "bogus", None):
            rec = {"data_dir": str(self.data), "generation": "gen-live", "store_id": "a" * 32,
                   "domain": dom.to_dict(), "endpoint_directory": ep_dir, "ports": free_ports(), "pid": None}
            if phase is not None:
                rec["phase"] = phase
            rec_obj = _rec(self.data, rec)
            self.assertFalse(server._settlement_status(rec_obj, kill=False)[0])
            self.assertFalse(server._settlement_status(rec_obj, kill=True)[0])
        for bad_pid in ("4242", 1, -5, True):
            rec_obj = _rec(self.data, {"data_dir": str(self.data), "phase": "running", "pid": bad_pid,
                                       "generation": "gen-live", "domain": dom.to_dict()})
            self.assertFalse(server._settlement_status(rec_obj, kill=False)[0])
            self.assertFalse(server._settlement_status(rec_obj, kill=True)[0])
        pre_dir = (Path(self.tmp.name) / "prespawn-fail").resolve()
        pre_dir.mkdir(mode=0o700)
        with patch.object(server, "install", return_value=Path("/bin/true")), \
                patch.object(server, "_port_free", return_value=True), \
                patch.object(server.subprocess, "Popen", side_effect=OSError("exec failed")):
            with self.assertRaisesRegex(OSError, "exec failed"):
                server.start(pre_dir, free_ports())
        self.assertIsNone(server.read_state(pre_dir))
        self.assertEqual(server.reservations()["reservations"], [])

        # 4. LinuxGeneration & LinuxWitness enforce strict generation/cwd admission and generation identity equality.
        ldom = server.LinuxDomain("b1", "p1", "n1")
        self.assertIsNone(server.LinuxGeneration.from_dict({}))
        self.assertIsNone(server.LinuxGeneration.from_dict({"boot": "b1", "start_ticks": "001"}))
        self.assertIsNone(server.LinuxGeneration.from_dict({"boot": "b\x00c", "start_ticks": "1"}))
        w1 = server.ProcessWitness.parse(
            {"pgid": 4242, "boot": "b1", "start_ticks": "1", "exe": "/a", "cwd": "/tmp/d", "command": ["/bin/c"]},
            domain=ldom, pid=4242, expected_cwd="/tmp/d",
        )
        w2 = server.ProcessWitness.parse(
            {"pgid": 4242, "boot": "b1", "start_ticks": "1", "exe": "/b", "cwd": "/tmp/d", "command": ["/bin/c"]},
            domain=ldom, pid=4242, expected_cwd="/tmp/d",
        )
        self.assertIsNotNone(w1)
        self.assertIsNotNone(w2)
        self.assertTrue(w1.same_identity_as(w2))
        for bad_cwd in ("", "   ", "relative/dir", "/tmp/dir/"):
            wit = {"pgid": 4242, "boot": "b1", "start_ticks": "1", "exe": "/bin/c",
                   "cwd": bad_cwd, "command": ["/bin/c"]}
            self.assertIsNone(server.ProcessWitness.parse(wit, domain=ldom, pid=4242, expected_cwd=bad_cwd))

        # 5. _StrictParser rejects -h* typos with exit 2; _StoreOnce rejects repeated value flags;
        #    per-branch _command_candidates() routes ambiguous env invocations to env_boundary().
        for non_env_err in (
            ["start", "-http-port", "9000"],
            ["start", "-http-port=9000"],
            ["start", "-health-port", "13134"],
            ["start", "-help"],
            ["stop", "-help"],
            ["status", "--data-dir", "/tmp/a", "--data-dir", "/tmp/b"],
            ["reconcile", "--expected-record", "0" * 64, "--expected-record", "1" * 64, "--reason", "r"],
            ["reconcile", "--expected-reservation", "0" * 64, "--expected-reservation", "1" * 64, "--reason", "r"],
            ["start", "--http-port", "8080", "--http-port", "8081"],
            ["stop", "--timeout", "1", "--timeout", "2"],
            ["status", "--admission-timeout", "1", "--admission-timeout", "2"],
            ["bogus", "--timeout", "env", "extra"],
            ["--timeout", "env", "--", "status"],
        ):
            with self.subTest(non_env_err=non_env_err):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        server.main(non_env_err)
                self.assertEqual(cm.exception.code, 2)
                self.assertEqual(out.getvalue(), "")

        for env_err in (
            ["--help", "-data-dir", "status", "--timeout", "env"],
            ["-data-dir", "status", "--timeout", "env"],
            ["--help", "--data-di", "status", "--timeout", "env", "extra"],
            ["--help", "--timeout", "env", "-data-dir", "status"],
            ["--help", "-http-port", "status", "--timeout", "env"],
            ["--data-dir", "env", "-http-port", "8000"],
            ["--data-dir", "env", "-help"],
            ["-http-prt", "9000", "env"],
            ["-home", "/tmp/d", "env"],
            ["-host", "127.0.0.1", "env"],
            ["--data-dir", "env", "-http-prt", "8000"],
            ["--data-dir", "env", "--data-dir", "other", "--help"],
            ["--timeout", "env", "--", "bogus"],
        ):
            with self.subTest(env_err=env_err):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(server.main(env_err), 2)
                self.assertEqual(out.getvalue(), "false\n")

    def test_managed_public_values_and_record_projections(self):
        path = server.CanonicalPath.parse_strict(str(self.data))
        self.assertEqual(path.as_path(), self.data)
        self.assertEqual(server.CanonicalPath.from_user_data_dir(None).as_path(), server._default_data_dir())
        self.assertEqual(server.status(None)["data_dir"], str(server._default_data_dir()))
        self.assertEqual(server.stop(None)["status"], "unrecorded")
        with self.assertRaisesRegex(server.ServerError, "no running"):
            server.env(None)
        with self.assertRaisesRegex(server.ServerError, "launch record unavailable"):
            server.reconcile(None, "retired", expected_record="a" * 64)
        with patch.object(server, "_start_locked", return_value={"status": "starting"}) as launch:
            self.assertEqual(server.start(None, server.PORTS)["status"], "starting")
        self.assertEqual(launch.call_args.args[0], server._default_data_dir())
        for key in ("http", "otlp_grpc", "otlp_http", "health"):
            self.assertEqual(getattr(server.parse_cli(["start"]), key + "_port"), server.PORTS[key])
        self.assertEqual(server.parse_cli(["start"]).admission_timeout, server.ADMISSION_TIMEOUT)
        self.assertIsNone(server.CanonicalPath.parse_strict("/tmp/./data"))
        self.assertEqual(server.Pid.parse(2).value, 2)
        for bad in (True, 1, 2**31):
            self.assertIsNone(server.Pid.parse(bad))
        self.assertEqual(server.HexDigest.parse("f" * 32, length=32).value, "f" * 32)
        self.assertIsNone(server.HexDigest.parse("F" * 64))
        token = server.GenerationToken.parse("g-\udcff")
        self.assertEqual(token.env_entry_bytes, b"CAT_CAFE_SKILL_GENERATION=g-\xff")
        self.assertIsNone(server.GenerationToken.parse("g-\ud800"))
        domain = server.LinuxDomain("boot", "pid", "net")
        key = server.LinuxGeneration("boot", "1")
        witness = server.LinuxWitness(2, key, None, str(self.data), ("/bin/c",))
        self.assertTrue(witness.same_identity_as(server.LinuxWitness(2, key, "image", str(self.data), ("/bin/c",))))
        self.assertIsNone(server.ProcessWitness.parse(witness.to_dict(), domain=domain, pid=2,
                                                      expected_cwd=str(self.data)))
        with self.assertRaises(ValueError):
            server.LinuxWitness(1, key, None, str(self.data), ("c",))
        with self.assertRaises(ValueError):
            server.DarwinWitness(1, server.DarwinStartKey.parse("Thu Jan  1 00:00:00 2026"), "/c")
        for bad in ("\ud800", "\udc7f", "\udd00"):
            with self.assertRaises(ValueError):
                server.ReservationOwner(str(self.data), "g", bad)
            self.assertIsNone(server.ObservationDomain.parse({"platform": "darwin", "boot": bad}))
            self.assertIsNone(server.LinuxGeneration.parse(bad, "1"))
        self.assertEqual(server.ReservationOwner(str(self.data), "g", "s\udcff").store_id, "s\udcff")

        ep = str(server._endpoint_directory(domain))
        raw = {"phase": "starting", "pid": None, "data_dir": str(self.data), "generation": "g",
               "endpoint_directory": ep, "domain": domain.to_dict(), "ports": dict(server.PORTS),
               "store_id": "store", "binary": "/bin/c", "log": "log", "version": "v",
               "unsettled": {"steps": ["first"]}}
        with patch.object(server.Ports, "from_mapping", wraps=server.Ports.from_mapping) as parse:
            record = server.LaunchRecord.from_dict(self.data, raw)
            self.assertIsInstance(record, server.StartingNoPidRecord)
            self.assertIs(record.metadata.ports, record.ports)
            self.assertIsNone(record.pid)
            self.assertEqual(parse.call_count, 1)
        with patch.object(server.Ports, "from_mapping", wraps=server.Ports.from_mapping) as parse:
            launched = server.LaunchRecord.from_dict(self.data, {**raw, "pid": 2})
            self.assertIsInstance(launched, server.LaunchedRecord)
            self.assertIs(launched.metadata.ports, launched.ports)
            parse.assert_called_once()
        self.assertIsInstance(record.unsettled, server.UnsettledMark)
        raw["unsettled"]["steps"].clear()
        self.assertEqual(record.unsettled.to_dict(), {"steps": ["first"]})
        for spelling in (ep + "/", ep.replace("/endpoint-", "/./endpoint-"), ep.replace("/endpoint-", "//endpoint-")):
            damaged = server.LaunchRecord.from_dict(self.data, {**raw, "endpoint_directory": spelling})
            self.assertIsInstance(damaged, server.LegacyIncompleteRecord)
            self.assertIsNone(damaged.reservation_target)

    def test_healthy_launch_does_not_wait_for_a_duplicate_bootstrap_socket(self):
        pair = socket.socketpair
        def inherited_pair():
            parent, child = pair()
            self.addCleanup(child.dup().close)
            return parent, child
        with patch.object(server.socket, "socketpair", side_effect=inherited_pair):
            result = server.start(self.data, free_ports(), self.archive, timeout=10)
        self.assertEqual(result["status"], "running")
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_matching_generation_in_ordinary_and_explicit_retirement(self):
        self.data.mkdir(mode=0o700)
        domain = server.LinuxDomain("boot", "pid", "net")
        raw = {"pid": 4242, "phase": "starting", "data_dir": str(self.data), "generation": "g",
               "domain": domain.to_dict(), "process": {"boot": "boot", "start_ticks": "2"}}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "_observation_domain", return_value=domain), \
                patch.object(server, "_linux_generation", return_value=server.LinuxGeneration("boot", "2")), \
                patch.object(server, "_observe_liveness", return_value="stopped"), \
                patch.object(server, "_live_members", return_value=[]), \
                patch.object(server, "_launch_token_carriers", return_value=[]):
            for item in (raw, {**raw, "unsettled": {}}):
                server._atomic_json(self.data / "server.json", item)
                record = server.read_state(self.data)
                self.assertEqual(server._ownership(record)[0], "stopped")
                with self.assertRaisesRegex(server.ServerError, "generation still observable"):
                    server.reconcile(self.data, "checked", expected_record=record.record_sha256)
                self.assertEqual(server.read_state(self.data).record_sha256, record.record_sha256)
            self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_install_binds_relative_archive_before_cache_admission(self):
        original_dir = Path.cwd()
        other = self.data.parent / "other"
        other.mkdir()
        acquire = server._locked
        @contextlib.contextmanager
        def change_dir(path, **kwargs):
            os.chdir(other)
            with acquire(path, **kwargs):
                yield
        try:
            os.chdir(self.archive.parent)
            with patch.object(server, "_locked", side_effect=change_dir):
                binary = server.install(self.archive.name)
            self.assertTrue(binary.is_file())
        finally:
            os.chdir(original_dir)

    def test_failed_start_wait_authority_and_exit_observation(self):
        held = SimpleNamespace(pid=4242, returncode=None, poll=lambda: None)
        with patch.object(signal, "getsignal", return_value=signal.SIG_DFL), \
                patch.object(server, "_signal_launch_member", return_value=False) as bound, \
                patch.object(server, "_signal_unreaped_group", return_value=True) as direct:
            self.assertFalse(server._signal_failed_start(held, None, signal.SIGTERM, False))
            direct.assert_not_called()
            bound.assert_called_once()
            self.assertTrue(server._signal_failed_start(held, None, signal.SIGTERM, True))
            direct.assert_called_once()
        held.returncode = 0
        with patch.object(signal, "getsignal", return_value=signal.SIG_IGN):
            msg = str(server._child_exit_error(held, self.data / "log"))
            self.assertIn("status unavailable", msg)
            self.assertNotIn("with status 0", msg)

        class Handle:
            poll = subprocess.Popen.poll
            pid = 4242
            returncode = None
        for result, message in ((0, "exited with status 0"), (5 << 8, "exited with status 5")):
            child = Handle()
            with patch.object(os, "waitpid", return_value=(child.pid, result)):
                server._poll_child(child)
            self.assertIn(message, str(server._child_exit_error(child, self.data / "log")))
        child = Handle()
        with patch.object(os, "waitpid", side_effect=ChildProcessError):
            server._poll_child(child)
        self.assertIn("status unavailable", str(server._child_exit_error(child, self.data / "log")))

    def test_public_api_surface(self):
        expected = {
            "VERSION", "PORTS", "ADMISSION_TIMEOUT", "ServerError", "Busy",
            "ParsedCommand", "HelpRequest", "ParseError", "parse_cli",
            "CanonicalPath", "GenerationToken", "HexDigest", "Pid", "UnsettledMark",
            "Ports", "ObservationDomain", "LinuxDomain", "DarwinDomain",
            "LinuxGeneration", "DarwinStartKey", "ProcessWitness", "LinuxWitness", "DarwinWitness",
            "ReservationOwner", "LaunchMetadata", "LaunchRecord",
            "ReservingRecord", "StartingNoPidRecord", "LaunchedRecord", "LegacyIncompleteRecord",
            "read_state", "install", "start", "stop", "status", "env",
            "reservations", "reconcile", "managed_access", "main",
        }
        self.assertEqual(set(server.__all__), expected)
        for name in expected:
            self.assertTrue(hasattr(server, name), name)
        leaked = [
            name for name, val in vars(server).items()
            if not name.startswith("_")
            and name not in expected
            and getattr(val, "__module__", None) == server.__name__
        ]
        self.assertEqual(leaked, [])


if __name__ == "__main__":
    unittest.main()
