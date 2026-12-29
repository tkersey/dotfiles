"""Presentation and persistence contracts. These do not evaluate model judgment."""
from __future__ import annotations

from copy import deepcopy
from html.parser import HTMLParser
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts/report.py"
spec = importlib.util.spec_from_file_location("elenctic_report", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def sample(*, execution: str = "fork", policy: str = "pragmatic") -> dict:
    return {
        "schema": "elenctic-report/v1",
        "identity": {
            "schema": "elenctic-review-identity/v1", "mode": "campaign", "repo": "example/service",
            "pr": 42, "campaign_id": "campaign-fixture", "campaign_context_id": "sha256:brief",
            "campaign_seed_thread_id": None if execution == "subagents" else "seed-fixture",
            "merge_policy": policy, "execution_mode": execution,
            "base_ref": "main", "base": "a" * 40, "candidate": "b" * 40, "view": "pr-head",
            "coverage": "partial", "selected_scope_coverage": "complete",
            "whole_pr_coverage": "partial", "verdict": "BLOCKED",
        },
        "title": "Review queue cancellation and recovery", "pr_url": "https://github.com/example/service/pull/42",
        "generated_at": "2026-12-28T17:00:00Z", "summary": "One merge blocker, one risk, and one concern.",
        "coverage_note": "3 selected files reviewed; 1 pre-Viewed exclusion has no admitted review evidence.",
        "report_text": "Illustrative fixture, not a real PR review.\nBLOCKED: cancellation can acknowledge before effects stop.",
        "findings": [
            {"id": "f-cancel", "disposition": "merge-blocker", "title": "Cancellation acknowledges before the worker stops",
             "location": "src/queue.ts:81–96 → src/worker.ts:44",
             "detail": "The changed cancellation path returns success while an admitted worker can still commit its side effect. The existing timeout controls waiting, not worker termination.",
             "required_outcome": "Establish the promised cancellation boundary, or return the actual pending outcome under the accepted contract.",
             "draft": "Cancellation should not report completion while the worker can still commit, because callers rely on that result to decide whether retrying is safe.",
             "sources": [{"label": "Source at reviewed head", "url": "https://github.com/example/service/blob/" + "b" * 40 + "/src/queue.ts#L81-L96"}]},
            {"id": "f-recovery", "disposition": "risk", "title": "Recovery depends on the deployment shutdown grace period",
             "location": "src/recovery.ts:27", "detail": "The code preserves pending work, but the supported deployment grace period is not established by this fixture. No mandatory contract violation is asserted.",
             "required_outcome": "Confirm the deployment assumption before changing the recovery policy."},
            {"id": "f-docs", "disposition": "concern", "title": "Clarify the meaning of a pending cancellation result",
             "location": "docs/lifecycle.md:19", "detail": "The documented example does not show the pending outcome. This is nonblocking guidance, not another code defect.",
             "required_outcome": "Clarify the example without changing the accepted lifecycle contract."},
        ],
    }


class ReportMarkup(HTMLParser):
    """Collect actual DOM targets and script content independently of attribute syntax."""

    def __init__(self, document):
        super().__init__()
        self.targets = {}
        self.scripts = []
        self.text = []
        self.in_script = False
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.targets[attrs["id"]] = tag
        if tag == "script":
            self.in_script = True
            self.scripts.append({"attrs": attrs, "body": ""})

    def handle_data(self, data):
        if self.in_script:
            self.scripts[-1]["body"] += data
        else:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False


def fingerprints(payload):
    return {f["id"]: f["fingerprint"] for f in payload["findings"]}


class ReportTests(unittest.TestCase):
    def test_offline_document_and_all_findings(self):
        raw = sample()
        document, payload = report.render(raw)
        markup = ReportMarkup(document)
        self.assertIn("connect-src 'none'", document)
        self.assertFalse(any("src" in s["attrs"] for s in markup.scripts))
        self.assertCountEqual([f["id"] for f in payload["findings"]], [f["id"] for f in raw["findings"]])
        self.assertIn(raw["report_text"], "".join(markup.text))
        self.assertNotIn("Ergasterion", document)

    def test_untrusted_text_cannot_end_data_script(self):
        raw = sample()
        attack = '</script><img src=x onerror="window.pwned=true"> & <svg/onload=alert(1)>'
        raw["findings"][0]["title"] = attack
        raw["report_text"] = attack
        document, _ = report.render(raw)
        self.assertNotIn(attack, document)
        self.assertIn("\\u003c/script\\u003e", document)
        self.assertIn("&lt;/script&gt;", document)

    def test_dangerous_urls_and_duplicate_ids_rejected(self):
        for url in ("javascript:alert(1)", "data:text/html,x", "https://user:secret@example.com", "//example.com"):
            raw = sample(); raw["pr_url"] = url
            with self.subTest(target="pr_url", url=url), self.assertRaises(ValueError):
                report.prepare(raw)
            raw = sample(); raw["findings"][0]["sources"][0]["url"] = url
            with self.subTest(target="source.url", url=url), self.assertRaises(ValueError):
                report.prepare(raw)
        raw = sample(); raw["findings"][1]["id"] = raw["findings"][0]["id"]
        with self.assertRaises(ValueError):
            report.prepare(raw)

    def test_identity_allowlist_and_verdict_contradictions_rejected(self):
        for field, value in [("verdict", "APPROVE"), ("coverage", "complete"), ("campaign_context_id", None)]:
            raw = sample(); raw["identity"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                report.prepare(raw)
        # Reject unknown/spoofed identity keys, retired keys, and worker-only keys.
        for extra in ("attempt_id", "assignment_id", "target", "worker_id", "turn_id",
                      "campaign_policy_id", "native_standard_cleans", "unknown"):
            raw = sample(); raw["identity"][extra] = "injected"
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                report.prepare(raw)
        raw = sample(); raw["findings"][1]["draft"] = "A nonblocker must not gain a draft."
        with self.assertRaises(ValueError):
            report.prepare(raw)

    def test_whole_pr_coverage_requires_complete_selected_scope_for_every_verdict(self):
        for verdict in ("BLOCKED", "INCOMPLETE", "APPROVE"):
            raw = sample(); raw["identity"]["verdict"] = verdict
            if verdict != "BLOCKED":
                raw["findings"] = []
            raw["identity"].update(coverage="complete", whole_pr_coverage="complete")
            with self.subTest(verdict=verdict):
                self.assertEqual(report.prepare(raw)["identity"]["selected_scope_coverage"], "complete")
                raw["identity"]["selected_scope_coverage"] = "partial"
                with self.assertRaises(ValueError):
                    report.prepare(raw)
                if verdict != "APPROVE":
                    raw["identity"].update(coverage="partial", whole_pr_coverage="partial")
                    self.assertEqual(report.prepare(raw)["identity"]["selected_scope_coverage"], "partial")

    def test_no_complete_file_cannot_support_even_scoped_approval_and_malformed_history_fails(self):
        raw = sample()
        raw["findings"] = []
        raw["identity"].update(verdict="APPROVE", selected_scope_coverage="complete",
                               whole_pr_coverage="not-established")
        with self.assertRaises(ValueError):
            report.prepare(raw)
        raw["identity"]["whole_pr_coverage"] = "partial"
        self.assertEqual(report.prepare(raw)["identity"]["verdict"], "APPROVE")

        previous = report.prepare(sample())
        old = previous["findings"][0]
        for rows in (None, {}, [{}], [{"id": []}], [old, old]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                report.prepare(sample(), previous={**previous, "findings": rows})

    def test_seedless_incomplete_and_subagent_scopes(self):
        for execution in ("fork", "subagents"):
            raw = sample(execution=execution); raw["findings"] = []
            raw["identity"].update(
                verdict="INCOMPLETE", selected_scope_coverage="partial", whole_pr_coverage="not-established",
                campaign_context_id=None, campaign_seed_thread_id=None,
            )
            _, parsed = report.render(raw)
            self.assertIsNone(parsed["identity"]["campaign_seed_thread_id"])
            self.assertEqual(parsed["identity"]["verdict"], "INCOMPLETE")
        for verdict in ("INCOMPLETE", "APPROVE", "BLOCKED"):
            raw = sample(execution="subagents")
            raw["identity"]["verdict"] = verdict
            if verdict != "BLOCKED":
                raw["findings"] = []
            if verdict == "INCOMPLETE":
                raw["identity"].update(selected_scope_coverage="partial", whole_pr_coverage="not-established",
                                       campaign_context_id=None)
            else:
                raw["identity"].update(coverage="complete", whole_pr_coverage="complete")
            with self.subTest(verdict=verdict):
                document, parsed = report.render(raw)
                self.assertEqual(parsed["identity"], raw["identity"])
                data, = (s["body"] for s in ReportMarkup(document).scripts if s["attrs"].get("id") == "report-data")
                self.assertEqual(json.loads(data)["identity"], raw["identity"])

    def test_subagents_cannot_claim_seed_and_modes_and_policies_must_be_explicit(self):
        for seed in ("seed-fixture", "", False):
            raw = sample(execution="subagents")
            raw["identity"]["campaign_seed_thread_id"] = seed
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                report.prepare(raw)
        for field, bad_values in (
            ("execution_mode", (None, "", "default", "subagent", "Fork", True, [], {})),
            ("merge_policy", (None, "", "default", "Pragmatic", True, [], {})),
        ):
            for value in bad_values:
                raw = sample(); raw["identity"][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    report.prepare(raw)
            raw = sample(); del raw["identity"][field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                report.prepare(raw)

    def test_fingerprints_are_order_independent_for_findings_and_sources(self):
        raw = sample()
        raw["findings"][0]["sources"] = [
            {"label": "Second", "url": "https://github.com/example/service/pull/42#discussion_r2"},
            {"label": "First", "url": "https://github.com/example/service/pull/42#discussion_r1"},
        ]
        first = report.prepare(raw)
        raw["generated_at"] = "2026-12-29T17:00:00Z"
        raw["findings"][0]["sources"].reverse()
        raw["findings"].reverse()
        second = report.prepare(raw)
        self.assertEqual(first["report_key"], second["report_key"])
        self.assertEqual(fingerprints(first), fingerprints(second))
        next(f for f in raw["findings"] if f["id"] == "f-cancel")["detail"] += " New evidence."
        changed = report.prepare(raw)
        self.assertNotEqual(fingerprints(changed)["f-cancel"], fingerprints(first)["f-cancel"])
        raw["identity"]["candidate"] = "c" * 40
        self.assertNotEqual(report.prepare(raw)["report_key"], first["report_key"])
        retargeted = sample()
        retargeted["identity"]["base_ref"] = "release/1.0"
        self.assertNotEqual(report.prepare(retargeted)["report_key"], first["report_key"])

    def test_policy_and_execution_isolate_namespaces_and_cannot_change_on_regeneration(self):
        keys = set()
        for execution in ("fork", "subagents"):
            for policy in ("pragmatic", "pedantic"):
                raw = sample(execution=execution, policy=policy)
                parsed = report.prepare(raw)
                keys.add(parsed["report_key"])
                self.assertEqual(report.prepare(raw, previous=parsed)["report_key"], parsed["report_key"])
        self.assertEqual(len(keys), 4)
        previous = report.prepare(sample(execution="fork", policy="pragmatic"))
        for mutated in (sample(execution="fork", policy="pedantic"),
                        sample(execution="subagents", policy="pragmatic")):
            with self.assertRaises(ValueError):
                report.prepare(mutated, previous=previous)

    def test_disposition_changes_reopen_finding_evidence_within_bound_policy(self):
        raw = sample()
        old = report.prepare(raw)
        raw["findings"][0].update(disposition="risk", draft="",
                                  detail="Established edge failure retained as nonblocking under the bound policy.")
        raw["identity"]["verdict"] = "APPROVE"
        new = report.prepare(raw, previous=old)
        self.assertEqual(old["report_key"], new["report_key"])
        self.assertNotEqual(fingerprints(old)["f-cancel"], fingerprints(new)["f-cancel"])

    def test_atomic_private_output_tempdir_and_validation_guards(self):
        # Default output=None creates a private tempdir and report.html.
        created = report.write_report(sample())
        try:
            self.assertTrue(created.is_file())
            self.assertEqual(created.parent.stat().st_mode & 0o077, 0)
            self.assertEqual(created.stat().st_mode & 0o777, 0o600)
        finally:
            shutil.rmtree(created.parent)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            report.write_report(sample(), path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            report.write_report(sample(), path)
            # Cross-campaign overwrite rejected.
            other = sample(); other["identity"]["campaign_id"] = "another-campaign"
            with self.assertRaises(ValueError):
                report.write_report(other, path)
            # Symlink target rejected.
            link_path = Path(directory) / "link.html"; link_path.symlink_to(path)
            with self.assertRaises(ValueError):
                report.write_report(sample(), link_path)
            # Non-.html extension rejected.
            with self.assertRaises(ValueError):
                report.write_report(sample(), Path(directory) / "report.txt")
            # Non-dict embedded report-data rejected cleanly with ValueError.
            bad_html = Path(directory) / "bad.html"
            bad_html.write_text('<script id="report-data" type="application/json">[]</script>', encoding="utf-8")
            with self.assertRaises(ValueError):
                report.write_report(sample(), bad_html)
            # Foreign HTML without report-data rejected.
            foreign = Path(directory) / "foreign.html"
            foreign.write_text("<html><body>not elenctic</body></html>", encoding="utf-8")
            with self.assertRaises(ValueError):
                report.write_report(sample(), foreign)
            # Non-private parent directory rejected.
            public_dir = Path(directory) / "public"
            public_dir.mkdir(mode=0o755)
            public_dir.chmod(0o755)
            with self.assertRaises(ValueError):
                report.write_report(sample(), public_dir / "report.html")

    def test_cli_writes_private_report_and_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as directory:
            inp = Path(directory) / "input.json"
            out = Path(directory) / "report.html"
            inp.write_text(json.dumps(sample()), encoding="utf-8")
            run = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp), "--output", str(out)],
                                 text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            receipt = json.loads(run.stdout)
            self.assertEqual(Path(receipt["path"]).resolve(), out.resolve())
            self.assertEqual(receipt["bytes"], out.stat().st_size)
            self.assertIn(sample()["title"], out.read_text(encoding="utf-8"))
            # Invalid JSON/schema exits 2 cleanly without traceback.
            inp.write_text('{"schema":"wrong"}', encoding="utf-8")
            bad = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp)],
                                 text=True, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("elenctic report:", bad.stderr)


NODE = shutil.which("node") or shutil.which(os.environ.get("CODEX_PRIMARY_RUNTIME_NODE", ""))


@unittest.skipUnless(NODE, "Node unavailable; headless script checks unrun")
class ScriptBehaviorTests(unittest.TestCase):
    """Execute the full rendered <script> against a minimal DOM harness (no source slicing)."""

    def run_rendered(self, raw: dict, *, previous=None, local=None, session=None,
                     local_failure=None, session_failure=None, actions: str = "") -> dict:
        document, payload = report.render(raw, previous=previous)
        markup = ReportMarkup(document)
        driver = r'''
          const fs = require('node:fs');
          const input = JSON.parse(fs.readFileSync(0, 'utf8'));

          const byId = new Map();
          class Node {
            constructor(tag, id = '') {
              this.tagName = tag.toUpperCase();
              this._id = '';
              this._text = '';
              this.value = '';
              this.checked = false;
              this.hidden = false;
              this.disabled = false;
              this.open = false;
              this.type = '';
              this.href = '';
              this.download = '';
              this.className = '';
              this.dataset = {};
              this.style = {};
              this.attributes = {};
              this.children = [];
              this.listeners = new Map();
              this.classList = {
                set: new Set(),
                toggle(name, force) {
                  if (force === undefined) this.set.has(name) ? this.set.delete(name) : this.set.add(name);
                  else if (force) this.set.add(name); else this.set.delete(name);
                },
                contains(name) { return this.set.has(name); },
              };
              if (id) this.id = id;
            }
            get textContent() {
              return this._text + this.children.map(n => typeof n === 'string' ? n : n.textContent).join('');
            }
            set textContent(value) { this._text = String(value ?? ''); this.children = []; }
            get id() { return this._id; }
            set id(v) { this._id = v; if (v) byId.set(v, this); }
            append(...nodes) { for (const n of nodes) this.children.push(n); }
            replaceChildren(...nodes) { this._text = ''; this.children = [...nodes]; }
            remove() {}
            setAttribute(k, v) { this.attributes[k] = String(v); }
            getAttribute(k) { return this.attributes[k]; }
            addEventListener(type, fn) {
              if (!this.listeners.has(type)) this.listeners.set(type, []);
              this.listeners.get(type).push(fn);
            }
            dispatch(type, event = {}) {
              for (const fn of this.listeners.get(type) || []) fn(event);
            }
            click() { this.dispatch('click'); }
            focus() {}
            scrollIntoView() {}
            querySelector(sel) {
              if (sel.startsWith('#')) return byId.get(sel.slice(1)) || null;
              return null;
            }
            cloneNode() { return this; }
            get outerHTML() { return '<html/>'; }
          }

          for (const [id, tag] of Object.entries(input.targets)) {
            const n = new Node(tag, id);
            if (id === 'status') n.value = 'all';
          }
          for (const {attrs, body} of input.scripts) {
            if (attrs.id) byId.get(attrs.id).textContent = body;
          }

          const localItems = {...input.local};
          const sessionItems = {...input.session};
          let currentLocalFailure = input.local_failure;
          let currentSessionFailure = input.session_failure;
          function makeStore(items, getFailure) {
            return {
              getItem(k) {
                if (getFailure() === 'read') throw new Error('Read failure');
                return Object.hasOwn(items, k) ? items[k] : null;
              },
              setItem(k, v) {
                const f = getFailure();
                if (f === 'unavailable') throw new Error('Unavailable');
                if (!k.endsWith(':probe')) {
                  if (f === 'write') throw new Error('Unavailable');
                  if (f === 'readback') return;
                }
                items[k] = v;
              },
              removeItem: k => { delete items[k]; },
            };
          }

          const windowListeners = new Map();
          const exportedBlobs = [];
          globalThis.Blob = class Blob { constructor(parts, opts) { this.text = parts.join(''); this.type = opts?.type; } };
          globalThis.URL = {
            createObjectURL(blob) { exportedBlobs.push(blob); return 'blob:stub'; },
            revokeObjectURL() {},
          };
          const document = {
            getElementById: id => byId.get(id) || null,
            createElement: tag => new Node(tag),
            documentElement: new Node('html'),
            body: new Node('body'),
            activeElement: null,
          };
          const window = {
            localStorage: makeStore(localItems, () => currentLocalFailure),
            sessionStorage: makeStore(sessionItems, () => currentSessionFailure),
            addEventListener(type, fn) {
              if (!windowListeners.has(type)) windowListeners.set(type, []);
              windowListeners.get(type).push(fn);
            },
            print() {},
          };
          globalThis.window = window;
          globalThis.document = document;
          const copied = [], observed = {};
          Object.defineProperty(globalThis, 'navigator', {
            value: {clipboard: {writeText: async text => copied.push(text)}}, configurable: true
          });
          for (const {attrs, body} of input.scripts) {
            if (!attrs.type || /^(text|application)\/javascript$/i.test(attrs.type)) new Function(body)();
          }
          function* elements(root) {
            yield root;
            for (const child of root.children || []) yield* elements(child);
          }
          const find = (root, match) => [...elements(root)].find(match);
          const withClass = (root, name) => find(root, n => n.className?.split(/\s+/).includes(name));
          const card = id => byId.get('finding-' + id);
          const checkbox = id => find(card(id), n => n.type === 'checkbox');
          function setChecked(id, value) {
            const control = checkbox(id);
            control.checked = value;
            control.dispatch('change');
          }
          function storageStatus() {
            const live = byId.get('storage');
            return {
              warning: live.classList.contains('warning'),
              outcomes: [...elements(live)].filter(n => n.id === 'save-outcome').map(n => n.textContent),
              text: live.textContent,
            };
          }
          function metadataFields() {
            const fields = [];
            let term;
            for (const node of elements(byId.get('metadata'))) {
              if (node.tagName === 'DT') term = node.textContent;
              if (node.tagName === 'DD') fields.push([term, node.textContent]);
            }
            return fields;
          }
          if (input.actions) {
            const controls = {byId, windowListeners, localItems, sessionItems, exportedBlobs, find, withClass,
              setChecked, observed, storageStatus, setLocalFailure: v => { currentLocalFailure = v; },
              setSessionFailure: v => { currentSessionFailure = v; }};
            new Function(...Object.keys(controls), input.actions)(...Object.values(controls));
          }

          const findingStates = {};
          for (const f of input.report.findings) {
            const art = card(f.id);
            const changedEl = withClass(art, 'changed');
            const note = find(art, n => n.tagName === 'TEXTAREA');
            findingStates[f.id] = {checked: checkbox(f.id).checked, changedHidden: changedEl.hidden, note: note.value};
          }
          console.log(JSON.stringify({
            storage: storageStatus(), observed, copied,
            progress: byId.get('progress').textContent,
            local: localItems,
            session: sessionItems,
            findingStates,
            exportedTexts: exportedBlobs.map(b => b.text),
            metadata: metadataFields(),
          }));
        '''
        run = subprocess.run(
            [NODE, "-e", driver],
            input=json.dumps({
                "targets": markup.targets, "scripts": markup.scripts, "report": payload,
                "local": local or {}, "session": session or {},
                "local_failure": local_failure, "session_failure": session_failure, "actions": actions,
            }),
            capture_output=True, text=True, check=True, timeout=10,
        )
        return json.loads(run.stdout)

    def progress_entry(self, raw, *, finding_id="f-cancel", checked=True, updated=20,
                       note="Saved note", fingerprint=None):
        payload = report.prepare(raw)
        finding = next(f for f in payload["findings"] if f["id"] == finding_id)
        return {payload["report_key"] + ":handling": json.dumps({
            "schema": "elenctic-handling/v1", "report_key": payload["report_key"],
            "entries": {finding["id"]: {
                "checked": checked, "updated": updated, "note": note,
                "fingerprint": fingerprint or finding["fingerprint"],
            }},
        })}

    def assert_storage(self, status, outcome, *, read_gap=False):
        self.assertEqual(status["outcomes"], [outcome])
        self.assertEqual(status["warning"], read_gap or outcome != "Autosaved")
        self.assertIn(outcome, status["text"])
        # Explanations can move or change. Case 45 checks their meaning.
        self.assertTrue(status["text"].replace(outcome, "").strip(" ."))
        if outcome != "Last edit: Not saved":
            self.assertNotIn("Last edit: Not saved", status["text"])

    def test_recovered_local_store_persists_newer_session_progress_and_requires_readback(self):
        raw = sample()
        older = self.progress_entry(raw, checked=False, updated=10, note="Old local")
        newer = self.progress_entry(raw, checked=True, updated=20, note="New session")
        failed = self.run_rendered(raw, local=older, session=newer, local_failure="unavailable")
        self.assert_storage(failed["storage"], "Session storage only")
        recovered = self.run_rendered(raw, local=failed["local"], session=failed["session"])
        self.assert_storage(recovered["storage"], "Autosaved")
        reopened = self.run_rendered(raw, local=recovered["local"], session={})
        self.assertTrue(reopened["findingStates"]["f-cancel"]["checked"])
        self.assertEqual(re.findall(r"\d+", reopened["progress"]), ["1", "3"])

        # Readback failure on localStorage must fall back to sessionStorage.
        readback_fail = self.run_rendered(raw, local=older, session=newer, local_failure="readback")
        self.assert_storage(readback_fail["storage"], "Session storage only")
        self.assertTrue(readback_fail["findingStates"]["f-cancel"]["checked"])

    def test_changed_fingerprint_preserved_in_export_and_not_shown_for_unchecked_notes(self):
        raw = sample()
        # Checked finding whose evidence later changes -> reopened + warning visible + preserved on export!
        stale_checked = self.progress_entry(raw, checked=True, updated=20, note="Was handled", fingerprint="stale-fp")
        out = self.run_rendered(raw, local=stale_checked, actions="byId.get('export').click();")
        self.assertFalse(out["findingStates"]["f-cancel"]["checked"])
        self.assertFalse(out["findingStates"]["f-cancel"]["changedHidden"])
        exported = json.loads(out["exportedTexts"][0])
        self.assertEqual(exported["entries"]["f-cancel"]["fingerprint"], "stale-fp")
        self.assertTrue(exported["entries"]["f-cancel"]["checked"])

        # Unchecked finding with only a note -> evidence change should NOT show false reopened-check warning.
        stale_note = self.progress_entry(raw, checked=False, updated=20, note="Just a note", fingerprint="stale-fp")
        out_note = self.run_rendered(raw, local=stale_note)
        self.assertTrue(out_note["findingStates"]["f-cancel"]["changedHidden"])

    def test_write_warning_only_clears_after_a_successful_save(self):
        raw = sample()
        for initial, failure in ((None, "write"), ("unavailable", "unavailable"),
                                 ("read", "read"), (None, "readback")):
            with self.subTest(initial=initial, failure=failure):
                out = self.run_rendered(raw, local_failure=initial, session_failure=initial, actions=f"""
                  observed.open = storageStatus();
                  setLocalFailure('{failure}');
                  setSessionFailure('{failure}');
                  setChecked('f-cancel', true);
                  observed.failed = storageStatus();
                  setSessionFailure(null);
                  setLocalFailure(null);
                  setChecked('f-docs', true);
                """)
                self.assert_storage(out["observed"]["open"], "Not saved" if initial else "Autosaved")
                self.assert_storage(out["observed"]["failed"], "Last edit: Not saved")
                self.assert_storage(out["storage"], "Autosaved")
                reopened = self.run_rendered(raw, local=out["local"])
                self.assert_storage(reopened["storage"], "Autosaved")
                for finding_id in ("f-cancel", "f-docs"):
                    self.assertTrue(reopened["findingStates"][finding_id]["checked"])

    def test_cross_tab_recheck_supersedes_stale_warning(self):
        raw = sample()
        stale = self.progress_entry(raw, fingerprint="old", updated=10)
        incoming = self.progress_entry(raw, updated=20, note="From tab 2")
        out = self.run_rendered(raw, local=stale, actions=f"""
          const [[key, newValue]] = Object.entries({json.dumps(incoming)});
          localItems[key] = newValue;
          for (const fn of windowListeners.get('storage') || []) fn({{key, newValue}});
        """)
        current = out["findingStates"]["f-cancel"]
        self.assertTrue(current["checked"])
        self.assertEqual(current["note"], "From tab 2")
        self.assertTrue(current["changedHidden"])
        self.assertIn(["Execution", "Forked sessions"], out["metadata"])

    def test_older_view_preserves_unseen_entries_but_excludes_them_from_export(self):
        newer = sample()
        older = deepcopy(newer)
        older["findings"] = [f for f in older["findings"] if f["id"] != "f-docs"]
        saved = self.progress_entry(newer, finding_id="f-docs", note="Newer view only")
        for edit in ("", "setChecked('f-cancel', true);"):
            with self.subTest(edit=bool(edit)):
                out = self.run_rendered(older, local=saved, actions=edit + "byId.get('export').click();")
                exported = json.loads(out["exportedTexts"][0])
                self.assertNotIn("f-docs", exported["entries"])
                reopened = self.run_rendered(newer, local=out["local"])
                current = reopened["findingStates"]
                self.assertEqual(current["f-cancel"]["checked"], bool(edit))
                self.assertTrue(current["f-docs"]["checked"])
                self.assertEqual(current["f-docs"]["note"], "Newer view only")

    def test_unread_store_is_preserved_until_its_newer_edits_can_be_merged(self):
        raw = sample()
        incoming = self.progress_entry(raw, finding_id="f-docs", note="Unseen edit")
        for store in ("local", "session"):
            with self.subTest(store=store):
                out = self.run_rendered(raw, actions=f"""
                  const [[key, value]] = Object.entries({json.dumps(incoming)});
                  const items = {store}Items, fail = set{store.capitalize()}Failure;
                  items[key] = value;
                  fail('read');
                  setChecked('f-cancel', true);
                  observed.partial = storageStatus();
                  observed.duringFailure = items[key];
                  fail(null);
                  setChecked('f-recovery', true);
                """)
                saved = "Session storage only" if store == "local" else "Autosaved"
                self.assert_storage(out["observed"]["partial"], saved, read_gap=True)
                self.assertEqual(out["observed"]["duringFailure"], next(iter(incoming.values())))
                self.assert_storage(out["storage"], "Autosaved")
                reopened = self.run_rendered(raw, local=out["local"])
                self.assertEqual(reopened["findingStates"]["f-docs"]["note"], "Unseen edit")
                for f in raw["findings"]:
                    self.assertTrue(reopened["findingStates"][f["id"]]["checked"])

    def check_handoff_destination(self, raw):
        base_ref = raw["identity"]["base_ref"]
        out = self.run_rendered(raw, actions="""
          find(byId.get('resolution-R1'), n =>
            n.tagName === 'BUTTON' && n.textContent === 'Copy R1 handoff').click();
        """)
        metadata = out["metadata"]
        self.assertEqual([value for term, value in metadata if term == "Destination"], [base_ref])
        handoff, = out["copied"]
        header = handoff.partition("\n\n")[0]
        fields = re.findall(r"\bDestination:[ \t]*(.+)", header)
        self.assertEqual(len(fields), 1)
        # Punctuation outside the quoted value belongs to the surrounding text.
        destination, _ = json.JSONDecoder().raw_decode(fields[0])
        self.assertEqual(destination, base_ref)
        return metadata, handoff

    def test_destination_in_metadata_and_copied_handoff(self):
        from test_construction import sample as construction_sample
        from test_resolution import sample as res_sample
        for raw in (res_sample(), construction_sample(campaign=True), construction_sample()):
            for base_ref in ("main", "release/3", 'release/3,"rc"'):
                with self.subTest(workflow=raw["workflow"], mode=raw["identity"]["mode"], base_ref=base_ref):
                    raw["identity"]["base_ref"] = base_ref
                    self.check_handoff_destination(raw)

    def test_resolution_handoff_includes_execution_mode_and_policy(self):
        from test_resolution import sample as res_sample
        for mode, label in (("subagents", "Subagents"), ("fork", "Forked sessions")):
            for policy in ("pragmatic", "pedantic"):
                with self.subTest(mode=mode, policy=policy):
                    raw = res_sample()
                    raw["identity"].update(execution_mode=mode, merge_policy=policy)
                    if mode == "subagents":
                        raw["identity"]["campaign_seed_thread_id"] = None
                    metadata, handoff = self.check_handoff_destination(raw)
                    self.assertIn(["Execution", label], metadata)
                    self.assertIn(["Merge policy", policy.capitalize()], metadata)
                    self.assertIn("Execution: " + label, handoff)
                    self.assertIn("Merge policy: " + policy.capitalize(), handoff)
                    members = next(g["finding_ids"] for g in raw["resolution"]["groups"] if g["id"] == "R1")
                    for finding in raw["findings"]:
                        if finding["id"] in members:
                            self.assertIn(finding["detail"], handoff)
                        else:
                            self.assertNotIn(finding["detail"], handoff)


if __name__ == "__main__":
    unittest.main()
