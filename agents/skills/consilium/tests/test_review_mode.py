"""Source-contract checks for Consilium's review mode and default rubric."""

from itertools import product
from pathlib import Path
from types import SimpleNamespace
import re
import unittest

SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_ROOT / "SKILL.md"
REVIEW_MODE = SKILL_ROOT / "references" / "review-mode.md"
REVIEW_RUBRIC = SKILL_ROOT / "references" / "review-rubric.md"
TRANSPORTS = SKILL_ROOT / "references" / "transports.md"
ACTUATING_CLOSEOUT = SKILL_ROOT.parent / "actuating" / "review-closeout.md"

FRESH_EYES_DOCTRINE = (
    "Once again, check over everything again with fresh eyes looking for any "
    "blunders, mistakes, errors, oversights, omissions, problems, "
    "misconceptions, bugs, etc. Be SUPER thorough and meticulous!"
)

# Distinctive investigative requirements that must sit inside each lens body,
# so a lens cannot be reduced to its heading.
LENS_BODY_REQUIREMENTS = {
    "### 1. Soundness-Skeptic": (
        "work backward through the premises and evidence justifying them",
        "attack its weakest necessary premise",
        "**violation witness**",
        "**justification failure**",
    ),
    "### 2. Footgun": (
        "*before* inspecting the implementation",
        "`actor -> plausible action -> evidence-backed expectation -> "
        "hidden hazard or contract mismatch -> actual consequence`",
        "Warnings never waive an accepted safety contract",
    ),
    "### 3. Invariant": (
        "`valid admission -> permitted operation, alias write, interleaving, "
        "callback, composition, or lifecycle event -> violated invariant`",
        "Crossing an admission cut never proves preservation afterward",
        "reject-all is not success",
    ),
    "### 4. Complexity & Semantic Authority": (
        "Start from independently maintained correctness facts",
        "Duplicate semantic owners",
        "unknown ownership is uncertainty, not deletion authority",
        "**independent test or verification oracles**",
        "Checking the same law alone cannot establish redundancy",
        "preserve every distinct observation, trust assumption, and failure check",
    ),
    "### 5. Fresh-Eyes & Blunder Avoidance": (
        FRESH_EYES_DOCTRINE,
        "Start from the accepted outcome rather than the candidate's "
        "architecture or explanation",
        "then attack a materially different required case or failure path",
        "Equally challenge *unjustified stronger guarantees*",
    ),
}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """Return one heading's body, up to the next heading of the same or higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    lines = text.split("\n")
    starts = [
        i for i, line in enumerate(lines)
        if line == heading or line.startswith(heading + " ")
    ]
    if len(starts) != 1:
        raise AssertionError(f"expected exactly one section {heading!r}, found {len(starts)}")
    body = []
    for line in lines[starts[0] + 1:]:
        match = re.match(r"(#+) ", line)
        if match and len(match.group(1)) <= level:
            break
        body.append(line)
    return "\n".join(body)


def bullet(text: str, label: str) -> str:
    """Return one top-level `- **label**` bullet from a section body."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.startswith(f"- **{label}")]
    if len(starts) != 1:
        raise AssertionError(f"expected exactly one bullet {label!r}, found {len(starts)}")
    body = [lines[starts[0]]]
    for line in lines[starts[0] + 1:]:
        if line.startswith("- ") or (line and not line.startswith(" ")):
            break
        body.append(line)
    return "\n".join(body)


# The only cap wording allowed is the negated explanation that no cap exists.
CAP_NEGATION = "no fixed edit-round cap"
ACTIVE_CAP_WORDING = (
    r"stopped \(round[- ]cap\)",
    r"\bround[- ]cap\b",
    r"\bbelow the (?:edit[- ])?(?:round[- ])?cap\b",
    r"\bcap (?:is |was |has been )?reached\b",
    r"\bcapped campaign",
    r"\bedit[- ]round[- ]cap",
)


def active_cap_wording(text: str) -> list[str]:
    """Return the removed-cap patterns a text still asserts, across wraps and capitalization."""
    active = normalize(text).lower().replace(CAP_NEGATION, "")
    return [pattern for pattern in ACTIVE_CAP_WORDING if re.search(pattern, active)]


def table_rows(body: str) -> list[list[str]]:
    return [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in body.splitlines() if line.startswith("|")
    ]


def rules(path, heading, **inputs):
    source = section(read(path), heading)
    code, = re.findall(r"^```python\n(.*?)^```$", source, re.S | re.M)
    exec(compile(code, str(path), "exec"), inputs)
    return SimpleNamespace(**{k: v for k, v in inputs.items() if not k.startswith("_")})


def frozen(subject="C", requirements="mixed", standard="default", replacement=None,
           terms="", guidance="rubric", verdict_format="findings"):
    def encode(items):
        if not all(isinstance(v, (str, tuple)) for v in items):
            raise AssertionError(f"missing assignment input in {items!r}")
        fields = (encode(v) if isinstance(v, tuple) else v.encode() for v in items)
        return b"".join(str(len(v)).encode() + b"\n" + v for v in fields)

    return rules(REVIEW_MODE, "## Freezing the common premise", subject=subject, C=subject, requirements=requirements,
                 default_severity=standard, replacement_severity=replacement, caller_terms=terms,
                 guidance=guidance, verdict_format=verdict_format, claim_and_evidence="claim",
                 ballot_format="assessment", construction_assignment="repair", report_format="report",
                 encode=encode)


def reviewed(run, events):
    return run.common, object(), (object(), [(run.C, "")]), events


def events_for(run):
    def event(reviewer, kind, verdict=None, held=False, assignment=None):
        return SimpleNamespace(key=(run.common, reviewer), kind=kind, verdict=verdict,
                               held=held, assignment=assignment)
    return event


