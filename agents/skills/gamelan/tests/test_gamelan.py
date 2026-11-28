"""Run with the pinned Gamelan SDK: uv run --with gamelan==0.0.11 python -m unittest discover -s tests."""
import copy
import importlib.util
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gamelan_skill_cli", ROOT / "scripts/gamelan_cli.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.program = cli.read(ROOT / "assets/two-researchers.json")
        self.trace = cli.read(ROOT / "assets/two-researchers.trace.json")

    def test_join_in_reverse_order(self):
        partial = cli.simulate(self.program, self.trace[:-1])
        self.assertEqual(partial["status"], "awaiting_effects")
        self.assertEqual([item["id"] for item in partial["claimed"]], ["1.0"])
        self.assertFalse(partial["state"]["done"])
        result = cli.simulate(self.program, self.trace)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["state"], {"successes": 2, "done": True})
        self.assertEqual(result["ready"], [])
        self.assertEqual(result["claimed"], [])
        self.assertEqual([item["id"] for item in result["completed"]], ["1.1", "1.0"])

    def test_failure_is_not_completion(self):
        trace = copy.deepcopy(self.trace)
        trace[-1]["outcome"] = "failed"
        result = cli.simulate(self.program, trace)
        self.assertEqual(result["status"], "quiescent")
        self.assertFalse(result["state"]["done"])

    def test_no_unclaimed_or_duplicate_resolution(self):
        with self.assertRaises(ValueError):
            cli.simulate(self.program, [self.trace[0], self.trace[-1]])
        with self.assertRaises(ValueError):
            cli.simulate(self.program, self.trace + [self.trace[-1]])

    def test_invalid_key_and_same_batch_duplicate(self):
        for key in ("unscoped", "Research:left"):
            p = copy.deepcopy(self.program)
            p["transducers"][0]["rules"][0]["emits"][1]["fields"][1]["val_expr"]["value"]["value"] = key
            with self.assertRaises(ValueError):
                cli.simulate(p, self.trace[:1])

    def test_shadowing_and_forged_result(self):
        for event in ({"op":"event","tag":"Start","data":{"successes":99}},
                      {"op":"event","tag":"Start","data":{"key":"Research:left"}},
                      {"op":"event","tag":"ResearchResult","data":{}}):
            with self.assertRaises(ValueError):
                cli.simulate(self.program, [event])

    def test_durable_replay_and_stale_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            for rev, op in enumerate(self.trace):
                view = cli.stored(path, op, rev)
                self.assertEqual(view, cli.stored(path))
                self.assertEqual(view, cli.simulate(self.program, self.trace[:rev+1]))
                with self.assertRaises(ValueError):
                    cli.stored(path, op, rev)
                self.assertEqual(view, cli.stored(path))
            with self.assertRaises(FileExistsError):
                cli.initialize(path, self.program)

    def test_failed_operation_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            view = cli.stored(path, self.trace[0], 0)
            with self.assertRaises(ValueError):
                cli.stored(path, self.trace[-1], 1)
            self.assertEqual(view, cli.stored(path))

    def test_replay_detects_divergence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            cli.stored(path, self.trace[0], 0)
            with sqlite3.connect(path) as db:
                db.execute("UPDATE journal SET successor='wrong'")
            with self.assertRaises(ValueError):
                cli.stored(path)

    def test_cli_entrypoint_uses_installed_kernel(self):
        run = subprocess.run(
            [sys.executable, str(ROOT / "scripts/gamelan_cli.py"), "simulate",
             str(ROOT / "assets/two-researchers.json"),
             str(ROOT / "assets/two-researchers.trace.json")],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(cli.decode(run.stdout)["status"], "complete")

    def test_parser(self):
        for text in ('{"a":1,"a":2}', '{"a":1.0}', '{"a":9223372036854775808}'):
            with self.assertRaises(ValueError):
                cli.decode(text)


if __name__ == "__main__":
    unittest.main()
