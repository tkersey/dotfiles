"""Offline tests of the local server script, using a fake release archive."""
import contextlib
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
                        patch.dict(server.ARCHIVES, {server.target(): digest})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        with contextlib.suppress(Exception):
            server.stop(self.data)
        # A failed test must not leak its server, or its handle, into the next
        # (the unreaped handle pins the group id, so the group signal is safe).
        for process in list(server.LAUNCHED.values()):
            with contextlib.suppress(OSError):
                os.killpg(process.pid, signal.SIGKILL)
            with contextlib.suppress(Exception):
                process.wait(timeout=5)
        server.LAUNCHED.clear()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_start_status_env_stop(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive, timeout=20)
        self.assertEqual(started["status"], "running")
        self.assertTrue(server.endpoints_reserved(server.read_state(self.data)))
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
        self.assertFalse(server.endpoints_reserved(state))
        self.assertFalse(server.alive(started["pid"]))
        self.assertEqual(server.status(self.data)["status"], "unrecorded")
        self.assertTrue(server.port_free(ports["http"]))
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
        self.assertFalse(any(p.is_dir() for p in (server.cache_home() / server.VERSION).iterdir()))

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
        later_at_gate = threading.Event()
        original_locked = server.locked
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

        with patch.object(cat_cafe, "local_manager", return_value=server), \
                patch.object(cat_cafe.Client, "_request", side_effect=hold), \
                patch.object(server, "locked", side_effect=observe_gate), \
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
        domain = {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"}
        witness = {"pgid": 4242, "started": "Sun Nov 29 04:09:24 2026", "command": ["catcafe"],
                   "start_ticks": "33", "boot": "b1", "exe": "/x/catcafe", "cwd": str(self.data)}
        record = {"pid": 4242, "data_dir": str(self.data), "domain": domain, "process": witness}
        stepped = {**witness, "started": "Sun Nov 29 05:09:23 2026"}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "observation_domain", return_value=domain), \
                patch.object(server, "linux_generation", return_value=("b1", "33")), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "process_identity", return_value=stepped):
            self.assertEqual(server.ownership(record), "owned")
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "observation_domain", return_value={"platform": "darwin"}), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "process_identity", return_value=stepped):
            self.assertEqual(server.ownership({**record, "domain": {"platform": "darwin"}}), "unknown")

    def test_linux_reused_pid_is_an_established_exit_without_ownership_evidence(self):
        self.data.mkdir(mode=0o700)
        domain = {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"}
        witness = {"pgid": 4242, "command": ["catcafe"], "start_ticks": "33",
                   "boot": "b1", "exe": "/x/catcafe", "cwd": str(self.data)}
        record = {"pid": 4242, "data_dir": str(self.data), "domain": domain, "process": witness}
        server.atomic_json(self.data / "server.json", record)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "observation_domain", return_value=domain), \
                patch.object(server, "process_liveness", return_value="running"), \
                patch.object(server, "process_identity", side_effect=PermissionError("exe/cwd inaccessible")) as identity, \
                patch.object(server, "signal_owned") as signal_:
            with patch.object(server, "linux_generation", return_value=("b1", "99")):
                self.assertEqual(server.ownership(record), "stopped")
                self.assertEqual(server.status(self.data)["status"], "stopped")
                self.assertEqual(server.stop(self.data)["status"], "stopped")
            identity.assert_not_called()
            signal_.assert_not_called()
            with patch.object(server, "linux_generation", return_value=("b1", "33")):
                self.assertEqual(server.ownership(record), "unknown")
        self.assertIsNone(server.read_state(self.data))

    def test_linux_generation_observation_needs_neither_ps_nor_exe_cwd(self):
        domain = {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "read_text", return_value="b1"), \
                patch.object(server, "linux_stat",
                             return_value={"state": "S", "pgid": 4242, "start_ticks": "99"}), \
                patch.object(server, "alive", return_value=True), \
                patch.object(server.os, "readlink", side_effect=PermissionError("not accessible")), \
                patch.object(server.subprocess, "run", side_effect=AssertionError("unnecessary ps")):
            self.assertEqual(server.linux_generation(4242), ("b1", "99"))
            self.assertEqual(server.process_liveness(4242), "running")

    def test_foreign_pid_domain_does_not_authorize_exit_or_signal(self):
        self.data.mkdir(mode=0o700)
        domain = {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"}
        record = {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                  "process": {"boot": "b1", "start_ticks": "33"}}
        server.atomic_json(self.data / "server.json", record)
        with patch.object(server, "observation_domain", return_value={**domain, "pid_ns": "p2"}), \
                patch.object(server, "process_liveness", side_effect=AssertionError("foreign PID")), \
                patch.object(server, "signal_owned") as signal_:
            self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
            with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
                server.stop(self.data)
            signal_.assert_not_called()
        self.assertEqual(server.read_state(self.data), record)
        self.assertEqual(server.endpoint_directory(domain),
                         server.endpoint_directory({**domain, "pid_ns": "p2"}))

    def test_two_directories_cannot_reserve_one_endpoint(self):
        ports = free_ports()
        other = self.data.parent / "other"
        other_ports = free_ports()
        # Only the API conflicts; distinct health listeners could otherwise
        # make the losing launch appear healthy.
        other_ports["http"] = ports["http"]
        original_reserve = server.reserve_endpoints
        together = threading.Barrier(2)

        def reserve(state):
            together.wait(timeout=10)
            return original_reserve(state)

        def start_candidate(data, endpoints):
            try:
                return server.start(data, endpoints, self.archive)
            except server.ServerError as exc:
                return exc

        try:
            with patch.object(server, "reserve_endpoints", side_effect=reserve), \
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
            self.assertTrue(server.endpoints_reserved(state))
            self.assertTrue(server.healthy(state))
            self.assertEqual(server.stop(winner)["status"], "stopped")
            self.assertFalse(server.endpoints_reserved(state))
            self.assertEqual(server.start(loser, ports, self.archive)["status"], "running")
        finally:
            server.stop(self.data)
            server.stop(other)

    def test_reservation_survives_listener_loss_and_failed_readiness(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        other = self.data.parent / "other"
        # Even if a listener has disappeared, a live launch owns its
        # reservation. A successful preflight must not supersede it.
        with patch.object(server, "port_free", return_value=True), \
                patch.object(server.subprocess, "Popen") as spawn:
            with self.assertRaisesRegex(server.ServerError, "reserved by"):
                server.start(other, state["ports"], self.archive)
            spawn.assert_not_called()
        self.assertTrue(server.endpoints_reserved(state))
        impostor = {**state, "data_dir": str(other), "generation": "different"}
        with patch.object(server, "build_opener") as opener:
            self.assertFalse(server.healthy(impostor))
            opener.assert_not_called()
        server.release_endpoints(impostor)
        self.assertTrue(server.endpoints_reserved(state))
        self.assertEqual(server.status(self.data)["store_id"], started["store_id"])

    def test_interrupted_reservation_is_recoverable_but_launch_intent_is_unknown(self):
        self.data.mkdir(mode=0o700)
        domain = server.observation_domain()
        state = {"pid": None, "phase": "reserving", "domain": domain,
                 "data_dir": str(self.data), "ports": free_ports(), "generation": "g",
                 "store_id": "s", "endpoint_directory": str(server.endpoint_directory(domain))}
        server.atomic_json(self.data / "server.json", state)
        server.reserve_endpoints(state)
        self.assertEqual(server.status(self.data)["status"], "stopped")
        server.atomic_json(self.data / "server.json", {**state, "phase": "starting"})
        with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
            server.stop(self.data)
        self.assertTrue(server.endpoints_reserved(state))
        # The preceding reserving state establishes non-launch.
        server.atomic_json(self.data / "server.json", state)
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server.endpoints_reserved(state))

    def test_busy_admission_does_not_signal_or_erase_and_gate_is_released(self):
        started = server.start(self.data, free_ports(), self.archive)
        record = server.read_state(self.data)
        with server.lifecycle_lock(self.data, shared=True):
            with patch.object(server, "signal_owned") as signal_, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                result = server.main(["stop", "--data-dir", str(self.data), "--admission-timeout", "0"])
                self.assertEqual(result, 1)
                self.assertEqual(json.loads(output.getvalue())["status"], "busy")
                signal_.assert_not_called()
            self.assertEqual(server.read_state(self.data), record)
            self.assertTrue(server.endpoints_reserved(record))
            # The timed-out mutation must release the gate, not impede
            # another shared admission.
            with server.lifecycle_lock(self.data, shared=True, timeout=0):
                pass
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertEqual(started["status"], "running")

    def test_reservation_lock_timeout_is_busy_and_leaves_no_record(self):
        # Nothing was reserved: no second wait on the same lock, no record.
        with patch.object(server, "reserve_endpoints", side_effect=server.Busy("endpoint registry busy")), \
                patch.object(server, "release_endpoints") as release:
            with self.assertRaises(server.Busy):
                server.start(self.data, free_ports(), self.archive)
        release.assert_not_called()
        self.assertIsNone(server.read_state(self.data))

    def test_cleanup_failure_still_reports_the_launch_failure(self):
        cleanup = server.ServerError("endpoint reservation cleanup unavailable; retain launch record")
        with patch.object(server, "port_free", return_value=False), \
                patch.object(server, "release_endpoints", side_effect=cleanup):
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
        self.assertEqual(list(server.LAUNCHED), [started["pid"]])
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
        self.assertEqual(server.LAUNCHED, {})
        with patch.object(server, "healthy", return_value=False), self.assertRaises(server.ServerError):
            server.start(self.data, ports, self.archive, timeout=0.5)
        self.assertEqual(server.LAUNCHED, {})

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
                self.assertEqual(server.LAUNCHED, {})

    def test_interrupted_spawn_keeps_the_uncertain_launch(self):
        # Interrupted inside Popen, a child may run with no recorded PID: the
        # starting intent and reservation stay for explicit reconciliation.
        ports = free_ports()
        with patch.object(server.subprocess, "Popen", side_effect=KeyboardInterrupt):
            with self.assertRaisesRegex(server.ServerError, "interrupted while spawning"):
                server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        self.assertEqual((state["phase"], state["pid"]), ("starting", None))
        self.assertTrue(server.endpoints_reserved(state))
        record = server.status(self.data)["record_sha256"]
        server.reconcile(self.data, "established: the interrupted spawn left no process", expected_record=record)
        self.assertFalse(server.endpoints_reserved(state))
        # A failed fork or exec establishes non-launch: nothing is retained.
        with patch.object(server.subprocess, "Popen", side_effect=OSError(errno.ENOENT, "no binary")):
            with self.assertRaises(OSError):
                server.start(self.data, ports, self.archive)
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(server.endpoints_reserved(state))

    def written_pid(self, path, timeout=10):
        deadline = time.monotonic() + timeout
        while not path.exists():
            self.assertLess(time.monotonic(), deadline, f"{path.name} not written")
            time.sleep(0.02)
        pid = int(path.read_text())

        def kill_stray():
            # Only the stand-in plugin itself (it ignores SIGTERM), never a
            # process that later reused its PID.
            done = server.ps(pid, "command")
            if done.returncode == 0 and "time.sleep(300)" in done.stdout:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)
        self.addCleanup(kill_stray)
        return pid

    def gone(self, pid, timeout=10):
        # A killed orphan may linger as a zombie until its new parent reaps it.
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if server.process_liveness(pid) == "stopped":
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
                self.assertEqual(server.LAUNCHED, {})  # the dead leader was reaped too

    def test_a_group_without_the_launch_generation_is_left_alone(self):
        # Without the proof (the group id may have been reused), never signal.
        for carries in (False, True):
            generation = secrets.token_hex(16)
            env = {**os.environ, **({server.LAUNCH_ENV: generation} if carries else {})}
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                     env=env, start_new_session=True)
            self.addCleanup(child.wait)
            self.addCleanup(lambda child=child: child.poll() is None and child.kill())
            time.sleep(0.2)
            server.end_launch_group({"pid": child.pid, "generation": generation,
                                     "domain": server.observation_domain()})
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
        self.assertFalse(server.alive(started["pid"]))

    @unittest.skipUnless(sys.platform == "linux", "only Linux records a generation before the full witness")
    def test_launch_interrupted_after_its_generation_stays_stoppable(self):
        # start was killed after recording only the child's generation: the
        # live process with that generation, this cwd and this command is it.
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        partial = {**state, "phase": "starting",
                   "process": {k: state["process"][k] for k in ("boot", "start_ticks")}}
        server.atomic_json(self.data / "server.json", partial)
        self.assertEqual(server.ownership(server.read_state(self.data)), "owned")
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server.alive(started["pid"]))

    def test_every_record_start_writes_resolves_to_its_launch(self):
        # Wherever start is interrupted after spawning, the record it left is
        # resolvable: replay each server.json start wrote (after reserving,
        # which precedes any spawn) against the running server.
        written = []
        real = server.atomic_json
        def capture(path, value):
            if path.name == "server.json":
                written.append(json.loads(json.dumps(value)))
            return real(path, value)
        with patch.object(server, "atomic_json", side_effect=capture):
            started = server.start(self.data, free_ports(), self.archive)
        final = server.read_state(self.data)
        self.assertEqual(written[0]["phase"], "reserving")
        self.assertGreaterEqual(len(written), 4)  # starting (no PID), PID, witness, running
        for record in written[1:]:
            label = (record["phase"], record["pid"] is not None, tuple(sorted(record.get("process") or ())))
            with self.subTest(record=label):
                server.atomic_json(self.data / "server.json", record)
                state = server.read_state(self.data)
                self.assertEqual(server.ownership(state), "owned")
                self.assertEqual(state["pid"], started["pid"])
        server.atomic_json(self.data / "server.json", final)
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_a_launch_interrupted_before_its_pid_is_recorded_is_stoppable(self):
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        server.atomic_json(self.data / "server.json", {
            **{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None})
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server.alive(started["pid"]))

    def test_status_digest_names_the_record_on_disk(self):
        # status re-derives an interrupted launch's witness, but the digest it
        # reports is the one reconcile must name: the record's on disk.
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        server.atomic_json(self.data / "server.json", {
            **{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None})
        observed = server.status(self.data)
        self.assertEqual(observed["pid"], started["pid"])
        self.assertEqual(observed["record_sha256"], server.record_digest(server.read_state(self.data)))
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
        # Same PID, binary and session, but another launch's generation: the
        # token is the witness, so the record is not this process's.
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        foreign = {**{k: v for k, v in state.items() if k != "process"}, "phase": "starting",
                   "generation": secrets.token_hex(16)}
        self.assertNotEqual(server.ownership(foreign), "owned")
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertFalse(server.alive(started["pid"]))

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
        real_identity, real_signal = server.process_identity, server.signal_owned
        def signal_owned(state, sig):
            real_signal(state, sig)
            signalled_at.append(time.monotonic())
        def process_identity(pid):
            unreadable = signalled_at and time.monotonic() - signalled_at[0] < 0.5
            return None if unreadable else real_identity(pid)
        with patch.object(server, "signal_owned", side_effect=signal_owned), \
                patch.object(server, "process_identity", side_effect=process_identity):
            self.assertEqual(server.stop(self.data, timeout=1.5)["status"], "stopped")

    def test_escalation_waits_for_a_process_that_is_exiting(self):
        # SIGTERM's grace ends while the server is still exiting with its
        # identity unreadable: the SIGKILL attempt keeps observing instead of
        # aborting stop, and the process finishes exiting by itself.
        self.data.mkdir(mode=0o700)
        (self.data / "exit-late-on-term").touch()
        server.start(self.data, free_ports(), self.archive)
        signalled_at = []
        real_identity, real_signal = server.process_identity, server.signal_owned
        def signal_owned(state, sig):
            real_signal(state, sig)
            signalled_at.append(time.monotonic())
        def process_identity(pid):
            return None if signalled_at else real_identity(pid)
        with patch.object(server, "signal_owned", side_effect=signal_owned), \
                patch.object(server, "process_identity", side_effect=process_identity):
            self.assertEqual(server.stop(self.data, timeout=0.5)["status"], "stopped")

    def test_shutdown_ends_well_when_the_process_exits_between_observations(self):
        state = {"pid": 4242}
        with patch.object(server, "ownership", side_effect=["unknown", "stopped", "stopped"]), \
                patch.object(server, "recorded_process_running", return_value=False):
            self.assertTrue(server.await_shutdown(state, time.monotonic() + 5))

    def test_reconcile_refuses_while_the_recorded_process_runs(self):
        # Ownership unknown (e.g. identity unreadable), but the recorded
        # generation or start time is still at the PID: no retirement.
        server.start(self.data, free_ports(), self.archive)
        record = server.status(self.data)["record_sha256"]
        with patch.object(server, "ours", return_value=False):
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
        with patch.object(server, "signal_owned", side_effect=server.ServerError("ownership changed")), \
                patch.object(server, "ownership", side_effect=["unknown", "stopped"]), \
                patch.object(server, "recorded_process_running", return_value=False):
            server.signal_if_owned({"pid": 4242}, signal.SIGKILL, time.monotonic() + 5)

    def test_a_signal_attempt_never_counts_an_unsent_signal(self):
        # The recorded process remains with its identity unreadable: keep
        # observing until the deadline, then fail; never return as if sent.
        with patch.object(server, "signal_owned", side_effect=server.ServerError("ownership changed")), \
                patch.object(server, "ownership", return_value="unknown"), \
                patch.object(server, "recorded_process_running", return_value=True):
            with self.assertRaisesRegex(server.ServerError, "SIGTERM not delivered before its deadline"):
                server.signal_if_owned({"pid": 4242}, signal.SIGTERM, time.monotonic() + 0.3)

    def test_an_unsettled_group_keeps_its_record(self):
        # Termination not established: the record (its generation) and the
        # reservation stay, marked; stop completes, status reports it, start
        # refuses a successor, and re-examination or reconcile settles it.
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        generation = server.read_state(self.data)["generation"]
        os.kill(started["pid"], signal.SIGKILL)
        self.assertTrue(self.gone(started["pid"]))
        unproven = server.ServerError("process group inspection failed")
        with patch.object(server, "group_members", side_effect=unproven):
            result = server.stop(self.data)
            self.assertEqual((result["status"], result["launch_group"]), ("stopped", "unsettled"))
            # Marked once: re-examination keeps the record and its digest
            # (a second later, a rewritten mark would differ).
            time.sleep(1.1)
            self.assertEqual(server.stop(self.data)["record_sha256"], result["record_sha256"])
            kept = server.read_state(self.data)
            self.assertEqual((kept["generation"], "unsettled" in kept), (generation, True))
            shown = server.status(self.data)
            self.assertEqual((shown["status"], shown["launch_group"], shown["record_sha256"]),
                             ("stopped", "unsettled", result["record_sha256"]))
            self.assertTrue(any(group["owner"]["generation"] == generation
                                for group in server.reservations()["reservations"]))
            with self.assertRaisesRegex(server.ServerError, "reconcile --expected-record " + result["record_sha256"]):
                server.start(self.data, free_ports(), self.archive)
            # The operator attests the group ended: reconcile retires record and reservation.
            server.reconcile(self.data, "group ended", expected_record=result["record_sha256"])
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(any(group["owner"]["generation"] == generation
                             for group in server.reservations()["reservations"]))
        self.assertEqual(server.start(self.data, ports, self.archive)["status"], "running")

    def test_a_failed_stop_leaves_the_record_as_found(self):
        # Exit not established: the record is untouched (a phase-less record
        # stays phase-less), so status, env and managed clients keep working.
        server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        server.atomic_json(self.data / "server.json", {k: v for k, v in state.items() if k != "phase"})
        found = (self.data / "server.json").read_bytes()
        with patch.object(server, "signal_if_owned", side_effect=server.ServerError("SIGTERM not delivered")):
            with self.assertRaisesRegex(server.ServerError, "SIGTERM not delivered"):
                server.stop(self.data)
        self.assertEqual((self.data / "server.json").read_bytes(), found)
        self.assertEqual(server.status(self.data)["status"], "running")
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_stop_persists_re_derived_witness_before_signalling(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        incomplete = {**{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None}
        server.atomic_json(self.data / "server.json", incomplete)
        with patch.object(server, "atomic_json", side_effect=OSError("disk full")), \
                patch.object(server, "signal_if_owned", side_effect=AssertionError("signalled before saving witness")):
            with self.assertRaises(OSError):
                server.stop(self.data, timeout=0.2)
        with patch.object(server, "release_endpoints",
                          side_effect=server.ServerError("endpoint reservation cleanup unavailable; retain launch record")):
            with self.assertRaisesRegex(server.ServerError, "endpoint reservation cleanup unavailable"):
                server.stop(self.data)
        saved = server.read_state(self.data)
        self.assertEqual((saved["phase"], saved["pid"]), ("starting", started["pid"]))
        self.assertTrue(server.complete_process_witness(saved, saved.get("process")))
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(server.endpoints_reserved(state))

    def test_stop_interrupted_after_leader_exit_keeps_re_derived_witness(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        incomplete = {**{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None}
        server.atomic_json(self.data / "server.json", incomplete)
        real_await = server.await_shutdown
        def interrupt_after_exit(current, deadline):
            real_await(current, deadline)
            raise KeyboardInterrupt
        with patch.object(server, "await_shutdown", side_effect=interrupt_after_exit):
            with self.assertRaises(KeyboardInterrupt):
                server.stop(self.data)
        saved = server.read_state(self.data)
        self.assertEqual((saved["phase"], saved["pid"]), ("starting", started["pid"]))
        self.assertTrue(server.complete_process_witness(saved, saved.get("process")))
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertIsNone(server.read_state(self.data))
        self.assertFalse(server.endpoints_reserved(state))

    def test_start_persists_re_derived_witness_when_unhealthy_or_mismatched(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        incomplete = {**{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None}
        server.atomic_json(self.data / "server.json", incomplete)
        with patch.object(server, "healthy", return_value=False):
            with self.assertRaisesRegex(server.ServerError, "unhealthy"):
                server.start(self.data, ports, self.archive)
        saved = server.read_state(self.data)
        self.assertEqual((saved["phase"], saved["pid"]), ("starting", started["pid"]))
        self.assertTrue(server.complete_process_witness(saved, saved.get("process")))
        server.atomic_json(self.data / "server.json", incomplete)
        with self.assertRaisesRegex(server.ServerError, "different configuration"):
            server.start(self.data, free_ports(), self.archive)
        saved = server.read_state(self.data)
        self.assertEqual((saved["phase"], saved["pid"]), ("starting", started["pid"]))
        self.assertTrue(server.complete_process_witness(saved, saved.get("process")))
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_failed_start_before_pid_assignment_still_settles_launch_group(self):
        ports = free_ports()
        real_fdopen = server.os.fdopen
        real_popen = server.subprocess.Popen
        spawned = []
        fired = []
        class InterruptOnClose:
            def __init__(self, inner):
                self._inner = inner
            def __enter__(self):
                return self._inner.__enter__()
            def __exit__(self, *args):
                self._inner.__exit__(*args)
                if spawned and not fired:
                    fired.append(True)
                    raise KeyboardInterrupt
        def record_popen(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            spawned.append(proc.pid)
            return proc
        seen = []
        def unsettled_group(state):
            seen.append(state.get("pid"))
            return False
        with patch.object(server.os, "fdopen", side_effect=lambda *a, **kw: InterruptOnClose(real_fdopen(*a, **kw))), \
                patch.object(server.subprocess, "Popen", side_effect=record_popen), \
                patch.object(server, "end_launch_group", side_effect=unsettled_group):
            with self.assertRaises(KeyboardInterrupt):
                server.start(self.data, ports, self.archive)
        self.assertEqual(len(spawned), 1)
        self.assertEqual(seen, spawned)
        saved = server.read_state(self.data)
        self.assertEqual(saved["pid"], spawned[0])
        self.assertTrue(server.unsettled_mark(saved))
        self.assertTrue(server.endpoints_reserved(saved))
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_the_mark_is_one_predicate_and_ps_keeps_trailing_spaces(self):
        # A record whose "unsettled" is not the mark settle_record writes is
        # not marked, for ownership and status alike.
        self.assertFalse(server.unsettled_mark({"unsettled": True}))
        self.assertTrue(server.unsettled_mark({"unsettled": {"reason": "r", "at": "t"}}))
        # ps prints a command's trailing spaces raw, and the witness keeps them.
        shown = subprocess.CompletedProcess(["ps"], 0, stdout="  4242 Thu Jan  1 00:00:00 2026 /p/bin  \n", stderr="")
        with patch.object(server.sys, "platform", "darwin"), patch.object(server, "alive", return_value=True), \
                patch.object(server, "ps", return_value=shown):
            self.assertEqual(server.process_identity(4242)["command"], "/p/bin  ")

    def test_a_marked_record_without_its_witness_is_still_re_examined(self):
        # A start that failed before recording its witness: the mark itself
        # establishes the leader exited, so status reports it and the next
        # start re-examines (and here settles) it.
        started = server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        os.kill(started["pid"], signal.SIGKILL)
        self.assertTrue(self.gone(started["pid"]))
        server.atomic_json(self.data / "server.json", {
            **{k: v for k, v in state.items() if k != "process"}, "phase": "starting",
            "unsettled": {"reason": "launch group not established ended", "at": "20260101T000000Z"}})
        shown = server.status(self.data)
        self.assertEqual((shown["status"], shown["launch_group"]), ("stopped", "unsettled"))
        self.assertEqual(server.start(self.data, free_ports(), self.archive)["status"], "running")

    def test_a_failed_start_keeps_an_unsettled_record_until_it_settles(self):
        # The next start re-examines the kept record: its proven group is
        # ended then, and the start proceeds.
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        try:
            with patch.object(server, "end_launch_group", return_value=False):
                with self.assertRaisesRegex(server.ServerError, r"(?s)exited with status 3.*unsettled.*"
                                                                r"reconcile --expected-record [0-9a-f]{64}"):
                    server.start(self.data, free_ports(), self.archive)
        finally:
            plugin = self.written_pid(self.data / "plugin.pid")  # registers the stand-in's cleanup
        shown = server.status(self.data)
        self.assertEqual((shown["status"], shown["launch_group"]), ("stopped", "unsettled"))
        (self.data / "spawn-plugin").unlink()
        (self.data / "crash-after-plugin").unlink()
        self.assertEqual(server.start(self.data, free_ports(), self.archive)["status"], "running")
        self.assertTrue(self.gone(plugin), "re-examination did not end the kept launch's plugin")
        server.stop(self.data)
        # A mark that cannot be written keeps the record and reports both failures.
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        real_atomic_json = server.atomic_json
        def atomic_json(path, value):
            if "unsettled" in value:
                raise OSError("disk full")
            return real_atomic_json(path, value)
        try:
            with patch.object(server, "end_launch_group", return_value=False), \
                    patch.object(server, "atomic_json", side_effect=atomic_json):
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
        with patch.object(server, "group_members", side_effect=server.ServerError("inspection failed")):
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
            self.assertEqual(server.observation_domain()["boot"], "b1")
        # Another process's arguments or environment may hold any bytes: ps
        # (LC_ALL=C) escapes them, so a process and the host-wide scan still read.
        generation = "g" + os.urandom(8).hex()
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                                 env={**os.environ, server.LAUNCH_ENV: generation,
                                      "CAT_CAFE_TEST_BYTES": os.fsdecode(b"\xff\xfe")})
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        deadline = time.monotonic() + 10
        while not server.carries_launch(child.pid, generation):
            self.assertLess(time.monotonic(), deadline, "child environment never observed")
            time.sleep(0.05)
        self.assertIn(child.pid, server.launch_token_carriers(generation))

    def test_procfs_stat_parses_any_process_name(self):
        # A process may name itself anything, a ")" or undecodable bytes included.
        line = b"4242 (we) \xff) S 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 12345 0 0\n"
        with patch.object(server.Path, "read_bytes", return_value=line):
            self.assertEqual(server.linux_stat(4242),
                             {"state": "S", "pgid": 4242, "num_threads": 1, "start_ticks": "12345"})

    def test_an_unobservable_domain_is_not_a_settled_group(self):
        with patch.object(server, "same_domain", return_value=False):
            self.assertFalse(server.end_launch_group({"pid": 4242, "generation": "g"}))
        # Only an admissible pre-launch reserving intent establishes non-launch without a PID.
        dom = server.observation_domain()
        reserving = {
            "phase": "reserving", "pid": None, "data_dir": str(self.data),
            "generation": "g", "store_id": "a" * 32, "domain": dom,
            "endpoint_directory": str(server.endpoint_directory(dom)),
            "ports": free_ports(),
        }
        self.assertTrue(server.end_launch_group(reserving))
        self.assertFalse(server.end_launch_group({"pid": None, "generation": "g"}))

    def test_env_stdout_is_false_when_interrupted(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(server, "run", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data)]), 130)
        self.assertEqual(out.getvalue(), "false\n")
        self.assertIn("KeyboardInterrupt", err.getvalue())

    def test_group_settlement_decides_delete_or_archive(self):
        state = {"pid": 4242, "generation": "g"}
        with patch.object(server, "same_domain", return_value=True):
            # Another process holds the recorded PID: settled, members unread.
            with patch.object(server, "superseded", return_value=True), \
                    patch.object(server, "group_members", side_effect=AssertionError("inspected members")):
                self.assertTrue(server.end_launch_group(state))
            with patch.object(server, "superseded", return_value=False), \
                    patch.object(server, "signal_group") as killed:
                with patch.object(server, "live_members", return_value=[]):
                    self.assertTrue(server.end_launch_group(state))  # the group ended
                with patch.object(server, "live_members", return_value=[1, 2]), \
                        patch.object(server, "carries_launch", return_value=False):
                    self.assertFalse(server.end_launch_group(state))  # unproven members remain
                with patch.object(server, "live_members", side_effect=server.ServerError("failed")):
                    self.assertFalse(server.end_launch_group(state))  # inspection failed
                with patch.object(server, "live_members", side_effect=[[1, 2], []]), \
                        patch.object(server, "carries_launch", return_value=False):
                    self.assertTrue(server.end_launch_group(state))  # exited while being read
                killed.assert_not_called()
                with patch.object(server, "live_members", side_effect=[[1, 2], []]), \
                        patch.object(server, "carries_launch", return_value=True):
                    self.assertTrue(server.end_launch_group(state))  # proven, emptied after SIGKILL
                killed.assert_called_once_with(4242, signal.SIGKILL)
                with patch.object(server, "live_members", return_value=[1]), \
                        patch.object(server, "carries_launch", return_value=True):
                    self.assertFalse(server.end_launch_group(state))  # outlived SIGKILL
        # Proof is positive only: an environment that cannot be read proves nothing.
        failed = subprocess.CompletedProcess(["ps"], 1, stdout="", stderr="denied")
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "darwin_process_environ", return_value=None):
            self.assertFalse(server.carries_launch(4242, "g"))
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "read_bytes", side_effect=PermissionError(errno.EACCES, "denied")):
            self.assertFalse(server.carries_launch(4242, "g"))
        # A failed enumeration is not an empty group.
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(server.ServerError, "group inspection failed"):
                server.group_members(4242)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server.Path, "iterdir", return_value=[Path("/proc/4242"), Path("/proc/4243")]):
            for error, skipped in ((FileNotFoundError(errno.ENOENT, "gone"), True),
                                   (PermissionError(errno.EACCES, "hidepid"), True),
                                   (OSError(errno.EIO, "io"), False)):
                with self.subTest(error=error), patch.object(server, "linux_stat", side_effect=error):
                    if skipped:
                        self.assertEqual(server.group_members(4242), [])
                    else:
                        with self.assertRaisesRegex(server.ServerError, "group inspection failed"):
                            server.group_members(4242)

    def test_a_failed_inspection_during_shutdown_keeps_observing(self):
        # ps cannot fork (EAGAIN): nothing is established; observe again.
        with patch.object(server, "ownership", side_effect=["unknown", "stopped"]), \
                patch.object(server, "recorded_process_running", side_effect=OSError(errno.EAGAIN, "fork")):
            self.assertTrue(server.await_shutdown({"pid": 4242}, time.monotonic() + 5))

    def test_the_exported_url_is_the_one_accepted_spelling(self):
        # The client refuses a default port; the manager must not export one.
        for port, url in ((80, "http://127.0.0.1"), (8000, "http://127.0.0.1:8000")):
            state = {"ports": {**free_ports(), "http": port}}
            self.assertEqual(server.endpoints(state)["url"], url)
            cat_cafe.Client(url, "w", "p")

    def test_stop_never_skips_sigterm_on_a_transient_identity_miss(self):
        # A /proc read or ps fork fails briefly while the server runs: the
        # attempt re-observes and delivers SIGTERM, not SIGKILL after grace.
        server.start(self.data, free_ports(), self.archive)
        real_ours, real_signal = server.ours, server.signal_owned
        calls, delivered = [0], []
        def ours(state):
            # stop's ownership check reads it; the first signal attempt and
            # its re-observation miss it.
            calls[0] += 1
            return False if calls[0] in (2, 3) else real_ours(state)
        def signal_owned(state, sig):
            real_signal(state, sig)
            delivered.append(sig)
        with patch.object(server, "ours", side_effect=ours), \
                patch.object(server, "signal_owned", side_effect=signal_owned):
            self.assertEqual(server.stop(self.data, timeout=5)["status"], "stopped")
        self.assertEqual((calls[0] >= 3, delivered), (True, [signal.SIGTERM]))

    def test_ps_escape_spells_a_path_as_ps_does(self):
        # Witnessed on macOS: vis(3) under LC_ALL=C.
        for raw, shown in ((b"caf\xc3\xa9", "cafM-CM-)"), (b"\xc3\x84", "M-CM^D"), (b"x\x01\x7fz", "x^A^?z"),
                           (b"a\nb\tc", "a\\012b\\011c"), (b"\xc2\xa0", "M-B\\240"), (b"\\w ~", "\\w ~")):
            with self.subTest(raw=raw):
                self.assertEqual(server.ps_escape(os.fsdecode(raw)), shown)

    def test_an_interrupted_launch_is_re_derived_from_a_non_ascii_install_path(self):
        # macOS compares ps's escaped argv with the recorded binary path.
        cache = Path(self.tmp.name).resolve() / "cach\u00e9 \u4e2d \u00c4"
        with patch.dict(os.environ, {"XDG_CACHE_HOME": str(cache)}):
            ports = free_ports()
            started = server.start(self.data, ports, self.archive)
            state = server.read_state(self.data)
            self.assertIn("\u4e2d", state["binary"])
            server.atomic_json(self.data / "server.json", {
                **{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None})
            again = server.start(self.data, ports, self.archive)
            self.assertEqual((again["already_running"], again["pid"]), (True, started["pid"]))

    def test_start_completes_a_healthy_interrupted_launch(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        state = server.read_state(self.data)
        server.atomic_json(self.data / "server.json", {
            **{k: v for k, v in state.items() if k != "process"}, "phase": "starting", "pid": None})
        # Without the environment proof there is no witness: ownership unknown.
        with patch.object(server, "carries_launch", return_value=False):
            self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
        again = server.start(self.data, ports, self.archive)
        self.assertTrue(again["already_running"])
        self.assertEqual(again["pid"], started["pid"])
        recorded = server.read_state(self.data)
        self.assertEqual((recorded["phase"], recorded["pid"]), ("running", started["pid"]))
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_env_usage_errors_are_found_by_argparse_itself(self):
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

    def test_invoked_command_uses_argparse_grammar(self):
        # Exact options (allow_abbrev=False), "--" and option values resolve as
        # argparse resolves them, even when another argument's value is invalid.
        for raw, command in ((["--data-dir", "env", "start", "--http-port", "abc"], "start"),
                             (["--enable-providers", "env", "--http-port", "abc"], "env"),
                             (["--enable", "env", "--http-port", "abc"], None),
                             (["--enable-p", "env", "--http-port", "abc"], None),
                             (["--data-dir=env", "status"], "status"),
                             (["--http-port", "abc", "--", "env"], "env")):
            with self.subTest(raw=raw):
                self.assertEqual(server.invoked_command(raw), command)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["--enable-p", "env", "--http-port", "abc"]), 2)
        self.assertEqual(out.getvalue(), "false\n")

    @unittest.skipUnless(sys.platform == "darwin", "macOS identifies the process by its start time")
    def test_another_start_time_for_the_recorded_pid_means_stopped(self):
        server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        other = {**state, "process": {**state["process"], "started": "Thu Jan  1 00:00:00 1970"}}
        self.assertEqual(server.ownership(other), "stopped")
        self.assertEqual(server.ownership(state), "owned")
        self.assertEqual(server.stop(self.data)["status"], "stopped")

    def test_failed_cleanup_never_keeps_a_reaped_handle(self):
        # The leader crashed (reaped), then cleanup failed: its handle must not
        # remain to vouch for a later holder of the PID.
        self.data.mkdir(mode=0o700)
        (self.data / "spawn-plugin").touch()
        (self.data / "crash-after-plugin").touch()
        with patch.object(server, "end_launch_group", side_effect=RuntimeError("group probe failed")):
            with self.assertRaisesRegex(server.ServerError, "launch cleanup failed"):
                server.start(self.data, free_ports(), self.archive)
        self.assertEqual(server.LAUNCHED, {})
        self.written_pid(self.data / "plugin.pid")  # registers the stand-in's cleanup

    def test_env_usage_errors_still_fail_the_eval(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(server.main(["env", "--data-dir", str(self.data), "--bogus"]), 2)
        self.assertEqual(out.getvalue(), "false\n")
        self.assertIn("unrecognized arguments", err.getvalue())
        # An option value "env" is not the env command: argparse's own exit.
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                server.main(["start", "--data-dir", "env", "--http-port", "abc"])
        self.assertEqual(out.getvalue(), "")

    def test_log_tail_reads_only_the_end(self):
        log = self.data.parent / "big.log"
        log.write_text("".join(f"line {i}\n" for i in range(50000)))
        self.assertEqual(server.tail(log, 3), "line 49997\nline 49998\nline 49999")

    def test_malformed_ports_reserve_nothing(self):
        server.start(self.data, free_ports(), self.archive)
        state = server.read_state(self.data)
        self.assertTrue(server.endpoints_reserved(state))
        for ports in (list(state["ports"].values()), "8000", None, {},
                      {"http": state["ports"]["http"]},
                      {k: state["ports"]["http"] for k in server.PORTS}):
            with self.subTest(ports=ports):
                self.assertFalse(server.endpoints_reserved({**state, "ports": ports}))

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
            server.atomic_json(self.data / "record.json", {"a": 1})
        self.assertEqual(synced, [False, True])

    def test_exited_launch_is_never_alive_again(self):
        # Reaped earlier by its own handle, the child is gone: a process that
        # later holds its PID is not the launch.
        child = subprocess.Popen(["sh", "-c", "exit 0"])
        child.wait()
        server.LAUNCHED[child.pid] = child
        self.addCleanup(server.LAUNCHED.pop, child.pid, None)
        with patch.object(server.os, "kill"):  # the PID now belongs to someone else
            self.assertFalse(server.alive(child.pid))
        self.assertNotIn(child.pid, server.LAUNCHED)

    def test_failed_start_signals_the_servers_process_group(self):
        # The server runs in its own session: cleanup signals the group, so a
        # plugin it spawned is not orphaned (the unreaped leader holds the pgid).
        signalled = []
        real = os.killpg
        def killpg(pgid, sig):
            signalled.append((pgid, sig))
            return real(pgid, sig)
        with patch.object(server, "healthy", return_value=False), \
                patch.object(server.os, "killpg", side_effect=killpg):
            with self.assertRaises(server.ServerError):
                server.start(self.data, free_ports(), self.archive, timeout=0.5)
        self.assertEqual(signalled[0][1], signal.SIGTERM)
        self.assertEqual(server.LAUNCHED, {})

    def test_malformed_endpoint_directory_is_not_this_domain(self):
        state = {"domain": server.observation_domain(), "endpoint_directory": 7}
        self.assertFalse(server.same_domain(state))

    def test_results_survive_an_absent_stdout(self):
        # stdout is None when fd 1 was closed at interpreter start.
        for emit, args in ((server.emit, ("{}", 0)), (cat_cafe.emit, ("{}", 0, 1, "ran"))):
            err = io.StringIO()
            with patch.object(sys, "stdout", None), patch.object(sys, "stderr", err):
                code = emit(*args)
            self.assertEqual(code, args[1] if emit is server.emit else 1)
            self.assertEqual(err.getvalue().splitlines()[-1], "{}")

    def test_unreapable_child_still_reports_the_launch_failure(self):
        # The child ignores SIGKILL past the wait (e.g. uninterruptible I/O):
        # cleanup fails, the record stays, and the original cause is kept.
        with contextlib.ExitStack() as stack:
            def unhealthy(state):
                # Scope both wait() and poll() to the launched child so cleanup's
                # pre-SIGKILL poll() cannot reap a fast SIGTERM exit mid-test.
                child = server.LAUNCHED[state["pid"]]
                stack.enter_context(patch.object(child, "wait",
                                                 side_effect=subprocess.TimeoutExpired("server", 10)))
                stack.enter_context(patch.object(child, "poll", return_value=None))
                raise RuntimeError("health probe failed")
            stack.enter_context(patch.object(server, "healthy", side_effect=unhealthy))
            with self.assertRaises(server.ServerError) as caught:
                server.start(self.data, free_ports(), self.archive)
        self.assertIn("launch cleanup failed", str(caught.exception))
        self.assertIn("health probe failed", str(caught.exception))
        record = server.read_state(self.data)
        self.assertIsNotNone(record)
        # The unreaped child keeps its handle, so stop here still reaps it,
        # once its death (SIGKILL is asynchronous) can be established.
        self.assertIn(record["pid"], server.LAUNCHED)
        self.assertTrue(self.gone(record["pid"]))
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertEqual(server.LAUNCHED, {})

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
        state = {"pid": 4242, "domain": {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"},
                 "process": {"boot": "b1", "start_ticks": "33"}}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "same_domain", return_value=True), \
                patch.object(server, "ownership", side_effect=["owned", "unknown", "unknown", "stopped"]), \
                patch.object(server, "linux_generation", return_value=("b1", "33")):
            self.assertTrue(server.await_shutdown(state, time.monotonic() + 5))
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "same_domain", return_value=True), \
                patch.object(server, "ownership", return_value="unknown"), \
                patch.object(server, "linux_generation", return_value=None):
            with self.assertRaisesRegex(server.ServerError, "unknown during shutdown"):
                server.await_shutdown(state, time.monotonic() + 5)

    def test_orphan_reservation_requires_exact_retirement_decision(self):
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        os.kill(started["pid"], signal.SIGKILL)
        deadline = time.monotonic() + 10
        while server.alive(started["pid"]):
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
        with patch.object(server, "signal_owned") as signal_:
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
        domain = server.observation_domain()
        self.data.mkdir(mode=0o700)
        record = {"pid": None, "phase": "starting", "domain": domain, "data_dir": str(self.data),
                  "ports": free_ports(), "generation": "g", "store_id": "s",
                  "endpoint_directory": str(server.endpoint_directory(domain))}
        server.atomic_json(self.data / "server.json", record)
        server.reserve_endpoints(record)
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
                    server.atomic_json(path, {k:v for k,v in record.items() if k != "generation"})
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
            server.atomic_json(path, record)
            server.reconcile(self.data, "synthetic launch never spawned",
                             expected_record=server.record_digest(record))

    def test_invalid_reservation_registry_is_not_an_empty_registry(self):
        directory = server.endpoint_directory(server.observation_domain())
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
                server.atomic_json(path, {"8000":{"data_dir":str(self.data)}})
            try:
                with self.assertRaises((OSError, ValueError, server.ServerError)):
                    server.reservations()
            finally:
                if case == "directory":
                    path.rmdir()
                else:
                    path.unlink()

    def test_shutdown_generation_check_never_inspects_foreign_pid(self):
        state = {"pid":4242, "process":{"boot":"b1","start_ticks":"33"}}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "same_domain", return_value=False), \
                patch.object(server, "ownership", return_value="unknown"), \
                patch.object(server, "linux_generation") as generation:
            with self.assertRaisesRegex(server.ServerError, "unknown during shutdown"):
                server.await_shutdown(state, time.monotonic() + 5)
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
        self.assertFalse(server.endpoints_reserved(state))
        with self.assertRaisesRegex(server.ServerError, "reservation root changed"):
            server.reservation_directory({**state, "endpoint_directory": str(self.data.parent / "x")})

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
        domain = server.observation_domain()
        uncertain = {"pid": None, "phase": "starting", "domain": domain, "data_dir": str(self.data),
                     "ports": ports, "generation": "g", "store_id": "s",
                     "endpoint_directory": str(server.endpoint_directory(domain))}
        server.atomic_json(self.data / "server.json", uncertain)
        server.reserve_endpoints(uncertain)
        self.assertEqual(server.status(self.data)["status"], "ownership_unknown")
        with self.assertRaisesRegex(server.ServerError, "ownership is unknown"):
            server.start(self.data, ports, self.archive)
        with self.assertRaisesRegex(server.ServerError, "requires a reason"):
            server.reconcile(self.data, "  ")
        expected = server.status(self.data)["record_sha256"]
        with patch.object(server, "signal_owned") as signal_, \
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
        domain = server.observation_domain()
        a = {"pid":None,"phase":"starting","data_dir":str(self.data),
             "domain":domain,"generation":"a","store_id":"s"}
        server.atomic_json(self.data / "server.json", a)
        expected = server.status(self.data)["record_sha256"]
        b = {**a, "generation":"b","pid":4242,
             "domain":{"platform":"linux","boot":"b1","pid_ns":"p1","net_ns":"n1"},
             "process":{"boot":"b1","start_ticks":"33"}}
        server.atomic_json(self.data / "server.json", b)
        with patch.object(server, "ownership", return_value="unknown"), \
                patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "same_domain", return_value=True), \
                patch.object(server, "linux_generation", return_value=("b1","33")), \
                patch.object(server, "signal_owned") as signal_:
            with self.assertRaisesRegex(server.ServerError, "record changed"):
                server.reconcile(self.data, "A exited", expected_record=expected)
            with self.assertRaisesRegex(server.ServerError, "generation still observable"):
                server.reconcile(self.data, "B exited", expected_record=server.record_digest(b))
            signal_.assert_not_called()
        self.assertEqual(server.read_state(self.data), b)
        self.assertEqual(list(self.data.glob("server.json.reconciled-*")), [])

    def test_incomplete_record_reconciliation_does_not_infer_reservation_owner(self):
        domain = server.observation_domain()
        self.data.mkdir(mode=0o700)
        state = {"pid": None, "phase":"starting", "domain":domain,
                 "data_dir":str(self.data), "ports":free_ports(), "generation":"g", "store_id":"s",
                 "endpoint_directory":str(server.endpoint_directory(domain))}
        server.atomic_json(self.data / "server.json", state)
        server.reserve_endpoints(state)
        incomplete = {k:v for k,v in state.items() if k != "generation"}
        server.atomic_json(self.data / "server.json", incomplete)
        result = server.reconcile(self.data, "verified launch ended, record damaged",
                                  expected_record=server.status(self.data)["record_sha256"])
        self.assertTrue(result["reservations_retained"])
        self.assertTrue(server.endpoints_reserved(state))
        self.assertEqual(server.status(self.data)["status"], "unrecorded")
        group, = server.reservations()["reservations"]
        server.reconcile(self.data, "verified original reservation retired",
                         expected_reservation=group["reservation_sha256"])
        self.assertFalse(server.endpoints_reserved(state))

    def test_launch_retries_a_transiently_missing_witness(self):
        # Popen can return before Linux publishes the new argv; an empty first
        # read must not abort a healthy launch.
        original, calls = server.process_identity, []

        def flaky(pid):
            calls.append(pid)
            if len(calls) <= 2:
                retained = server.read_state(self.data)
                self.assertEqual(retained["pid"], pid)
                self.assertEqual(retained["phase"], "starting")
                self.assertFalse(server.complete_process_witness(retained, retained.get("process")))
                self.assertFalse(server.ours(retained))
                if sys.platform == "linux" and "process" in retained:
                    self.assertEqual(server.generation_relation(retained), "same")
                self.assertTrue(server.endpoints_reserved(retained))
                return None
            return original(pid)

        with patch.object(server, "process_identity", side_effect=flaky):
            started = server.start(self.data, free_ports(), self.archive)
        self.assertEqual(started["status"], "running")
        self.assertGreaterEqual(len(calls), 3)
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_launch_without_a_witness_fails_within_its_budget(self):
        ports = free_ports()
        began = time.monotonic()
        with patch.object(server, "process_identity", return_value=None), \
                patch.object(server, "healthy", side_effect=AssertionError("unpublished launch")):
            with self.assertRaisesRegex(server.ServerError, "cannot establish identity"):
                server.start(self.data, ports, self.archive, timeout=0.5)
        self.assertLess(time.monotonic() - began, 10)
        self.assertIsNone(server.read_state(self.data))
        self.assertTrue(server.port_free(ports["http"]))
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
        registry = server.endpoint_directory(server.observation_domain()) / "owners.json"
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
                    witnesses.append(server.process_identity(child.pid))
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
        server.LAUNCHED[child.pid] = child  # as start_locked registers its spawn
        self.addCleanup(server.LAUNCHED.pop, child.pid, None)
        deadline = time.monotonic() + 10
        while server.alive(child.pid):
            self.assertLess(time.monotonic(), deadline, "child did not exit")
            time.sleep(0.01)
        self.assertEqual(server.process_liveness(child.pid), "stopped")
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
        server.alive(child.pid)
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
                self.assertTrue(server.port_free(46882))
            with patch.object(server.sys, "platform", "darwin"):
                # macOS declines a self-connection with EINVAL: probe again.
                outcomes[:] = [OSError(errno.EINVAL, "Invalid argument"), ConnectionRefusedError()]
                self.assertTrue(server.port_free(57000))
                outcomes[:] = [None]  # something accepted the connection
                self.assertFalse(server.port_free(57000))
                outcomes[:] = [OSError(errno.EINVAL, "Invalid argument")] * 5
                self.assertFalse(server.port_free(57000))

    def test_port_held_by_a_wildcard_listener_is_not_free(self):
        # macOS lets an SO_REUSEADDR bind of 127.0.0.1 succeed beside 0.0.0.0.
        with socket.socket() as listener:
            listener.bind(("0.0.0.0", 0))
            listener.listen()
            port = listener.getsockname()[1]
            self.assertFalse(server.port_free(port))
        self.assertTrue(server.port_free(port))

    def test_startup_crash_reports_the_real_exit_status(self):
        crashing = self.archive.with_name("crashing.tar.gz")
        with tarfile.open(crashing, "w:gz") as tar:
            for name, body in (("catcafe", b"#!/bin/sh\nexit 3\n"),
                               ("catcafe-evaluator-python", b"#!/bin/sh\nexit 0\n")):
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(body), 0o755
                tar.addfile(info, io.BytesIO(body))
        digest = hashlib.sha256(crashing.read_bytes()).hexdigest()
        original = server.process_identity

        def after_exit(pid):
            # Make the identity read meet a child that liveness observation has
            # already reaped: the path on which the exit status used to be lost.
            while server.alive(pid):
                time.sleep(0.01)
            return original(pid)

        with patch.dict(server.ARCHIVES, {server.target(): digest}), \
                patch.object(server, "process_identity", side_effect=after_exit):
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
            with patch.object(cat_cafe, "local_manager", return_value=server):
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
                                ("reconcile", "reconcile"), ("reservations", "reservations")):
            out = io.StringIO()
            with patch.object(server, target, side_effect=AttributeError("boom")), \
                    contextlib.redirect_stdout(out):
                argv = [command] if command == "reservations" else [command, "--data-dir", str(self.data)]
                self.assertEqual(server.main(argv), 1, command)
            self.assertEqual(json.loads(out.getvalue()),
                             {"status": "error", "message": "unexpected AttributeError: boom"}, command)

    def test_reconcile_retires_records_with_malformed_domain_once(self):
        self.data.mkdir(mode=0o700)
        domain = server.observation_domain()
        valid = {"pid": None, "phase": "starting", "domain": domain, "data_dir": str(self.data),
                 "ports": free_ports(), "generation": "g", "store_id": "s",
                 "endpoint_directory": str(server.endpoint_directory(domain))}
        server.reserve_endpoints(valid)
        for damaged in ({k: v for k, v in valid.items() if k != "domain"}, {**valid, "domain": "x"},
                        {**valid, "domain": {"platform": "elsewhere"}}):
            with self.subTest(domain=damaged.get("domain", "<missing>")):
                server.atomic_json(self.data / "server.json", damaged)
                before = set(self.data.glob("server.json.reconciled-*"))
                result = server.reconcile(self.data, "verified launch ended, record damaged",
                                          expected_record=server.record_digest(damaged))
                self.assertEqual(result["status"], "reconciled")
                self.assertTrue(result["reservations_retained"])
                self.assertEqual(len(set(self.data.glob("server.json.reconciled-*")) - before), 1)
                self.assertIsNone(server.read_state(self.data))
                self.assertTrue(server.endpoints_reserved(valid))
        group, = server.reservations()["reservations"]
        server.reconcile(self.data, "verified original reservation retired",
                         expected_reservation=group["reservation_sha256"])
        self.assertFalse(server.endpoints_reserved(valid))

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
        record = {"pid": 4242, "data_dir": str(self.data), "domain": server.observation_domain()}
        server.atomic_json(self.data / "server.json", record)
        with patch.object(server, "alive", return_value=True), \
                patch.object(server, "linux_stat", side_effect=PermissionError("unavailable")), \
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
        self.data.mkdir(mode=0o700)
        domain = server.observation_domain()
        pid = 4242
        if sys.platform == "linux":
            witness = {"boot": domain["boot"], "start_ticks": "33"}
        else:
            witness = {"pgid": pid, "started": "Thu Jan  1 00:00:00 2026", "command": "catcafe"}
        record = {"pid": pid, "data_dir": str(self.data), "domain": domain, "process": witness}
        server.atomic_json(self.data / "server.json", record)
        with patch.object(server, "alive", return_value=True), \
                patch.object(server, "linux_stat",
                             side_effect=lambda p: {"state": "Z", "pgid": pid, "num_threads": 1, "start_ticks": "33"}
                             if p == pid else {"state": "S", "pgid": p, "num_threads": 1, "start_ticks": "1"}), \
                patch.object(server.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], 0, "Z", "")), \
                patch.object(server, "signal_owned") as signal_:
            self.assertEqual(server.status(self.data)["status"], "stopped")
            self.assertEqual(server.stop(self.data)["status"], "stopped")
            signal_.assert_not_called()
        self.assertIsNone(server.read_state(self.data))
        with patch.object(server, "process_liveness", side_effect=["running", "stopped"]), \
                patch.object(server, "linux_generation", return_value=(domain.get("boot"), "33")), \
                patch.object(server, "ours", return_value=False):
            self.assertEqual(server.ownership(record), "stopped")

    def test_generation_relation_rejects_inadmissible_witnesses_before_inference(self):
        self.data.mkdir(mode=0o700)
        domain = {"platform":"linux","boot":"b1","pid_ns":"p1","net_ns":"n1"}
        record = {"pid":4242, "phase":"starting", "data_dir":str(self.data),
                  "domain":domain,"generation":"launch","store_id":"store",
                  "ports":free_ports(),"endpoint_directory":str(server.endpoint_directory(domain))}
        valid = {"boot":"b1","start_ticks":"33"}
        server.atomic_json(self.data / "server.json", record)
        server.reserve_endpoints(record)
        try:
            with patch.object(server.sys, "platform", "linux"), \
                    patch.object(server, "observation_domain", return_value=domain), \
                    patch.object(server, "linux_generation", return_value=("b1","33")) as observe, \
                    patch.object(server, "process_liveness", return_value="running"), \
                    patch.object(server, "signal_owned") as signal_:
                for invalid in (None, {}, {"boot":None,"start_ticks":"33"},
                                {"boot":"b1","start_ticks":None}, {"boot":"b1","start_ticks":33},
                                {"boot":"b1","start_ticks":True}, {"boot":"b1","start_ticks":"-1"},
                                {"boot":"b1","start_ticks":"033"}, {"boot":"b1","start_ticks":"1e2"},
                                {"boot":"b1","start_ticks":"٣٣"}, {"boot":"b2","start_ticks":"33"},
                                {"boot":"b1","start_ticks":str(2**64)}):
                    bad = {**record,"process":invalid}
                    server.atomic_json(self.data / "server.json", bad)
                    self.assertEqual(server.generation_relation(bad), "unknown", invalid)
                    self.assertFalse(server.superseded(bad))
                    self.assertFalse(server.same_linux_generation(bad))
                    self.assertEqual(server.status(self.data)["status"],"ownership_unknown")
                    with self.assertRaisesRegex(server.ServerError,"ownership is unknown"):
                        server.stop(self.data)
                    self.assertEqual(server.read_state(self.data),bad)
                    self.assertTrue(server.endpoints_reserved(record))
                observe.assert_not_called()
                signal_.assert_not_called()
                good = {**record,"process":valid}
                self.assertEqual(server.generation_relation(good),"same")
                self.assertFalse(server.superseded(good))
                self.assertTrue(server.same_linux_generation(good))
                self.assertEqual(server.ownership(good),"unknown")  # no signalling witness
                for invalid in (None, ("b1",33), ("b1","033"), ("b2","99")):
                    observe.return_value = invalid
                    self.assertEqual(server.generation_relation(good),"unknown")
                observe.return_value = ("b1","99")
                self.assertEqual(server.generation_relation(good),"different")
                self.assertTrue(server.superseded(good))
                self.assertFalse(server.same_linux_generation(good))
                self.assertEqual(server.ownership(good),"stopped")
        finally:
            # These are synthetic records: no child has ever been spawned.
            server.release_endpoints(record)
            (self.data / "server.json").unlink(missing_ok=True)

    def test_bare_spawn_pid_never_authorizes_exit_or_signal(self):
        self.data.mkdir(mode=0o700)
        domain = server.observation_domain()
        state = {"pid":4242, "phase":"starting", "data_dir":str(self.data),
                 "domain":domain, "generation":"g","store_id":"s",
                 "ports":free_ports(),"endpoint_directory":str(server.endpoint_directory(domain))}
        server.atomic_json(self.data / "server.json", state)
        server.reserve_endpoints(state)
        try:
            with patch.object(server, "process_liveness", return_value="stopped") as inspect, \
                    patch.object(server, "signal_owned") as signal_:
                self.assertEqual(server.status(self.data)["status"],"ownership_unknown")
                self.assertFalse(server.ours(state))
                with self.assertRaisesRegex(server.ServerError,"ownership is unknown"):
                    server.stop(self.data)
                with self.assertRaisesRegex(server.ServerError,"ownership is unknown"):
                    server.start(self.data,state["ports"],self.archive)
                inspect.assert_not_called()
                signal_.assert_not_called()
            self.assertTrue(server.endpoints_reserved(state))
            self.assertEqual(server.read_state(self.data),state)
        finally:
            server.reconcile(self.data,"synthetic spawn record; no child exists",
                             expected_record=server.record_digest(state))

    def test_darwin_generation_helpers_refuse_foreign_domain_and_blank_started(self):
        foreign = {"pid": 4242, "data_dir": str(self.data),
                   "domain": {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"},
                   "process": {"pgid": 4242, "started": "Thu Jan 1 00:00:00 2026", "command": "/bin/catcafe"}}
        blank = {"pid": 4242, "data_dir": str(self.data),
                 "domain": {"platform": "darwin"},
                 "process": {"pgid": 4242, "started": "   ", "command": "/bin/catcafe"}}
        empty = {**blank, "process": {"pgid": 4242, "started": "", "command": "/bin/catcafe"}}
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "observation_domain", return_value={"platform": "darwin"}), \
                patch.object(server, "ps", side_effect=AssertionError("must not invoke ps")), \
                patch.object(server, "process_identity", side_effect=AssertionError("must not inspect pid")):
            self.assertFalse(server.same_darwin_start(foreign))
            self.assertFalse(server.superseded(foreign))
            self.assertFalse(server.same_darwin_start(blank))
            self.assertFalse(server.same_darwin_start(empty))
            self.data.mkdir(mode=0o700)
            server.atomic_json(self.data / "server.json", foreign)
            res = server.reconcile(self.data, "foreign linux host record",
                                   expected_record=server.record_digest(foreign))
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
        registry = Path(state["endpoint_directory"]) / "owners.json"
        saved = registry.read_bytes()
        try:
            registry.write_text("{bad json")
            with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
                server.endpoints_reserved(state)
            with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
                server.status(self.data)
            with self.assertRaisesRegex(server.ServerError, re.escape(str(registry))):
                server.managed_source(self.data, started["url"], started["store_id"], check_health=False)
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
                    self.assertFalse(server.healthy(state))
        finally:
            server.stop(self.data)

    def test_damaged_owned_and_release_records_name_server_json(self):
        self.data.mkdir(mode=0o700)
        record_path = self.data / "server.json"
        domain = server.observation_domain()
        # Owned record missing ports / metadata fields must fail naming server.json, not bare KeyError/TypeError.
        ports = free_ports()
        for bad, check_start in (
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain, "phase": "running"}, True),
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain, "phase": "running", "ports": {}}, True),
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain, "phase": "running", "ports": None}, True),
            ({"pid": 4242, "data_dir": str(self.data), "domain": domain, "phase": "running", "ports": ports}, False),
        ):
            server.atomic_json(record_path, bad)
            with self.subTest(bad=sorted(bad)), patch.object(server, "ownership", return_value="owned"):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.status(self.data)
                if check_start:
                    with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                        server.start(self.data, ports, self.archive)
        # Exited record carrying endpoint_directory without store_id/generation must name server.json on release.
        ep_dir = server.endpoint_directory(domain)
        ep_dir.mkdir(parents=True, exist_ok=True)
        for incomplete in (
            {"pid": 4242, "data_dir": str(self.data), "domain": domain,
             "endpoint_directory": str(ep_dir), "phase": "running"},
            {"data_dir": str(self.data), "domain": None,
             "endpoint_directory": str(ep_dir), "phase": "running"},
            {"data_dir": str(self.data), "domain": ["bad"],
             "endpoint_directory": str(ep_dir), "phase": "running"},
        ):
            server.atomic_json(record_path, incomplete)
            with self.subTest(domain=incomplete["domain"]), \
                    patch.object(server, "ownership", return_value="stopped"), \
                    patch.object(server, "live_members", return_value=[]):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.stop(self.data)
        # Unsettled records lacking generation stay unsettled on stop() (never released/deleted),
        # while direct release_endpoints() still names server.json on invalid domain values.
        for bad_domain in (None, ["bad"]):
            marked_bad = {"data_dir": str(self.data), "domain": bad_domain,
                          "endpoint_directory": str(ep_dir), "unsettled": {"reason": "x", "at": "t"}}
            server.atomic_json(record_path, marked_bad)
            with self.subTest(unsettled_domain=bad_domain):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.release_endpoints(marked_bad)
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
        domain = server.observation_domain()
        ports = free_ports()
        base = {"pid": 4242, "data_dir": str(self.data), "domain": domain, "phase": "running",
                "ports": ports, "store_id": "a" * 32, "provider_enabled": False,
                "log": str(self.data / "server.log"), "generation": "g1",
                "endpoint_directory": str(server.endpoint_directory(domain))}
        for variant in (base, {**base, "version": None}, {**base, "version": ""}):
            server.atomic_json(record_path, variant)
            with self.subTest(version=variant.get("version", "<missing>")), \
                    patch.object(server, "endpoints_reserved", return_value=True), \
                    patch.object(server, "build_opener", return_value=EmptyInfoOpener()), \
                    patch.object(server, "ownership", return_value="owned"):
                self.assertFalse(server.healthy(variant))
                with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                    server.describe(variant)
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
        server.LAUNCHED[4242] = handle
        try:
            foreign = {"pid": 4242, "data_dir": str(self.data), "generation": "old-gen",
                       "domain": {"platform": "other"}, "unsettled": {"reason": "x", "at": "t"}}
            server.atomic_json(self.data / "server.json", foreign)
            server.retire_launch(self.data, foreign, release=False)
            self.assertIs(server.LAUNCHED.get(4242), handle)
            same = {"pid": 4242, "data_dir": str(self.data), "generation": "old-gen",
                    "domain": server.observation_domain()}
            server.atomic_json(self.data / "server.json", same)
            with patch.object(server, "superseded", return_value=True):
                server.retire_launch(self.data, same, release=False)
            self.assertIs(server.LAUNCHED.get(4242), handle)
            server.atomic_json(self.data / "server.json", same)
            with patch.object(server, "superseded", return_value=False), \
                    patch.object(server, "end_launch_group", return_value=True):
                server.retire_launch(self.data, same, release=False)
            self.assertIs(server.LAUNCHED.get(4242), handle)
        finally:
            server.LAUNCHED.pop(4242, None)

    def test_nondict_state_handled_without_attribute_error(self):
        for bad in (None, [], "x", ["endpoint_directory"]):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(server.ServerError, r"server\.json"):
                    server.require_launch_metadata(bad)
                with self.assertRaisesRegex(server.ServerError, r"server\.json"):
                    server.describe(bad)
                with self.assertRaisesRegex(server.ServerError, r"server\.json"):
                    server.release_endpoints(bad)
                self.assertFalse(server.healthy(bad))

    def test_launched_eviction_preserves_reused_pid_handle(self):
        replacement = object()
        class SwapOnWait:
            returncode = None
            _cat_cafe_generation = "old-gen"
            def wait(self, timeout=None):
                self.returncode = 0
                server.LAUNCHED[4242] = replacement
        class SwapOnPoll:
            def poll(self):
                server.LAUNCHED[4242] = replacement
                return 0
        try:
            server.LAUNCHED[4242] = SwapOnWait()
            server.reap_launched(4242, "old-gen")
            self.assertIs(server.LAUNCHED.get(4242), replacement)

            server.LAUNCHED[4242] = SwapOnPoll()
            self.assertFalse(server.alive(4242))
            self.assertIs(server.LAUNCHED.get(4242), replacement)

            class ExitedChild:
                pid = 4242
                returncode = 1
                def poll(self):
                    return 1
            def swap_handle(_pid):
                server.LAUNCHED[4242] = replacement
                return None
            ports = free_ports()
            with patch.object(server, "install", return_value=self.data / "bin" / "catcafe"), \
                    patch.object(server, "port_free", return_value=True), \
                    patch.object(server.subprocess, "Popen", return_value=ExitedChild()), \
                    patch.object(server, "process_identity", side_effect=swap_handle), \
                    patch.object(server, "retire_launch", return_value=None):
                with self.assertRaises(server.ServerError):
                    server.start(self.data, ports, self.archive, timeout=1)
            self.assertIs(server.LAUNCHED.get(4242), replacement)
        finally:
            server.LAUNCHED.pop(4242, None)

    def test_canonical_data_dir_rejects_empty_and_blank_paths(self):
        for bad in ("", "   ", Path("   ")):
            with self.subTest(bad=bad), self.assertRaisesRegex(server.ServerError, "--data-dir is empty"):
                server.canonical_data_dir(bad)

    def test_unsupported_platform_is_reported(self):
        with patch.object(server.sys, "platform", "win32"):
            with self.assertRaisesRegex(server.ServerError, "no pinned CAT Cafe release"):
                server.target()

    def test_epoch1_domain_reservation_nul_and_surrogate_boundaries(self):
        # 1. reservation_directory does not depend on ambient state_home() / Path.home() / symlink basename.
        domain = server.observation_domain()
        ep_dir = server.endpoint_directory(domain)
        renamed = ep_dir.parent.parent.parent / "custom-link-name" / "endpoint-reservations" / ep_dir.name
        state = {"domain": domain, "endpoint_directory": str(renamed)}
        with patch.object(server, "state_home", side_effect=AssertionError("must not read ambient state_home")), \
                patch.object(server.Path, "home", side_effect=RuntimeError("no home")):
            self.assertEqual(server.reservation_directory(state), renamed)

        # 2. Embedded NUL bytes rejected cleanly as ServerError (never bare ValueError).
        nul_ep = str(ep_dir).replace("endpoint-reservations", "x\x00y/endpoint-reservations")
        with self.assertRaises(server.ServerError):
            server.reservation_directory({"domain": domain, "endpoint_directory": nul_ep})
        self.assertFalse(server.reservation_identified({"domain": domain, "endpoint_directory": nul_ep}))
        with self.assertRaises(server.ServerError):
            server.canonical_data_dir("/tmp/bad\x00dir")
        with self.assertRaises(server.ServerError):
            server.nonblank_path("/tmp/bad\x00.tar.gz", "--archive")

        # 3. reconcile refuses live same-domain server even if endpoint_directory is malformed,
        #    and fails closed if observation_domain() raises.
        started = server.start(self.data, free_ports(), self.archive)
        try:
            live = server.read_state(self.data)
            damaged = {**live, "endpoint_directory": 7}
            server.atomic_json(self.data / "server.json", damaged)
            self.assertFalse(server.same_domain(damaged))
            with self.assertRaisesRegex(server.ServerError, "still observable|owned and running"):
                server.reconcile(self.data, "attempt on live", expected_record=server.record_digest(damaged))
            self.assertIsNotNone(server.read_state(self.data))
            server.atomic_json(self.data / "server.json", live)
            with patch.object(server, "observation_domain", side_effect=server.ServerError("procfs mismatch")):
                with self.assertRaisesRegex(server.ServerError, "observation domain unavailable"):
                    server.reconcile(self.data, "attempt without domain",
                                     expected_record=server.record_digest(live))
            self.assertIsNotNone(server.read_state(self.data))
        finally:
            server.stop(self.data)

        # 4. Lone UTF-16 surrogates in generation or binary never leak bare UnicodeEncodeError.
        self.assertEqual(server.launch_token_carriers("\ud800"), [])
        self.assertFalse(server.carries_launch(os.getpid(), "\ud800"))
        surrogate_state = {"domain": domain, "phase": "starting", "pid": None,
                           "data_dir": str(self.data), "generation": "\ud800",
                           "binary": "/tmp/\ud800/catcafe"}
        self.assertIsNone(server.interrupted_launch_witness(surrogate_state))

        # 5. interrupted_launch_witness rejects empty or relative binary on macOS.
        for bad_bin in ("", "   ", "relative/catcafe"):
            rec = {"domain": domain, "phase": "starting", "pid": os.getpid(),
                   "data_dir": str(self.data), "generation": "g", "binary": bad_bin}
            with patch.object(server, "process_identity",
                              return_value={"pgid": os.getpid(), "started": "Thu Jan 1 00:00:00 2026",
                                            "command": "/usr/bin/python3 /tmp/relative/catcafe"}), \
                    patch.object(server, "carries_launch", return_value=True):
                self.assertIsNone(server.interrupted_launch_witness(rec), repr(bad_bin))

        # 6. linux_stat preserves raw start_ticks without str(int(...)) normalization.
        fake_stat = b"4242 (catcafe) S 1 4242 " + b"0 " * 16 + b"033 0\n"
        with patch.object(server.Path, "read_bytes", return_value=fake_stat):
            self.assertEqual(server.linux_stat(4242)["start_ticks"], "033")

        # 7. cache_home expands ~ and both XDG_*_HOME reject blank/relative paths.
        with patch.dict(os.environ, {"XDG_CACHE_HOME": "~/mycache"}):
            self.assertEqual(server.cache_home(), (Path.home() / "mycache" / "cat-cafe-skill").resolve())
        for var in ("XDG_CACHE_HOME", "XDG_STATE_HOME"):
            fn = server.cache_home if var == "XDG_CACHE_HOME" else server.state_home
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
            self.assertIn(b"caf\\xe9.local", ascii_err.buffer.getvalue())

            # 2. ours() rejects unsettled records even when phase == "running".
            live = server.read_state(self.data)
            self.assertTrue(server.ours(live))
            self.assertFalse(server.ours({**live, "unsettled": {"reason": "x", "at": "t"}}))

            # 3. managed_source() checks require_launch_metadata and names server.json.
            bad_meta = {**live, "log": ""}
            server.atomic_json(self.data / "server.json", bad_meta)
            with self.assertRaisesRegex(server.ServerError, "server\\.json"):
                server.managed_source(self.data, started["url"], check_health=False)
            server.atomic_json(self.data / "server.json", live)

            # 4. start_locked() rejects already-running server with different version.
            old_ver = {**live, "version": "v0.10.0"}
            server.atomic_json(self.data / "server.json", old_ver)
            with patch.object(server, "healthy", return_value=True):
                with self.assertRaisesRegex(server.ServerError, "different configuration"):
                    server.start(self.data, live["ports"], self.archive)
            server.atomic_json(self.data / "server.json", live)

            # 5. status() fails closed on damaged store/identity.json even when healthy() is False or phase == starting.
            ident = self.data / "store" / "identity.json"
            orig_ident = ident.read_bytes()
            try:
                ident.write_text("{damaged")
                with patch.object(server, "healthy", return_value=False):
                    with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                        server.status(self.data)
                server.atomic_json(self.data / "server.json", {**live, "phase": "starting"})
                with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                    server.status(self.data)
            finally:
                ident.write_bytes(orig_ident)
                server.atomic_json(self.data / "server.json", live)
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
                server.LAUNCHED[4242] = AlreadyReaped()
                self.assertTrue(server.alive(4242))
                self.assertNotIn(4242, server.LAUNCHED)
                server.LAUNCHED[4242] = AlreadyReaped()
                self.assertTrue(server.alive(4242, generation="gen-other"))
                server.LAUNCHED[4242] = AlreadyReaped()
                self.assertFalse(server.alive(4242, generation="gen-old"))
                # Different generation is ignored without polling.
                class OtherGen:
                    returncode = None
                    _cat_cafe_generation = "gen-other"
                    def poll(self):
                        raise AssertionError("must not poll another generation")
                server.LAUNCHED[4242] = OtherGen()
                self.assertTrue(server.alive(4242, generation="gen-mine"))
        finally:
            server.LAUNCHED.pop(4242, None)

        # 7. reserve_endpoints() rejects a second launch for same data_dir or store_id on alternate ports.
        domain = server.observation_domain()
        ep = str(server.endpoint_directory(domain))
        r1 = {"domain": domain, "data_dir": str(self.data), "store_id": "a" * 32,
              "generation": "g1", "ports": free_ports(), "endpoint_directory": ep}
        r2 = {**r1, "generation": "g2", "ports": free_ports()}
        server.reserve_endpoints(r1)
        try:
            with self.assertRaisesRegex(server.ServerError, "reserved by"):
                server.reserve_endpoints(r2)
        finally:
            server.release_endpoints(r1)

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
                    server.admission_deadline(bad_t)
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
        r_orph = {"domain": domain, "data_dir": str(orphan_dir), "store_id": "b" * 32,
                  "generation": "go", "ports": free_ports(), "endpoint_directory": ep}
        server.reserve_endpoints(r_orph)
        try:
            group, = [g for g in server.reservations()["reservations"] if g["owner"]["generation"] == "go"]
            with self.assertRaises(server.ServerError):
                server.reconcile(orphan_dir, "ended", expected_reservation=group["reservation_sha256"],
                                 admission_timeout=-1)
            self.assertFalse(orphan_dir.exists())
        finally:
            server.release_endpoints(r_orph)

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
                    server.cache_home()
        with patch.object(server.os, "environ", {"HOME": "", "XDG_CACHE_HOME": "~/cache"}):
            with self.assertRaises(server.ServerError):
                server.cache_home()

        # 2. read_json_record escapes lone UTF-16 surrogates in duplicate member errors.
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        bad_rec = self.data / "dup.json"
        bad_rec.write_text('{"\\ud800":1,"\\ud800":2}', encoding="utf-8")
        with self.assertRaises(server.ServerError) as cm:
            server.read_json_record(bad_rec)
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
        domain = server.observation_domain()
        ep = str(server.endpoint_directory(domain))
        other_state = {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                       "generation": "gen-b", "endpoint_directory": ep, "phase": "running",
                       "process": ({"pgid": 4242, "boot": domain["boot"], "start_ticks": "10",
                                    "exe": "/bin/x", "cwd": str(self.data), "command": ["/bin/x"]}
                                   if sys.platform == "linux" else
                                   {"pgid": 4242, "started": "Thu Jan 1 00:00:00 2026", "command": "/bin/x"})}
        try:
            server.LAUNCHED[4242] = TaggedUnreaped()
            with patch.object(server.os, "kill", return_value=None), \
                    patch.object(server, "ps", return_value=subprocess.CompletedProcess([], 0, "S", "")), \
                    patch.object(server, "linux_stat", side_effect=FileNotFoundError):
                self.assertTrue(server.alive(4242, "gen-b"))
                self.assertTrue(server.alive(4242, None))
                self.assertIn(4242, server.LAUNCHED)
                server.ours(other_state)
                self.assertIn(4242, server.LAUNCHED)
                server.superseded(other_state)
                self.assertIn(4242, server.LAUNCHED)
                # Active wait_launched (REAPING) skips poll() even for same-gen or bare alive().
                handle = server.LAUNCHED[4242]
                server.REAPING[id(handle)] = 1
                try:
                    self.assertTrue(server.alive(4242, "gen-a"))
                    self.assertTrue(server.alive(4242))
                finally:
                    server.REAPING.pop(id(handle), None)
        finally:
            server.LAUNCHED.pop(4242, None)

        # 5. interrupted_launch_witness rejects omitted/invalid pid and damaged/contradictory process fields.
        base_start = {"phase": "starting", "data_dir": str(self.data), "domain": domain,
                      "generation": "gen-int", "binary": "/bin/catcafe", "endpoint_directory": ep}
        with patch.object(server, "launch_token_carriers", side_effect=AssertionError("must not scan")), \
                patch.object(server, "process_identity", side_effect=AssertionError("must not inspect")):
            for bad in (base_start,
                        {**base_start, "pid": "bad"},
                        {**base_start, "pid": -5},
                        {**base_start, "pid": True},
                        {**base_start, "pid": 1},
                        {**base_start, "pid": None, "process": {}},
                        {**base_start, "pid": 4242, "process": "corrupt"},
                        {**base_start, "pid": 4242, "process": {"pgid": 9999, "boot": domain.get("boot", "b"), "start_ticks": "1"}},
                        {**base_start, "pid": 4242, "generation": "   "},
                        {**base_start, "pid": 4242, "unsettled": {"reason": "x"}}):
                self.assertIsNone(server.interrupted_launch_witness(bad), bad)

        # 6. macOS superseded() requires admitted lstart and uses in_process_domain().
        darwin_state = {"pid": 4242, "data_dir": str(self.data), "domain": {"platform": "darwin"},
                        "endpoint_directory": 7, "generation": "g1",
                        "process": {"pgid": 4242, "started": "Sun Dec  6 11:47:37 2026", "command": "/bin/c"}}
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "observation_domain", return_value={"platform": "darwin"}):
            with patch.object(server, "process_identity",
                              return_value={"pgid": 4242, "started": "Sun Dec 6 11:47:37 2026", "command": "/bin/c"}):
                self.assertFalse(server.superseded(darwin_state))
                for bad_started in (" Sun Dec 6 11:47:37 2026", "2026-12-06T11:47:37Z", "not-a-date", "Thu Feb 30 00:00:00 2026"):
                    bad_st = {**darwin_state, "process": {**darwin_state["process"], "started": bad_started}}
                    self.assertFalse(server.superseded(bad_st), bad_started)
            with patch.object(server, "process_identity",
                              return_value={"pgid": 4242, "started": "Mon Dec 7 00:00:00 2026", "command": "/bin/c"}):
                self.assertTrue(server.superseded(darwin_state))
            with patch.object(server, "process_identity",
                              return_value={"pgid": 4242, "started": "", "command": "/bin/c"}):
                self.assertFalse(server.superseded(darwin_state))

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

        # 8. start --enable-providers rejects missing/whitespace keys before creating data dir.
        fresh_dir = Path(self.tmp.name) / "no-creds"
        for env_patch in ({}, {"OPENAI_API_KEY": "   "}, {"OPENAI_API_KEY": "sk-ok", "ANTHROPIC_API_KEY": "\t"}):
            cleaned = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")}
            with patch.object(server.os, "environ", {**cleaned, **env_patch}):
                with self.assertRaises(server.ServerError):
                    server.start(fresh_dir, free_ports(), self.archive, providers=True)
            self.assertFalse(fresh_dir.exists())

        # 9. reconcile() refuses live token carriers even when leader is stopped/unsettled or non-starting,
        # and fails closed on strict ps/procfs errors; status() surfaces live carrier as unsettled.
        rec_dir = (Path(self.tmp.name) / "reconcile-live").resolve()
        rec_dir.mkdir(mode=0o700)
        rec = {"pid": 999999, "phase": "running", "data_dir": str(rec_dir), "domain": domain,
               "generation": "gen-plugin", "unsettled": {"reason": "test", "at": "20261206T000000Z"}}
        server.atomic_json(rec_dir / "server.json", rec)
        digest = server.record_digest(rec)
        with patch.object(server, "carries_launch", return_value=False), \
                patch.object(server, "launch_token_carriers", return_value=[100001]):
            with self.assertRaisesRegex(server.ServerError, "still observable"):
                server.reconcile(rec_dir, "still running plugin", expected_record=digest)
        rec_unmarked = {k: v for k, v in rec.items() if k != "unsettled"}
        server.atomic_json(rec_dir / "server.json", rec_unmarked)
        with patch.object(server, "ownership", return_value="stopped"), \
                patch.object(server, "launch_token_carriers", return_value=[100001]):
            self.assertEqual(server.status(rec_dir).get("launch_group"), "unsettled")
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "run_ps", return_value=subprocess.CompletedProcess([], 1, "", "err")):
            self.assertEqual(server.launch_token_carriers("g"), [])
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server.launch_token_carriers("g", strict=True)
        def fail_env(pid, *, strict=False):
            if strict:
                raise server.ServerError("process inspection failed; retain record")
            return None
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "darwin_process_environ", side_effect=fail_env):
            self.assertFalse(server.carries_launch(4242, "g"))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server.carries_launch(4242, "g", strict=True)
        # Linux strict inspection propagates EIO (unlike ENOENT/EACCES) and retire_launch uses in_process_domain.
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "linux_stat", side_effect=OSError(errno.EIO, "io")):
            self.assertIsNone(server.linux_generation(4242))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server.linux_generation(4242, strict=True)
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
            server.LAUNCHED[4242] = ReapMe()
            with patch.object(server, "end_launch_group", return_value=True), \
                    patch.object(server, "superseded", return_value=False):
                server.retire_launch(rec_dir, {"pid": 4242, "data_dir": str(rec_dir),
                                               "domain": domain, "endpoint_directory": 7,
                                               "generation": "g1"}, release=False)
            self.assertEqual(waited, [5])
            self.assertNotIn(4242, server.LAUNCHED)
        finally:
            server.LAUNCHED.pop(4242, None)
        # signal_unreaped_group does not signal if handle already exited.
        class AlreadyDone:
            pid = 4242
            returncode = None
            def poll(self):
                self.returncode = 0
                return 0
        with patch.object(server, "signal_group", side_effect=AssertionError("must not signal exited child")):
            self.assertFalse(server.signal_unreaped_group(AlreadyDone(), signal.SIGTERM))
        shutil.rmtree(rec_dir)

        # 10. start_locked() and managed_source() eagerly name damaged store/identity.json and avoid double probe.
        ports = free_ports()
        started = server.start(self.data, ports, self.archive)
        try:
            live = server.read_state(self.data)
            ident = self.data / "store" / "identity.json"
            orig_ident = ident.read_bytes()
            try:
                # Non-running owned phase still names damaged identity.json in start_locked and managed_source.
                server.atomic_json(self.data / "server.json", {**live, "phase": "stopping"})
                ident.write_text("{damaged", encoding="utf-8")
                with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                    server.start(self.data, ports, self.archive)
                with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                    server.managed_source(self.data, started["url"], check_health=False)
                # Explicit wrong --archive fails even when server is already running.
                ident.write_bytes(orig_ident)
                server.atomic_json(self.data / "server.json", live)
                with self.assertRaisesRegex(server.ServerError, "not the pinned"):
                    server.start(self.data, ports, wrong)
                # Promoting phase="starting" probes healthy() once without torn write on flap.
                server.atomic_json(self.data / "server.json", {**live, "phase": "starting"})
                calls = []
                def probe_once(_st):
                    calls.append(1)
                    return len(calls) == 1
                with patch.object(server, "healthy", side_effect=probe_once):
                    promoted = server.start(self.data, ports, self.archive)
                self.assertTrue(promoted["already_running"])
                self.assertEqual(len(calls), 1)
                self.assertEqual(server.read_state(self.data)["phase"], "running")
            finally:
                ident.write_bytes(orig_ident)
                server.atomic_json(self.data / "server.json", live)
        finally:
            server.stop(self.data)

        # 11. reserve_endpoints honors admission_timeout=0 when registry .lock is held.
        ep_dir = server.endpoint_directory(domain)
        ep_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        holder = os.open(ep_dir / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
            t0 = time.monotonic()
            with self.assertRaises(server.Busy):
                server.reserve_endpoints(
                    {"domain": domain, "data_dir": str(self.data), "store_id": "c" * 32,
                     "generation": "g-busy", "ports": free_ports(), "endpoint_directory": str(ep_dir)},
                    admission_timeout=0)
            self.assertLess(time.monotonic() - t0, 5.0)
        finally:
            os.close(holder)

    def test_epoch3_regressions(self):
        domain = server.observation_domain()

        # 1. end_launch_group() and status() stay unsettled on detached generation carriers,
        # inspection errors, and unproven same-pgid members (even when superseded or pid=None).
        state_det = {"pid": 4242, "generation": "gen-detached", "domain": domain, "phase": "running"}
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "superseded", return_value=True), \
                patch.object(server, "group_members", side_effect=AssertionError("must not read pgid")), \
                patch.object(server, "launch_token_carriers", return_value=[55555]):
            self.assertFalse(server.end_launch_group(state_det))
            self.assertTrue(server.launch_remnants_unsettled(state_det))
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "superseded", return_value=False), \
                patch.object(server, "live_members", return_value=[]), \
                patch.object(server, "launch_token_carriers", side_effect=server.ServerError("boom")):
            self.assertFalse(server.end_launch_group(state_det))
            self.assertTrue(server.launch_remnants_unsettled(state_det))
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "launch_token_carriers", return_value=[55555]):
            self.assertFalse(server.end_launch_group({
                "pid": None, "generation": "gen-detached", "domain": domain, "phase": "starting",
                "unsettled": {"reason": "r", "at": "20261206T000000Z"},
            }))
        # Unmarked stopped record in status() reports launch_group: unsettled on scan error or unproven pgid member.
        st_dir = (Path(self.tmp.name) / "status-unsettled").resolve()
        st_dir.mkdir(mode=0o700)
        st_rec = {"pid": 999998, "phase": "running", "data_dir": str(st_dir), "domain": domain, "generation": "gen-st"}
        server.atomic_json(st_dir / "server.json", st_rec)
        with patch.object(server, "ownership", return_value="stopped"), \
                patch.object(server, "live_members", return_value=[]), \
                patch.object(server, "launch_token_carriers", side_effect=server.ServerError("ps failed")):
            self.assertEqual(server.status(st_dir).get("launch_group"), "unsettled")
        with patch.object(server, "ownership", return_value="stopped"), \
                patch.object(server, "superseded", return_value=False), \
                patch.object(server, "live_members", return_value=[999997]):
            self.assertEqual(server.status(st_dir).get("launch_group"), "unsettled")

        # 2. shutdown_observation() uses strict=True and returns "unwitnessed" on transient ps/procfs failures.
        d_state = {"pid": 4242, "domain": {"platform": "darwin"}, "generation": "g",
                   "process": {"pgid": 4242, "started": "Thu Jan  1 00:00:00 2026", "command": "/bin/c"}}
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "observation_domain", return_value={"platform": "darwin"}), \
                patch.object(server, "ownership", return_value="unknown"), \
                patch.object(server, "run_ps", side_effect=OSError(errno.EAGAIN, "fork")):
            self.assertEqual(server.shutdown_observation(d_state), "unwitnessed")
        l_state = {"pid": 4242, "domain": {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"},
                   "generation": "g", "process": {"boot": "b1", "start_ticks": "42"}}
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "observation_domain", return_value=l_state["domain"]), \
                patch.object(server, "ownership", return_value="unknown"), \
                patch.object(server, "linux_stat", side_effect=OSError(errno.EIO, "io")):
            self.assertEqual(server.shutdown_observation(l_state), "unwitnessed")

        # 3. Single-owner darwin_start_key(): rejects trailing newline, wrong weekday, and bad witnesses everywhere.
        self.assertEqual(server.darwin_start_key("Thu Jan  1 00:00:00 2026"), "Thu Jan 1 00:00:00 2026")
        for bad_ts in ("Thu Jan  1 00:00:00 2026\n", "Mon Jan 1 00:00:00 2026", "recorded start", "Feb 30 00:00:00 2026"):
            self.assertIsNone(server.darwin_start_key(bad_ts), repr(bad_ts))
            with patch.object(server.sys, "platform", "darwin"):
                self.assertFalse(server.complete_process_witness({"pid": 4242}, {"pgid": 4242, "started": bad_ts, "command": "/bin/c"}))
                self.assertFalse(server.same_process({"pgid": 4242, "started": bad_ts, "command": "/bin/c"},
                                                     {"pgid": 4242, "started": bad_ts, "command": "/bin/c"}))
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "alive", return_value=True), \
                patch.object(server, "run_ps", side_effect=OSError(errno.EAGAIN, "fork")):
            self.assertIsNone(server.process_identity(4242))

        # 4. strict=True forwarded to in_process_domain() and linux_generation() handles UnicodeDecodeError / bad key.
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "in_process_domain", side_effect=server.ServerError("domain err")) as ipd:
            with self.assertRaisesRegex(server.ServerError, "domain err"):
                server.generation_relation(l_state, strict=True)
            ipd.assert_called_once_with(l_state, strict=True)
        with patch.object(server.sys, "platform", "darwin"), \
                patch.object(server, "in_process_domain", side_effect=server.ServerError("domain err")) as ipd:
            with self.assertRaisesRegex(server.ServerError, "domain err"):
                server.same_darwin_start(d_state, strict=True)
            ipd.assert_called_once_with(d_state, strict=True)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "linux_stat", return_value={"state": "S", "pgid": 4242, "start_ticks": "00123"}), \
                patch.object(server.Path, "read_text", return_value="b1\n"):
            self.assertIsNone(server.linux_generation(4242))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server.linux_generation(4242, strict=True)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "linux_stat", return_value={"state": "S", "pgid": 4242, "start_ticks": "123"}), \
                patch.object(server.Path, "read_text", side_effect=UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")):
            self.assertIsNone(server.linux_generation(4242))
            with self.assertRaisesRegex(server.ServerError, "inspection failed"):
                server.linux_generation(4242, strict=True)

        # 5. reconcile --expected-reservation refuses live generation token carriers.
        orph = (Path(self.tmp.name) / "orphan-live-carrier").resolve()
        orph.mkdir(mode=0o700)
        ep_dir = server.endpoint_directory(domain)
        orecord = {"domain": domain, "data_dir": str(orph), "store_id": "d" * 32,
                   "generation": "gen-orphan-live", "ports": free_ports(), "endpoint_directory": str(ep_dir)}
        server.reserve_endpoints(orecord)
        try:
            group = next(g for g in server.reservations()["reservations"]
                         if g["owner"]["generation"] == "gen-orphan-live")
            with patch.object(server, "launch_token_carriers", return_value=[77777]):
                with self.assertRaisesRegex(server.ServerError, "still observable"):
                    server.reconcile(orph, "ended", expected_reservation=group["reservation_sha256"])
            self.assertTrue(server.endpoints_reserved(orecord))
        finally:
            server.release_endpoints(orecord)

        # 6. macOS KERN_PROCARGS2 ignores argv and space-split unrelated env values, matches true envp only.
        if sys.platform == "darwin":
            gen_tok = f"e3tok-{secrets.token_hex(8)}"
            p_argv = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)", "", f"{server.LAUNCH_ENV}={gen_tok}"],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")},
            )
            p_other = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "NOTE": f"saw {server.LAUNCH_ENV}={gen_tok} stop"},
            )
            p_real = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), server.LAUNCH_ENV: gen_tok},
            )
            try:
                time.sleep(0.15)
                self.assertFalse(server.carries_launch(p_argv.pid, gen_tok))
                self.assertFalse(server.carries_launch(p_other.pid, gen_tok))
                self.assertTrue(server.carries_launch(p_real.pid, gen_tok))
                self.assertEqual(server.launch_token_carriers(gen_tok, strict=True), [p_real.pid])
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
        server.REAPING[id(dp)] = 2
        try:
            self.assertFalse(server.signal_unreaped_group(dp, signal.SIGKILL))
            self.assertFalse(server.child_exited(dp))
        finally:
            server.REAPING.pop(id(dp), None)

        # 8. --archive escapes lone surrogates and cold-cache install normalizes OSError to ServerError.
        with self.assertRaises(server.ServerError) as ctx:
            server.verify_explicit_archive(Path("/tmp/bad-\ud800.tar.gz"), "0" * 64, "a.tar.gz")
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
                  "domain": domain, "generation": "g-own", "store_id": "e" * 32,
                  "ports": ports_a, "endpoint_directory": str(ep_dir)}
        server.atomic_json(bad_own / "server.json", st_own)
        with patch.object(server, "persist_witness", return_value="owned"), \
                patch.object(server, "endpoints_reserved", return_value=True):
            with self.assertRaisesRegex(server.ServerError, "identity\\.json"):
                server.start_locked(bad_own, ports_b, None, 1, False)

        # 10. healthy() catches RecursionError; read_json_record() bounds deep JSON naming the file.
        deep_rec = bad_own / "deep.json"
        deep_rec.write_text('{"a":' * (server.MAX_RECORD_NESTING + 5) + "1" + "}" * (server.MAX_RECORD_NESTING + 5))
        with self.assertRaisesRegex(server.ServerError, "deep\\.json"):
            server.read_json_record(deep_rec)
        class FakeResp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): return b"{}"
        class FakeOpener:
            def open(self, url, timeout=2): return FakeResp()
        with patch.object(server, "same_domain", return_value=True), \
                patch.object(server, "endpoints_reserved", return_value=True), \
                patch.object(server, "build_opener", return_value=FakeOpener()) as bo, \
                patch.object(server.json, "loads", side_effect=RecursionError("deep")) as jl:
            self.assertFalse(server.healthy({"ports": ports_a, "version": server.VERSION}))
        self.assertEqual(bo.call_count, 1)
        self.assertEqual(jl.call_count, 1)

    def test_epoch4_regressions(self):
        import ctypes
        import struct
        domain = server.observation_domain()
        ep_dir = server.endpoint_directory(domain)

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
            got = server.darwin_process_environ(4242, strict=True)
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
                self.assertIsNone(server.darwin_process_environ(4242, strict=False))
                with self.assertRaisesRegex(server.ServerError, "process inspection failed"):
                    server.darwin_process_environ(4242, strict=True)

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
                self.assertEqual(server.darwin_process_environ(4242, strict=True),
                                 [b"CAT_CAFE_SKILL_GENERATION=first", b"AFTER=1"])
        if sys.platform == "darwin":
            tok = f"e4empty-{secrets.token_hex(8)}"
            proc = subprocess.Popen(
                ["", "-c", "import time; time.sleep(5)"],
                executable=sys.executable,
                env={server.LAUNCH_ENV: tok, "PATH": os.environ.get("PATH", "/usr/bin:/bin")},
            )
            try:
                time.sleep(0.15)
                self.assertTrue(server.carries_launch(proc.pid, tok, strict=True))
                self.assertEqual(server.launch_token_carriers(tok, strict=True), [proc.pid])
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
        server.REAPING[id(fake_proc)] = 1
        try:
            with patch.object(server.subprocess, "Popen", return_value=fake_proc), \
                    patch.object(server, "observe_identity", side_effect=server.ServerError("boom")), \
                    patch.object(server, "retire_launch", side_effect=AssertionError("must not retire live leader")):
                with self.assertRaisesRegex(server.ServerError, "exit not established"):
                    server.start_locked(reap_dir, free_ports(), self.archive, 1, False)
            retained = server.read_state(reap_dir)
            self.assertIsNotNone(retained)
            self.assertNotIn("unsettled", retained)
            self.assertIs(server.LAUNCHED.get(fake_proc.pid), fake_proc)
            server.release_endpoints(retained)
        finally:
            server.REAPING.pop(id(fake_proc), None)
            server.LAUNCHED.pop(fake_proc.pid, None)

        # 4 & 5. release_endpoints honors admission_timeout; stop/reconcile propagate Busy without stray archives;
        # reconcile --expected-record leaves zero .reconciled-* files on damaged owners.json or busy lock.
        rec_dir = (Path(self.tmp.name) / "rec-busy").resolve()
        rec_dir.mkdir(mode=0o700)
        rec_ports = free_ports()
        rec_state = {"pid": 999991, "version": server.VERSION, "binary": "/bin/catcafe",
                     "ports": rec_ports, "data_dir": str(rec_dir), "log": str(rec_dir / "server.log"),
                     "store_id": "f" * 32, "provider_enabled": False, "generation": "gen-rec-busy",
                     "domain": domain, "endpoint_directory": str(ep_dir), "phase": "running"}
        server.reserve_endpoints(rec_state)
        server.atomic_json(rec_dir / "server.json", rec_state)
        rec_sha = server.record_digest(rec_state)
        try:
            with server.locked(ep_dir / ".lock"):
                t0 = time.monotonic()
                with self.assertRaises(server.Busy):
                    server.release_endpoints(rec_state, admission_timeout=0, busy_as_error=False)
                with self.assertRaises(server.ServerError) as cm_err:
                    server.release_endpoints(rec_state, admission_timeout=0, busy_as_error=True)
                self.assertNotIsInstance(cm_err.exception, server.Busy)
                with patch.object(server, "ownership", return_value="stopped"), \
                        patch.object(server, "live_members", return_value=[]), \
                        patch.object(server, "launch_token_carriers", return_value=[]):
                    with self.assertRaises(server.Busy):
                        server.stop(rec_dir, admission_timeout=0)
                with patch.object(server, "ownership", return_value="stopped"), \
                        patch.object(server, "carries_launch", return_value=False), \
                        patch.object(server, "launch_token_carriers", return_value=[]):
                    with self.assertRaises(server.Busy):
                        server.reconcile(rec_dir, "ended", expected_record=rec_sha, admission_timeout=0)
                self.assertLess(time.monotonic() - t0, 5.0)
            self.assertEqual(list(rec_dir.glob("server.json.reconciled-*")), [])
            self.assertIsNotNone(server.read_state(rec_dir))
            owners_path = ep_dir / "owners.json"
            orig_owners = owners_path.read_bytes()
            try:
                owners_path.write_text("{corrupt")
                with patch.object(server, "ownership", return_value="stopped"), \
                        patch.object(server, "carries_launch", return_value=False), \
                        patch.object(server, "launch_token_carriers", return_value=[]):
                    with self.assertRaisesRegex(server.ServerError, "owners\\.json"):
                        server.reconcile(rec_dir, "ended", expected_record=rec_sha, admission_timeout=0)
                self.assertEqual(list(rec_dir.glob("server.json.reconciled-*")), [])
                self.assertIsNotNone(server.read_state(rec_dir))
            finally:
                owners_path.write_bytes(orig_owners)
        finally:
            server.release_endpoints(rec_state)

        # 6. start_locked converts Busy -> ServerError after retiring a stopped predecessor, keeping fresh-dir Busy.
        fresh_dir = (Path(self.tmp.name) / "fresh-busy").resolve()
        fresh_dir.mkdir(mode=0o700)
        with patch.object(server, "install", side_effect=server.Busy("cache busy")):
            with self.assertRaises(server.Busy):
                server.start_locked(fresh_dir, free_ports(), self.archive, 1, False)
        for target_fn in ("install", "reserve_endpoints"):
            pred_dir = (Path(self.tmp.name) / f"pred-busy-{target_fn}").resolve()
            pred_dir.mkdir(mode=0o700)
            pred_rec = {"pid": 999992, "phase": "running", "data_dir": str(pred_dir),
                        "domain": domain, "generation": f"g-{target_fn}"}
            server.atomic_json(pred_dir / "server.json", pred_rec)
            with patch.object(server, "ownership", return_value="stopped"), \
                    patch.object(server, "retire_launch", return_value={}), \
                    patch.object(server, target_fn, side_effect=server.Busy("lock busy")):
                with self.assertRaises(server.ServerError) as cm_pred:
                    server.start_locked(pred_dir, free_ports(), self.archive, 1, False)
                self.assertNotIsInstance(cm_pred.exception, server.Busy)

        # 7. read_json_record names the file path on post-open fd OSError (fstat / dup / read).
        io_rec = fresh_dir / "fderr.json"
        io_rec.write_text("{}")
        with patch.object(server.os, "fstat", side_effect=OSError(errno.EIO, "fstat failed")):
            with self.assertRaisesRegex(server.ServerError, "fderr\\.json"):
                server.read_json_record(io_rec)
        with patch.object(server.os, "dup", side_effect=OSError(errno.EMFILE, "too many files")):
            with self.assertRaisesRegex(server.ServerError, "fderr\\.json"):
                server.read_json_record(io_rec)
        class FailingReader:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): raise OSError(errno.EIO, "read failed")
        def bad_fdopen(fd, *a, **kw):
            server.os.close(fd)
            return FailingReader()
        with patch.object(server.os, "fdopen", side_effect=bad_fdopen):
            with self.assertRaisesRegex(server.ServerError, "fderr\\.json"):
                server.read_json_record(io_rec)

        # 8. Single-owner is_reserving_intent: unsettled beats reserving; malformed reserving is checked;
        # unsettled without generation remains unsettled.
        valid_reserving = {"phase": "reserving", "pid": None, "data_dir": str(fresh_dir),
                           "generation": "g-res", "store_id": "a" * 32,
                           "endpoint_directory": str(ep_dir), "ports": free_ports(), "domain": domain}
        self.assertTrue(server.is_reserving_intent(valid_reserving))
        both = {**valid_reserving, "unsettled": {"reason": "x", "at": "20261206T000000Z"}}
        self.assertFalse(server.is_reserving_intent(both))
        self.assertEqual(server.ownership(both), "stopped")
        self.assertTrue(server.launch_remnants_unsettled(both))
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "launch_token_carriers", return_value=[88888]):
            self.assertFalse(server.end_launch_group(both))
        malformed_reserving = {**valid_reserving, "pid": 4242}
        self.assertFalse(server.is_reserving_intent(malformed_reserving))
        self.assertEqual(server.ownership(malformed_reserving), "unknown")
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "superseded", return_value=False), \
                patch.object(server, "live_members", return_value=[4242]), \
                patch.object(server, "carries_launch", return_value=False):
            self.assertTrue(server.launch_remnants_unsettled(malformed_reserving))
            self.assertFalse(server.end_launch_group(malformed_reserving))
        self.assertFalse(server.end_launch_group({"pid": None, "generation": "",
                                                  "unsettled": {"reason": "x", "at": "20261206T000000Z"}}))

        # 9. ServerError and Busy sanitize lone UTF-16 surrogates.
        for exc_cls in (server.ServerError, server.Busy):
            err = exc_cls("bad \ud800 segment")
            self.assertEqual(str(err), "bad \\ud800 segment")
            str(err).encode("utf-8")

    def test_epoch5_regressions(self):
        # 1. read_json_record wraps open-time OSError and UnicodeEncodeError as ServerError naming file.
        missing = self.data / "absent.json"
        self.assertIsNone(server.read_json_record(missing))
        target = self.data / "owners.json"
        for exc in (
            PermissionError(errno.EACCES, "Permission denied"),
            OSError(errno.ELOOP, "Too many levels of symbolic links"),
            NotADirectoryError(errno.ENOTDIR, "Not a directory"),
            OSError(errno.EIO, "I/O error"),
        ):
            with patch.object(server.os, "open", side_effect=exc):
                with self.assertRaisesRegex(server.ServerError, re.escape(str(target))):
                    server.read_json_record(target)
        surrogate_path = Path("/nonexistent/\ud800/server.json")
        with self.assertRaisesRegex(server.ServerError, r"\\ud800/server\.json") as cm_sur:
            server.read_json_record(surrogate_path)
        str(cm_sur.exception).encode("utf-8")
        # Real dangling symlink fails closed with ServerError naming the symlink path.
        dangling = self.data / "dangling.json"
        dangling.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        dangling.parent.chmod(0o700)
        dangling.symlink_to(self.data / "nowhere")
        try:
            with self.assertRaisesRegex(server.ServerError, re.escape(str(dangling))):
                server.read_json_record(dangling)
        finally:
            dangling.unlink()

        # 2. reserve_endpoints validates owner/timeout before mkdir and wraps pre-write mkdir/.lock OSError,
        #    so start_locked unlinks transient phase='reserving' server.json without spurious cleanup error.
        domain = server.observation_domain()
        ep_dir = server.endpoint_directory(domain)
        bad_root = self.data.parent / "should-not-exist"
        bad_ep = bad_root / "endpoint-reservations" / server.network_domain_key(domain)
        ports = free_ports()
        with patch.object(Path, "mkdir", side_effect=AssertionError("must not call mkdir")):
            with self.assertRaisesRegex(server.ServerError, "invalid reservation owner"):
                server.reserve_endpoints({"ports": ports, "domain": domain,
                                          "endpoint_directory": str(bad_ep), "data_dir": str(self.data)})
        self.assertFalse(bad_root.exists())
        valid_state = {"ports": ports, "domain": domain, "endpoint_directory": str(bad_ep),
                       "data_dir": str(self.data), "store_id": "a" * 32, "generation": "g1"}
        with patch.object(Path, "mkdir", side_effect=AssertionError("must not call mkdir")):
            with self.assertRaisesRegex(server.ServerError, "admission timeout"):
                server.reserve_endpoints(valid_state, admission_timeout=-1)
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
        with patch.object(server, "atomic_json", side_effect=OSError(errno.EIO, "sync failed")):
            with self.assertRaises(OSError):
                server.reserve_endpoints({**valid_state, "endpoint_directory": str(ep_dir)})

        # 3. store_identity() names the exact offending path when store, identity.json, or a member is a symlink.
        sym_dir = self.data.parent / "sym-store-case"
        sym_dir.mkdir()
        (sym_dir / "store").symlink_to(self.data.parent / "elsewhere")
        with self.assertRaisesRegex(server.ServerError, re.escape(str(sym_dir / "store"))):
            server.store_identity(sym_dir)
        (sym_dir / "store").unlink()
        (sym_dir / "store").mkdir()
        (sym_dir / "store" / "identity.json").symlink_to(self.data.parent / "other.json")
        with self.assertRaisesRegex(server.ServerError, re.escape(str(sym_dir / "store" / "identity.json"))):
            server.store_identity(sym_dir)
        (sym_dir / "store" / "identity.json").unlink()
        (sym_dir / "store" / "traces").symlink_to(self.data.parent / "other-traces")
        with self.assertRaisesRegex(server.ServerError, re.escape(str(sym_dir / "store" / "traces"))):
            server.store_identity(sym_dir, create=True)

        # 4. Unmarked records with valid pid but missing/blank generation inspect domain and live_members.
        for legacy in (
            {"pid": 4242, "domain": domain, "phase": "running"},
            {"pid": 4242, "domain": domain, "generation": "   ", "phase": "running"},
        ):
            with patch.object(server, "in_process_domain", return_value=True), \
                    patch.object(server, "superseded", return_value=False), \
                    patch.object(server, "live_members", return_value=[4243]) as lm, \
                    patch.object(server, "signal_group", side_effect=AssertionError("must not signal")):
                self.assertTrue(server.launch_remnants_unsettled(legacy))
                self.assertFalse(server.end_launch_group(legacy))
                self.assertGreaterEqual(lm.call_count, 2)
            with patch.object(server, "in_process_domain", return_value=False):
                self.assertTrue(server.launch_remnants_unsettled(legacy))
                self.assertFalse(server.end_launch_group(legacy))
            with patch.object(server, "in_process_domain", return_value=True), \
                    patch.object(server, "superseded", return_value=False), \
                    patch.object(server, "live_members", side_effect=server.ServerError("ps failed")):
                self.assertTrue(server.launch_remnants_unsettled(legacy))
                self.assertFalse(server.end_launch_group(legacy))
            with patch.object(server, "in_process_domain", return_value=True), \
                    patch.object(server, "superseded", return_value=False), \
                    patch.object(server, "live_members", return_value=[]):
                self.assertFalse(server.launch_remnants_unsettled(legacy))
                self.assertTrue(server.end_launch_group(legacy))

    def test_epoch6_regressions(self):
        # 1. Unmarked records without generation pass None (not _UNSET) to live_members(),
        #    leaving unrelated generation-tagged LAUNCHED handles unpolled and unevicted.
        domain = server.observation_domain()
        polled = []

        class TaggedHandle:
            pid = 4242
            returncode = None
            _cat_cafe_generation = "gen-other-launch"

            def poll(self):
                polled.append("polled")
                self.returncode = 0
                return 0

        legacy = {"pid": 4242, "domain": domain, "phase": "running"}
        with server.LAUNCHED_LOCK:
            prev = server.LAUNCHED.get(4242)
            server.LAUNCHED[4242] = TaggedHandle()
        try:
            def probe_only_kill(pid, sig):
                self.assertEqual(sig, 0)
                return None

            with patch.object(server, "in_process_domain", return_value=True), \
                    patch.object(server, "superseded", return_value=False), \
                    patch.object(server, "group_members", return_value=[4242]), \
                    patch.object(server.os, "kill", side_effect=probe_only_kill):
                with patch.object(server, "live_members", return_value=[4242]) as lm_spy:
                    self.assertTrue(server.launch_remnants_unsettled(legacy))
                    self.assertFalse(server.end_launch_group(legacy))
                    self.assertEqual(lm_spy.call_args_list, [((4242, None), {}), ((4242, None), {})])
                with patch.object(server, "linux_stat", return_value={"state": "S", "pgid": 4242, "start_ticks": "1"}), \
                        patch.object(server, "ps", return_value=subprocess.CompletedProcess(["ps"], 0, "S\n", "")):
                    self.assertTrue(server.launch_remnants_unsettled(legacy))
                    self.assertFalse(server.end_launch_group(legacy))
            self.assertEqual(polled, [])
            with server.LAUNCHED_LOCK:
                self.assertIn(4242, server.LAUNCHED)
        finally:
            with server.LAUNCHED_LOCK:
                if prev is None:
                    server.LAUNCHED.pop(4242, None)
                else:
                    server.LAUNCHED[4242] = prev

        # 2. reconcile --expected-record runs launch_token_carriers(gen, strict=True) even when
        #    in_process_domain() is False (pid_ns/net_ns mismatch or missing domain), without
        #    inspecting foreign numeric PIDs.
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        child_dom = {"platform": "linux", "boot": "b1", "pid_ns": "pid:[100]", "net_ns": "net:[200]"}
        ports = free_ports()
        ep_linux = server.endpoint_directory(child_dom)
        for label, cur_dom, rec_dom in (
            ("parent_pid_ns", {**child_dom, "pid_ns": "pid:[1]"}, child_dom),
            ("other_net_ns", {**child_dom, "net_ns": "net:[999]"}, child_dom),
            ("missing_domain", child_dom, None),
        ):
            rec = {"pid": 4242, "phase": "running", "data_dir": str(self.data),
                   "ports": ports, "generation": f"gen-{label}", "store_id": "a" * 32,
                   "endpoint_directory": str(ep_linux)}
            if rec_dom is not None:
                rec["domain"] = rec_dom
            server.atomic_json(self.data / "server.json", rec)
            reserve_rec = {**rec, "domain": child_dom}
            server.reserve_endpoints(reserve_rec)
            try:
                with patch.object(server.sys, "platform", "linux"), \
                        patch.object(server, "observation_domain", return_value=cur_dom), \
                        patch.object(server, "recorded_process_running",
                                     side_effect=AssertionError("must not inspect foreign numeric PID")), \
                        patch.object(server, "carries_launch",
                                     side_effect=AssertionError("must not inspect foreign numeric PID")), \
                        patch.object(server, "launch_token_carriers", return_value=[9999]) as ltc:
                    with self.assertRaisesRegex(server.ServerError, "generation still observable"):
                        server.reconcile(self.data, "attempt while live",
                                         expected_record=server.record_digest(rec))
                    ltc.assert_called_once_with(f"gen-{label}", strict=True)
                self.assertIsNotNone(server.read_state(self.data))
                self.assertTrue(server.endpoints_reserved(reserve_rec))
                with patch.object(server.sys, "platform", "linux"), \
                        patch.object(server, "observation_domain", return_value=cur_dom), \
                        patch.object(server, "launch_token_carriers",
                                     side_effect=server.ServerError("process inspection failed")):
                    with self.assertRaisesRegex(server.ServerError, "process inspection failed"):
                        server.reconcile(self.data, "inspection broken",
                                         expected_record=server.record_digest(rec))
            finally:
                server.release_endpoints(reserve_rec)
                (self.data / "server.json").unlink(missing_ok=True)
        # Foreign record without generation still reconciles without scanning local token carriers.
        no_gen = {"pid": 4242, "phase": "running", "data_dir": str(self.data), "domain": child_dom}
        server.atomic_json(self.data / "server.json", no_gen)
        with patch.object(server.sys, "platform", "linux"), \
                patch.object(server, "observation_domain", return_value={**child_dom, "pid_ns": "pid:[1]"}), \
                patch.object(server, "launch_token_carriers",
                             side_effect=AssertionError("must not scan without generation")):
            done = server.reconcile(self.data, "no-gen foreign ended",
                                    expected_record=server.record_digest(no_gen))
            self.assertEqual(done["status"], "reconciled")

        # 3. Marked pre-reservation legacy records lacking generation re-examine live_members(pgid, None)
        #    and settle once empty (without signalling), while missing-pid or endpoint-bearing records stay unsettled.
        marked_legacy = {"pid": 4242, "domain": domain, "data_dir": str(self.data), "phase": "running",
                         "unsettled": {"reason": "launch group not established ended", "at": "20261206T000000Z"}}
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "superseded", return_value=False), \
                patch.object(server, "signal_group", side_effect=AssertionError("must not signal")):
            with patch.object(server, "live_members", return_value=[4243]) as lm_busy:
                self.assertFalse(server.end_launch_group(marked_legacy))
                lm_busy.assert_called_once_with(4242, None)
            with patch.object(server, "live_members", return_value=[]) as lm_done:
                self.assertTrue(server.end_launch_group(marked_legacy))
                lm_done.assert_called_once_with(4242, None)
        marked_modern_damaged = {**marked_legacy, "endpoint_directory": str(server.endpoint_directory(domain))}
        with patch.object(server, "live_members", side_effect=AssertionError("must stay unsettled")):
            self.assertFalse(server.end_launch_group(marked_modern_damaged))
            self.assertFalse(server.end_launch_group({**marked_legacy, "pid": None}))

    def test_epoch7_regressions(self):
        self.data.mkdir(mode=0o700, exist_ok=True)
        domain = server.observation_domain()
        key = server.network_domain_key(domain)
        absent_ep = self.data.parent / "absent-state-root" / "endpoint-reservations" / key
        self.assertFalse(absent_ep.exists())
        record_path = self.data / "server.json"

        # 1. release_endpoints validates admission_timeout and reservation_owner even when endpoint_directory is absent,
        #    and stop() fails closed naming server.json without unlinking or marking damaged unmarked records.
        for label, bad_rec in (
            ("no_gen_unmarked", {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                                 "endpoint_directory": str(absent_ep), "phase": "running"}),
            ("no_store_unmarked", {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                                   "generation": "gen-ok", "endpoint_directory": str(absent_ep),
                                   "phase": "running"}),
            ("no_store_marked", {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                                 "generation": "gen-ok", "endpoint_directory": str(absent_ep),
                                 "phase": "running", "unsettled": {"reason": "x", "at": "t"}}),
        ):
            with self.subTest(variant=label):
                with self.assertRaisesRegex(server.ServerError, "invalid reservation owner"):
                    server.release_endpoints(bad_rec)
                with self.assertRaisesRegex(server.ServerError, "admission timeout"):
                    server.release_endpoints(bad_rec, admission_timeout=-1)
                server.atomic_json(record_path, bad_rec)
                with patch.object(server, "ownership", return_value="stopped"), \
                        patch.object(server, "live_members", return_value=[]), \
                        patch.object(server, "launch_token_carriers", return_value=[]):
                    with self.assertRaisesRegex(server.ServerError, re.escape(str(record_path))):
                        server.stop(self.data)
                self.assertEqual(server.read_state(self.data), bad_rec)
        # Legacy record without endpoint_directory still rejects invalid admission_timeout.
        with self.assertRaisesRegex(server.ServerError, "admission timeout"):
            server.release_endpoints({"pid": 4242, "data_dir": str(self.data)}, admission_timeout=-1)
        # Valid reserving/exited record with absent endpoint_directory still returns cleanly without mkdir.
        valid_absent = {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                        "generation": "gen-ok", "store_id": "0" * 32,
                        "endpoint_directory": str(absent_ep), "phase": "reserving"}
        self.assertIsNone(server.release_endpoints(valid_absent))
        self.assertFalse(absent_ep.exists())

        # 2. Unmarked endpoint_directory-bearing records lacking generation report unsettled in
        #    launch_remnants_unsettled(), end_launch_group(), and status().
        unmarked_modern = {"pid": 4242, "data_dir": str(self.data), "domain": domain,
                           "endpoint_directory": str(absent_ep), "phase": "running"}
        with patch.object(server, "in_process_domain", return_value=True), \
                patch.object(server, "superseded", return_value=False), \
                patch.object(server, "live_members", side_effect=AssertionError("must not claim settled")):
            self.assertTrue(server.launch_remnants_unsettled(unmarked_modern))
            self.assertFalse(server.end_launch_group(unmarked_modern))
        server.atomic_json(record_path, unmarked_modern)
        with patch.object(server, "ownership", return_value="stopped"):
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
            server.atomic_json(record_path, rec)
            with self.subTest(domain=label), \
                    patch.object(server.sys, "platform", "linux"), \
                    patch.object(server, "observation_domain",
                                 side_effect=server.ServerError("procfs does not describe this PID namespace")) as od, \
                    patch.object(server, "launch_token_carriers",
                                 side_effect=AssertionError("must not scan foreign /proc")):
                with self.assertRaisesRegex(server.ServerError, "observation domain unavailable: procfs"):
                    server.reconcile(self.data, "foreign proc check",
                                     expected_record=server.record_digest(rec))
                od.assert_called_once()
            self.assertIsNotNone(server.read_state(self.data))
            record_path.unlink(missing_ok=True)

        # 4. invoked_command() does not misroute non-env syntax errors carrying literal "env" option values.
        for raw, expected_cmd in (
            (["reconcile", "--data-dir", "env", "--expected-record", "a", "--expected-reservation", "b"], "reconcile"),
            (["start", "--data-dir", "env", "--timeout"], "start"),
            (["stop", "--data-dir", "env", "--admission-timeout"], "stop"),
            (["env", "--timeout"], "env"),
            (["env", "--expected-record", "a", "--expected-reservation", "b"], "env"),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(server.invoked_command(raw), expected_cmd)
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
        # 1. Total non-exiting CLI scanner derived from build_parser()._actions handles
        #    store_true =value, ambiguous abbreviations, --help/--he, invalid choices,
        #    and unknown pre-command flags without misrouting across env_boundary().
        for raw, expected_cmd in (
            (["start", "--data-dir", "env", "--enable-providers=1"], "start"),
            (["--enable=1", "start", "--data-dir", "env"], "start"),
            (["reconcile", "--reason", "env", "--expected", "abc"], "reconcile"),
            (["reconcile", "--data-dir", "env", "--expected-r", "abc"], "reconcile"),
            (["start", "--data-dir", "env", "--otlp", "4317"], "start"),
            (["start", "--data-dir", "env", "--a", "1"], "start"),
            (["status", "--data-dir", "env", "--h"], "status"),
            (["--h=1", "status", "--data-dir", "env"], "status"),
            (["status", "--data-dir", "env", "--e"], "status"),
            (["--enable-providers=1", "env"], "env"),
            (["env", "--otlp", "4317"], "env"),
            (["env", "--help"], "env"),
            (["--help", "env"], "env"),
            (["--he", "env", "status"], None),
            (["--he", "status", "env"], None),
            (["--he", "start", "--data-dir", "env"], None),
            (["--datadir", "start", "env"], None),
            (["-d", "status", "env"], None),
            (["--data-dir", "env", "--help"], None),
            (["bogus", "--data-dir", "env"], None),
            (["--data-dir", "env", "--"], None),
        ):
            with self.subTest(cmd_raw=raw):
                self.assertEqual(server.invoked_command(raw), expected_cmd)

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
        domain = server.observation_domain()
        ep = str(server.endpoint_directory(domain))
        p1 = free_ports()
        p2 = free_ports()
        while set(p2.values()) == set(p1.values()):
            p2 = free_ports()
        r1 = {"domain": domain, "endpoint_directory": ep, "data_dir": str(self.data),
              "store_id": "a" * 32, "generation": "gen-e8-unique", "ports": p1}
        r_same_diff_ports = {**r1, "ports": p2}
        r_other_same_gen = {"domain": domain, "endpoint_directory": ep,
                            "data_dir": str(self.data.parent / "other-e8"),
                            "store_id": "b" * 32, "generation": "gen-e8-unique", "ports": p2}
        server.reserve_endpoints(r1)
        try:
            server.reserve_endpoints(r1)  # idempotent on exact same 4 ports
            with self.assertRaisesRegex(server.ServerError, "different ports"):
                server.reserve_endpoints(r_same_diff_ports)
            with self.assertRaisesRegex(server.ServerError, "launch generation.*reserved by"):
                server.reserve_endpoints(r_other_same_gen)
            self.assertEqual(len(server.endpoint_records(Path(ep))), len(server.PORTS))
        finally:
            server.release_endpoints(r1)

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
               "domain": domain, "generation": "gen-pred-e8", "store_id": "c" * 32,
               "ports": free_ports(), "endpoint_directory": ep, "version": server.VERSION}
        server.atomic_json(pred / "server.json", rec)
        with patch.dict(os.environ, {"XDG_STATE_HOME": "relative/state"}), \
                patch.object(server, "persist_witness", return_value="stopped"), \
                patch.object(server, "retire_launch", side_effect=AssertionError("must not retire")), \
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
        # 1. _command_candidates() matches argparse space-in-token rules, multi-char single-dash
        #    unknown options, actual exit-0 help outcomes, and mixed-arity/unknown consumed-env errors.
        for raw, expected_cmd in (
            (["--data-dir", "--foo bar", "status"], "status"),
            (["--data-dir", "--foo bar", "env"], "env"),
            (["--data-dir", "- ", "status"], "status"),
            (["--reason", "--foo bar", "reconcile"], "reconcile"),
            (["-foo bar", "env"], None),
            (["-foo bar", "status"], None),
            (["--unknown=a b", "status"], None),
            (["-data-dir", "start", "env"], None),
            (["-data-dir", "status", "env"], None),
            (["-h", "status"], "status"),
        ):
            with self.subTest(cmd_raw=raw):
                self.assertEqual(server.invoked_command(raw), expected_cmd)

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

        self.assertTrue(server.valid_digest("0" * 64))
        self.assertFalse(server.valid_digest(EvilEqStr("0" * 64)))

        # 3. reserve_endpoints() and release_endpoints() reject non-dict and dict-subclass states with ServerError.
        class DictSub(dict):
            pass

        for bad_state in (None, [], "bad", DictSub()):
            with self.assertRaisesRegex(server.ServerError, "expected object"):
                server.reserve_endpoints(bad_state)
            with self.assertRaisesRegex(server.ServerError, "expected object"):
                server.release_endpoints(bad_state)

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

        # With _StrictParser, unknown single-dash -hx branches 0/1 like any other unknown flag,
        # while '-h ' (space-bearing token) is a positional non-command.
        self.assertIsNone(server.invoked_command(["-hx", "status", "env"]))
        out_hx = io.StringIO()
        with contextlib.redirect_stdout(out_hx), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(server.main(["-hx", "status", "env"]), 2)
        self.assertEqual(out_hx.getvalue(), "false\n")
        self.assertIsNone(server.invoked_command(["-h ", "status", "env"]))
        out_hsp = io.StringIO()
        with contextlib.redirect_stdout(out_hsp), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm_hsp:
                server.main(["-h ", "status", "env"])
        self.assertEqual(cm_hsp.exception.code, 2)
        self.assertEqual(out_hsp.getvalue(), "")

        # Single-dash '-=...' tokens containing spaces track active interpreter argparse._parse_optional.
        parser = server.build_parser()
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                dash_eq_is_opt = parser._parse_optional("-=a b") is not None
            except SystemExit:
                dash_eq_is_opt = True
        for raw_eq in (["-=a b", "env"], ["-h", "-=a b", "env"], ["--data-dir", "env", "-=a b"]):
            with self.subTest(raw_eq=raw_eq, dash_eq_is_opt=dash_eq_is_opt):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    if dash_eq_is_opt:
                        self.assertEqual(server.main(raw_eq), 2)
                        self.assertEqual(out.getvalue(), "false\n")
                    else:
                        with self.assertRaises(SystemExit):
                            server.main(raw_eq)
        self.assertEqual(
            server.invoked_command(["-=a b", "env"]),
            "env" if dash_eq_is_opt else None,
        )
        self.assertEqual(
            server.invoked_command(["-=a b", "status"]),
            "status" if dash_eq_is_opt else None,
        )

        # 2. Reservation validators enforce exact built-in dict/str types, exact keys, and single read.
        with tempfile.TemporaryDirectory() as td:
            live_dom = server.observation_domain()
            ep_dir = Path(td) / "endpoint-reservations" / server.network_domain_key(live_dom)
            ports_a = {"http": 43001, "otlp_grpc": 43002, "otlp_http": 43003, "health": 43004}
            victim = {
                "data_dir": str(Path(td) / "victim"),
                "generation": "gen-victim",
                "store_id": "a" * 32,
                "domain": live_dom,
                "endpoint_directory": str(ep_dir),
                "ports": ports_a,
            }
            server.reserve_endpoints(victim)
            impostor = {
                **victim,
                "data_dir": EvilEqStr(str(Path(td) / "attacker")),
                "generation": EvilEqStr("gen-atk"),
                "store_id": EvilEqStr("b" * 32),
            }
            self.assertFalse(server.valid_reservation_owner({k: impostor[k] for k in ("data_dir", "generation", "store_id")}))
            self.assertFalse(server.valid_ports(DictSub(ports_a)))
            self.assertFalse(server.endpoints_reserved(impostor))
            with self.assertRaises(server.ServerError):
                server.reserve_endpoints(impostor)
            with self.assertRaises(server.ServerError):
                server.release_endpoints(impostor)
            ghost_state = {GhostKey("endpoint_directory"): str(ep_dir), "data_dir": victim["data_dir"]}
            with self.assertRaises(server.ServerError):
                server.release_endpoints(ghost_state)
            self.assertTrue(server.endpoints_reserved(victim))
            server.release_endpoints(victim)
            self.assertFalse(server.endpoints_reserved(victim))

        # 3. managed_source rejects non-str/subclass url and expected and multi-slash URLs.
        with tempfile.TemporaryDirectory() as td:
            data = Path(td).resolve()
            fake_state = {
                "phase": "running",
                "data_dir": str(data),
                "store_id": "a" * 32,
                "ports": {"http": 43101, "otlp_grpc": 43102, "otlp_http": 43103, "health": 43104},
            }
            with (
                mock.patch.object(server, "read_state", return_value=fake_state),
                mock.patch.object(server, "ours", return_value=True),
                mock.patch.object(server, "owned_launch_integrity", return_value=(True, "a" * 32)),
            ):
                self.assertEqual(server.managed_source(data, "http://127.0.0.1:43101", "a" * 32, check_health=False), "a" * 32)
                self.assertEqual(server.managed_source(data, "http://127.0.0.1:43101/", "a" * 32, check_health=False), "a" * 32)
                for bad_url in (None, 123, "http://127.0.0.1:43101///", EvilEqStr("http://127.0.0.1:9999")):
                    with self.assertRaises(server.ServerError):
                        server.managed_source(data, bad_url, "a" * 32, check_health=False)
                for bad_exp in (123, EvilEqStr("b" * 32)):
                    with self.assertRaises(server.ServerError):
                        server.managed_source(data, "http://127.0.0.1:43101", bad_exp, check_health=False)

        # 4. reconcile rejects str-subclass whitespace and lone-surrogate reasons.
        for bad_reason in (SelfStripStr("   "), "\ud800", "bad \udcff"):
            with self.assertRaisesRegex(server.ServerError, "reconcile requires a reason"):
                server.reconcile("/tmp/unused", bad_reason, expected_record="0" * 64)

        # 5. generation_key, darwin_start_key, validate_timeout, same_process_domain reject subclasses.
        self.assertIsNone(server.generation_key(EvilEqStr("boot"), "1"))
        self.assertIsNone(server.generation_key("boot", EvilEqStr("1")))
        self.assertIsNone(server.darwin_start_key(FakeSplitLstart("Mon Feb 31 00:00:00 2024")))
        with self.assertRaises(server.ServerError):
            server.validate_timeout(EvilFloat(-999.0), "timeout")
        self.assertFalse(server.same_process_domain({"domain": {"platform": EvilEqStr("other")}}))
        ts = "Thu Jan  1 00:00:00 1970"
        self.assertFalse(server.same_process({"pgid": 1, "started": ts, "command": "/bin/c"},
                                             {"pgid": True, "started": ts, "command": "/bin/c"}))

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
            server.atomic_json(self.data / "server.json", rec)
            with (
                patch.object(server.sys, "platform", "linux"),
                patch.object(server, "observation_domain",
                             side_effect=server.ServerError("foreign procfs")) as od,
                patch.object(server, "launch_token_carriers",
                             side_effect=AssertionError("must not scan foreign procfs")),
            ):
                with self.assertRaisesRegex(server.ServerError, "observation domain unavailable"):
                    server.reconcile(self.data, "verified dead",
                                     expected_record=server.record_digest(rec))
                od.assert_called_once()
        (self.data / "server.json").unlink(missing_ok=True)

        # 2. Linux process_liveness() treats multi-threaded zombie leader (num_threads > 1) as running.
        mt_stat = b"4242 (catcafe) Z 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 2 0 12345 0 0\n"
        st_stat = b"4242 (catcafe) Z 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 12345 0 0\n"
        neg_stat = b"4242 (catcafe) Z 1 4242 4242 0 -1 0 0 0 0 0 0 0 0 0 20 0 -1 0 12345 0 0\n"
        with patch.object(server.Path, "read_bytes", return_value=mt_stat):
            self.assertEqual(server.linux_stat(4242)["num_threads"], 2)
        with patch.object(server.Path, "read_bytes", return_value=neg_stat):
            with self.assertRaises(ValueError):
                server.linux_stat(4242)
        with patch.object(server.sys, "platform", "linux"), patch.object(server, "alive", return_value=True):
            with patch.object(server.Path, "read_bytes", return_value=mt_stat):
                self.assertEqual(server.process_liveness(4242), "running")
            with patch.object(server.Path, "read_bytes", return_value=st_stat):
                self.assertEqual(server.process_liveness(4242), "stopped")
            with patch.object(server, "linux_stat",
                              return_value={"state": "Z", "pgid": 4242, "start_ticks": "12345"}):
                self.assertEqual(server.process_liveness(4242), "unknown")

        # 3. reservation_directory() rejects untyped/non-str/blank domains and darwin+pid_ns aliasing.
        darwin_live = {"platform": "darwin"}
        self.assertNotEqual(
            server.network_domain_key(darwin_live),
            server.network_domain_key({"platform": "darwin", "pid_ns": None}),
        )
        self.assertEqual(
            server.network_domain_key({"platform": "linux", "boot": "b", "net_ns": "n", "pid_ns": "p1"}),
            server.network_domain_key({"platform": "linux", "boot": "b", "net_ns": "n", "pid_ns": "p2"}),
        )
        for bad_dom in ({}, {"platform": 1}, {"platform": "   "}, {"platform": "darwin", "pid_ns": "p"},
                        {"platform": "darwin", "pid_ns": None}, {"platform": "linux", "pid_ns": None}):
            key = server.network_domain_key(bad_dom)
            ep = str(self.data / "endpoint-reservations" / key)
            st = {"domain": bad_dom, "endpoint_directory": ep}
            self.assertFalse(server.reservation_identified(st))
            with self.assertRaisesRegex(server.ServerError, "invalid reservation domain"):
                server.reservation_directory(st)

        # 4. _exact_dict(), valid_reservation_owner(), and _valid_domain_record() reject paired UTF-16 surrogates
        #    while preserving lone POSIX surrogateescape low surrogates.
        self.assertFalse(server._exact_dict({"\ud800\udc00": 1}))
        self.assertTrue(server._exact_dict({"ok": 1}))
        base_owner = {"data_dir": str(self.data), "generation": "gen-1", "store_id": "a" * 32}
        self.assertTrue(server.valid_reservation_owner(base_owner))
        self.assertFalse(server.valid_reservation_owner({**base_owner, "generation": "\ud800\udc00"}))
        self.assertFalse(server.valid_reservation_owner({**base_owner, "data_dir": "/tmp/\ud800\udc00"}))
        self.assertTrue(server.valid_reservation_owner({**base_owner, "data_dir": "/tmp/\udcff"}))
        self.assertFalse(server._valid_domain_record(
            {"platform": "linux", "boot": "\ud800\udc00", "pid_ns": "p1", "net_ns": "n1"}
        ))

        # 5. nonblank_path() calls os.fspath() once, requires exact str, wraps TypeError, and returns snapshot.
        fp = FlipPath(["/tmp/first", "   ", "/tmp/evil\x00"])
        self.assertEqual(server.nonblank_path(fp, "--data-dir"), "/tmp/first")
        self.assertEqual(fp.calls, 1)
        fp_dir = FlipPath([str(self.data), "/tmp/other"])
        self.assertEqual(server.canonical_data_dir(fp_dir), self.data.resolve())
        self.assertEqual(fp_dir.calls, 1)
        fp_arch = FlipPath(["/tmp/arch.tar.gz", "/tmp/other.tar.gz"])
        self.assertEqual(server.resolve_explicit_archive(fp_arch), Path("/tmp/arch.tar.gz"))
        self.assertEqual(fp_arch.calls, 1)
        for bad_path in (StrSub("   "), StrSub("/tmp/ok"), BadPath(), 123, b"/tmp/bytes"):
            with self.assertRaises(server.ServerError):
                server.nonblank_path(bad_path, "--archive")

        # 6. Direct-Python state helpers fail closed on non-dict, dict-subclass, and key-subclass inputs.
        marked_sub = DictSub({"pid": None, "unsettled": {"reason": "x", "at": "t"}})
        marked_key = {KeySub("unsettled"): {"reason": "x", "at": "t"}, "pid": None}
        for bad_state in (None, "nope", [], marked_sub, marked_key):
            self.assertTrue(server.launch_remnants_unsettled(bad_state))
            self.assertFalse(server.end_launch_group(bad_state))
            self.assertFalse(server.ours(bad_state))
            self.assertFalse(server.superseded(bad_state))
            self.assertFalse(server.same_darwin_start(bad_state))
            self.assertEqual(server.persist_witness(self.data, bad_state), "unknown")
            with self.assertRaises(server.ServerError):
                server.reservation_owner(bad_state)
            with self.assertRaises(server.ServerError):
                server.record_ref(bad_state)
            with self.assertRaises(server.ServerError):
                server.settle_record(self.data, bad_state, False)

    def test_epoch12_regressions(self):
        # 1. _valid_domain_record requires exact platform keys and trimmed non-empty values.
        live_linux = {"platform": "linux", "boot": "boot-1", "pid_ns": "pid:[1]", "net_ns": "net:[2]"}
        self.assertTrue(server._valid_domain_record(live_linux))
        self.assertTrue(server._valid_domain_record({"platform": "darwin"}))
        for bad_dom in (
            {"platform": "linux", "boot": "boot-1", "net_ns": "net:[2]"},
            {"platform": "linux", "boot": "boot-1", "pid_ns": " pid:[1] ", "net_ns": "net:[2]"},
            {"platform": "linux", "boot": "boot-1", "pid_ns": "pid:[1]", "net_ns": "net:[2]", "extra": "x"},
            {"platform": "linux"},
            {"platform": "darwin", "extra": "x"},
            {"platform": "freebsd"},
        ):
            self.assertFalse(server._valid_domain_record(bad_dom), repr(bad_dom))
        # Incomplete Linux domain omitting pid_ns must NOT alias live owners.json on reconcile.
        self.data.mkdir(mode=0o700, exist_ok=True)
        ep_linux = server.endpoint_directory(live_linux)
        live_state = {
            "pid": 4242, "phase": "running", "domain": live_linux,
            "data_dir": str(self.data), "generation": "gen-live", "store_id": "a" * 32,
            "endpoint_directory": str(ep_linux), "ports": free_ports(),
            "process": {"pgid": 4242, "boot": "boot-1", "start_ticks": "999"},
        }
        server.reserve_endpoints(live_state)
        try:
            incomplete = {**live_state, "domain": {"platform": "linux", "boot": "boot-1", "net_ns": "net:[2]"}}
            server.atomic_json(self.data / "server.json", incomplete)
            with patch.object(server.sys, "platform", "linux"), \
                    patch.object(server, "observation_domain", return_value=live_linux), \
                    patch.object(server, "launch_token_carriers", return_value=[]):
                rec = server.reconcile(self.data, "incomplete domain test",
                                       expected_record=server.record_digest(incomplete))
            self.assertEqual(rec["status"], "reconciled")
            self.assertTrue(rec["reservations_retained"])
            self.assertTrue(server.endpoints_reserved(live_state))
        finally:
            server.release_endpoints(live_state)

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

        # 5. retire_launch() and settle_record(..., True) require _exact_dict before inspection/unlink.
        class ContainsSpy(dict):
            called = False
            def __contains__(self, key):
                self.called = True
                return super().__contains__(key)
        sentinel = self.data / "server.json"
        sentinel.write_text('{"keep":1}', encoding="utf-8")
        try:
            spy = ContainsSpy({"endpoint_directory": "/tmp/x"})
            for bad_st in (None, 123, True, spy):
                with self.assertRaises(server.ServerError):
                    server.retire_launch(self.data, bad_st)
                with self.assertRaises(server.ServerError):
                    server.settle_record(self.data, bad_st, True)
            self.assertFalse(spy.called)
            self.assertTrue(sentinel.exists())
        finally:
            sentinel.unlink(missing_ok=True)

        # 6. is_reserving_intent() uses reservation_identified(), rejecting bad endpoint_directory/domain.
        bad_res = {
            "phase": "reserving", "pid": None, "data_dir": str(self.data),
            "generation": "g-bad", "store_id": "a" * 32,
            "endpoint_directory": None, "ports": free_ports(),
            "domain": {"platform": "linux", "boot": "foreign"},
        }
        self.assertFalse(server.is_reserving_intent(bad_res))
        self.assertTrue(server.launch_remnants_unsettled(bad_res))
        self.assertFalse(server.end_launch_group(bad_res))

        # 7. Leading ./~ does not expand ~ or bypass HOME/absolute-XDG guards.
        with patch.object(server.os, "environ", {"HOME": "", "XDG_STATE_HOME": "./~/x"}):
            with self.assertRaises(server.ServerError):
                server.state_home()
        with patch.object(server.os, "environ", {"HOME": "/home/u", "XDG_STATE_HOME": "./~/x"}):
            with self.assertRaises(server.ServerError):
                server.state_home()
        with patch.object(server.os, "environ", {"HOME": ""}):
            self.assertEqual(server.canonical_data_dir("./~/x"), Path("./~/x").resolve())
            self.assertEqual(server.resolve_explicit_archive("./~/a.tar.gz"), Path("./~/a.tar.gz"))

        # 8. start() / start_locked() snapshot mutable ports dict across blocking I/O.
        p_mut = free_ports()
        orig_http = p_mut["http"]
        captured_states = []
        def mutate_on_env(*args, **kwargs):
            p_mut["http"] = orig_http + 100
            return {}
        def stop_at_reserve(st, **kwargs):
            captured_states.append(dict(st["ports"]))
            raise server.ServerError("stop probe")
        with patch.object(server, "install", return_value=Path("/bin/true")), \
                patch.object(server, "local_environment", side_effect=mutate_on_env), \
                patch.object(server, "reserve_endpoints", side_effect=stop_at_reserve):
            with self.assertRaisesRegex(server.ServerError, "stop probe"):
                server.start(self.data, p_mut)
        self.assertEqual(captured_states[0]["http"], orig_http)

        # 9 & 10. fsencode parity in token scanners (strict=True raises on non-fsencodeable) and owner check.
        self.assertEqual(server.launch_token_carriers("\ud800", strict=False), [])
        self.assertFalse(server.carries_launch(os.getpid(), "\ud800", strict=False))
        with self.assertRaises(server.ServerError):
            server.launch_token_carriers("\ud800", strict=True)
        with self.assertRaises(server.ServerError):
            server.carries_launch(os.getpid(), "\ud800", strict=True)
        tok_sur = server._launch_token_bytes("gen-\udcff", strict=True)
        self.assertEqual(tok_sur, os.fsencode(f"{server.LAUNCH_ENV}=gen-\udcff"))
        owner_ok = {"data_dir": "/tmp/\udcff", "generation": "gen-\udcff", "store_id": "a" * 32}
        self.assertTrue(server.valid_reservation_owner(owner_ok))
        for bad_sur in ("\ud800", "\udc00", "\udc7f"):
            self.assertFalse(server.valid_reservation_owner({**owner_ok, "data_dir": f"/tmp/{bad_sur}"}))
            self.assertFalse(server.valid_reservation_owner({**owner_ok, "generation": f"g-{bad_sur}"}))

        # 11. generation_key, recorded_generation, and complete_process_witness reject NUL/paired surrogates/bad domain.
        self.assertIsNone(server.generation_key("b\x00c", "1"))
        self.assertIsNone(server.generation_key("\ud800\udc00", "1"))
        bad_gen_state = {
            "pid": 4242, "data_dir": "/tmp/d",
            "domain": {"platform": "linux", "boot": "b", "pid_ns": None, "net_ns": "n"},
            "process": {"pgid": 4242, "boot": "b", "start_ticks": "1", "exe": "/bin/x", "cwd": "/tmp/d", "command": ["/bin/x"]},
        }
        self.assertIsNone(server.recorded_generation(bad_gen_state))
        with patch.object(server.sys, "platform", "linux"):
            self.assertFalse(server.complete_process_witness(bad_gen_state, bad_gen_state["process"]))
        with patch.object(server.sys, "platform", "darwin"):
            self.assertFalse(server.complete_process_witness(
                {"pid": 4242}, {"pgid": 4242, "started": "Thu Jan  1 00:00:00 1970", "command": "/bin/\ud800\udc00"}
            ))
            self.assertFalse(server.complete_process_witness(
                {"pid": 4242}, {"pgid": 4242, "started": "Thu Jan  1 00:00:00 1970", "command": "/bin/a\x00b"}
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

        # 2. valid_reservation_owner() rejects syntactically non-canonical absolute data_dir spellings.
        base_owner = {"data_dir": "/tmp/foo", "generation": "gen-1", "store_id": "a" * 32}
        self.assertTrue(server.valid_reservation_owner(base_owner))
        for non_canon in ("/tmp/foo/", "/tmp//foo", "/tmp/./foo", "/tmp/a/../foo", "//tmp/foo", "///tmp/foo", "/tmp/foo/.."):
            with self.subTest(non_canon=non_canon):
                self.assertFalse(server.valid_reservation_owner({**base_owner, "data_dir": non_canon}))

        # 3. Unified settlement fails closed on non-reserving PID-less/malformed records;
        #    start_locked() pre-spawn cleanup releases endpoints and deletes server.json cleanly.
        dom = server.observation_domain()
        ep_dir = str(server.endpoint_directory(dom))
        for phase in ("starting", "running", "stopping", "bogus", None):
            rec = {"data_dir": str(self.data), "generation": "gen-live", "store_id": "a" * 32,
                   "domain": dom, "endpoint_directory": ep_dir, "ports": free_ports(), "pid": None}
            if phase is not None:
                rec["phase"] = phase
            self.assertTrue(server.launch_remnants_unsettled(rec))
            self.assertFalse(server.end_launch_group(rec))
        for bad_pid in ("4242", 1, -5, True):
            rec = {"phase": "running", "pid": bad_pid, "generation": "gen-live", "domain": dom}
            self.assertTrue(server.launch_remnants_unsettled(rec))
            self.assertFalse(server.end_launch_group(rec))
        pre_dir = (Path(self.tmp.name) / "prespawn-fail").resolve()
        pre_dir.mkdir(mode=0o700)
        with patch.object(server, "install", return_value=Path("/bin/true")), \
                patch.object(server, "port_free", return_value=True), \
                patch.object(server.subprocess, "Popen", side_effect=OSError("exec failed")):
            with self.assertRaisesRegex(OSError, "exec failed"):
                server.start(pre_dir, free_ports())
        self.assertIsNone(server.read_state(pre_dir))
        self.assertEqual(server.reservations()["reservations"], [])

        # 4. same_process() admits Linux generation_key() directly; complete_process_witness() requires canonical cwd.
        ldom = {"platform": "linux", "boot": "b1", "pid_ns": "p1", "net_ns": "n1"}
        with patch.object(server.sys, "platform", "linux"):
            self.assertFalse(server.same_process({}, {}))
            self.assertFalse(server.same_process({"boot": "b1", "start_ticks": "001"},
                                                 {"boot": "b1", "start_ticks": "001"}))
            self.assertFalse(server.same_process({"boot": "b\x00c", "start_ticks": "1"},
                                                 {"boot": "b\x00c", "start_ticks": "1"}))
            self.assertTrue(server.same_process({"boot": "b1", "start_ticks": "1", "exe": "/a"},
                                                {"boot": "b1", "start_ticks": "1", "exe": "/b"}))
            for bad_cwd in ("", "   ", "relative/dir", "/tmp/dir/"):
                st = {"pid": 4242, "data_dir": bad_cwd, "domain": ldom}
                wit = {"pgid": 4242, "boot": "b1", "start_ticks": "1", "exe": "/bin/c",
                       "cwd": bad_cwd, "command": ["/bin/c"]}
                self.assertFalse(server.complete_process_witness(st, wit))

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


if __name__ == "__main__":
    unittest.main()
