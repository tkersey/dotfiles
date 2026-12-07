"""Behavioral regressions. All writes/deletions stay in disposable fixtures."""
from __future__ import annotations

import json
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
    def drain(self, *args):
        return self.tool("zig_cache_drain.py", *args)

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

    def test_global_object_deletion_preserves_packages(self):
        object_file = self.file("o/hash/object", root=self.global_cache)
        dependency = self.file("p/pkg/source.zig", root=self.global_cache)
        result = self.drain("--yes", "--include-global")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(object_file.exists())
        self.assertTrue(dependency.exists())
        self.assertIn("CACHE_GLOBAL_DRAINED", result.stdout)
        self.assertNotIn("CACHE_LOCAL_DRAINED", result.stdout)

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


class ClosureTests(Fixture):
    def scan(self, *args, root=None):
        result = self.tool("zig_repo_closure_scan.py", *args, root=root)
        return result, json.loads(result.stdout)["zig_repo_closure_scan"]

    def test_non_ascii_and_control_characters_are_preserved(self):
        self.repo()
        names = ["café.zig", "space name.zig", "tab\tname.zig", "line\nbreak.zig", 'quote"name.zig']
        for name in names:
            self.file(name)
        result, body = self.scan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({c["path"] for c in body["changes"]}, set(names))
        self.commit()
        for name in names:
            self.file(name, "changed")
        _, body = self.scan()
        self.assertEqual({c["path"] for c in body["changes"]}, set(names))

    def test_staged_change_is_not_duplicated(self):
        self.repo()
        self.file("build.zig", "changed")
        self.git("add", "build.zig")
        _, body = self.scan()
        self.assertEqual(len(body["changes"]), 1)

    def test_staged_addition_survives_worktree_deletion(self):
        self.repo()
        added = self.file("new.zig")
        self.git("add", "new.zig")
        added.unlink()
        _, body = self.scan()
        self.assertEqual([(c["status"], c["path"]) for c in body["changes"]], [("A", "new.zig")])

    def test_clean_branch_requires_explicit_review_range(self):
        base = self.repo()
        self.file("new.zig")
        self.commit()
        _, working = self.scan()
        self.assertEqual(working["scope"]["kind"], "working-tree")
        self.assertEqual(working["changes"], [])
        result, review = self.scan("--base", base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(review["scope"]["kind"], "review")
        self.assertEqual(review["changes"][0]["path"], "new.zig")

    def test_review_rejects_mixed_or_wrong_snapshot(self):
        base = self.repo()
        self.file("new.zig")
        head = self.commit()
        self.file("new.zig", "dirty")
        result, body = self.scan("--base", base)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(body["verdict"], "error")
        self.git("restore", "new.zig")
        result, _ = self.scan("--base", head, "--head", base)
        self.assertNotEqual(result.returncode, 0)

    def test_head_without_base_is_rejected(self):
        self.repo()
        result, _ = self.scan("--head", "HEAD")
        self.assertNotEqual(result.returncode, 0)

    def test_rename_from_zig_to_unrecognized_suffix_remains_relevant(self):
        self.repo()
        self.file("old.zig")
        self.commit()
        self.git("mv", "old.zig", "new.data")
        _, body = self.scan()
        row = body["changes"][0]
        self.assertEqual((row["old_path"], row["path"]), ("old.zig", "new.data"))

    def test_unborn_repository(self):
        self.git("init", "-q")
        self.file("first.zig")
        self.git("add", "first.zig")
        result, body = self.scan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(body["changes"][0]["path"], "first.zig")

    def test_oversized_contract_is_reported_and_strict_fails(self):
        self.repo()
        self.file("registry.json", "x" * 100)
        result, body = self.scan("--max-file-bytes", "20", "--strict")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(body["coverage"], "partial")
        self.assertEqual(body["skipped"][0]["path"], "registry.json")
        self.assertEqual(body["verdict"], "incomplete")

    def test_symlink_contract_is_not_silently_omitted(self):
        self.repo()
        (self.root / "registry.json").symlink_to(self.root / "build.zig")
        result, body = self.scan("--strict")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(body["skipped"])

    def test_tree_scan_ignores_noncandidate_file_symlink_but_flags_dir_and_escaping_links(self):
        self.repo()
        self.file("assets/logo.png", "png")
        self.file("src/extra.zig", "pub fn x() void {}\n")
        (self.root / "logo.png").symlink_to("assets/logo.png")
        (self.root / "CLAUDE.md").symlink_to("assets/logo.png")
        self.git("add", ".")
        self.git("commit", "-m", "add noncandidate file symlinks")
        result, body = self.scan("--base", "HEAD~1", "--head", "HEAD", "--strict")
        self.assertEqual(result.returncode, 0, body)
        self.assertEqual(body["coverage"], "complete-within-locator-scope")
        self.assertEqual(body["skipped"], [])
        (self.root / "src_link").symlink_to("src")
        self.git("add", "src_link")
        self.git("commit", "-m", "add symlink directory")
        result, body = self.scan("--base", "HEAD~1", "--head", "HEAD", "--strict")
        self.assertEqual(result.returncode, 1, body)
        self.assertEqual(body["coverage"], "partial")
        self.assertEqual(body["skipped"][0]["path"], "src_link")
        self.assertEqual(body["skipped"][0]["reason"], "symlink directory not followed")
        (self.root / "src_link").unlink()
        (self.root / "escape.png").symlink_to("../outside.png")
        self.git("add", "-A")
        self.git("commit", "-m", "add escaping symlink")
        result, body = self.scan("--base", "HEAD~1", "--head", "HEAD", "--strict")
        self.assertEqual(result.returncode, 1, body)
        self.assertEqual(body["skipped"][0]["path"], "escape.png")

    def test_tree_scan_decodes_non_utf8_symlink_and_avoids_partial_clone_lazy_fetch(self):
        self.repo()
        # Construct a Git tree with a non-UTF-8 regular file and matching symlink directly in Git objects,
        # kept outside a sparse checkout cone so the full CLI runs on macOS APFS as well as Linux.
        self.file("src/keep.zig", "pub fn keep() void {}\n")
        self.git("add", "src/keep.zig")
        self.git("commit", "-m", "add src/keep.zig")
        base_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, env=self.env, text=True
        ).strip()
        src_tree = subprocess.check_output(
            ["git", "rev-parse", "HEAD:src"], cwd=self.root, env=self.env, text=True
        ).strip()
        target_name = b"bad-\xff.bin"
        file_sha = subprocess.check_output(
            ["git", "hash-object", "-w", "--stdin"], cwd=self.root, env=self.env, input=b"raw"
        ).decode("ascii").strip()
        link_sha = subprocess.check_output(
            ["git", "hash-object", "-w", "--stdin"], cwd=self.root, env=self.env, input=target_name
        ).decode("ascii").strip()
        sub_tree = subprocess.check_output(
            ["git", "mktree", "-z"],
            cwd=self.root,
            env=self.env,
            input=(
                f"100644 blob {file_sha}\t".encode("ascii") + target_name + b"\0"
                + f"120000 blob {link_sha}\tlink.bin\0".encode("ascii")
            ),
        ).decode("ascii").strip()
        root_tree = subprocess.check_output(
            ["git", "mktree", "-z"],
            cwd=self.root,
            env=self.env,
            input=(
                f"040000 tree {src_tree}\tsrc\0"
                f"040000 tree {sub_tree}\tsub\0"
            ).encode("ascii"),
        ).decode("ascii").strip()
        commit_sha = subprocess.check_output(
            ["git", "commit-tree", root_tree, "-p", base_sha, "-m", "non-utf8 link"],
            cwd=self.root,
            env=self.env,
        ).decode("ascii").strip()
        self.git("branch", "nonutf8", commit_sha)
        sparse_nonutf8 = self.base / "sparse-nonutf8"
        subprocess.check_call(
            ["git", "clone", "--sparse", "--branch", "nonutf8", self.root.as_uri(), str(sparse_nonutf8)],
            env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.check_call(
            ["git", "sparse-checkout", "set", "src"],
            cwd=sparse_nonutf8, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        nu_proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
             "--root", str(sparse_nonutf8), "--base", "HEAD~1", "--head", "HEAD", "--format", "json", "--strict"],
            env=self.env, text=True, capture_output=True,
        )
        nu_body = json.loads(nu_proc.stdout)["zig_repo_closure_scan"]
        self.assertEqual(nu_proc.returncode, 0, nu_body)
        self.assertEqual(nu_body["coverage"], "complete-within-locator-scope")
        self.assertEqual(nu_body["skipped"], [])
        # Partial-clone GIT_NO_LAZY_FETCH probes require host Git >= 2.45; legacy <2.45 guard runs separately.
        import re as _re
        ver_out = subprocess.check_output(["git", "--version"], env=self.env, text=True)
        ver_match = _re.search(r"git version (\d+)\.(\d+)", ver_out)
        host_git_ver = (int(ver_match.group(1)), int(ver_match.group(2))) if ver_match else (0, 0)
        if host_git_ver < (2, 45):
            self.skipTest(f"GIT_NO_LAZY_FETCH probes require Git >= 2.45 (got {ver_out.strip()})")
        # Blobless partial clone must not lazily fetch excluded/noncandidate blobs and must skip missing candidates.
        self.file("assets/big.bin", "unrelated-promisor-payload")
        self.file("docs/registry.json", "[]")
        self.git("add", ".")
        self.git("commit", "-m", "add promisor blobs")
        self.git("config", "uploadpack.allowFilter", "true")
        partial = self.base / "partial"
        subprocess.check_call(
            ["git", "clone", "--filter=blob:none", "--sparse", self.root.as_uri(), str(partial)],
            env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.check_call(
            ["git", "sparse-checkout", "set", "src"],
            cwd=partial, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        unrelated_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD:assets/big.bin"], cwd=self.root, env=self.env, text=True
        ).strip()
        candidate_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD:docs/registry.json"], cwd=self.root, env=self.env, text=True
        ).strip()
        no_lazy = {**self.env, "GIT_NO_LAZY_FETCH": "1"}
        self.assertNotEqual(
            subprocess.run(["git", "cat-file", "-e", unrelated_sha], cwd=partial, env=no_lazy).returncode, 0
        )
        self.assertNotEqual(
            subprocess.run(["git", "cat-file", "-e", candidate_sha], cwd=partial, env=no_lazy).returncode, 0
        )
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
             "--root", str(partial), "--base", "HEAD~1", "--head", "HEAD", "--format", "json", "--strict"],
            env=self.env, text=True, capture_output=True,
        )
        pbody = json.loads(proc.stdout)["zig_repo_closure_scan"]
        self.assertEqual(proc.returncode, 1, pbody)
        self.assertTrue(any(s["path"] == "docs/registry.json" for s in pbody["skipped"]), pbody["skipped"])
        self.assertNotEqual(
            subprocess.run(["git", "cat-file", "-e", unrelated_sha], cwd=partial, env=no_lazy).returncode, 0
        )
        self.assertNotEqual(
            subprocess.run(["git", "cat-file", "-e", candidate_sha], cwd=partial, env=no_lazy).returncode, 0
        )
        # Edited delete+add rename in a blobless partial clone degrades to --no-renames (verdict: incomplete)
        # even under a non-English caller locale.
        self.file("docs/old.md", "line 1\nline 2\nline 3\n")
        self.git("add", "docs/old.md")
        self.git("commit", "-m", "add docs/old.md")
        self.git("rm", "-q", "docs/old.md")
        self.file("docs/new.md", "line 1\nline 2 modified\nline 3\n")
        self.git("add", "docs/new.md")
        self.git("commit", "-m", "edited move docs/old.md -> docs/new.md")
        partial_ren = self.base / "partial-rename"
        subprocess.check_call(
            ["git", "clone", "--filter=blob:none", "--sparse", self.root.as_uri(), str(partial_ren)],
            env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.check_call(
            ["git", "sparse-checkout", "set", "src"],
            cwd=partial_ren, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        fr_env = {**self.env, "LC_ALL": "fr_FR.UTF-8", "LANG": "fr_FR.UTF-8", "LANGUAGE": "fr_FR"}
        ren_proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
             "--root", str(partial_ren), "--base", "HEAD~1", "--head", "HEAD", "--format", "json", "--strict"],
            env=fr_env, text=True, capture_output=True,
        )
        ren_body = json.loads(ren_proc.stdout)["zig_repo_closure_scan"]
        self.assertEqual(ren_proc.returncode, 1, ren_body)
        self.assertEqual(ren_body["verdict"], "incomplete", ren_body)
        self.assertTrue(any(s["path"] == "<git-diff>" for s in ren_body["skipped"]), ren_body["skipped"])

    def test_tree_scan_blocks_promisor_variants_on_old_git_without_lazy_fetch(self):
        import shutil
        real_git = shutil.which("git", path=os.environ["PATH"])
        assert real_git is not None
        cases = (
            ("valueless-promisor", '[remote "origin"]\n\tpromisor\n'),
            ("partial-clone-filter", '[remote "origin"]\n\tpartialCloneFilter = blob:none\n'),
            ("extensions-partialclone", '[extensions]\n\tpartialclone = origin\n'),
        )
        for label, cfg_snippet in cases:
            with self.subTest(case=label):
                repo = self.base / f"old-{label}"
                repo.mkdir()
                self.git("init", "-q", root=repo)
                self.file("build.zig", "// base\n", root=repo)
                self.git("add", ".", root=repo)
                self.git("commit", "-qm", "init", root=repo)
                with (repo / ".git" / "config").open("a", encoding="utf-8") as fh:
                    fh.write(cfg_snippet)
                old_git_bin = self.base / f"bin-{label}"
                old_git_bin.mkdir()
                git_log = self.base / f"log-{label}.txt"
                wrapper = old_git_bin / "git"
                wrapper.write_text(
                    f"#!{sys.executable}\n"
                    f"import subprocess, sys\n"
                    f"with open({str(git_log)!r}, 'a') as fh: fh.write(' '.join(sys.argv[1:]) + '\\n')\n"
                    f"if sys.argv[1:] == ['--version']:\n"
                    f"    print('git version 2.44.0')\n"
                    f"    raise SystemExit(0)\n"
                    f"raise SystemExit(subprocess.call([{real_git!r}, *sys.argv[1:]]))\n"
                )
                wrapper.chmod(0o755)
                old_env = {**self.env, "PATH": str(old_git_bin) + os.pathsep + self.env["PATH"]}
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
                     "--root", str(repo), "--base", "HEAD", "--head", "HEAD", "--format", "json", "--strict"],
                    env=old_env, text=True, capture_output=True,
                )
                body = json.loads(proc.stdout)["zig_repo_closure_scan"]
                self.assertEqual(proc.returncode, 1, body)
                self.assertEqual(body["verdict"], "incomplete", body)
                self.assertIn("2.45", body["skipped"][0]["reason"])
                logged = git_log.read_text()
                self.assertNotIn("cat-file", logged)
                self.assertNotIn("ls-tree", logged)
                # --head without --base still returns verdict: error before the legacy partial-clone early return.
                bad_proc = subprocess.run(
                    [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
                     "--root", str(repo), "--head", "HEAD", "--format", "json"],
                    env=old_env, text=True, capture_output=True,
                )
                bad_body = json.loads(bad_proc.stdout)["zig_repo_closure_scan"]
                self.assertEqual(bad_proc.returncode, 1, bad_body)
                self.assertEqual(bad_body["verdict"], "error", bad_body)
                self.assertIn("--base", bad_body["error"])
        # Chained info/alternates and C-quoted GIT_ALTERNATE_OBJECT_DIRECTORIES containing ':' are detected via Git.
        alt_c = self.base / 'alt_c:colon "q"' / "objects"
        (alt_c / "pack").mkdir(parents=True)
        (alt_c / "pack" / "pack-deadbeef.promisor").write_text("")
        alt_b = self.base / "alt_b" / "objects"
        (alt_b / "info").mkdir(parents=True)
        (alt_b / "pack").mkdir(parents=True)
        (alt_b / "info" / "alternates").write_text(f"{alt_c}\n", encoding="utf-8")
        chained_repo = self.base / "chained-alt-repo"
        chained_repo.mkdir()
        self.git("init", "-q", root=chained_repo)
        self.file("build.zig", "// base\n", root=chained_repo)
        self.git("add", ".", root=chained_repo)
        self.git("commit", "-qm", "init", root=chained_repo)
        (chained_repo / ".git" / "objects" / "info" / "alternates").write_text(f"{alt_b}\n", encoding="utf-8")
        env_repo = self.base / "env-alt-repo"
        env_repo.mkdir()
        self.git("init", "-q", root=env_repo)
        self.file("build.zig", "// base\n", root=env_repo)
        self.git("add", ".", root=env_repo)
        self.git("commit", "-qm", "init", root=env_repo)
        old_alt_bin = self.base / "bin-alt"
        old_alt_bin.mkdir()
        wrapper = old_alt_bin / "git"
        wrapper.write_text(
            f"#!{sys.executable}\n"
            f"import subprocess, sys\n"
            f"if sys.argv[1:] == ['--version']:\n"
            f"    print('git version 2.44.0')\n"
            f"    raise SystemExit(0)\n"
            f"raise SystemExit(subprocess.call([{real_git!r}, *sys.argv[1:]]))\n"
        )
        wrapper.chmod(0o755)
        alt_base_env = {**self.env, "PATH": str(old_alt_bin) + os.pathsep + self.env["PATH"]}
        c_quoted_alt = '"' + str(alt_c).replace("\\", "\\\\").replace('"', '\\"') + '"'
        for label, target_repo, extra_env in (
            ("chained-alternates", chained_repo, {}),
            ("c-quoted-env-alternate", env_repo, {"GIT_ALTERNATE_OBJECT_DIRECTORIES": c_quoted_alt}),
        ):
            with self.subTest(case=label):
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
                     "--root", str(target_repo), "--base", "HEAD", "--head", "HEAD", "--format", "json", "--strict"],
                    env={**alt_base_env, **extra_env}, text=True, capture_output=True,
                )
                body = json.loads(proc.stdout)["zig_repo_closure_scan"]
                self.assertEqual(proc.returncode, 1, body)
                self.assertEqual(body["verdict"], "incomplete", body)
                self.assertIn("2.45", body["skipped"][0]["reason"])

    def test_tree_scan_excludes_tracked_output_dir_symlink_and_batches_cat_file(self):
        self.repo()
        self.file("real_out/artifact.bin", "bin")
        for idx in range(5):
            self.file(f"fixtures/case_{idx}.json", f'{{"id": {idx}}}')
        self.git("add", ".")
        self.git("commit", "-m", "add fixtures and real_out")
        (self.root / "zig-out").symlink_to("real_out")
        self.git("add", "zig-out")
        self.git("commit", "-m", "add zig-out symlink")
        wt_res, wt_body = self.scan("--strict")
        self.assertEqual(wt_res.returncode, 0, wt_body)
        import shutil
        real_git = shutil.which("git", path=os.environ["PATH"])
        assert real_git is not None
        log_bin = self.base / "log-git-bin"
        log_bin.mkdir()
        cat_log = self.base / "cat-file.log"
        wrapper = log_bin / "git"
        wrapper.write_text(
            f"#!{sys.executable}\n"
            f"import subprocess, sys\n"
            f"if len(sys.argv) > 1 and sys.argv[1] == 'cat-file':\n"
            f"    with open({str(cat_log)!r}, 'a') as fh: fh.write(' '.join(sys.argv[1:]) + '\\n')\n"
            f"raise SystemExit(subprocess.call([{real_git!r}, *sys.argv[1:]]))\n"
        )
        wrapper.chmod(0o755)
        log_env = {**self.env, "PATH": str(log_bin) + os.pathsep + self.env["PATH"]}
        rv_proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "zig_repo_closure_scan.py"),
             "--root", str(self.root), "--base", "HEAD~1", "--head", "HEAD", "--format", "json", "--strict"],
            env=log_env, text=True, capture_output=True,
        )
        rv_body = json.loads(rv_proc.stdout)["zig_repo_closure_scan"]
        self.assertEqual(rv_proc.returncode, 0, rv_body)
        self.assertEqual(rv_body["coverage"], "complete-within-locator-scope")
        self.assertEqual(rv_body["skipped"], [])
        cat_invocations = [line for line in cat_log.read_text().splitlines() if line.strip()]
        self.assertEqual(len(cat_invocations), 2, cat_invocations)
        # Local git replace refs must not alter committed review scan reads or fingerprints.
        target_sha = self.git("rev-parse", "HEAD:fixtures/case_0.json")
        fake_sha = subprocess.check_output(
            ["git", "hash-object", "-w", "--stdin"], cwd=self.root, env=self.env, input=b'{"id": 999}'
        ).decode("ascii").strip()
        self.git("replace", target_sha, fake_sha)
        rep_res, rep_body = self.scan("--base", "HEAD~1", "--head", "HEAD", "--strict")
        self.assertEqual(rep_res.returncode, 0, rep_body)
        self.assertEqual(rep_body["contract_fingerprint"], rv_body["contract_fingerprint"])

    def test_strict_gap_and_registered_positive_control(self):
        self.repo()
        self.file("registry.json", "[]")
        self.file("extra.zig")
        result, body = self.scan("--strict")
        self.assertEqual(result.returncode, 2)
        self.assertIn("extra.zig", body["likely_unregistered_paths"])
        self.file("registry.json", '["extra.zig"]')
        _, body = self.scan()
        extra = next(c for c in body["changes"] if c["path"] == "extra.zig")
        self.assertEqual(extra["contract_references"][0]["contract_path"], "registry.json")

    def test_git_worktree_scope(self):
        self.repo()
        worktree = self.base / "worktree"
        self.git("worktree", "add", "--detach", str(worktree), "HEAD")
        self.file("new.zig", root=worktree)
        result, body = self.scan(root=worktree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(body["changes"][0]["path"], "new.zig")

    def test_review_mode_reads_contracts_from_git_tree_not_ignored_files(self):
        base = self.repo()
        self.file(".gitignore", "ignored-registry.json\n")
        self.file("registry.json", "[]")
        self.file("extra.zig")
        self.commit()
        _, before = self.scan("--base", base)
        self.file("ignored-registry.json", '["extra.zig"]')
        result, after = self.scan("--base", base, "--strict")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(after["contract_fingerprint"], before["contract_fingerprint"])
        self.assertNotIn("ignored-registry.json", after["contract_candidates"])
        self.assertIn("extra.zig", after["likely_unregistered_paths"])

    def test_invalid_ref_is_an_error_not_no_changes(self):
        self.repo()
        result, body = self.scan("--base", "missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(body["verdict"], "error")


if __name__ == "__main__":
    unittest.main()
