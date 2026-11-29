"""Offline tests of the local server script, using a fake release archive."""
import contextlib
import fcntl
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
import socket
import subprocess
import threading
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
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
threading.Thread(target=serve, args=(os.environ["CAT_HEALTH_ENDPOINT"],), daemon=True).start()
serve(os.environ["CAT_HTTP_ENDPOINT"])
"""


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
        self.patches = [patch.dict(os.environ, {"XDG_CACHE_HOME": str(root / "cache")}),
                        patch.dict(server.ARCHIVES, {server.target(): digest})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        with contextlib.suppress(Exception):
            server.stop(self.data)
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_start_status_env_stop(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive, timeout=20)
        self.assertEqual(started["status"], "running")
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
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server.alive(started["pid"]))
        self.assertEqual(server.status(self.data)["status"], "stopped")
        self.assertTrue(server.port_free(ports["http"]))
        with contextlib.redirect_stdout(io.StringIO()):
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
        self.assertFalse(any(p.is_dir() for p in (server.cache_home() / server.VERSION).iterdir()))

    def test_busy_port_is_refused_before_starting(self):
        ports = free_ports()
        with socket.socket() as held:
            held.bind(("127.0.0.1", ports["http"]))
            with self.assertRaisesRegex(server.ServerError, f"http={ports['http']}"):
                server.start(self.data, ports, self.archive)
        self.assertIsNone(server.read_state(self.data))

    def test_stale_state_never_signals_another_process(self):
        self.data.mkdir()
        (self.data / "server.json").write_text(json.dumps({
            "pid": os.getpid(), "binary": "/nonexistent/catcafe", "ports": free_ports(),
            "version": server.VERSION, "data_dir": str(self.data), "log": "x"}))
        self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
        with patch.object(server, "signal_owned", side_effect=AssertionError("wrong process")):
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

    def test_storage_identity_survives_restart_not_replacement(self):
        ports = free_ports()
        a = server.start(self.data, ports, self.archive)
        server.stop(self.data)
        b = server.start(self.data, ports, self.archive)
        self.assertEqual(a["store_id"], b["store_id"])
        self.assertEqual(server.managed_source(self.data,b["url"],a["store_id"]),a["store_id"])
        server.stop(self.data)
        other = self.data.parent / "other"
        c = server.start(other, ports, self.archive)
        try:
            self.assertNotEqual(a["store_id"], c["store_id"])
            with self.assertRaisesRegex(server.ServerError,"storage identity changed"):
                server.managed_source(other,c["url"],a["store_id"])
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
        with patch.object(server, "healthy", return_value=False):
            with self.assertRaisesRegex(server.ServerError, "did not become healthy"):
                server.start(self.data, ports, self.archive, timeout=0.1)
        self.assertIsNone(server.read_state(self.data))
        self.assertTrue(server.port_free(ports["http"]))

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
        with patch.object(cat_cafe, "local_manager", return_value=server), \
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
        sent = []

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

        with patch.object(cat_cafe, "local_manager", return_value=server), \
                patch.object(cat_cafe.Client, "_request", side_effect=hold), \
                ThreadPoolExecutor(max_workers=3) as pool:
            first = pool.submit(client.request, "GET", "/a", {}, None)
            try:
                self.assertTrue(entered.wait(10))
                shutdown = pool.submit(server.stop, self.data)
                deadline = time.monotonic() + 10
                while not gate_held():
                    self.assertLess(time.monotonic(), deadline, "stop never reached the gate")
                    time.sleep(0.01)
                later = pool.submit(client.request, "GET", "/b", {}, None)
                time.sleep(0.3)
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
        self.data.mkdir()
        witness = {"pgid": 4242, "started": "Sun Nov 29 04:09:24 2026", "command": "catcafe",
                   "start_ticks": "33", "boot": "b1", "exe": "/x/catcafe", "cwd": str(self.data)}
        record = {"pid": 4242, "data_dir": str(self.data), "process": witness}
        # A clock step moves Linux ps lstart for the same process.
        stepped = {**witness, "started": "Sun Nov 29 05:09:23 2026"}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "process_identity", return_value=stepped):
            self.assertEqual(server.ownership(record), "owned")
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "process_identity", return_value=stepped):
            self.assertEqual(server.ownership(record), "unknown")

    def test_linux_reused_pid_is_an_established_exit(self):
        self.data.mkdir()
        witness = {"pgid": 4242, "started": "x", "command": "catcafe", "start_ticks": "33",
                   "boot": "b1", "exe": "/x/catcafe", "cwd": str(self.data)}
        record = {"pid": 4242, "data_dir": str(self.data), "process": witness}
        server.atomic_json(self.data / "server.json", record)
        other_boot = {**witness, "boot": "b2", "command": "unrelated"}
        other_start = {**witness, "start_ticks": "99", "command": "unrelated"}
        same_generation = {**witness, "command": "unrelated"}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "signal_owned") as signal_:
            for current in (other_boot, other_start):
                with patch.object(server, "process_identity", return_value=current):
                    self.assertEqual(server.ownership(record), "stopped")
            # The same generation running something else is not an exit.
            with patch.object(server, "process_identity", return_value=same_generation):
                self.assertEqual(server.ownership(record), "unknown")
            with patch.object(server, "process_identity", return_value=other_start):
                self.assertEqual(server.status(self.data)["status"], "stopped")
                self.assertEqual(server.stop(self.data)["status"], "stopped")
            signal_.assert_not_called()
        self.assertIsNone(server.read_state(self.data))
        # Without a clock-independent generation key the mismatch stays unknown.
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "process_identity", return_value=other_start):
            self.assertEqual(server.ownership(record), "unknown")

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
        self.data.mkdir()
        record = {"pid": os.getpid(), "data_dir": str(self.data)}
        server.atomic_json(self.data / "server.json", record)
        with patch.object(server, "alive", return_value=True), \
                patch.object(server.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], 1, "", "unavailable")), \
                patch.object(server, "signal_owned") as signal_:
            self.assertEqual(server.process_liveness(record["pid"]), "unknown")
            self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
            with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                server.stop(self.data)
            signal_.assert_not_called()
        self.assertEqual(server.read_state(self.data), record)

    def test_zombie_and_exit_during_identity_are_stopped_not_unknown(self):
        self.data.mkdir()
        record = {"pid": os.getpid(), "data_dir": str(self.data)}
        server.atomic_json(self.data / "server.json", record)
        with patch.object(server, "alive", return_value=True), \
                patch.object(server.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], 0, "Z", "")), \
                patch.object(server, "signal_owned") as signal_:
            self.assertEqual(server.status(self.data)["status"], "stopped")
            self.assertEqual(server.stop(self.data)["status"], "stopped")
            signal_.assert_not_called()
        self.assertIsNone(server.read_state(self.data))
        with patch.object(server, "process_liveness", side_effect=["running", "stopped"]), \
                patch.object(server, "ours", return_value=False):
            self.assertEqual(server.ownership(record), "stopped")

    def test_unsupported_platform_is_reported(self):
        with patch.object(server.sys, "platform", "win32"):
            with self.assertRaisesRegex(server.ServerError, "no pinned CAT Cafe release"):
                server.target()


if __name__ == "__main__":
    unittest.main()