class ConsiliumReviewModeTests(unittest.TestCase):
    def test_rubric_amalgamates_standard_and_all_five_angles(self) -> None:
        text = read(REVIEW_RUBRIC)
        self.assertIn(FRESH_EYES_DOCTRINE, text)
        for marker in (
            "## Scope, Goal Alignment, and Repository Rules",
            "Repository Rule Attribution",
            "AGENTS.override.md",
            "`base_sha..C`",
            "`whole-file`",
            "`preservation`",
            "`policy-change`",
            "`mixed`",
            "### 1. Soundness-Skeptic",
            "### 2. Footgun",
            "### 3. Invariant",
            "### 4. Complexity & Semantic Authority",
            "### 5. Fresh-Eyes & Blunder Avoidance",
            '"verdict": "APPROVE" | "REQUEST_CHANGES"',
            '"severity": "BLOCKING" | "NON-BLOCKING"',
            '"overall_explanation"',
            '"overall_confidence_score"',
        ):
            self.assertIn(marker, text, f"missing rubric requirement: {marker}")

    def test_clean_default_keeps_the_response_object(self) -> None:
        rubric = read(REVIEW_RUBRIC)
        qualification = section(rubric, "## Qualification, Counterevidence, and Evidence Integrity")
        bar = normalize(bullet(qualification, "Qualification Bar:"))
        self.assertIn('set `"findings": []` in the complete JSON object', bar)
        self.assertNotIn("or `[]`", bar)
        guidance = section(read(REVIEW_MODE), "## Review guidance and overrides")
        overrides = normalize(bullet(guidance, "Caller override:"))
        self.assertIn("findings-only array, `[]` represents clean", overrides)

    def test_commit_log_is_part_of_both_assignments_even_for_an_empty_diff(self) -> None:
        scope = normalize(bullet(section(read(REVIEW_RUBRIC), "## Scope, Goal Alignment, and Repository Rules"), "Review Scope:"))
        self.assertIn("In both scopes inspect the commit log for `base_sha..C`, even for an empty diff", scope)
        self.assertIn("The log is empty when `base_sha == C`", scope)
        freeze = normalize(section(read(REVIEW_MODE), "## Freezing the common premise"))
        self.assertIn("require commit-log inspection in both scopes, including under overrides", freeze)
        self.assertIn("including the commit log", normalize(section(read(REVIEW_MODE), "## Complete inspection")))

    def test_history_only_findings_have_a_truthful_location_even_without_source_lines(self) -> None:
        rubric = read(REVIEW_RUBRIC)
        schema = normalize(section(rubric, "## Output Schema"))
        self.assertIn(
            '"code_location": { "absolute_file_path": "<file path>", '
            '"line_range": {"start": <int>, "end": <int>} } | null,',
            schema,
        )
        self.assertIn(
            "Use the exact implicated file and line range whenever one exists. "
            "Only when none exists, set `code_location` to `null` and locate the evidence in `body`.",
            schema,
        )
        self.assertIn("commit SHA and affected field or parent relation", schema)
        self.assertIn("without disclosing private content", schema)
        self.assertIn("the command or observation and exact subject", schema)
        self.assertNotIn("Anchor `code_location` on the diff", rubric)
        override = normalize(bullet(section(read(REVIEW_MODE), "## Review guidance and overrides"), "Caller override:"))
        self.assertIn("findings without a source line", override)

    def test_inline_empty_file_can_supply_direct_evidence_for_a_blocker(self) -> None:
        shared = section(read(SKILL_MD), "## Shared loop rules")
        self.assertIn("supply those bytes inline", normalize(bullet(shared, "Complete inspection:")))
        verdict = normalize(bullet(shared, "Seat verdict:"))
        self.assertIn("Require decisive evidence on the exact subject under defaults and overrides", verdict)
        self.assertIn("`file:line`, source trace, or command evidence", verdict)
        self.assertNotIn("with file:line or command evidence", verdict)
        rubric = read(REVIEW_RUBRIC)
        severity = section(rubric, "## Severity, Priority, Verdict, and Comment Discipline")
        self.assertIn("`file:line`, source trace, or command evidence", normalize(bullet(severity, "Severity")))
        self.assertIn("direct observation of an empty file", normalize(section(rubric, "## Output Schema")))

    def test_edit_assignment_retains_resolved_defects_outside_the_vote(self) -> None:
        guidance = section(read(REVIEW_MODE), "## Review guidance and overrides")
        override = normalize(bullet(guidance, "Caller override:"))
        self.assertIn("At kickoff for standalone convergence, bind where the writer reports resolved defects", override)
        self.assertIn("A findings-only array alone cannot carry this evidence", override)
        self.assertIn("If no authorized format can carry both, resolve the conflict before dispatch", override)
        edit = normalize(bullet(guidance, "Standalone edit passes:"))
        self.assertIn("including validation repairs", edit)
        self.assertIn("identify each resolved defect, its location, evidence and fix separately from remaining findings", edit)
        evidence = normalize(section(read(SKILL_MD), "## Assignment evidence"))
        self.assertIn("Preserve even writer-resolved reports and findings from held replies", evidence)
        self.assertIn("still open after rechecking on `C` or `C+1`", evidence)

    def test_severity_reaches_all_assessors_before_any_verdict(self) -> None:
        heading = "## Freezing the common premise"
        body = section(read(REVIEW_MODE), heading)
        standard = body.split("**default severity**", 1)[1].split("\n\n", 1)[1].split("\n\n", 1)[0]
        labels = re.findall(r"^- `([^`]+)` (.*?)(?=^- |\Z)", standard, re.M | re.S)
        self.assertCountEqual([label for label, _ in labels], ["BLOCKING", "NON-BLOCKING"])
        for criterion, expected in (
            ("broken contract or test", "BLOCKING"),
            ("justification failure on a mandatory obligation", "BLOCKING"),
            ("proved breach can be low priority", "BLOCKING"),
            ("breaches of explicit structural requirements without runtime failure", "BLOCKING"),
            ("`file:line`, source trace, or command evidence", "BLOCKING"),
            ("grounded simplification without an established violation", "NON-BLOCKING"),
            ("optional follow-up", "NON-BLOCKING"),
        ):
            self.assertEqual([label for label, rule in labels if criterion in normalize(rule)], [expected])
        self.assertIn("Apply the severity standard and tolerances in the frozen acceptance criteria",
                      normalize(read(REVIEW_RUBRIC)))
        for replacement, tolerance, guidance in product(
            (None, "regulatory failures only"), ("", "below 5% advisory"), ("rubric", "caller prompt")
        ):
            with self.subTest(replacement=replacement, tolerance=tolerance, guidance=guidance):
                result = frozen(standard=standard, replacement=replacement, terms=tolerance, guidance=guidance)
                basis = ("C", "mixed", replacement or standard, tolerance)
                self.assertEqual(result.whole_head, (basis, guidance, "findings"))
                self.assertEqual(result.ballot, (basis, "claim", "assessment"))
                self.assertEqual(result.panel_writer, (basis, "repair", "report"))
                for assignment in (result.whole_head, result.ballot, result.panel_writer):
                    self.assertIn((replacement or standard).encode(), result.encode(assignment))
                    self.assertIn(tolerance.encode(), result.encode(assignment))

    def test_actual_prompt_bytes_survive_freezing(self) -> None:
        for raw in (REVIEW_RUBRIC.read_bytes(), 'Include "scope"\nΩ\r\n'.encode()):
            run = frozen(guidance=raw.decode())
            self.assertIn(raw, run.common)
            self.assertNotIn(raw, run.encode(run.ballot))
            self.assertNotIn(raw, run.encode(run.panel_writer))
            self.assertNotEqual(run.common, frozen(guidance=raw.decode().rstrip()).common)

    def test_each_lens_body_keeps_its_investigative_requirements(self) -> None:
        text = read(REVIEW_RUBRIC)
        self.assertEqual(
            re.findall(r"^### (\d)\. ", text, flags=re.M),
            ["1", "2", "3", "4", "5"],
            "the rubric must keep exactly five ordered lens sections",
        )
        for heading, requirements in LENS_BODY_REQUIREMENTS.items():
            body = normalize(section(text, heading))
            for requirement in requirements:
                self.assertIn(
                    normalize(requirement), body,
                    f"{heading} lost its body requirement: {requirement}",
                )

    def test_rubric_is_caller_agnostic(self) -> None:
        text = read(REVIEW_RUBRIC)
        for leaked in ("Actuating", "Review Fold", "Codex", "overall_correctness"):
            self.assertNotIn(leaked, text, f"caller-specific term leaked into rubric: {leaked}")

    def test_finding_body_evidence_depends_on_the_claim(self) -> None:
        rubric = read(REVIEW_RUBRIC)
        severity = section(rubric, "## Severity, Priority, Verdict, and Comment Discipline")
        comments = normalize(bullet(severity, "Inline Comment Craft:"))
        self.assertIn("For a defect, identify the violated obligation or failed premise.", comments)
        self.assertIn("For advice, explain the concrete benefit without implying a violation.", comments)
        (body,) = [line for line in section(rubric, "## Output Schema").splitlines() if '"body":' in line]
        self.assertIn("violated obligation or failed premise for defects, concrete benefit for advice", body)

    def test_review_mode_binds_defaults_overrides_and_freezing(self) -> None:
        normalized = normalize(read(REVIEW_MODE))
        for marker in (
            "[review rubric](review-rubric.md)",
            "## When to invoke review mode",
            "## Kickoff inputs",
            "## Review guidance and overrides",
            "## Freezing the common premise",
            "## Complete inspection",
            "## Caller-governed panel composition",
            "a caller may replace the default rubric with custom review guidance",
            "bind how each seat expresses its verdict and classifies each finding before dispatch",
            "SHA-256 of those exact frozen common bytes, excluding the digest itself",
        ):
            self.assertIn(marker, normalized, f"missing review-mode contract clause: {marker}")

    def test_skill_and_transports_wire_default_rubric_and_review_mode(self) -> None:
        skill = read(SKILL_MD)
        self.assertIn("[review mode](references/review-mode.md)", skill)
        self.assertIn("[review rubric](references/review-rubric.md)", skill)
        self.assertIn("[review mode](references/review-mode.md#review-guidance-and-overrides)", skill)
        transports = read(TRANSPORTS)
        self.assertIn("[review-rubric.md](review-rubric.md)", transports)
        self.assertIn('plain `codex exec` with `- <"$prompt"`', transports)

    def test_verdict_key_changes_with_common_bytes_or_seat_substitution(self) -> None:
        freezing = normalize(section(read(REVIEW_MODE), "## Freezing the common premise"))
        self.assertIn(
            "Any change to the frozen common bytes (head, guidance, focus, output convention, "
            "required proof, or observation reference) changes every seat's verdict key "
            "and invalidates every dependent vote.",
            freezing,
        )
        self.assertIn("Each seat may review afresh on its new key and use one rebuttal if its mode permits", freezing)
        stable = (
            "While the frozen common bytes remain unchanged, only a seat substitution changes "
            "a verdict key, and only for the substituted seat."
        )
        self.assertIn(stable, freezing)
        preserved = freezing.split(stable, 1)[1]
        for unchanged in (
            "availability changes", "retries and fresh sessions of the same assignment",
            "late results", "eligible rejoins",
        ):
            self.assertIn(unchanged, preserved, f"{unchanged} must keep every verdict key")
        self.assertIn(
            "leave both the frozen common bytes and every seat's verdict key intact",
            preserved,
        )
        self.assertIn("prior votes, recovery evidence, and the one-rebuttal limit survive", preserved)
        self.assertNotIn("change only the affected seat's verdict key", freezing)
        self.assertNotRegex(
            freezing, r"late results,? and substitutions",
            "late results must not be grouped with substitutions",
        )
        kickoff = normalize(section(read(SKILL_MD), "## Freeze kickoff parameters"))
        verdict_key = kickoff.split("Every whole-head voting pass prompt states `base_sha`", 1)[1].split(
            "Identify the reviewer at kickoff or substitution:", 1
        )[0]
        self.assertIn("and `C` and carries the complete frozen input specified there", verdict_key)
        self.assertIn("[one frozen input](references/review-mode.md#freezing-the-common-premise)", kickoff)
        for part in (
            "repository, `base_sha`, and current `head_sha = C`",
            "selected file paths, and immutable external input identities",
            "full premise (`goal_type`, acceptance criteria, allowed scope) plus any caller-bound Goal "
            "and contract digests, required proof and validation evidence, and pre-review publication observation",
            "exact delivered review guidance bytes",
            "plus any appended focus) and the bound output convention",
        ):
            self.assertIn(part, freezing)
        self.assertIn(
            "Combine those frozen common bytes with the selected reviewer to form the **verdict key**.",
            verdict_key,
        )
        self.assertIn(
            "A fresh session or retry of the same assignment preserves the key and its retry limits",
            kickoff,
        )
        self.assertIn("On eligible rejoin, restore evidence matching the returning reviewer's own key", kickoff)
        closeout = normalize(section(read(ACTUATING_CLOSEOUT), "## Consilium review"))
        self.assertIn("A seat substitution changes that seat's key.", closeout)
        self.assertIn("Late results and changes in availability leave the frozen input intact.", closeout)

    # F2: read-only by default, with an explicit edit grant only on standalone edit passes.
    def test_rubric_read_only_mandate_is_conditional_on_an_explicit_edit_grant(self) -> None:
        rubric = normalize(read(REVIEW_RUBRIC))
        grant = "unless the dispatch explicitly grants in-scope edit authority"
        self.assertIn(f"strictly read-only {grant}", rubric)
        self.assertIn(
            "Unless the dispatch explicitly grants in-scope edit authority, "
            "remain strictly read-only throughout review:",
            rubric,
        )
        for sentence in re.findall(r"[^.]*strictly read-only[^.]*\.", rubric):
            self.assertIn(
                grant, sentence.lower(),
                f"unconditional read-only mandate: {sentence.strip()}",
            )
        self.assertIn("an explicit dispatch grant of edit authority, override these defaults", rubric)
        self.assertIn("Never infer edit authority from write access", rubric)

    def test_rubric_defines_post_edit_reporting(self) -> None:
        rubric = read(REVIEW_RUBRIC)
        severity = section(rubric, "## Severity, Priority, Verdict, and Comment Discipline")
        reporting = normalize(bullet(severity, "Post-Edit Reporting:"))
        self.assertIn(
            "`findings` and `verdict` cover only `BLOCKING` defects still unresolved after your edits",
            reporting,
        )
        self.assertIn("plus every remaining `NON-BLOCKING` note", reporting)
        self.assertIn("Omit each defect your own edits resolved from `findings`", reporting)
        self.assertIn("in `overall_explanation`", reporting)
        verdict_rule = normalize(bullet(severity, "Verdict Rule:"))
        self.assertIn('Emit `"REQUEST_CHANGES"` if and only if `findings` contains at least one `"BLOCKING"`', verdict_rule)
        self.assertIn(
            "After authorized edits, both describe only what remains unresolved",
            normalize(section(rubric, "## Output Schema")),
        )

    def test_review_mode_and_skill_scope_the_edit_grant(self) -> None:
        guidance = section(read(REVIEW_MODE), "## Review guidance and overrides")
        edit_passes = normalize(bullet(guidance, "Standalone edit passes:"))
        self.assertIn("only a standalone convergence run gives that grant", edit_passes)
        self.assertIn("outside the frozen common bytes", edit_passes)
        self.assertIn("report only the blockers still unresolved", edit_passes)
        self.assertIn(
            "when a caller override replaces the default rubric, include post-edit reporting in "
            "the replacement or the edit-grant addendum as well",
            edit_passes,
        )
        self.assertIn("Every other voting pass carries no edit grant and stays strictly read-only", edit_passes)
        read_only = edit_passes.split("stays strictly read-only", 1)[1]
        for mode in (
            "review-only runs",
            "`parallel` review rounds",
            "read-only `serial` collection",
            "inspection follow-ups",
            "rebuttals",
            "every caller-governed panel review",
        ):
            self.assertIn(mode, read_only, f"{mode} must stay read-only")
        skill = read(SKILL_MD)
        serial = normalize(section(skill, "## Mode 2: `serial` (opt-in)"))
        self.assertIn(
            "[explicit in-scope edit grant](references/review-mode.md#review-guidance-and-overrides) "
            "with a verified edit boundary",
            serial,
        )
        self.assertIn("use read-only access if the edit role is held", serial)
        self.assertIn(
            "Give the **single writer** the explicit in-scope edit grant",
            normalize(section(skill, "## Mode 1: `parallel` (default)")),
        )
        self.assertIn("Review assignments are read-only.", normalize(section(skill, "## Actuating panel")))
        self.assertIn("in parallel read-only", normalize(section(skill, "## Review-only run")))

    def test_validation_changes_require_rechecking_and_successor_votes_require_new_history(self) -> None:
        evidence = normalize(section(read(SKILL_MD), "## Assignment evidence"))
        commit = normalize(section(read(SKILL_MD), "## Edits and commits"))
        before_validation, validation = commit.split("2. Run required validation.", 1)
        validation, successor = validation.split("3. Commit `C+1`", 1)
        before_cleanup = before_validation.split("1. Discard or repair out-of-scope changes.", 1)[0]
        self.assertIn("Bind the standalone report to the exact tree at return", evidence)
        self.assertIn("Inspect each report and actual edit before further use.", before_cleanup)
        self.assertIn(
            "If validation or a repair modifies files, including generated artifacts, "
            "reapply step 1's scope, clean-tree, and oscillation checks before step 3.",
            validation,
        )
        self.assertIn("Commit only a tree covered by passing validation.", validation)
        self.assertIn("Keep `base_sha` fixed. Freeze `C+1` with every seat pending, including its author.", successor)
        self.assertNotIn("approved_on_head = {author}", successor)
        self.assertNotIn("without another review", successor)
        self.assertIn("only through a normally due voting pass on the new key, including an untouched writer return", successor)
        self.assertIn(
            "Reuse only that binding's unheld, complete observations of the exact returned tree and "
            "prior history if the committed tree and all other inputs match, including scope, guidance, "
            "required proof, validation evidence and observation.",
            successor,
        )
        self.assertIn(
            "The deciding session must inspect the new log entry together with the affected source "
            "and reassess the whole successor before crediting either `APPROVE` or `REQUEST_CHANGES`.",
            successor,
        )
        self.assertIn("Supply matching bytes within the read boundary or reread the source", successor)
        self.assertIn("A precommit report alone supplies neither vote", successor)

        guidance = section(read(REVIEW_MODE), "## Review guidance and overrides")
        edit_passes = normalize(bullet(guidance, "Standalone edit passes:"))
        self.assertIn(
            "bound to the exact tree at return before scope cleanup, validation, or repair",
            edit_passes,
        )
        for link in (
            "[commit path](../SKILL.md#edits-and-commits)",
            "[writer assignments](../SKILL.md#writer-assignments)",
            "[assignment evidence](../SKILL.md#assignment-evidence)",
        ):
            self.assertIn(link, edit_passes)
        self.assertNotIn("approved_on_head", edit_passes)

    # F3 / R3-1 / R5-1: standalone runs hold incomplete inspection on active seats with
    # caller-neutral recovery that never pools separate partial reads into one vote.
    def test_standalone_runs_hold_incomplete_inspection(self) -> None:
        skill = read(SKILL_MD)
        shared = section(skill, "## Shared loop rules")
        hold = normalize(bullet(shared, "Complete inspection:"))
        for clause in (
            "Hold any `APPROVE`, `REQUEST_CHANGES` or rebuttal reply unless the response and session "
            "evidence establish complete inspection on the current key",
            "Inspect the original session first",
            "Treat disclosed gaps and unverified scope alike, up to the whole assignment if coverage is unknown",
            "Incomplete inspection alone never removes a seat from quorum",
            "For each due active hold give that same seat a read-only follow-up on its original key",
            "Deliver the frozen common bytes unchanged and name the omission separately",
            "Standalone recovery is caller-neutral and uses no Actuating credit rules",
        ):
            self.assertIn(clause, hold)
        self.assertNotIn("review-contract.md", hold)
        self.assertIn("or by the shared inspection, validation, breach, and transport recovery rules",
                      normalize(bullet(shared, "One review verdict per seat per verdict key.")))
        seats = normalize(section(skill, "## Seats, state, and convergence"))
        self.assertIn("Retain inactive keys' evidence for eligible rejoin. Never transfer it to a substitute.", seats)
        self.assertIn("requires every active key approved and no verified blocker", seats)
        review = normalize(section(skill, "## Review-only run"))
        self.assertIn("Finish other due inquiries before halting for exhausted inspection as `HALTED (blocked)`", review)
        self.assertIn("Only complete unheld inspections by all active seats with quorum complete the round", review)
        for heading in ("## Mode 1:", "## Mode 2:"):
            schedule = normalize(section(skill, heading))
            self.assertIn("[standalone convergence](#standalone-convergence)", schedule)
            self.assertNotIn("approved_on_head", schedule)
            self.assertNotIn("**Clean + `APPROVE`:**", schedule)

    def test_standalone_findings_follow_the_resulting_tree(self) -> None:
        evidence = normalize(section(read(SKILL_MD), "## Assignment evidence"))
        self.assertIn("Before recovery, selecting a writer or stopping, check all new and carried evidence "
                      "against the resulting tree and current premise, including after cleanup, validation or repair.", evidence)
        self.assertIn("Apply declines only to the same unresolved blocker and reviewer binding", evidence)
        self.assertIn("Preserve every finding with its original subject, even on failure", evidence)

    def test_standalone_decisions_wait_for_all_dispatched_attempts(self) -> None:
        skill = read(SKILL_MD)
        shared = section(skill, "## Shared loop rules")
        self.assertIn(
            "including on resume, wait for every dispatched attempt to exit, including rebuttals and recovery. "
            "Account for all results, failures and breaches before writer selection, parent worktree changes "
            "or a terminal decision. Run each edit pass alone.", normalize(bullet(shared, "Outstanding work:")),
        )
        self.assertIn("settle [outstanding work](#shared-loop-rules) before acting",
                      normalize(section(skill, "## Seats, state, and convergence")).lower())

    def test_standalone_convergence_after_rechecking_findings(self) -> None:
        skill = read(SKILL_MD)
        decision = section(skill, "## Standalone convergence")
        self.assertIn("first matching row", decision)
        self.assertIn(
            "Refuting a blocker neither withdraws an objection nor restores a spent rebuttal.",
            normalize(decision),
        )
        rows = table_rows(decision)
        self.assertEqual(rows[0][1:], ["Parallel", "Serial"])
        repair = "Select writer"
        exhausted, halt = "Required recovery exhausted", "`HALTED (blocked)`"
        recover = "Recover same key"
        split = "`STOPPED (oscillation / policy-split)`"
        blocker, held, missing = "Executable repair", "Recoverable hold", "Missing verdict"
        no_writer = "Verified blocker without executable repair"
        self.assertIn("An executable repair requires a verified open blocker and an eligible writer", normalize(decision))
        self.assertIn("A recoverable hold is an active held vote or reply with a follow-up still due", normalize(decision))
        spent, objection = "Active objection after rebuttal", "Active objection awaiting decision"
        unreplaced = "Unavailable objector"
        reversal = "Oscillation detected"
        for facts, actions in (
            ({blocker, held, missing, objection}, [repair, repair]),
            ({blocker, missing}, [repair, repair]),
            ({blocker, exhausted, held}, [repair, repair]),
            ({blocker, spent, objection}, [repair, repair]),
            ({blocker, unreplaced}, [repair, repair]),
            ({unreplaced, "All active seats approved"}, [split, split]),
            ({unreplaced, held}, [recover, recover]),
            ({unreplaced, held, spent}, [recover, recover]),
            ({exhausted, held, missing}, [recover, recover]),
            ({exhausted, missing}, [halt, halt]),
            ({unreplaced, exhausted}, [split, split]),
            ({no_writer, held}, [recover, recover]),
            ({reversal, held, no_writer}, [recover, recover]),
            ({reversal, held, exhausted}, [recover, recover]),
            ({reversal, exhausted}, [split, split]),
            ({reversal, no_writer}, [split, split]),
            ({reversal, "All active seats approved"}, [split, split]),
            ({no_writer, unreplaced}, ["Apply repair stop", "Apply repair stop"]),
            ({blocker, "All active seats approved"}, [repair, repair]),
            ({held, objection}, [recover, recover]),
            ({held, missing, spent, objection}, [recover, recover]),
            ({missing, objection}, ["Collect missing reviews", "Next missing seat"]),
            ({spent, objection}, [split, "Inapplicable"]),
            ({objection}, ["Rebut", split]),
            ({"All active seats approved"}, ["Converge", "Converge"]),
        ):
            with self.subTest(facts=facts):
                self.assertEqual(next((row[1:] for row in rows[2:] if row[0] in facts), None), actions)
        self.assertIn("At entry, on resume and after every return or substitution", normalize(decision))
        self.assertIn("Both schedules return here after [edits and commits](#edits-and-commits), "
                      "including no change, and after any review or recovery. Never dispatch directly from a return.",
                      normalize(decision))

    def test_reversal_bars_edits_but_preserves_recovery_and_quorum_on_restored_head(self) -> None:
        skill = read(SKILL_MD)
        check = normalize(section(skill, "## Edits and commits"))
        self.assertIn("A reversal bars all further edits and commits in this campaign, including on resume", check)
        self.assertIn("If found after editing, restore `C` immediately", check)
        self.assertIn("the decision on `C` with oscillation detected, including any due recovery", check)
        self.assertIn("before writer dispatch on the proposed repair and before commit on the actual change", check)
        self.assertNotIn("changed earlier in this campaign", check)
        decision = normalize(section(skill, "## Standalone convergence"))
        self.assertIn("No repair is executable after oscillation, even for a new blocker", decision)
        self.assertIn("recheck findings and apply availability and quorum rules. Use the first matching row", decision)

    def test_reversal_uses_the_campaign_commits_and_the_net_proposal(self) -> None:
        reversal = rules(SKILL_MD, "## Edits and commits").reversals

        kickoff = SimpleNamespace(head_sha="H0")
        draft = SimpleNamespace(commit=None, returned="draft")
        first, second = (SimpleNamespace(commit=h) for h in ("H1", "H2"))
        parents = {"H1": "H0", "H2": "H1", "foreign": "H0"}
        states = {"H0": "00", "draft": "11", "H1": "10", "H2": "11", "proposal": "01"}

        def probe(rounds, C):
            def changes(a, b):
                return ((i, x, y) for i, (x, y) in enumerate(zip(states[a], states[b])) if x != y)

            def undoes(old, new):
                return old == (new[0], new[2], new[1])

            return reversal(kickoff, rounds, C, "proposal", parents.get, changes, undoes)

        self.assertEqual(probe([draft], "H0"), [])
        self.assertEqual(probe([first], "H1"), [((0, "0", "1"), (0, "1", "0"))])
        self.assertEqual(probe([first, draft], "H1"), [((0, "0", "1"), (0, "1", "0"))])
        self.assertEqual(probe([first, draft, second], "H2"), [((0, "0", "1"), (0, "1", "0"))])
        for incomplete in ([], [first], [second], [second, first], [first, first, second],
                           [SimpleNamespace(commit="foreign"), second], [SimpleNamespace(commit="unknown")]):
            self.assertIsNone(probe(incomplete, "H2"))
        for a, b, c, candidate in product(("00", "01", "10", "11"), repeat=4):
            states.update(H0=a, H1=b, H2=c, proposal=candidate)
            expected = {i for i in range(2) if candidate[i] != c[i] and (a[i] != b[i] or b[i] != c[i])}
            found = probe([first, draft, second], "H2")
            self.assertEqual({new[0] for _, new in found}, expected, (a, b, c, candidate))

    def test_supersession_covers_only_the_refuted_panel_decision(self) -> None:
        reversals = rules(SKILL_MD, "## Edits and commits").reversals
        panel = SimpleNamespace(head_sha="H0", actuating_supersession=True)
        standalone = SimpleNamespace(head_sha="H0", actuating_supersession=False)
        earlier = SimpleNamespace(head_sha="H0")
        history = [SimpleNamespace(commit=h) for h in ("H1", "H2")]
        parents = {"H1": "H0", "H2": "H1"}
        old, new = "per-mode", "per-store"
        edits = {("H0", "H1"): [old, "keep retries"], ("H1", "H2"): [new]}

        def probe(proposed, evidence, *, rounds=history[:1], head="H1", kickoff=panel):
            def changes(a, b):
                return proposed if b == "proposal" else edits[a, b]

            def undoes(before, after):
                return (before, after) in {(old, new), (new, old), ("keep retries", "drop retries")}

            return reversals(kickoff, rounds, head, "proposal", parents.get, changes, undoes,
                             supersessions=evidence)

        evidence = {("H1", old, "H1", new, "H1")}
        self.assertEqual(probe([new], evidence), [])
        for kickoff in (standalone, earlier):
            self.assertEqual(probe([new], evidence, kickoff=kickoff), [(old, new)])
        self.assertEqual(probe([new], set()), [(old, new)])
        self.assertEqual(probe([new, "drop retries"], evidence), [("keep retries", "drop retries")])
        self.assertIsNone(probe([new], evidence, rounds=[]))
        for i in range(5):
            wrong = ["H1", old, "H1", new, "H1"]
            wrong[i] = "H0"
            self.assertEqual(probe([new], {tuple(wrong)}), [(old, new)])
        # The original fact predates H2. Reusing it cannot justify switching back.
        recycled = {("H2", new, "H2", old, "H1")}
        self.assertEqual(probe([old], recycled, rounds=history, head="H2"), [(new, old)])

    def test_kickoff_does_not_move_with_review_or_publication(self) -> None:
        skill = normalize(read(SKILL_MD))
        for clause in ("Keep `kickoff.head_sha` immutable", "chain from `kickoff.head_sha` through `C`",
                       "before authorizing any edit or commit. If that fails, report `HALTED (blocked)`",
                       "Ship push the final validated `C` as `<C>:refs/heads/<branch>`"):
            self.assertIn(clause, skill)
        self.assertIn("current `head_sha = C`", normalize(section(read(REVIEW_MODE), "## Freezing the common premise")))

    def test_objection_requires_the_same_voter_and_whole_head_input_even_after_loss(self) -> None:
        original = frozen()
        primary, substitute = (1, "primary"), (1, "fallback")
        event = events_for(original)
        objection = event(primary, "vote", "REQUEST_CHANGES", True)
        reply = event(primary, "vote", "APPROVE", True, "inspection")
        approved = event(primary, "vote", "APPROVE")
        loss = event(primary, "loss", assignment="inspection")
        votes = [objection, reply]
        for current, binding, retained in (
            (frozen(), primary, True), (original, substitute, False),
            (frozen(guidance="rubric + focus"), primary, False),
            (frozen(verdict_format="JSON"), primary, False),
            (frozen(terms="tolerance"), primary, False),
            (frozen(subject="successor"), primary, False),
            (frozen(requirements="new proof"), primary, False),
        ):
            self.assertEqual(current.standings([reviewed(original, votes)], [binding])["history"].get(binding, []),
                             votes if retained else [])
            history = [reviewed(original, votes + [loss])]
            view = current.standings(history, [binding])
            self.assertEqual(view["active"][binding], (False, True, True) if retained else None)
            self.assertEqual(view["lost"], {})
            absent = current.standings(history, [])
            self.assertEqual(absent["spent"], set())
            self.assertEqual(absent["lost"], {primary: [(loss, False)]} if current.common == original.common else {})
        for sequence, status in (([approved, reply], (False, False, True)),
                                 (votes + [approved], (True, False, False)),
                                 ([approved, objection], (False, True, True))):
            self.assertEqual(original.standings([reviewed(original, sequence)], [primary]),
                             dict(active={primary: status}, lost={}, history={primary: sequence}, spent=set(),
                                  discarded=[], checked=sequence, pending=[]))
        self.assertEqual(frozen(verdict_format="JSON").standings([reviewed(original, votes + [approved])], [primary]),
                         dict(active={primary: None}, lost={}, history={}, spent=set(), discarded=[], checked=[], pending=[]))

    def test_superseded_input_never_revives_votes_holds_losses_or_queries(self) -> None:
        a, b = (1, "primary"), (2, "primary")
        run = frozen()
        event = events_for(run)
        approvals = [event(r, "vote", "APPROVE") for r in (a, b)]
        earlier = [event(a, "vote", "REQUEST_CHANGES"), event(a, "dispatch", assignment="rebuttal"),
                   event(a, "vote", "APPROVE", True, "rebuttal"), event(a, "loss", assignment="inspection")]
        for old, changed in product((approvals, earlier), (frozen(guidance="focus"), frozen(requirements="proof"))):
            first = reviewed(run, old)
            resume = (run.common, object(), None, [])
            resumed = run.standings([first, resume], [a, b])
            self.assertIsNotNone(resumed)
            self.assertEqual(resumed["history"].get(a), [e for e in old if e.key[1] == a])
            self.assertEqual(resumed, run.standings([first], [a, b]))
            held = [events_for(changed)(r, "vote", "APPROVE", True) for r in (a, b)]
            for middle in ((changed.common, object(), None, []), reviewed(changed, []), reviewed(changed, held)):
                history = [first, middle, resume]
                for active in ([a, b], []):
                    self.assertEqual(run.standings(history, active),
                                     dict(active=dict.fromkeys(active), lost={}, history={}, spent=set(),
                                          discarded=[], checked=[], pending=[]))
                fresh = event(a, "vote", "REQUEST_CHANGES")
                history.append(reviewed(run, [fresh]))
                self.assertEqual(run.standings(history, [b]),
                                 dict(active={b: None}, lost={a: []}, history={a: [fresh]}, spent=set(),
                                      discarded=[], checked=[fresh], pending=[]))

    def test_credit_follows_dispatch_across_changes_during_drain(self) -> None:
        run = frozen()
        changed = frozen(guidance="extra focus")
        a, b = seats = [(1, "primary"), (2, "primary")]
        event = events_for(run)
        clean = (run.C, "")
        passed = ("original", [clean])
        starts = [event(r, "dispatch", assignment="review") for r in seats]
        replies = [event(r, "vote", "APPROVE") for r in seats]
        approved = (True, False, False)

        def stream(changes, split):
            for launch in starts:
                yield run.common, id(launch), passed, [launch]
            for i in range(3):
                if i == split:
                    for adoption in changes:
                        yield adoption.common, object(), None, []
                if i < 2:
                    yield run.common, id(starts[i]), passed, [replies[i]]

        for split in range(3):
            uninterrupted = run.standings(stream([frozen()], split), seats)
            self.assertEqual(uninterrupted["active"], dict.fromkeys(seats, approved))
            self.assertEqual(uninterrupted["checked"], replies)
            for i, reviewer in enumerate(seats):
                self.assertEqual(uninterrupted["history"][reviewer], [starts[i], replies[i]])

            expired = list(stream([changed, run], split))
            self.assertEqual(run.standings(iter(expired), seats), run.standings([], seats))
            launch = event(a, "dispatch", assignment="review")
            reply = event(a, "vote", "APPROVE")
            fresh = [(run.common, id(launch), ("next", [clean]), [e]) for e in (launch, reply)]
            view = run.standings(iter(expired + fresh), seats)
            self.assertEqual(view["active"], {a: approved, b: None})
            self.assertEqual(view["history"], {a: [launch, reply]})
            self.assertEqual(len(view["checked"]), 1)
            self.assertIs(view["checked"][0], reply)

    def test_credit_follows_work_even_without_a_whole_head_review_round(self) -> None:
        a = (1, "primary")
        run, other = frozen(), frozen(terms="revised threshold")
        event = events_for(run)
        clean = (run.C, "")
        for kind, checks in (("ballot", [clean]), ("ballot", [(None, "")]),
                             ("ballot", [(run.C, " M x")]), ("serial", None)):
            launch = event(a, "dispatch", assignment=kind)
            report = event(a, "vote", "APPROVE", assignment=kind)
            if kind == "ballot":
                report = event(a, "ballot", assignment=kind)
                report.reply = ("X", "support", "BLOCKING")
            work = id(launch)
            review = ("old", checks) if checks else None
            start = (run.common, work, review, [launch])
            reply = (run.common, work, review, [report])
            active = run.standings([start, reply], [a])
            if checks is None:
                self.assertEqual(active["active"][a], (True, False, False))
            elif checks == [clean]:
                self.assertEqual(active["checked"], [report])
            elif checks == [(None, "")]:
                self.assertIsNone(active)
            else:
                self.assertEqual(active["discarded"], ["old"])
            reset = [(x.common, object(), None, []) for x in (other, run)]
            self.assertEqual(run.standings([start, *reset, reply], [a]), run.standings([], [a]))

        # Even a missing check on work begun under a different input
        # belongs to that work, including when its reply arrives here.
        old = events_for(other)
        launch = old(a, "dispatch", assignment="review")
        unknown = ("other", [(None, "")])
        history = [(other.common, id(launch), unknown, [launch]),
                   (run.common, object(), None, []),
                   (run.common, id(launch), unknown, [old(a, "vote", "APPROVE")])]
        self.assertEqual(run.standings(history, [a]), run.standings([], [a]))

    def test_round_admission_uses_the_original_checks_across_serial_returns_and_resume(self) -> None:
        run = frozen(subject="successor")
        effects = rules(SKILL_MD, "## Assignment evidence").consequences
        event = events_for(run)
        a, b = (1, "primary"), (2, "primary")
        approved = (True, False, False)
        clean = (run.C, "")
        seats = [a, b]
        start = [event(r, "dispatch", assignment="review") for r in seats]

        def answer(r):
            report = event(r, "vote", "APPROVE", assignment="review")
            return effects(0, None, "vote", report, run.C, run.C, set(), set(), set(), set())[1]

        first, second = [start[0], answer(a)], [start[1]]
        retry = [start[1], answer(b)]
        for failed in (("kickoff", ""), (run.C, "?? untracked"), (None, " M changed"), ("other", None)):
            for checks in ([clean, failed], [failed, clean], [failed, failed], [(None, None), failed]):
                for again, current_a, current_b in (([], None, None), (retry, None, approved),
                                                    (retry + first, approved, approved)):
                    batches = iter((iter(first), iter(second)))
                    records = (e for batch in batches for e in batch)
                    original = (run.common, object(), ("original", iter(checks)), records)
                    rerun = (run.common, object(), ("rerun", [clean]), again)
                    view = run.standings(iter([original, rerun] if again else [original]), seats)
                    self.assertEqual(view, dict(active={a: current_a, b: current_b}, discarded=["original"],
                                                checked=[e for e in again if e.kind == "vote"], pending=[],
                                                lost={}, spent=set(),
                                                history={a: first * (2 if current_a else 1),
                                                         b: second + (retry if current_b else [])}))
            separate = [reviewed(run, first), (run.common, object(), ("failed", [failed]), second)]
            separate_view = run.standings(separate, seats)
            self.assertIsNotNone(separate_view)
            self.assertEqual(separate_view["active"], {a: approved, b: None})
            twice = separate + [(run.common, object(), ("rerun", [failed]), retry)]
            view = run.standings(twice, seats)
            self.assertIsNotNone(view)
            self.assertEqual(view["discarded"], ["failed", "rerun"])
            self.assertEqual(view["active"], {a: approved, b: None})
        for unknown in ([], [(None, "")], [clean, (run.C, None)], [(None, None), clean]):
            pending = (run.common, object(), ("original", iter(unknown)), first)
            self.assertIsNone(run.standings([pending], seats))
        ok = (run.common, object(), ("original", iter([clean, clean])), first + retry)
        self.assertEqual(run.standings([ok], seats)["active"], {a: approved, b: approved})

    def test_round_admission_spans_intervening_events_and_rejoin(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b, c = (1, "primary"), (2, "primary"), (3, "primary")
        substitute = (2, "fallback")
        preflight = event(b, "preflight", assignment="review")
        loss = event(b, "loss", assignment="review")
        first = event(a, "vote", "APPROVE")
        clean, dirty = (run.C, ""), (run.C, " M changed")
        approval = (True, False, False)
        for (last, index), check in product(((c, 0), (c, 1), (c, 2), (substitute, 1)), (clean, dirty)):
            last_vote = event(last, "vote", "APPROVE")
            between = [preflight, loss]
            if last == substitute:
                between.append(event(substitute, "select"))
            rows = [(run.common, object(), ("R", [clean]), [first]),
                    (run.common, object(), ("R", [check]), [last_vote])]
            rows.insert(index, (run.common, object(), None, between))
            view = run.standings(iter(rows), [a, last])
            self.assertIsNotNone(view)
            self.assertEqual(view["discarded"], [] if check == clean else ["R"])
            self.assertEqual(view["checked"], [first, last_vote] if check == clean else [first])
            self.assertEqual(view["pending"], [])
            self.assertEqual(view["history"].get(b), [preflight, loss])
            self.assertEqual(view["active"], dict.fromkeys([a, last], approval if check == clean else None))
            if check == dirty:
                unavailable = [event(a, "preflight"), event(a, "loss")]
                retry = (run.common, object(), ("retry", [clean]), [event(last, "vote", "APPROVE")])
                rows.extend([(run.common, object(), None, unavailable), retry,
                             (run.common, object(), None, [event(a, "select")])])
                restored = run.standings(iter(rows), [a, last])
                self.assertEqual(restored["active"], {a: None, last: approval})
                self.assertEqual(restored["discarded"], ["R"])

        for checks in ([dirty], [(None, "")]):
            old = (run.common, object(), ("old", checks), [first])
            reset = (frozen(terms="changed").common, object(), None, [])
            self.assertEqual(run.standings([old, reset, (run.common, object(), None, [])], [a]),
                             run.standings([], [a]))

    def test_assessment_credit_follows_the_checks_covering_the_reply(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b = (1, "primary"), (2, "primary")
        clean, dirty = (run.C, ""), (run.C, "?? scratch")
        finding = event(a, "vote", "REQUEST_CHANGES", assignment="review")
        finding.findings = [("X", "trace", "BLOCKING")]
        silent = event(a, "vote", "APPROVE")
        silent.findings = []
        other = event(b, "vote", "REQUEST_CHANGES")
        other.findings = finding.findings

        def batch(name, checks, *events):
            return run.common, object(), (name, iter(checks)), iter(events)

        for first, second, preserved in (
            ([clean], [dirty], True), ([dirty], [clean], False), ([dirty], [dirty], False),
            ([clean, dirty], [dirty], False), ([("moved", "")], [clean], False),
            ([(None, "")], [dirty], False),
        ):
            original = [batch("original", first, finding), batch("original", second)]
            retry = batch("retry", [clean], silent, other)
            view = run.standings(iter([*original, retry]), [a, b])
            self.assertIsNotNone(view)
            self.assertEqual(view["discarded"], ["original"])
            self.assertEqual(view["history"].get(a), [finding, silent])
            self.assertEqual(view["active"][a], (True, False, False))
            self.assertEqual(view["pending"], [finding] if first == [(None, "")] else [])
            support = [r.key[1] for r in view["checked"] if ("X", "trace", "BLOCKING") in r.findings]
            self.assertEqual(support, [a, b] if preserved else [b])

        shared = batch("shared", [dirty], finding, other)
        self.assertEqual(run.standings([shared], [a, b])["checked"], [])
        grant = (run.common, object(), None, [silent])
        granted = run.standings([grant], [a])
        self.assertIsNotNone(granted)
        self.assertEqual(granted["checked"], [])
        self.assertIsNone(run.standings([batch("missing", [])], [a]))
        ballot = event(a, "ballot", assignment="ballot")
        ballot.reply = ("X", "support", "BLOCKING")
        for answer in ("reject", "insufficient evidence", "support"):
            fresh = event(a, "ballot", assignment="ballot")
            fresh.reply = ("X", answer, "NON-BLOCKING" if answer == "support" else None)
            failed = batch("ballot", [dirty], ballot)
            retry = batch("retry", [clean], fresh)
            view = run.standings([failed, retry], [a])
            self.assertEqual(view["checked"], [fresh])
            self.assertEqual(view["history"].get(a), [ballot, fresh])
            self.assertEqual(view["active"], {a: None})
            self.assertEqual(view["spent"], set())

        peer = event(b, "ballot", assignment="ballot")
        for observations, checked, pending in (
            ([clean], [ballot], []), ([(run.C, None)], [], [ballot]),
            ([dirty], [], []), ([(None, ""), dirty], [], []),
        ):
            separate = [batch("ballots", observations, ballot), batch("ballots", [dirty], peer)]
            view = run.standings(iter(separate), [a, b])
            self.assertIsNotNone(view)
            self.assertEqual(view["discarded"], ["ballots"])
            self.assertEqual(view["history"], {a: [ballot], b: [peer]})
            self.assertEqual(view["checked"], checked)
            self.assertEqual(view["pending"], pending)
        shared = batch("shared", [(None, ""), dirty], ballot, peer)
        view = run.standings([shared], [a, b])
        self.assertEqual((view["checked"], view["pending"]), ([], []))
        changed = frozen(terms="new threshold")
        stale = events_for(changed)(a, "ballot", assignment="ballot")
        for role in ("review", "inspection", "rebuttal"):
            partial = event(a, "vote", "REQUEST_CHANGES", True, role)
            partial.findings = finding.findings
            original = batch(role, [clean], partial)
            self.assertEqual(run.standings([original], [b])["checked"], [partial])
        old = batch("old", [clean], finding)
        current = batch("new", [clean], stale)
        restored = run.standings([old, (changed.common, object(), None, []), current], [a])
        self.assertEqual(restored["checked"], [])
        for unknown in ([], [(run.C, None)], [(None, "")]):
            pending = [batch("pending", unknown, ballot), batch("pending", [clean], other)]
            self.assertIsNone(run.standings(pending, [a, b]))
        cross = normalize(section(read(SKILL_MD), "## Actuating finding cross-review"))
        self.assertIn('only from `view["checked"]`', cross)
        self.assertIn("A valid explicit reassessment replaces that seat's earlier one on the same question. "
                      "Omission does not.", cross)

    def test_round_admission_preserves_contact_and_unreplaced_objections(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b, c = (1, "primary"), (1, "fallback"), (2, "primary")
        seed = (run.common, object(), None, [event(c, "vote", "APPROVE")])
        objection = event(a, "vote", "REQUEST_CHANGES")
        initial = [seed, reviewed(run, [objection])]
        query = event(a, "dispatch", assignment="rebuttal")
        lost = event(a, "loss", assignment="rebuttal")
        reply = event(a, "vote", "APPROVE", True, "rebuttal")
        substitute = [event(b, "select"), event(b, "vote", "APPROVE"), event(b, "loss")]
        dirty = [(run.C, " M file")]
        for answer in (reply, event(a, "vote", "APPROVE", False, "rebuttal")):
            failed = (run.common, object(), ("reply", dirty), [query, answer])
            view = run.standings(initial + [failed], [a, c])
            self.assertIsNotNone(view)
            self.assertEqual(view["active"], {a: (False, True, False), c: (True, False, False)})
            self.assertEqual(view["spent"], {a})
            self.assertEqual(view["history"].get(a), [objection, query, answer])
        interrupted = initial + [reviewed(run, [query, lost])]
        for checks, rejected in ((dirty, True), ([(run.C, "")], False)):
            history = interrupted + [(run.common, object(), ("fallback", checks), substitute)]
            view = run.standings(history, [c])
            self.assertIsNotNone(view)
            self.assertEqual(view["lost"], {a: [(lost, False)]} if rejected else {})
            self.assertEqual(run.contested(view, True, False), rejected)
            self.assertEqual(view["spent"], {a})
            self.assertEqual(view["history"].get(b), substitute)
            fresh = (run.common, object(), None, [])
            reset = history + [(frozen(terms="new").common, object(), None, []), fresh]
            self.assertEqual(run.standings(reset, [c]), run.standings([fresh], [c]))

    def test_one_decision_keeps_history_votes_and_contact_together(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b, c = [(slot, "primary") for slot in (1, 2, 3)]
        peers = [event(r, "vote", "APPROVE") for r in (b, c)]
        objection = event(a, "vote", "REQUEST_CHANGES")
        query = event(a, "dispatch", assignment="rebuttal")
        maintained = event(a, "vote", "REQUEST_CHANGES", assignment="rebuttal")
        withdrawn = event(a, "vote", "APPROVE", assignment="rebuttal")
        preflight = event(a, "preflight", assignment="rebuttal")
        interrupted = event(a, "loss", assignment="rebuttal")
        gone = event(a, "loss")
        skill = read(SKILL_MD)
        parallel = {fact: action for fact, action, _ in table_rows(section(skill, "## Standalone convergence"))[2:]}
        panel = {fact: action for opened, _, fact, action in table_rows(section(skill, "## Actuating panel"))[2:]
                 if opened == "no"}
        stop = "STOPPED (oscillation / policy-split)"
        for tail, sent, missing, approved, standalone, governed in (
            ([], False, False, False, "Rebut", "Rebut"),
            ([query, maintained], True, False, False, stop, stop),
            ([preflight, query, withdrawn], True, False, True, "Converge", "CONVERGED"),
            ([query, interrupted], True, True, False, stop, stop),
            ([preflight, interrupted], False, True, False, stop, stop),
            ([gone], False, True, False, stop, "CONVERGED"),
        ):
            records = peers + [objection] + tail
            active = {b: (True, False, False), c: (True, False, False)}
            if not missing:
                active[a] = (approved, not approved, False)
            history = {a: [objection] + tail, b: peers[:1], c: peers[1:]}
            lost = {a: [(tail[-1], False)]} if missing else {}
            for split, outer, left, right in product(range(len(records) + 1), *[(list, iter)] * 3):
                groups = outer([reviewed(run, left(records[:split])), reviewed(run, right(records[split:]))])
                view = run.standings(groups, iter(active))
                self.assertEqual(view, dict(active=active, lost=lost, history=history, spent={a} if sent else set(),
                                            discarded=[], pending=[], checked=[e for e in records if e.kind == "vote"]))
                if run.contested(view, False, True):
                    fact = "Unavailable objector"
                elif all(v[0] for v in view["active"].values()):
                    fact = "All active seats approved"
                else:
                    fact = "Active objection after rebuttal" if a in view["spent"] else "Active objection awaiting decision"
                self.assertEqual(parallel[fact].strip("`"), standalone)
                if run.contested(view, True, True):
                    status = "unresolved after rebuttal"
                elif all(v[0] for v in view["active"].values()):
                    status = "all approved"
                else:
                    status = "unresolved after rebuttal" if a in view["spent"] else "objection awaiting rebuttal"
                self.assertEqual(panel[status], governed)

    def test_slot_loss_uses_reviews_and_actual_loss_phases(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b, c, d = (1, "primary"), (1, "fallback"), (2, "primary"), (3, "primary")
        approve, objection = "APPROVE", "REQUEST_CHANGES"
        actions = table_rows(section(read(SKILL_MD), "## Standalone convergence"))[2:]

        def standings(records, active):
            return run.standings([reviewed(run, records)], active)

        peers = [event(c, "vote", approve), event(d, "vote", approve)]
        lost_a = event(a, "loss", assignment="rebuttal")
        original = [event(a, "select"), event(a, "vote", objection), event(a, "dispatch", assignment="rebuttal"), lost_a]
        pending = original + [event(b, "select")]
        waiting = standings(peers + pending, [b, c, d])
        self.assertEqual((waiting["active"][b], waiting["lost"]), (None, {}))
        held = event(b, "vote", approve, True)
        unfinished = event(b, "vote", objection, True)
        complete = event(b, "vote", approve)
        opposed = event(b, "vote", objection)
        stale = events_for(frozen(guidance="other"))(b, "vote", approve)
        failed = event(b, "loss", assignment="review")
        partial = event(b, "loss", assignment="inspection")
        between = event(b, "loss")
        query = event(b, "dispatch", assignment="rebuttal")
        reply = event(b, "vote", approve, True, "rebuttal")
        prior = [(lost_a, False)]
        for returns, loss, expected, panel in (
            ([], failed, {a: prior}, True),
            ([stale], failed, {a: prior}, True),
            ([held], partial, {a: prior}, True),
            ([unfinished], partial, {a: prior, b: [(partial, False)]}, True),
            ([unfinished, held], partial, {a: prior, b: [(partial, False)]}, True),
            ([complete], between, {}, False),
            ([held, complete], between, {}, False),
            ([complete, held], partial, {}, False),
            ([opposed], between, {b: [(between, False)]}, False),
            ([opposed, query, reply], partial, {b: [(partial, True)]}, True),
        ):
            history = pending + returns + [loss]
            for others in (peers, peers[:1]):
                view = standings(history + others, [c, d])
                self.assertEqual(view["lost"], expected)
                self.assertEqual(view["history"].get(a), original)
                self.assertEqual(view["history"].get(b), [pending[-1]] + ([] if returns == [stale] else returns) + [loss])
                self.assertEqual(view["spent"], {a, b} if query in returns else {a})
                self.assertEqual(view["active"], {c: (True, False, False), d: (True, False, False) if others == peers else None})
                self.assertEqual(run.contested(view, True, True), panel)
                facts = {"All active seats approved" if all(view["active"].values()) else "Missing verdict"}
                if run.contested(view, False, True):
                    facts.add("Unavailable objector")
                normal = ["Converge"] * 2 if others == peers else ["Collect missing reviews", "Next missing seat"]
                self.assertEqual(next(row[1:] for row in actions if row[0] in facts),
                                 ["`STOPPED (oscillation / policy-split)`"] * 2 if expected else normal)
            rejoin = history + [event(a, "select")]
            restored = standings(rejoin, [a, c, d])
            self.assertEqual((restored["active"][a], restored["lost"]), ((False, True, False), {}))
            later = event(a, "loss")
            again = rejoin + [later]
            lost = standings(again, [c, d])
            self.assertIn(a, lost["spent"])
            self.assertEqual(lost["lost"], {a: [(later, False)]})
            if returns == [complete]:
                again += [event(b, "select"), failed, event(a, "dispatch", assignment="ballot")]
                self.assertEqual(standings(again, [c, d])["lost"], {})
        before = standings(original + peers, [c, d])
        self.assertEqual(before["lost"], {a: prior})
        self.assertEqual(before["spent"], {a})
        second_loss = pending + [unfinished, between, event(b, "select"), partial]
        after = standings(second_loss, [c, d])
        self.assertEqual(after["spent"], {a})
        self.assertEqual(after["lost"], {a: prior, b: [(between, False), (partial, False)]})

    def test_slot_loss_without_a_failure_of_the_displaced_objector(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b, c, d = (1, "primary", 1), (1, "fallback", 2), (2, "primary", 2), (3, "primary", 3)
        before = [event(d, "select"), event(b, "select"), event(d, "vote", "APPROVE"),
                  event(b, "vote", "REQUEST_CHANGES"), event(a, "select"), event(c, "select")]
        after = [event(a, "loss", assignment="review"), event(c, "vote", "APPROVE")]
        for reply, expected in (([], True), ([event(a, "vote", "APPROVE", True)], True),
                                ([event(a, "vote", "APPROVE")], False)):
            view = run.standings([reviewed(run, before + reply + after)], [c, d])
            self.assertEqual(view["active"], {c: (True, False, False), d: (True, False, False)})
            self.assertEqual(view["lost"], {b: []} if expected else {})
            self.assertEqual(view["spent"], set())
            self.assertEqual(run.contested(view, False, True), expected)
            self.assertFalse(run.contested(view, True, True))
            self.assertFalse(run.contested(view, False, False))

    def test_slot_loss_preserves_each_interruption_until_a_completed_review(self) -> None:
        run = frozen()
        event = events_for(run)
        a, b, c = (1, "primary"), (1, "fallback"), (2, "primary")
        peer = event(c, "vote", "APPROVE")
        initial = [event(a, "vote", "REQUEST_CHANGES", True)]
        rebuttal = [event(a, "vote", "REQUEST_CHANGES"), event(a, "dispatch", assignment="rebuttal"),
                    event(a, "vote", "APPROVE", True, "rebuttal")]
        alternatives = ([], [event(b, "select"), event(b, "loss", assignment="review")],
                        [event(b, "select"), event(b, "vote", "APPROVE", True), event(b, "loss")])
        inspection = event(a, "loss", assignment="inspection")
        for origin, substitute, phase in product((initial, rebuttal), alternatives, (None, "writer")):
            other = event(a, "loss", assignment=phase)
            for first, last in ((inspection, other), (other, inspection)):
                left = [peer] + origin + [first] + substitute
                right = [event(a, "select"), last]
                history = [reviewed(run, left), reviewed(run, right)]
                view = run.standings(history, [c])
                self.assertIn(a, view["lost"])
                self.assertEqual([e for e, _ in view["lost"][a]], [first, last])
                self.assertTrue(run.contested(view, False, False))
                self.assertEqual(run.contested(view, True, False), origin == rebuttal)
                for r in (a, b):
                    finish = [event(r, "select"), event(r, "vote", "APPROVE"), event(r, "loss")]
                    self.assertEqual(run.standings(history + [reviewed(run, finish)], [c])["lost"], {})

    def test_inspection_loss_depends_on_unfinished_rebuttal_evidence(self) -> None:
        run = frozen()
        event = events_for(run)
        effects = rules(SKILL_MD, "## Assignment evidence").consequences
        a, b = (1, "primary"), (2, "primary")
        start = [event(a, "vote", "REQUEST_CHANGES"), event(b, "vote", "APPROVE"),
                 event(a, "dispatch", assignment="rebuttal")]
        writer = event(a, "vote", "REQUEST_CHANGES", True, "writer")
        problem = {"X"}
        action, vote, declined = effects(0, None, "vote", writer, "C", "C", problem, problem, problem, problem)
        self.assertEqual((action, vote, declined), (None, writer, problem))
        for held in (True, False):
            reply = event(a, "vote", "REQUEST_CHANGES", held, "rebuttal")
            for resolution in ([], [event(a, "vote", "REQUEST_CHANGES", False, "inspection")]):
                if not held and resolution:
                    continue
                for last in ("inspection", "writer", None):
                    records = start + [reply] + resolution + [vote, event(a, "loss", assignment=last)]
                    view = run.standings([reviewed(run, records)], [b])
                    self.assertTrue(run.contested(view, False, True))
                    self.assertEqual(run.contested(view, False, False), held and not resolution and last == "inspection")

    def test_clean_votes_replace_only_their_own_key(self) -> None:
        skill = read(SKILL_MD)
        seats = normalize(section(skill, "## Seats, state, and convergence"))
        self.assertIn("On each active key use its latest [clean vote](#assignment-evidence), holds and spent attempts", seats)
        self.assertIn("Count only unheld approvals on those keys", seats)
        self.assertIn("A hold or objection removes approval. Only explicit unheld approval withdraws an objection.", seats)
        evidence = normalize(section(skill, "## Assignment evidence"))
        self.assertIn("This includes an untouched standalone grant", evidence)
        self.assertIn("A modified pass never replaces a clean vote or hold", evidence)
        self.assertIn("hold any surviving post-edit objection for inspection on `C`", evidence)

    def test_review_mode_and_rubric_support_the_inspection_hold(self) -> None:
        review_mode = read(REVIEW_MODE)
        body = section(review_mode, "## Complete inspection")
        inspection = normalize(body)
        self.assertIn("This applies to every mode, not only to caller-governed panels", inspection)
        self.assertIn(
            "a prior result alone—`[]` under a findings-only override, or a summary without raw code "
            "facts—never shows what the seat inspected",
            inspection,
        )
        standalone = normalize(bullet(body, "Standalone runs (review-only, `parallel`, and `serial`):"))
        for clause in (
            "[Shared loop rules](../SKILL.md#shared-loop-rules)",
            "[Review-only run](../SKILL.md#review-only-run)",
            "[Standalone convergence](../SKILL.md#standalone-convergence)",
            "[Availability and degraded quorum](../SKILL.md#availability-and-degraded-quorum)",
            "holding incomplete `APPROVE` or `REQUEST_CHANGES` votes",
            "caller-neutral same-key read-only follow-ups without pooling partial reads",
            "(skipping follow-ups on a superseded head once `C+1` commits)",
        ):
            self.assertIn(clause, standalone, f"review-mode standalone inspection routing lost: {clause}")
        self.assertNotIn("(../SKILL.md#actuating-panel)", standalone)
        self.assertNotIn("STOPPED (oscillation / policy-split)", standalone)
        panel = normalize(bullet(body, "Actuating panel:"))
        self.assertIn("(../SKILL.md#actuating-panel)", panel)
        self.assertIn("holds any vote while required inspection evidence is missing", panel)
        self.assertNotIn(
            "Complete inspection",
            section(review_mode, "## Caller-governed panel composition"),
            "the inspection hold must not be confined to caller-governed panels",
        )
        rubric = normalize(read(REVIEW_RUBRIC))
        self.assertIn(
            "Name every assigned file, diff region, or required input you did not fully inspect",
            rubric,
        )
        self.assertIn("its credit may be withheld until that inspection is completed", rubric)
        self.assertIn("Never fabricate a code finding for unavailable validation", rubric)

    # R5-1: a fresh recovery session rereads the frozen source, and credit needs joint-inspection evidence.
    def test_fresh_session_inspection_recovery_cannot_pool_partial_reads(self) -> None:
        hold = normalize(bullet(section(read(SKILL_MD), "## Shared loop rules"), "Complete inspection:"))
        steps = (
            "Resume its isolated session only when read-only context survives and the reviewer can still see the relevant earlier observations.",
            "Otherwise give a fresh isolated session of that seat its own original result separately.",
            "Have it reread the relevant frozen source or supply those bytes inline within the original read boundary.",
            "Before credit, completion or rebuttal require evidence that the deciding reviewer inspected the omitted "
            "change together with the earlier evidence it affects and reassessed the whole-patch verdict.",
            "Never pool independent partial reads.",
            "If an active seat still lacks evidence after permitted recovery, mark recovery exhausted.",
        )
        for step in steps:
            self.assertIn(step, hold)
        positions = [hold.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions), "recovery must reread and show evidence before credit")
        for pooled in (
            "pass its own prior result to a fresh isolated session",
            "have it cover the omission and reassess its whole verdict",
        ):
            self.assertNotIn(pooled, hold, f"a prior result alone could be credited: {pooled}")

    # R5-2: edits discarded back to clean `C` are a no-change return on `C`, never a `C+1` commit.
    def test_commit_path_returns_on_clean_head_when_every_edit_is_discarded(self) -> None:
        skill = read(SKILL_MD)
        commit = normalize(section(skill, "## Edits and commits"))
        entry, edited = commit.split("1. Discard or repair out-of-scope changes.")
        scope, validation = edited.split("2. Run required validation.")
        self.assertIn("Enter only for a modified return relative to `C`", entry)
        self.assertIn("Validation repairs stay within step 2", entry)
        self.assertNotIn("every edit pass", entry)
        self.assertIn("If no in-scope diff remains, commit nothing and return on clean `C` as a no-change "
                      "return under [assignment evidence](#assignment-evidence). Otherwise check for reversal.", scope)
        self.assertNotIn("C+1", scope)
        self.assertIn("3. Commit `C+1`", validation)
        for heading in ("## Mode 1:", "## Mode 2:"):
            schedule = normalize(section(skill, heading))
            self.assertIn("[assignment evidence](#assignment-evidence)", schedule)
            self.assertNotIn("`C+1`", schedule)
            self.assertNotIn("go directly to", schedule)
        evidence = normalize(section(skill, "## Assignment evidence"))
        self.assertIn("A completed edit discarded in scope cleanup can consume a pair", evidence)
        self.assertIn("Recompute [writer assignments](#writer-assignments) on that evidence", evidence)
        guidance = section(read(REVIEW_MODE), "## Review guidance and overrides")
        self.assertIn("discarded-edit returns on clean `C`", normalize(bullet(guidance, "Standalone edit passes:")))

    def test_serial_preserves_prior_clean_verdict_and_handles_clean_approvals_with_open_blockers(self) -> None:
        skill = read(SKILL_MD)
        shared = section(skill, "## Shared loop rules")
        self.assertIn("Each action retains its own authority and limits, including "
                      "[serial re-review after discard](#mode-2-serial-opt-in).",
                      normalize(bullet(shared, "One review verdict per seat per verdict key.")))
        serial = normalize(section(skill, "## Mode 2:"))
        self.assertIn("use read-only access if the edit role is held or a missing review follows "
                      "a discarded edit on that key", serial)
        self.assertIn("A read-only objection carries its blockers forward without recording a decline.", serial)
        evidence = normalize(section(skill, "## Assignment evidence"))
        self.assertIn("Charge the returned set to that binding once, even if its vote is held", evidence)
        self.assertIn("If cleanup restores `C`, keep any prior vote or hold. If neither exists, hold any surviving "
                      "post-edit objection for inspection on `C`. Only a missing review remains due for read-only "
                      "collection. Findings confined to discarded edits stay historical.", evidence)
        self.assertIn("if admission fails after read-only work, discard that round's verdicts", normalize(shared))

    def test_grant_and_vote_have_independent_consequences(self) -> None:
        effects = rules(SKILL_MD, "## Assignment evidence").consequences
        for role, returned, report, grant, assigned, own, survives in product(
            ("vote", "writer", "ballot"), ("C", "edited"), ("approval", "objection", "held", None),
            (False, True), (False, True), (False, True), (False, True)
        ):
            given = {"X"} if assigned else set()
            found = {"X"} if own else set()
            access = {"X"} if grant else set()
            remaining = {"X", "unrelated"} if survives else {"unrelated"}
            action, vote, declines = effects(0, None, role, report, "C", returned, access, given, found, remaining)
            self.assertEqual(action, None if report is not None else "HALTED (blocked)")
            opportunity = (role == "vote" and (own or assigned)) or (role == "writer" and assigned)
            self.assertEqual(vote, report if returned == "C" and role == "vote" else None)
            self.assertEqual(declines, {"X"} if report and opportunity and grant and survives else set())

    def test_advisories_never_replace_a_settled_outcome(self) -> None:
        effects = rules(SKILL_MD, "## Assignment evidence").consequences
        failure = section(read(TRANSPORTS), "## Failure classification")
        rows = table_rows(failure)[2:]
        actions = {evidence: action for evidence, _, action in rows}
        warning = "unsupported service-tier"
        for role, report, credited in (("vote", "APPROVE", "APPROVE"), ("vote", [], []),
                                       ("writer", "declined", None), ("ballot", "reject", None)):
            for cause, code, expected in (
                (None, 0, None), (None, 1, "HALTED (blocked)"), (None, None, "HALTED (blocked)"),
                ("crash", 0, "Retry once"), ("quota`", 1, "Resolve fallback immediately"),
                ("required edit alone", 0, "Apply [writer assignments]"),
            ):
                for items in ([cause], [warning, cause], [cause, warning, warning]):
                    matches = [action for item in items if item for key, action in actions.items() if item in key]
                    result = effects(code, next(iter(matches), None), role, report, "C", "C", {"X"}, {"X"}, set(), {"X"})
                    if expected is None:
                        self.assertEqual(result, (None, credited, set() if role == "ballot" else {"X"}))
                    else:
                        self.assertIn(expected, result[0])
                        self.assertEqual(result[1:], (None, set()))
                    self.assertEqual(len(matches), int(cause is not None))
        for evidence, classification, _ in rows:
            self.assertNotIn("Not a failure", classification)
            self.assertNotRegex(evidence.lower(), r"warning|non-fatal|advisory|service-tier|notification timeout")
        text = normalize(failure)
        self.assertIn("Record non-fatal or recoverable JSONL items", text)
        self.assertIn("While work may be live, keep observing the same process", text)
        self.assertIn("Otherwise set `action = None`", text)

    def test_terminal_failure_cannot_be_scheduled_as_missing(self) -> None:
        effects = rules(SKILL_MD, "## Assignment evidence").consequences
        failure = section(read(TRANSPORTS), "## Failure classification")
        self.assertIn("`None` for failed launch without an exit code", normalize(failure))
        self.assertIn("If it cannot finish, use the [validation stop](../SKILL.md#edits-and-commits) as `action`",
                      normalize(failure))
        self.assertIn("An edit-only hold applies to the denied operation even during serial collection "
                      "with no assigned finding", normalize(failure))
        self.assertIn("Follow any returned action before using campaign decisions, including on resume",
                      normalize(section(read(SKILL_MD), "## Assignment evidence")))
        self.assertIn("A blocked assignment stays blocked until its cause changes", normalize(read(SKILL_MD)))
        rows = table_rows(failure)[2:]
        for role, code, report in product(("vote", "writer", "ballot"), (None, 1, 126, 137), (None, "partial")):
            result = effects(code, None, role, report, "C", "C", {"X"}, {"X"}, set(), {"X"})
            self.assertEqual(result, ("HALTED (blocked)", None, set()))
        for cause, response in (("crash", "Retry once"), ("quota`", "Resolve fallback immediately"),
                                ("required edit alone", "Apply [writer assignments]")):
            action, = [action for evidence, _, action in rows if cause in evidence]
            self.assertIn(response, action)
            for code in (None, 0, 126):
                self.assertEqual(effects(code, action, "writer", None, "C", "C", {"X"}, {"X"}, set(), {"X"}),
                                 (action, None, set()))
        stop = "HALTED (validation-failed)"
        self.assertEqual(effects(126, stop, "writer", None, "C", "edited", {"X"}, {"X"}, set(), {"X"}),
                         (stop, None, set()))
        self.assertEqual(effects(0, None, "vote", [], "C", "C", set(), set(), set(), set()), (None, [], set()))

    def test_failed_attempt_and_completed_discard_do_not_exhaust_the_same_writer(self) -> None:
        skill = read(SKILL_MD)
        effects = rules(SKILL_MD, "## Assignment evidence").consequences
        capacity = table_rows(section(skill, "## Writer assignments"))[2:]
        actions = table_rows(section(skill, "## Standalone convergence"))[2:]
        failures = table_rows(section(read(TRANSPORTS), "## Failure classification"))[2:]
        transient, = [row for row in failures if "crash" in row[0]]
        self.assertIn("Retry once with fresh output paths", transient[2])
        self.assertIn("Complete required transport retries before deciding the assignment's outcome",
                      normalize(section(skill, "## Assignment evidence")))
        for role in ("vote", "writer"):
            for code, failure, report in [(1, None, "partial"), (0, transient[1], "partial"),
                                          (0, "denied", "partial"), (0, None, None)]:
                self.assertEqual(effects(code, failure, role, report, "C", "edited", {"X"}, {"X"}, set(), {"X"}),
                                 (failure or "HALTED (blocked)", None, set()))
            action, vote, declined = effects(0, None, role, "usable", "C", "edited", {"X"}, {"X"}, set(), {"X"})
            self.assertIsNone(action)
            self.assertIsNone(vote)
            self.assertEqual(declined, {"X"})
            for peer_access, expected in (("declined", "writers exhausted"), ("held", "edit access held"),
                                          ("verified", "eligible writer")):
                pairs = {("A", "X"), ("B", "X")} - {("A", x) for x in declined}
                if peer_access == "declined":
                    pairs.remove(("B", "X"))
                permissions = {("A", "X")}
                if peer_access == "verified":
                    permissions.add(("B", "X"))
                key = ["some" if pairs else "none", "some" if pairs & permissions else "none"]
                actual, = [status for a, b, status in capacity if [a, b] == key]
                self.assertEqual(actual, expected)
                if role == "vote":
                    facts = {"Recoverable hold", "Executable repair" if actual == "eligible writer"
                             else "Verified blocker without executable repair"}
                    self.assertEqual(next(row[1:] for row in actions if row[0] in facts),
                                     ["Select writer" if peer_access == "verified" else "Recover same key"] * 2)
                else:
                    panel = table_rows(section(skill, "## Actuating panel"))[2:]
                    action, = [a for opened, capacity, review, a in panel
                               if opened == "yes" and capacity == actual and review == "any"]
                    self.assertEqual(action, {"declined": "STOPPED (oscillation / policy-split)",
                                              "held": "HALTED (blocked)", "verified": "Assign repair"}[peer_access])

    # R5-3 / R9-1: a standalone objector that drops unreplaced keeps its objection in every recovery
    # phase; an Actuating panel limits that stop to rebuttal and otherwise halts on lost quorum.
    def test_unavailable_objector_preserves_objection_through_inspection_recovery(self) -> None:
        skill = read(SKILL_MD)
        availability = section(skill, "## Availability and degraded quorum")
        rule = normalize(bullet(availability, "Unavailable objector:"))
        for clause in (
            "for slots left unavailable after fallback use [`standings`](references/review-mode.md#freezing-the-common-premise)",
            "[`contested`](references/review-mode.md#freezing-the-common-premise) to decide whether a loss counts",
            "Without quorum report `STOPPED (oscillation / policy-split)` for a contested loss "
            "and `HALTED (insufficient quorum)` otherwise.",
        ):
            self.assertIn(clause, rule, f"unavailable-objector rule lost: {clause}")

        run = frozen()
        event = events_for(run)
        reviewer, peer = (1, "primary"), (2, "primary")
        query = event(reviewer, "dispatch", assignment="rebuttal")
        unrelated = [event(peer, "dispatch", assignment="rebuttal"),
                     events_for(frozen(terms="other"))(reviewer, "dispatch", assignment="rebuttal")]
        objection = event(reviewer, "vote", "REQUEST_CHANGES")
        incomplete = event(reviewer, "vote", "REQUEST_CHANGES", True)
        held = event(reviewer, "vote", "APPROVE", True, "rebuttal")
        for votes, assignment, expected in (
            ([objection], None, (False, False, False)),
            ([incomplete], "inspection", (False, True, False)),
            ([objection], "rebuttal", (True, True, True)),
            ([objection, query, held], "inspection", (True, True, True)),
            ([objection, query, objection], None, (True, False, False)),
        ):
            loss = event(reviewer, "loss", assignment=assignment)
            view = run.standings([reviewed(run, unrelated + votes + [loss])], [])
            self.assertTrue(run.contested(view, False, True))
            actual = tuple(run.contested(view, panel, quorum)
                           for panel, quorum in ((True, True), (False, False), (True, False)))
            self.assertEqual(actual, expected)
        for dispatch in ([], [query]):
            records = [objection] + dispatch + [event(reviewer, "loss", assignment="rebuttal")]
            self.assertTrue(run.contested(run.standings([reviewed(run, records)], []), True, False))
            records.append(event(reviewer, "select"))
            restored = run.standings([reviewed(run, records)], [reviewer])
            self.assertEqual(restored["history"].get(reviewer), records)
            self.assertEqual(reviewer in restored["spent"], bool(dispatch))
            records.append(event(reviewer, "loss"))
            later = run.standings([reviewed(run, records)], [])
            self.assertEqual(run.contested(later, True, True), bool(dispatch))
            self.assertFalse(run.contested(later, True, False))
        records = [event(peer, "vote", "REQUEST_CHANGES"), event(peer, "loss"),
                   objection, query, objection, event(reviewer, "loss")]
        self.assertTrue(run.contested(run.standings([reviewed(run, iter(records))], []), True, True))

        seats = normalize(section(skill, "## Seats, state, and convergence"))
        self.assertIn(
            "means `HALTED (insufficient quorum)`, except where the "
            "[unavailable-objector rule](#availability-and-degraded-quorum) applies.",
            seats,
        )
        self.assertIn(
            "requires every active key approved and no verified blocker, including from dropped or ineligible seats",
            seats,
        )
        decision = normalize(section(skill, "## Standalone convergence"))
        self.assertIn(
            "With quorum the [unavailable objector](#availability-and-degraded-quorum) row applies in "
            "every phase, including resume. An active objector never matches that row. "
            "A replacement uses only its own key.",
            decision,
        )
        parallel = normalize(section(skill, "## Mode 1: `parallel` (default)"))
        self.assertIn("never silently overrule an objecting seat.", parallel)
        self.assertIn("Both schedules return here after [edits and commits](#edits-and-commits), "
                      "including no change, and after any review or recovery.", decision)
        self.assertIn("apply availability and quorum rules. Use the first matching row", decision)
        panel_body = section(skill, "## Actuating panel")
        panel = normalize(panel_body)
        self.assertIn("All configured assessments remain required", panel)
        self.assertIn("Open liabilities of either severity take precedence", panel)
        self.assertIn(
            "Apply the [unavailable objector rule](#availability-and-degraded-quorum) before active votes. "
            "A contested loss sets the review status to unresolved after rebuttal.",
            panel,
        )
        self.assertIn("A maintained or ambiguous reply is unresolved, including after loss without a completed replacement review", panel)
        self.assertIn("Preserve held and complete objections for rejoin", rule)
        actions = table_rows(panel_body)[2:]
        for conflict in (True, False):
            status = "unresolved after rebuttal" if conflict else "all approved"
            for liability in ("yes", "no"):
                with self.subTest(conflict=conflict, liability=liability):
                    matches = [action for opened, capacity, review, action in actions
                               if opened == liability and capacity in ("any", "eligible writer")
                               and review in ("any", status)]
                    expected = "STOPPED (oscillation / policy-split)" if conflict else "CONVERGED"
                    self.assertEqual(matches, ["Assign repair" if liability == "yes" else expected])
        self.assertIn(
            "an unavailable objector triggered the [unavailable-objector rule](#availability-and-degraded-quorum)",
            normalize(section(skill, "## Stopping conditions")),
        )
        review_only = normalize(section(skill, "## Review-only run"))
        self.assertIn("**always** ends as `REVIEWED (read-only)`", review_only)
        self.assertIn("never launches rebuttals or edits", review_only)

        review_mode = read(REVIEW_MODE)
        standalone = normalize(bullet(
            section(review_mode, "## Complete inspection"),
            "Standalone runs (review-only, `parallel`, and `serial`):",
        ))
        self.assertIn("[Availability and degraded quorum](../SKILL.md#availability-and-degraded-quorum)", standalone)
        self.assertIn("unavailable-objector stops", standalone)

        # Only the Actuating panel's own scope may limit the rule to rebuttal.
        outside_panel = normalize(skill.replace(panel_body, ""))
        for name, text in (("SKILL.md", outside_panel), ("review-mode.md", normalize(review_mode))):
            for narrowed in (
                "unavailable-objector rule during rebuttal",
                "unavailable objector during rebuttal",
                "objector became unavailable during rebuttal",
                "except for an unavailable objector during a rebuttal",
                "an objector that drops during rebuttal inspection recovery",
                "covers only rebuttal",
                "during rebuttal (including rebuttal inspection recovery)",
            ):
                self.assertNotIn(narrowed, text, f"{name} still limits the rule to rebuttal: {narrowed}")

    def test_review_only_unavailable_objector_requires_surviving_cross_family_quorum(self) -> None:
        skill = read(SKILL_MD)
        availability = section(skill, "## Availability and degraded quorum")
        rule = normalize(bullet(availability, "Unavailable objector:"))
        self.assertIn("[Review-only runs](#review-only-run)", rule)
        review_only = normalize(section(skill, "## Review-only run"))
        self.assertIn("Never report `CONVERGED` or `STOPPED (oscillation / policy-split)`", review_only)
        self.assertIn("Without cross-family quorum, report `HALTED (insufficient quorum)`.", review_only)
        self.assertIn("Disclose retained verdicts, findings and unavailable seats.", review_only)
        self.assertIn(
            "Only complete unheld inspections by all active seats with quorum complete the round.",
            review_only,
        )
        standalone = normalize(bullet(
            section(read(REVIEW_MODE), "## Complete inspection"),
            "Standalone runs (review-only, `parallel`, and `serial`):",
        ))
        self.assertIn("[Review-only run](../SKILL.md#review-only-run)", standalone)
        self.assertIn("[Availability and degraded quorum](../SKILL.md#availability-and-degraded-quorum)", standalone)

    def test_kickoff_and_review_only_require_full_scope_author_inspection_evidence(self) -> None:
        skill = read(SKILL_MD)
        seats = normalize(section(skill, "## Seats, state, and convergence"))
        self.assertIn(
            "Only standalone convergence permits one initial author-implied approval. Seed it only for "
            "the active binding that authored `kickoff.head_sha` in this task with matching complete inspection of "
            "the entire frozen subject and history, zero remaining blockers and no explicit objection. "
            "Treat that seed as a clean approval on its original key. "
            "Pre-existing heads, review-only runs, panels and successors start without implied credit.", seats,
        )
        self.assertNotIn("For standalone campaigns, initialize `approved_on_head` to `{author}`", seats)
        review_only = normalize(section(skill, "## Review-only run"))
        self.assertIn("Author-implied credit alone leaves a review missing", review_only)
        self.assertNotIn("dispatch `pending_seats` in parallel read-only", review_only)

    def test_review_only_resume_finishes_due_work_without_restarting_held_reviews(self) -> None:
        body = section(read(SKILL_MD), "## Review-only run")
        self.assertIn("On resume settle outstanding attempts first", normalize(body))
        self.assertIn("For each active key", body)
        self.assertNotIn("lacking an unheld current-key verdict", normalize(body))
        self.assertCountEqual(table_rows(body)[2:], [
            ["Missing", "Initial review"],
            ["Held, recovery due", "Same-key follow-up only"],
            ["Held, recovery exhausted", "No dispatch"],
            ["Unheld approval or objection", "Reuse without dispatch"],
        ])

    def test_parallel_rebuttal_budget_follows_the_verdict_key(self) -> None:
        parallel = normalize(section(read(SKILL_MD), "## Mode 1: `parallel` (default)"))
        self.assertIn("at most one evidence-backed rebuttal query per verdict key", parallel)
        self.assertNotIn("on unchanged `C`", parallel)

    def test_parallel_rebuttal_reassesses_verified_blockers_before_policy_split_stop(self) -> None:
        skill = read(SKILL_MD)
        parallel = normalize(section(skill, "## Mode 1:"))
        self.assertIn("On a spent key a maintained or ambiguous objection is unresolved after rebuttal. "
                      "Check every reply under [assignment evidence](#assignment-evidence) even if the "
                      "objection was withdrawn.", parallel)
        evidence = normalize(section(skill, "## Assignment evidence"))
        self.assertIn("findings from held replies", evidence)
        self.assertIn("Before recovery, selecting a writer or stopping, check all new and carried evidence", evidence)
        self.assertIn("Only explicit unheld approval withdraws an objection",
                      normalize(section(skill, "## Seats, state, and convergence")))

    def test_freezing_enumerates_non_exhaustive_pass_specific_addenda(self) -> None:
        freezing = normalize(section(read(REVIEW_MODE), "## Freezing the common premise"))
        self.assertIn(
            "any pass-specific addendum (e.g., inspection omission, rebuttal query, standalone edit "
            "grant, parallel writer's assigned blockers and contested labels, or serial prior-round "
            "summaries, open blockers, and flagged tradeoffs) outside the common prompt.",
            freezing,
        )
        self.assertNotIn(
            "pass-specific addendum (inspection omission, rebuttal query, or standalone edit grant)",
            freezing,
        )

    # R5-5: non-verdict assignments still carry the frozen subject and premise.
    def test_non_verdict_assignments_keep_frozen_subject_and_premise(self) -> None:
        premise = (
            "still receive the frozen subject and premise (`base_sha`, `C`, `goal_type`, acceptance "
            "criteria, frozen contracts under `mixed`, "
        )
        skill = read(SKILL_MD)
        self.assertIn(
            premise + "allowed file scope) but use their own assignment-specific instructions and "
            "response formats instead of the whole-head rubric.",
            normalize(section(skill, "## Freeze kickoff parameters")),
        )
        self.assertIn(
            "Give each other configured reviewer the same claim, cited evidence and relevant "
            "counterevidence on the frozen head, with the "
            "[frozen subject and premise](#freeze-kickoff-parameters) to judge Goal-entailed severity.",
            normalize(section(skill, "## Actuating finding cross-review")),
        )
        review_mode = read(REVIEW_MODE)
        self.assertIn(
            premise + "and allowed file scope), so a fresh isolated cross-reviewer can judge "
            "Goal-entailed blocking severity and tell a `policy-change` from a `preservation` or "
            "`mixed` regression, but use their own assignment-specific instructions and response "
            "formats instead of the whole-head rubric and output convention.",
            normalize(review_mode),
        )
        self.assertIn(
            "[Non-verdict assignments](#consilium-review-mode) still receive the frozen subject and "
            "premise, but neither the review guidance bytes nor the whole-head output convention; "
            "bind them to their own assignment and response format.",
            normalize(section(review_mode, "## Freezing the common premise")),
        )

    # R9-3: ballots omit the review guidance bytes, so a caller's severity tolerance rides the premise.
    def test_caller_tolerances_reach_direct_assessments_and_ballots_before_they_count(self) -> None:
        freezing = normalize(section(read(REVIEW_MODE), "## Freezing the common premise"))
        self.assertIn(
            "Freeze every caller-defined goal-level severity criterion or tolerance in the acceptance "
            "criteria before any assignment.",
            freezing,
        )
        self.assertIn("Independent findings can count as assessments before any ballot", freezing)
        self.assertIn("A changed threshold invalidates dependent assessments as well as votes", freezing)
        self.assertNotIn("or carried with the ballot's counterevidence", freezing)

    # F4 / R4-3: no native diff-review transport inside Consilium.
    def test_transports_forbid_native_diff_review(self) -> None:
        transports = normalize(read(TRANSPORTS))
        self.assertIn("Dispatch every Codex voting pass", transports)
        self.assertIn("where `review_model` is inert", transports)
        self.assertIn("Do **not** use `codex exec review --base` in Consilium", transports)
        self.assertIn("forbids custom or wrapper instructions alongside `--base`", transports)
        self.assertIn("`developer_instructions` overlays keep Codex's built-in review rubric", transports)
        self.assertIn("fixed `ExitedReviewMode` result format", transports)
        for required in ("exclusive cross-seat guidance bytes", "bound verdict/severity convention"):
            self.assertIn(required, transports.split("Do **not** use `codex exec review --base`", 1)[1])
        self.assertNotRegex(transports, r"pin `review_model`")
        self.assertNotIn("overrides to native `$cas` diff review", transports)
        self.assertEqual(
            transports.count("codex exec review"), 1,
            "the only native-review mention must be its prohibition",
        )

    # F5 / R3-2 / R5-6: only whole-head voting pass prompts carry the rubric, frozen verdict inputs, and
    # whole-head schema; each document defines the pass types once and cross-references them elsewhere.
    def test_only_whole_head_voting_passes_carry_rubric_and_verdict_inputs(self) -> None:
        skill = read(SKILL_MD)
        normalized_skill = normalize(skill)
        kickoff = normalize(section(skill, "## Freeze kickoff parameters"))
        pass_types = "initial reviews, inspection follow-ups, rebuttals, and standalone edit-capable voting passes"
        self.assertIn(
            "inline the exact UTF-8 bytes of Consilium's amalgamated "
            "[review rubric](references/review-rubric.md) into every **whole-head voting pass** prompt "
            f"({pass_types}, in both standalone runs and caller-invoked "
            "[review mode](references/review-mode.md))",
            kickoff,
        )
        self.assertIn("Every whole-head voting pass prompt states `base_sha`", kickoff)
        self.assertIn("Send every whole-head voting pass the same frozen inputs", kickoff)
        self.assertIn(
            "**Non-verdict assignments** to voting seats "
            "([finding cross-review](#actuating-finding-cross-review) ballots and "
            "[Actuating panel](#actuating-panel) writer passes) still receive the frozen subject and premise",
            kickoff,
        )
        self.assertIn(
            "but use their own assignment-specific instructions and response formats instead of the "
            "whole-head rubric.",
            kickoff,
        )
        for defined_once in (pass_types, "**whole-head voting pass**", "**Non-verdict assignments**"):
            self.assertEqual(
                normalized_skill.count(defined_once), 1,
                f"SKILL.md must define this once, at kickoff: {defined_once}",
            )
            self.assertIn(defined_once, kickoff)
        for overly_broad in (
            "into every voting seat's prompt",
            "Every voting seat prompt states",
            "Every seat prompt states",
        ):
            self.assertNotIn(overly_broad, kickoff)
        panel = normalize(section(skill, "## Actuating panel"))
        self.assertIn("Decode whole-head voting responses only under the output convention bound at kickoff", panel)
        shared = section(skill, "## Shared loop rules")
        self.assertIn(
            "bind the expected response to the assignment before dispatch. "
            "[Non-verdict assignments](#freeze-kickoff-parameters) keep their own formats.",
            normalize(bullet(shared, "Assignment result:")),
        )
        self.assertIn(
            "every voting pass (including standalone review/edit) is a "
            "[whole-head voting pass](#freeze-kickoff-parameters) carrying the kickoff-bound review "
            "guidance. Inspect `base_sha..C` or the selected whole files at `C` plus the commit log since `base_sha` in both scopes.",
            normalize(bullet(shared, "Seat verdict:")),
        )

        review_mode = read(REVIEW_MODE)
        normalized_mode = normalize(review_mode)
        self.assertEqual(
            review_mode.split("\n", 1)[0], "# Consilium Review Mode",
            "the `#consilium-review-mode` cross-references need this title",
        )
        self.assertIn(
            "A **whole-head voting pass** is an initial review, inspection follow-up, rebuttal, or "
            "standalone edit-capable voting pass. Every whole-head voting pass uses Consilium's "
            "amalgamated [review rubric](review-rubric.md) by default",
            normalized_mode,
        )
        self.assertIn(
            "**Non-verdict assignments** sent to voting seats—"
            "[finding cross-review](../SKILL.md#actuating-finding-cross-review) ballots and "
            "[Actuating panel](../SKILL.md#actuating-panel) writer passes—still receive",
            normalized_mode,
        )
        for defined_once in (
            "standalone edit-capable voting pass",
            "**whole-head voting pass**",
            "**Non-verdict assignments**",
        ):
            self.assertEqual(
                normalized_mode.count(defined_once), 1,
                f"review-mode.md must define this once: {defined_once}",
            )
        guidance = normalize(section(review_mode, "## Review guidance and overrides"))
        self.assertIn(
            "On [whole-head voting passes](#consilium-review-mode), give every voting seat the exact "
            "same substantive review instructions on a given head; non-verdict assignments keep their own:",
            guidance,
        )
        self.assertIn("into every whole-head voting pass prompt", guidance)
        self.assertIn("Decode whole-head voting responses against the rubric's native JSON schema", guidance)
        self.assertIn("Non-verdict assignments validate against their own bound assignment formats.", guidance)
        freezing = normalize(section(review_mode, "## Freezing the common premise"))
        self.assertIn(
            "Deliver the identical common bytes on every [whole-head voting pass](#consilium-review-mode), "
            "keeping each seat's [reviewer binding](../SKILL.md#freeze-kickoff-parameters)",
            freezing,
        )
        self.assertIn(
            "[Non-verdict assignments](#consilium-review-mode) still receive the frozen subject and "
            "premise, but neither the review guidance bytes nor the whole-head output convention",
            freezing,
        )
        for overly_broad in (
            "into every voting seat's prompt",
            "Every Consilium voting seat uses Consilium's amalgamated",
            "Deliver the identical common bytes to every voting seat",
        ):
            self.assertNotIn(overly_broad, normalized_mode)
        closeout = normalize(section(read(ACTUATING_CLOSEOUT), "## Consilium review"))
        self.assertIn("Only whole-head voting passes receive the common bytes", closeout)
        self.assertIn("Ballots and panel writers receive the frozen subject and premise", closeout)
        for unscoped in ("give every reviewer", "Deliver the same bytes to every seat"):
            self.assertNotIn(unscoped, closeout)

    # R3-3: caller-invoked review mode still requires explicit user selection (no implicit workflow default).
    def test_caller_invoked_review_mode_requires_explicit_user_selection(self) -> None:
        authority = normalize(bullet(section(read(SKILL_MD), "## Invocation and authority"), "Explicit-only:"))
        self.assertIn("activate only on explicit user selection of Consilium", authority)
        self.assertIn("explicitly user-selected caller option invoking [review mode](references/review-mode.md)", authority)
        self.assertIn("never as an implicit default hard-wired by another workflow or skill", authority)

        review_mode = read(REVIEW_MODE)
        normalized_mode = normalize(review_mode)
        self.assertIn(
            "Any caller may run standalone review mode when the user explicitly selects Consilium "
            "(never as an implicit default hard-wired by another workflow or skill).",
            normalized_mode,
        )
        invoke = normalize(section(review_mode, "## When to invoke review mode"))
        self.assertIn(
            "Use review mode only when the user explicitly selects Consilium—directly or via an "
            "explicitly user-selected caller option",
            invoke,
        )
        self.assertIn(
            "review mode activates only on explicit user selection of Consilium (directly or through "
            "an explicitly user-selected caller option, never an implicit default hard-wired by "
            "another workflow or skill)",
            invoke,
        )
        for weakened in ("caller or user selection", "when a caller explicitly selects Consilium"):
            self.assertNotIn(weakened, normalized_mode)

    # F6 / R3-5: standalone review mode is open to any caller; the governed panel is Actuating's
    # while preserving Review Fold's admission authority and Ship's publication/observation authority.
    def test_governed_panel_is_bound_to_actuating_closeout(self) -> None:
        review_mode = read(REVIEW_MODE)
        normalized = normalize(review_mode)
        self.assertIn("Any caller may run standalone review mode when the user explicitly selects Consilium", normalized)
        invoke = normalize(section(review_mode, "## When to invoke review mode"))
        self.assertIn("**Standalone review or convergence (any caller):**", invoke)
        self.assertIn("it depends on no Actuating proof, admission, or assignment rule", invoke)
        self.assertIn("**Caller-governed panel (currently Actuating closeout only):**", invoke)
        self.assertIn(
            "Actuating drives closeout coordination—owning review-entry proof, construction "
            "assignments, and closure while obtaining [Review Fold](../../review-fold/SKILL.md) "
            "finding admission and [Ship](../../ship/SKILL.md) publication/observation so Review "
            "Fold's admission authority and Ship's publication/observation authority remain intact.",
            invoke,
        )
        self.assertNotIn("Actuating owns review-entry proof, Review Fold finding admission", normalized)
        self.assertIn("no other caller inherits them", invoke)
        panel = section(review_mode, "## Caller-governed panel composition")
        composition = normalize(panel)
        self.assertIn("Consilium's checked-in governed-panel rules are bound to one caller", composition)
        for link in (
            "(../../actuating/review-closeout.md#consilium-review)",
            "(../SKILL.md#actuating-panel)",
            "(../SKILL.md#actuating-finding-cross-review)",
            "[credit boundary](../SKILL.md#invocation-and-authority)",
        ):
            self.assertIn(link, composition, f"governed panel lost its Actuating binding: {link}")
        owners = re.findall(r"^\| \*\*([^*]+)\*\* \|", panel, flags=re.M)
        self.assertEqual(owners, ["Actuating", "Consilium"])
        actuating_row = next(line for line in panel.splitlines() if line.startswith("| **Actuating** |"))
        self.assertIn("Closeout coordination: owns review-entry proof", actuating_row)
        self.assertIn("obtaining Review Fold finding admission", actuating_row)
        self.assertIn("under Review Fold's admission authority", actuating_row)
        self.assertIn("Ship publication/observation (under Ship's publication and observation authority)", actuating_row)
        self.assertIn(
            "must first have its own panel, finding-admission, and credit contract "
            "explicitly bound in Consilium",
            composition,
        )
        self.assertIn("It never inherits the Actuating-specific rules above", composition)
        self.assertNotRegex(normalized, r"such as \[`\$actuating`\]")
        self.assertNotIn("or other structured workflows", normalized)
        authority = normalize(section(read(SKILL_MD), "## Invocation and authority"))
        self.assertIn(
            "Only an Actuating closeout explicitly bound to Consilium can use that "
            "campaign's convergence to discharge its review obligation",
            authority,
        )

    # F9: the ancestry check names which commit is the ancestor.
    def test_kickoff_states_the_ancestry_direction(self) -> None:
        kickoff = normalize(section(read(REVIEW_MODE), "## Kickoff inputs"))
        self.assertIn(
            "`head_sha` (with `base_sha` verified as its ancestor by "
            "`git merge-base --is-ancestor <base_sha> <head_sha>`)",
            kickoff,
        )
        self.assertNotIn("(verified ancestor)", kickoff)
        self.assertIn(
            "`git merge-base --is-ancestor <base_sha> <head_sha>`",
            normalize(section(read(SKILL_MD), "## Freeze kickoff parameters")),
        )

    # R5-4 / R5-7 / R5-8: no cap wording survives line wraps or capitalization, and the summary is accurate.
    def test_no_fixed_edit_round_cap(self) -> None:
        for wording in (
            "STOPPED\n(round-cap)",
            "Stopped (Round Cap)",
            "still below the\nedit cap",
            "Below the cap",
            "once the cap is\nreached",
            "Cap reached",
            "a capped\ncampaign",
            "Edit-round\ncap: 5",
            "the edit round cap applies",
            "There is no fixed edit-round cap, but the edit-round cap is 5.",
        ):
            self.assertTrue(active_cap_wording(wording), f"cap detector missed: {wording!r}")
        for allowed in (
            "Convergence has no fixed\nedit-round cap; it runs until every active seat approves.",
            "On terminal quota/cap, missing CLI/auth/model",
            "recompute capacity below; the edit capability changes",
        ):
            self.assertEqual(active_cap_wording(allowed), [], f"cap detector rejected: {allowed!r}")

        review_mode = read(REVIEW_MODE)
        for name, text in (("SKILL.md", read(SKILL_MD)), ("review-mode.md", review_mode)):
            self.assertEqual(active_cap_wording(text), [], f"removed cap wording remained in {name}")
        normalized_mode = normalize(review_mode)
        kickoff = normalize(section(review_mode, "## Kickoff inputs"))
        self.assertIn("Standalone review-only runs one parallel round", kickoff)
        self.assertIn("Only convergence offers `parallel` (default) or `serial` (opt-in)", kickoff)
        self.assertIn("Convergence has no fixed edit-round cap", kickoff)
        for owner in ("standalone-convergence", "actuating-panel", "stopping-conditions"):
            self.assertIn(f"(../SKILL.md#{owner})", kickoff)
        self.assertNotIn("until every active seat approves", kickoff)
        self.assertNotIn("until there are no open findings", normalized_mode)

    def test_actuating_panel_reviewer_binding_writer_assignments_and_decision_table(self) -> None:
        skill = read(SKILL_MD)
        kickoff = section(skill, "## Freeze kickoff parameters")
        match = re.search(r"^reviewer = \(([^)]+)\)$", kickoff, flags=re.M)
        self.assertIsNotNone(match, "verdict history needs a stable reviewer binding")
        components = match.group(1).split(", ")
        self.assertNotIn("session", components, "a fresh attempt must not change the reviewer key")
        primary = {
            "roster_slot": 1, "alternative": "primary", "transport": "/host/cli",
            "family": "Astra", "model": "same-model", "effort": "high", "session": "initial",
        }
        key = lambda b: tuple(b[c] for c in components)
        for field, other in (
            ("roster_slot", 2), ("alternative", "fallback"), ("transport", "/other/cli"),
            ("family", "other-family"), ("model", "other-model"), ("effort", "xhigh"),
        ):
            self.assertNotEqual(key(primary), key({**primary, field: other}), field)
        self.assertEqual(key(primary), key({**primary, "session": "rejoined"}))

        writer_sec = section(skill, "## Writer assignments")
        writer_rows = [
            [cell.strip() for cell in line.strip("|").split("|")]
            for line in writer_sec.splitlines() if line.startswith("|")
        ][2:]
        for states, expected in (
            (["declined", "held"], "edit access held"),
            (["held", "ready"], "eligible writer"),
            (["declined", "declined"], "writers exhausted"),
            (["held", "held"], "edit access held"),
            (["ready", "declined"], "eligible writer"),
        ):
            undeclined = "some" if any(s != "declined" for s in states) else "none"
            verified = "some" if "ready" in states else "none"
            self.assertEqual(
                [row[2] for row in writer_rows if row[0] == undeclined and row[1] == verified],
                [expected],
                str(states),
            )
        self.assertIn(
            "A decline belongs to the binding that actually received edit access for that finding.",
            normalize(writer_sec),
        )

        panel_sec = section(skill, "## Actuating panel")
        table_rows = [
            [cell.strip() for cell in line.strip("|").split("|")]
            for line in panel_sec.splitlines() if line.startswith("|")
        ]
        self.assertEqual(table_rows[0], ["Open liabilities", "Repair capacity", "Review status", "Action"])
        decisions = table_rows[2:]
        reached = set()
        repairs = {
            "eligible writer": "Assign repair",
            "edit access held": "HALTED (blocked)",
            "writers exhausted": "STOPPED (oscillation / policy-split)",
        }
        votes = {
            "missing current-key review": "Collect missing reviews",
            "all approved": "CONVERGED",
            "objection awaiting rebuttal": "Rebut",
            "unresolved after rebuttal": "STOPPED (oscillation / policy-split)",
        }
        for open_liab in ("yes", "no"):
            for capacity, repair_action in repairs.items():
                for verdict, vote_action in votes.items():
                    facts = (open_liab, capacity, verdict)
                    matches = [
                        (idx, row[3]) for idx, row in enumerate(decisions)
                        if all(row[i] in ("any", facts[i]) for i in range(3))
                    ]
                    for idx, _ in matches:
                        reached.add(idx)
                    self.assertEqual(
                        [action for _, action in matches],
                        [repair_action if open_liab == "yes" else vote_action],
                        f"ambiguous, missing, or wrong panel action for {facts}",
                    )
        self.assertEqual(len(reached), len(decisions), "unreachable panel decision")


if __name__ == "__main__":
    unittest.main()
