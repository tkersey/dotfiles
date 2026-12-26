"""Behavioral regressions for zig_cache_drain.py. All writes/deletions stay in disposable fixtures."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="zig-skill-test-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "project"
        self.root.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.home = self.base / "home"
        self.home.mkdir()
        self.global_cache = self.base / "shared-cache"
        self.global_cache.mkdir()
        git_local_vars = {
            "GIT_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR",
            "GIT_GRAFT_FILE", "GIT_SHALLOW_FILE", "GIT_NAMESPACE", "GIT_PREFIX",
            "GIT_SUPER_PREFIX", "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE",
            "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",
        }
        base_env = {k: v for k, v in os.environ.items() if k not in git_local_vars}
        self.env = {**base_env, "HOME": str(self.home), "LC_ALL": "C",
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                    "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
                    "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                    "TEST_GLOBAL_CACHE": str(self.global_cache)}
        self.stub("zig", "import json, os\nprint(json.dumps({'global_cache_dir': os.environ['TEST_GLOBAL_CACHE']}))")
        self.stub("pgrep", "raise SystemExit(1)")

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f"#!{sys.executable}\n{body}\n")
        path.chmod(0o755)

    def file(self, name, contents="sentinel", root=None):
        path = (root or self.root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
        return path

    def git(self, *args, root=None):
        return subprocess.run(["git", "-C", str(root or self.root), *args], env=self.env,
                              check=True, capture_output=True, text=True).stdout.strip()

    def repo(self):
        self.git("init", "-q")
        self.file("build.zig", "// fixture")
        return self.commit()

    def commit(self):
        self.git("add", "--all")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def tool(self, name, *args, root=None):
        return subprocess.run([sys.executable, str(SCRIPTS / name), "--root", str(root or self.root), *args],
                              env=self.env, capture_output=True, text=True, timeout=30)


class CacheTests(Fixture):
    def drain(self, *args, root=None):
        return self.tool("zig_cache_drain.py", *args, root=root)

    def test_default_dry_run_preserves_contents(self):
        sentinel = self.file(".zig-cache/o/item")
        result = self.drain()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(sentinel.exists())
        self.assertIn("CACHE_DRY_RUN_ONLY", result.stdout)
        self.assertNotIn("DRAINED", result.stdout)

    def test_local_deletion_reports_success_and_exits_zero(self):
        sentinel = self.file(".zig-cache/o/item")
        result = self.drain("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(sentinel.exists())
        self.assertIn("CACHE_LOCAL_DRAINED", result.stdout)

    def test_empty_selection_does_not_claim_deletion(self):
        result = self.drain("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CACHE_NO_CHANGES", result.stdout)
        self.assertNotIn("DRAINED", result.stdout)

    def test_protected_system_roots_including_var_are_refused(self):
        if Path("/var").exists():
            result = self.drain(root=Path("/var"))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("CACHE_ROOT_REFUSED", result.stderr)

    def test_arbitrary_global_path_refuses_before_local_deletion(self):
        sentinel = self.file("source.zig")
        local = self.file(".zig-cache/o/item")
        result = self.drain("--yes", "--include-global", "--global-path", str(self.root))
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(sentinel.exists() and local.exists())
        self.assertNotIn("DRAINED", result.stdout)

    def test_global_discovery_does_not_authorize_source_tree(self):
        sentinel = self.file("source.zig", root=self.global_cache)
        result = self.drain("--yes", "--include-global")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(sentinel.exists())
        self.assertIn("CACHE_LAYOUT_REFUSED", result.stderr)

    def test_global_cache_refuses_top_level_zig_source_even_with_known_subdir(self):
        obj = self.file("o/hash/object", root=self.global_cache)
        src = self.file("source.zig", root=self.global_cache)
        result = self.drain("--yes", "--include-global")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(obj.exists() and src.exists())
        self.assertIn("CACHE_LAYOUT_REFUSED", result.stderr)

    def test_global_cache_refuses_git_repo_even_with_known_subdir(self):
        self.git("init", "-q", root=self.global_cache)
        obj = self.file("o/hash/object", root=self.global_cache)
        result = self.drain("--yes", "--include-global")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(obj.exists())
        self.assertIn("CACHE_LAYOUT_REFUSED", result.stderr)

    def test_global_cache_inside_project_is_refused_before_deletion(self):
        self.env["TEST_GLOBAL_CACHE"] = str(self.root / "global")
        sentinel = self.file("global/o/source.zig")
        local = self.file(".zig-cache/o/item")
        result = self.drain("--yes", "--include-global")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(sentinel.exists() and local.exists())
        self.assertIn("CACHE_PATH_REFUSED", result.stderr)
        self.assertNotIn("DRAINED", result.stdout)

    def test_missing_global_cache_never_reports_drained(self):
        self.env["TEST_GLOBAL_CACHE"] = str(self.base / "missing")
        result = self.drain("--yes", "--include-global")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("DRAINED", result.stdout)

    def test_global_object_deletion_preserves_packages_and_unknown_subdirs(self):
        object_file = self.file("o/hash/object", root=self.global_cache)
        dependency = self.file("p/pkg/source.zig", root=self.global_cache)
        extra = self.file("downstream-local/keep.txt", root=self.global_cache)
        result = self.drain("--yes", "--include-global")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(object_file.exists())
        self.assertTrue(dependency.exists() and extra.exists())
        self.assertIn("CACHE_DEPENDENCIES_UNTOUCHED", result.stdout)
        self.assertIn("CACHE_UNKNOWN_UNTOUCHED", result.stdout)
        self.assertIn("CACHE_GLOBAL_DRAINED", result.stdout)
        self.assertNotIn("CACHE_LOCAL_DRAINED", result.stdout)

    def test_global_notices_are_suppressed_when_candidate_validation_fails(self):
        self.file("p/pkg/source.zig", root=self.global_cache)
        self.file("o/nested/.git", "gitdir: elsewhere", root=self.global_cache)
        result = self.drain("--yes", "--include-global")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("CACHE_DEPENDENCIES_UNTOUCHED", result.stdout)
        self.assertIn("CACHE_REPOSITORY_UNTOUCHED", result.stderr)

    def test_zon_global_discovery(self):
        self.stub("zig", "import json, os\nprint('.global_cache_dir = ' + json.dumps(os.environ['TEST_GLOBAL_CACHE']) + ',')")
        self.file("o/hash/object", root=self.global_cache)
        result = self.drain("--include-global")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would delete", result.stdout)

    def test_dependency_deletion_is_retired_even_without_git_metadata(self):
        source = self.file("zig-pkg/dependency/source.zig")
        local = self.file(".zig-cache/o/item")
        result = self.drain("--yes", "--include-zig-pkg")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(source.exists() and local.exists())

    def test_dirty_dependency_worktree_is_preserved(self):
        self.repo()
        dep = self.root / "zig-pkg" / "dep"
        self.git("worktree", "add", "--detach", str(dep), "HEAD")
        source = self.file("build.zig", "// modified", root=dep)
        result = self.drain("--yes", "--include-zig-pkg")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(source.read_text(), "// modified")
        self.assertTrue((dep / ".git").is_file())

    def test_worktree_gitfile_inside_cache_is_preserved(self):
        source = self.file(".zig-cache/work/.git", "gitdir: elsewhere")
        result = self.drain("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(source.exists())

    def test_tracked_files_are_preserved(self):
        self.repo()
        sentinel = self.file(".zig-cache/source.zig")
        self.commit()
        result = self.drain("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(sentinel.exists())

    def test_symlink_cache_cannot_redirect_deletion(self):
        source = self.file("source.zig", root=self.global_cache)
        (self.root / ".zig-cache").symlink_to(self.global_cache, target_is_directory=True)
        result = self.drain("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(source.exists())

    def test_nested_projects_and_outputs_are_not_implicitly_deleted(self):
        self.file(".zig-cache/item")
        nested = self.file("nested/.zig-cache/item")
        output = self.file("zig-out/app")
        result = self.drain("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(nested.exists() and output.exists())

    def test_output_is_deleted_only_when_selected(self):
        output = self.file("zig-out/app")
        result = self.drain("--yes", "--include-zig-out")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(output.exists())
        self.assertIn("CACHE_OUTPUT_DRAINED", result.stdout)

    def test_recent_descendant_prevents_age_based_deletion(self):
        sentinel = self.file(".zig-cache/o/item")
        old = time.time() - 10 * 86400
        os.utime(sentinel.parent, (old, old))
        os.utime(sentinel.parent.parent, (old, old))
        result = self.drain("--yes", "--older-than", "7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(sentinel.exists())
        self.assertIn("CACHE_SKIPPED_RECENT", result.stdout)

    def test_active_or_unavailable_process_check_refuses_deletion(self):
        sentinel = self.file(".zig-cache/o/item")
        for status in (0, 3):
            with self.subTest(status=status):
                self.stub("pgrep", f"raise SystemExit({status})")
                result = self.drain("--yes")
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(sentinel.exists())
                self.assertNotIn("DRAINED", result.stdout)

    def test_dry_run_does_not_require_quiescence(self):
        self.file(".zig-cache/item")
        self.stub("pgrep", "raise SystemExit(0)")
        self.assertEqual(self.drain().returncode, 0)

    def test_invalid_arguments_do_not_delete(self):
        sentinel = self.file(".zig-cache/item")
        for args in (("--root",), ("--older-than", "-1"), ("--older-than", "bad")):
            with self.subTest(args=args):
                self.assertNotEqual(self.drain("--yes", *args).returncode, 0)
                self.assertTrue(sentinel.exists())

    def test_env_package_inside_cache_refuses_before_any_deletion(self):
        package = self.file(".zig-cache/vendor/source.zig")
        other = self.file("zig-cache/o/object")
        self.env["ZIG_LOCAL_PKG_DIR"] = ".zig-cache/vendor"
        result = self.drain("--yes")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("CACHE_PACKAGE_PATH_UNTOUCHED", result.stderr)
        self.assertTrue(package.exists() and other.exists())

    def test_empty_env_pkg_dir_does_not_block_local_cleanup(self):
        cached = self.file(".zig-cache/o/object")
        self.env["ZIG_LOCAL_PKG_DIR"] = ""
        result = self.drain("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(cached.exists())

    def test_cli_pkg_dir_and_legacy_alias_are_resolved_against_project(self):
        for flag in ("--pkg-dir", "--pkg-path"):
            with self.subTest(flag=flag):
                package = self.file(".zig-cache/vendor/source.zig")
                result = self.drain("--yes", flag, ".zig-cache/vendor")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("CACHE_PACKAGE_PATH_UNTOUCHED", result.stderr)
                self.assertTrue(package.exists())

    def test_default_package_symlink_into_cache_is_preserved(self):
        package = self.file(".zig-cache/vendor/source.zig")
        (self.root / "zig-pkg").symlink_to(package.parent, target_is_directory=True)
        result = self.drain("--yes")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(package.exists())

    def test_separate_pkg_dir_does_not_disable_legitimate_cleanup(self):
        package = self.file("custom-packages/source.zig")
        cached = self.file(".zig-cache/o/object")
        result = self.drain("--yes", "--pkg-dir", "custom-packages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(cached.exists())
        self.assertTrue(package.exists())


if __name__ == "__main__":
    unittest.main()
