"""Offline tests of the local server script, using a fake release archive."""
import contextlib
import hashlib
import io
import json
import os
import socket
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import server

# Answers the two health probes on the endpoints the script assigns, and
# records the environment it was given.
FAKE_SERVER = """
import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path in ("/status", "/api/info") else 404)
        self.end_headers()
        self.wfile.write(b"{}")
    def log_message(self, *args):
        pass

def serve(endpoint):
    host, port = endpoint.rsplit(":", 1)
    ThreadingHTTPServer((host, int(port)), Handler).serve_forever()

with open(os.path.join(os.environ["DATA_DIR"], "env.json"), "w") as f:
    json.dump({k: v for k, v in os.environ.items() if k.startswith(("CAT_", "DATA_DIR", "TRACE_"))}, f)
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
        root = Path(self.tmp.name)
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
        self.assertEqual(started["env"], {
            "CAT_CAFE_URL": f"http://127.0.0.1:{ports['http']}", "CAT_CAFE_WORKSPACE": "default",
            "CAT_CAFE_PROJECT": "default",
            "OTEL_EXPORTER_OTLP_ENDPOINT": f"http://127.0.0.1:{ports['otlp_http']}"})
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
                         ["archive.sha256", "catcafe", "catcafe-evaluator-python"])
        self.assertFalse((Path(self.tmp.name) / "escape").exists())
        # A cached install is reused without the archive.
        self.assertEqual(server.install(), binary)

    def test_archive_with_another_digest_is_refused(self):
        other = Path(self.tmp.name) / "other.tar.gz"
        fake_archive(other, extra=[("README.md", b"changed")])
        with self.assertRaisesRegex(server.ServerError, "not the pinned"):
            server.install(other)
        self.assertFalse((server.cache_home() / server.VERSION).exists() and
                         any((server.cache_home() / server.VERSION).iterdir()))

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
        self.assertEqual(server.status(self.data)["status"], "stopped")
        self.assertEqual(server.stop(self.data)["status"], "stopped")
        self.assertIsNone(server.read_state(self.data))

    def test_unsupported_platform_is_reported(self):
        with patch.object(server.sys, "platform", "win32"):
            with self.assertRaisesRegex(server.ServerError, "no pinned CAT Cafe release"):
                server.target()


if __name__ == "__main__":
    unittest.main()
