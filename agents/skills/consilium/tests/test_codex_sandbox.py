"""Offline unit tests for consilium/scripts/codex_sandbox.py."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "codex_sandbox.py"
SPEC = importlib.util.spec_from_file_location("codex_sandbox", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MOD
SPEC.loader.exec_module(MOD)


def _profile_payload(entries_xml: str, *, fs_type: str = "restricted") -> str:
    xml = f'<permission_profile><file_system type="{fs_type}">{entries_xml}</file_system></permission_profile>'
    return json.dumps({"messages": [{"role": "developer", "content": [{"text": f"prefix\n{xml}\nsuffix"}]}]})


class McpOverrideTests(unittest.TestCase):
    def test_empty_and_dotted_names_are_quoted_toml_keys(self) -> None:
        self.assertEqual(MOD.build_mcp_override("[]"), "mcp_servers={}")
        raw = json.dumps([{"name": "github.enterprise"}, {"name": "cua_repl"}])
        self.assertEqual(
            MOD.build_mcp_override(raw),
            'mcp_servers={"github.enterprise"={enabled=false},"cua_repl"={enabled=false}}',
        )

    def test_rejects_non_list_and_control_characters(self) -> None:
        for bad in ("{}", "not-json", json.dumps([{"name": "bad\nname"}]), json.dumps([{"name": ""}]), json.dumps([123])):
            with self.subTest(bad=bad), self.assertRaises(MOD.SandboxError):
                MOD.build_mcp_override(bad)


class FsOverrideAndVerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name).resolve()
        self.repo = self.root / "repo"
        self.git_dir = self.root / "git-dir"
        self.git_common = self.root / "git-common"
        self.ref_dir = self.root / "ref-facts"
        self.scratch = self.root / "scratch"
        self.tmp_phys = self.root / "tmp-phys"
        self.codex_home = self.root / "codex-home"
        for p in (
            self.repo,
            self.repo / ".git",
            self.git_dir,
            self.git_common,
            self.ref_dir,
            self.scratch,
            self.tmp_phys,
            self.codex_home / "tmp",
        ):
            p.mkdir(parents=True, exist_ok=True)

    def _base_entries(self, *, mode: str = "ro", include_minimal: bool = True, escalatable: str = "false", extra: str = "") -> str:
        parts = []
        if include_minimal:
            parts.append('<entry access="read"><special>:minimal</special></entry>')
        if mode == "ro":
            for p in (self.repo, self.git_dir, self.git_common, self.ref_dir):
                parts.append(f'<entry access="read"><path>{p}</path></entry>')
        else:
            parts.append(f'<entry access="write"><path>{self.repo}</path></entry>')
            for p in (self.repo / ".git", self.git_dir, self.git_common, self.ref_dir):
                parts.append(f'<entry access="read"><path>{p}</path></entry>')
        for d in (str(self.tmp_phys), str(self.scratch)):
            if os.path.exists(d):
                parts.append(f'<entry access="deny" escalatable="{escalatable}"><path>{os.path.realpath(d)}</path></entry>')
        if extra:
            parts.append(extra)
        return "".join(parts)

    def test_fs_override_ro_and_rw_protect_git_dirs(self) -> None:
        ro = MOD.build_fs_override(
            "ro", str(self.repo), str(self.git_dir), str(self.git_common),
            str(self.tmp_phys), [str(self.ref_dir)], [str(self.scratch)],
            toolchains=(), deny_tmp=(),
        )
        self.assertTrue(ro.startswith("permissions.consilium_ro.filesystem={"))
        self.assertIn('":minimal"="read"', ro)
        self.assertIn(f'"{self.repo}"="read"', ro)
        self.assertIn(f'"{self.scratch}"="none"', ro)

        rw = MOD.build_fs_override(
            "rw", str(self.repo), str(self.git_dir), str(self.git_common),
            str(self.tmp_phys), [], [str(self.scratch)],
            toolchains=(), deny_tmp=(),
        )
        self.assertTrue(rw.startswith("permissions.consilium_rw.filesystem={"))
        self.assertIn(f'"{self.repo}"="write"', rw)
        self.assertIn(f'"{self.repo / ".git"}"="read"', rw)
        self.assertIn(f'"{self.git_dir}"="read"', rw)
        self.assertIn(f'"{self.git_common}"="read"', rw)

    def test_fs_override_fails_closed_when_grant_inside_denied_root(self) -> None:
        nested = self.scratch / "repo-inside-scratch"
        nested.mkdir()
        with self.assertRaisesRegex(MOD.SandboxError, "sits inside denied root"):
            MOD.build_fs_override(
                "ro", str(nested), str(self.git_dir), str(self.git_common),
                str(self.tmp_phys), [], [str(self.scratch)],
                toolchains=(), deny_tmp=(),
            )
        symlink_ref = self.root / "symlink-into-scratch"
        symlink_ref.symlink_to(nested)
        with self.assertRaisesRegex(MOD.SandboxError, "sits inside denied root"):
            MOD.build_fs_override(
                "ro", str(self.repo), str(self.git_dir), str(self.git_common),
                str(self.tmp_phys), [str(symlink_ref)], [str(self.scratch)],
                toolchains=(), deny_tmp=(),
            )
        if os.path.exists("/tmp"):
            with self.assertRaisesRegex(MOD.SandboxError, "sits inside denied root"):
                MOD.build_fs_override(
                    "ro", "/tmp/consilium-disallowed-repo", "/consilium-nonexistent/gd",
                    "/consilium-nonexistent/gc", str(self.tmp_phys), [], [str(self.scratch)],
                    toolchains=(),
                )

    def test_verify_profile_accepts_valid_ro_rw_and_single_arg0(self) -> None:
        arg0 = self.codex_home / "tmp" / "arg0-abc" / "codex-arg0-bin"
        payload_ro = _profile_payload(
            self._base_entries(mode="ro", extra=f'<entry access="read"><path>{arg0}</path></entry>')
        )
        res = MOD.verify_prompt_input(
            payload_ro, "ro", str(self.repo), str(self.git_dir), str(self.git_common),
            str(self.tmp_phys), [str(self.ref_dir)], [str(self.scratch)],
            codex_home=str(self.codex_home), toolchains=(), deny_tmp=(),
        )
        self.assertEqual(res["arg0_helpers"], [str(arg0)])
        self.assertEqual(res["writes"], [])

        payload_rw = _profile_payload(self._base_entries(mode="rw"))
        res_rw = MOD.verify_prompt_input(
            payload_rw, "rw", str(self.repo), str(self.git_dir), str(self.git_common),
            str(self.tmp_phys), [str(self.ref_dir)], [str(self.scratch)],
            codex_home=str(self.codex_home), toolchains=(), deny_tmp=(),
        )
        self.assertEqual(res_rw["writes"], [str(self.repo)])

    def test_verify_profile_rejects_violations(self) -> None:
        arg0_a = self.codex_home / "tmp" / "arg0-1" / "codex-arg0-a"
        arg0_b = self.codex_home / "tmp" / "arg0-2" / "codex-arg0-b"
        cases = {
            "missing_profile": (json.dumps({"messages": []}), "expected 1 permission_profile"),
            "duplicate_profile": (
                json.dumps([
                    _profile_payload(self._base_entries()),
                    _profile_payload(self._base_entries()),
                ]),
                "expected 1 permission_profile",
            ),
            "unrestricted_type": (_profile_payload(self._base_entries(), fs_type="full"), "type='restricted'"),
            "missing_minimal": (_profile_payload(self._base_entries(include_minimal=False)), "missing required :minimal"),
            "root_special": (
                _profile_payload(self._base_entries(extra='<entry access="read"><special>:root</special></entry>')),
                "disallowed special entry",
            ),
            "unexpected_read": (
                _profile_payload(self._base_entries(extra=f'<entry access="read"><path>{self.root}</path></entry>')),
                "unexpected read grant",
            ),
            "unexpected_write": (
                _profile_payload(self._base_entries(extra=f'<entry access="write"><path>{self.repo}</path></entry>')),
                "unexpected write grant",
            ),
            "escalatable_deny": (_profile_payload(self._base_entries(escalatable="true")), "escalatable deny"),
            "multiple_arg0": (
                _profile_payload(
                    self._base_entries(
                        extra=f'<entry access="read"><path>{arg0_a}</path></entry>'
                              f'<entry access="read"><path>{arg0_b}</path></entry>'
                    )
                ),
                "multiple arg0 helpers",
            ),
        }
        for name, (payload, expected_msg) in cases.items():
            with self.subTest(case=name), self.assertRaisesRegex(MOD.SandboxError, expected_msg):
                MOD.verify_prompt_input(
                    payload, "ro", str(self.repo), str(self.git_dir), str(self.git_common),
                    str(self.tmp_phys), [str(self.ref_dir)], [str(self.scratch)],
                    codex_home=str(self.codex_home), toolchains=(), deny_tmp=(),
                )

    def test_cli_enforces_checks_under_python_optimized_mode(self) -> None:
        proc = subprocess.run(
            [
                sys.executable, "-O", "-I", str(SCRIPT), "verify-profile",
                "ro", "/consilium-nonexistent/repo", "/consilium-nonexistent/gd",
                "/consilium-nonexistent/gc", str(self.tmp_phys), "--", str(self.scratch),
            ],
            input=json.dumps({"messages": []}),
            text=True,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("expected 1 permission_profile", proc.stderr)


if __name__ == "__main__":
    unittest.main()
