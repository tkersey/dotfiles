"""Source-contract checks for Consilium's review mode and default rubric."""

from pathlib import Path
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
        shared = section(read(SKILL_MD), "## Shared loop rules")
        self.assertIn("including writer-resolved defects from every pass", normalize(bullet(shared, "Standalone findings:")))
        self.assertIn("on either `C` or `C+1`", normalize(bullet(shared, "Standalone declined edit:")))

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
        self.assertIn(
            "the full premise (including any caller-bound digests, required proof and validation "
            "evidence, and pre-review publication observation)",
            verdict_key,
        )
        self.assertIn(
            "frozen as the run's common bytes per "
            "[freezing the common premise](references/review-mode.md#freezing-the-common-premise).",
            verdict_key,
        )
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
        shared = section(read(SKILL_MD), "## Shared loop rules")
        commit = normalize(bullet(shared, "Commit path"))
        before_validation, validation = commit.split("2. Run required validation.", 1)
        validation, successor = validation.split("3. Commit `C+1`", 1)
        before_cleanup = before_validation.split("1. Discard or repair out-of-scope changes.", 1)[0]
        self.assertIn("Bind the standalone report to the exact tree at return", before_cleanup)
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
            "[commit path](../SKILL.md#shared-loop-rules)",
            "[writer assignments](../SKILL.md#writer-assignments)",
            "[`serial` pass admission](../SKILL.md#mode-2-serial-opt-in)",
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
            "in standalone runs, review-only included",
            "hold any `APPROVE` or `REQUEST_CHANGES` until the response and available session evidence "
            "establish complete inspection on the current verdict key.",
            "Treat disclosed gaps and unverified scope alike, up to the whole assignment if coverage "
            "is unknown. Preserve and check the findings before deciding on recovery, repair or a stop.",
            "Never add a held vote to `approved_on_head`, and while any active seat's (`active_seats`) "
            "vote is held, never report `REVIEWED (read-only)` or `CONVERGED`.",
            "If a held seat becomes `unavailable` or is substituted under "
            "[availability rules](#availability-and-degraded-quorum), retain its partial findings and "
            "hold on its original reviewer key for possible rejoin, and evaluate completion and "
            "convergence against the remaining `active_seats` (preserving degraded-quorum and fallback "
            "convergence when no verified blocker is open, subject to the unavailable-objector rule "
            "there). Incomplete inspection alone never removes a seat from quorum.",
            "With quorum on unchanged admitted `C`, defer outstanding recovery only for an executable repair. "
            "Give each recoverable active hold a caller-neutral same-key "
            "read-only follow-up (no Actuating `review-credit-admission` dependency)",
            "deliver the frozen premise unchanged and name the omission separately.",
            "Resume its isolated session when read-only context and prior observations survive; "
            "otherwise give a fresh isolated session its own prior result separately and have it "
            "reread the relevant frozen source, or supply those bytes inline, within the original "
            "read boundary.",
            "Before finishing review-only, tallying approval, or sending a `parallel` rebuttal or "
            "crediting its reply, require evidence that the deciding session inspected the omitted "
            "change together with the earlier evidence it affects and reassessed its whole-head verdict.",
            "If an active seat still lacks required inspection after recovery, mark recovery exhausted. "
            "In review-only, finish other due follow-ups before halting as `HALTED (blocked)`. "
            "Otherwise apply [standalone convergence](#standalone-convergence).",
        ):
            self.assertIn(clause, hold, f"standalone inspection hold lost: {clause}")
        self.assertNotIn("(#actuating-panel)", hold)
        self.assertNotIn("review-contract.md", hold, "standalone recovery must stay caller-neutral")
        self.assertIn(
            "or by the shared inspection, validation, breach, and transport recovery rules",
            normalize(bullet(shared, "One review verdict per seat per verdict key.")),
        )
        parallel = normalize(section(skill, "## Mode 1: `parallel` (default)"))
        self.assertIn(
            "Derive `approved_on_head` from current unheld approvals only",
            normalize(section(skill, "## Standalone convergence")),
        )
        self.assertNotIn("Add each `APPROVE` to `approved_on_head`", parallel)
        rebut = parallel.split("5. **Rebut.**", 1)[1].split("6. **Write.**", 1)[0]
        self.assertIn("an explicit, unheld `APPROVE` adds it to `approved_on_head`", rebut)
        serial = normalize(section(skill, "## Mode 2: `serial` (opt-in)"))
        self.assertIn("Apply [standalone convergence](#standalone-convergence)", serial)
        self.assertNotIn("**Clean + `APPROVE`:**", serial)

    def test_standalone_findings_follow_the_resulting_tree(self) -> None:
        shared = section(read(SKILL_MD), "## Shared loop rules")
        decision = normalize(bullet(shared, "Standalone findings:"))
        self.assertIn(
            "Before selecting a writer or stopping, recheck new and carried findings against "
            "the resulting tree and current premise, including after cleanup, validation or repair.",
            decision,
        )
        self.assertIn("Apply declines only to the same unresolved blocker and reviewer binding.", decision)

    def test_standalone_decisions_wait_for_all_dispatched_attempts(self) -> None:
        shared = section(read(SKILL_MD), "## Shared loop rules")
        self.assertIn(
            "In standalone runs, including on resume, wait for every dispatched attempt to exit, "
            "including rebuttals and recovery. Apply admission and breach rules and account for all "
            "results and failures before writer selection, parent worktree changes or a terminal decision. "
            "Run each edit pass alone.",
            normalize(bullet(shared, "Outstanding work:")),
        )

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
            ({missing, objection}, ["Step 2", "Next missing seat"]),
            ({spent, objection}, [split, "Inapplicable"]),
            ({objection}, ["Step 5", split]),
            ({"All active seats approved"}, ["Converge", "Converge"]),
        ):
            with self.subTest(facts=facts):
                self.assertEqual(next((row[1:] for row in rows[2:] if row[0] in facts), None), actions)
        parallel = normalize(section(skill, "## Mode 1: `parallel` (default)"))
        serial = normalize(section(skill, "## Mode 2: `serial` (opt-in)"))
        entry = parallel.split("1. **Admit `C`.**", 1)[1].split("2. **Review.**", 1)[0]
        self.assertIn("Only in standalone `parallel` convergence, go to step 4 before dispatch on every head.", entry)
        tally = parallel.split("4. **Tally.**", 1)[1].split("5. **Rebut.**", 1)[0]
        self.assertIn("[standalone convergence](#standalone-convergence)", tally)
        self.assertIn("[standalone convergence](#standalone-convergence)", serial.split("3. **Dispatch")[0])

    def test_reversal_bars_edits_but_preserves_recovery_and_quorum_on_restored_head(self) -> None:
        skill = read(SKILL_MD)
        check = normalize(bullet(section(skill, "## Shared loop rules"), "Oscillation check:"))
        self.assertIn("A reversal bars all further edits and commits in this campaign, including on resume", check)
        self.assertIn("If found after editing, restore `C` immediately", check)
        self.assertIn("standalone convergence](#standalone-convergence) with oscillation detected", check)
        self.assertNotIn("restore `C` and stop", check)
        decision = normalize(section(skill, "## Standalone convergence"))
        self.assertIn("No repair is executable after oscillation, even for a new blocker", decision)
        self.assertIn("recheck findings and apply availability and quorum rules. Use the first matching row", decision)

    def test_clean_votes_replace_only_their_own_key(self) -> None:
        decision = normalize(section(read(SKILL_MD), "## Standalone convergence"))
        for rule in (
            "In both schedules, the latest admitted vote on clean `C`, including an untouched writer's, "
            "replaces only that key's vote.",
            "Derive `approved_on_head` from current unheld approvals only",
            "a hold or `REQUEST_CHANGES` removes prior approval",
            "Only explicit unheld approval withdraws an objection.",
            "Discarded edits and edit-only denials preserve prior clean votes and holds.",
            "Without a prior vote, hold any surviving post-edit objection for evidence on clean `C`.",
        ):
            self.assertIn(rule, decision)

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
            "Resume its isolated session when read-only context and prior observations survive;",
            "otherwise give a fresh isolated session its own prior result separately",
            "have it reread the relevant frozen source, or supply those bytes inline, within the "
            "original read boundary",
            "Before finishing review-only, tallying approval, or sending a `parallel` rebuttal or "
            "crediting its reply, require evidence that the deciding session inspected the omitted "
            "change together with the earlier evidence it affects and reassessed its whole-head verdict",
            "If an active seat still lacks required inspection after recovery, mark recovery exhausted.",
        )
        for step in steps:
            self.assertIn(step, hold, f"standalone fresh-session recovery lost: {step}")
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
        shared = section(skill, "## Shared loop rules")
        commit = normalize(bullet(shared, "Commit path"))
        discard, validate, successor = (
            "1. Discard or repair out-of-scope changes.",
            "2. Run required validation.",
            "3. Commit `C+1`",
        )
        for step in (discard, validate, successor):
            self.assertIn(step, commit, f"commit path lost step: {step}")
        entry = commit.split(discard, 1)[0]
        self.assertIn("Enter only for a modified return relative to `C`", entry)
        self.assertIn("An untouched grant follows the clean return rules of its schedule", entry)
        self.assertIn("Validation repairs stay within step 2", entry)
        self.assertNotIn("every edit pass", entry)
        step_one = commit.split(discard, 1)[1].split(validate, 1)[0]
        self.assertIn(
            "If no in-scope diff remains, commit nothing and return on clean `C` as a no-change "
            "return: standalone convergence credits no approval and applies the declined-edit rule; "
            "an Actuating panel follows its no-change return. Otherwise apply the oscillation check.",
            step_one,
            "a fully discarded pass must return on `C` before validation or commit",
        )
        self.assertNotIn("C+1", step_one, "step 1 must not commit a successor")
        self.assertLess(commit.index(validate), commit.index(successor))
        declined = normalize(bullet(shared, "Standalone declined edit:"))
        self.assertIn(
            "a seat has declined a blocker once it had edit access and left it unresolved on either "
            "`C` or `C+1`, including after any discard, whether assigned or its own.",
            declined,
        )
        self.assertIn(
            "Retain the blockers and use [writer assignments](#writer-assignments) for the next dispatch or stop.",
            declined,
        )

        parallel = normalize(section(skill, "## Mode 1: `parallel` (default)"))
        commit_step = parallel.split("7. **Commit.**", 1)[1]
        self.assertIn(
            "For a clean writer return, apply the declined-edit rule and return to step 4.",
            commit_step,
        )
        self.assertNotIn("go directly to step 6", commit_step)
        self.assertIn(
            "For edits, take the commit path: loop to step 1 on `C+1` only when it commits an "
            "in-scope change; if it discards every edit back to clean `C`, credit no approval and "
            "treat the return as clean.",
            commit_step,
        )
        self.assertNotIn("take the commit path and loop to step 1 on `C+1`.", commit_step)

        serial = normalize(section(skill, "## Mode 2: `serial` (opt-in)"))
        modified = serial.split("- **Modified files:**", 1)[1].split("- **Clean + `REQUEST_CHANGES`:**", 1)[0]
        self.assertIn(
            "take the commit path (after a read-only pass this is a read-only breach instead) and "
            "continue from step 1 on `C+1` only when it commits an in-scope change.",
            modified,
        )
        self.assertIn(
            "If it discards every edit back to clean `C`, credit no approval from the discarded pass,",
            modified,
        )
        self.assertNotIn("take the commit path and continue from step 1 on `C+1` (after", serial)
        self.assertIn(
            "If `S` had edit access, apply the declined-edit rule. Select any next repair through "
            "[writer assignments](#writer-assignments).",
            serial.split("- **Clean + `REQUEST_CHANGES`:**", 1)[1],
        )

        guidance = section(read(REVIEW_MODE), "## Review guidance and overrides")
        edit_passes = normalize(bullet(guidance, "Standalone edit passes:"))
        self.assertIn("discarded-edit returns on clean `C`", edit_passes)

    def test_serial_preserves_prior_clean_verdict_and_handles_clean_approvals_with_open_blockers(self) -> None:
        skill = read(SKILL_MD)
        shared = section(skill, "## Shared loop rules")
        same_key = normalize(bullet(shared, "One review verdict per seat per verdict key."))
        self.assertIn(
            "Each action retains its own authority and limits, including "
            "[serial re-review after discard](#mode-2-serial-opt-in).",
            same_key,
        )
        serial = normalize(section(skill, "## Mode 2: `serial` (opt-in)"))
        self.assertIn("use read-only access if the edit role is held or step 4 requires a read-only re-review", serial)
        clean_approve = serial.split("- **Clean approval:**", 1)[1].split("- **Modified files:**", 1)[0]
        self.assertIn(
            "Apply the declined-edit rule immediately with edit access, even if held.",
            clean_approve,
        )
        self.assertIn(
            "Credit only an unheld vote under [standalone convergence](#standalone-convergence).",
            clean_approve,
        )
        self.assertNotIn("defers credit and decline", clean_approve)
        modified = serial.split("- **Modified files:**", 1)[1].split("- **Clean + `REQUEST_CHANGES`:**", 1)[0]
        self.assertIn("drop findings confined to discarded edits", modified)
        self.assertIn("retain only findings that still apply to clean `C`", modified)
        self.assertIn("apply the declined-edit rule to blockers still open on `C`", modified)
        self.assertIn(
            "Preserve any valid current-key verdict `S` already held on clean `C` before that writer pass;",
            modified,
        )
        self.assertIn(
            "leave `S` pending for a read-only re-review of clean `C` only if `S` lacked a prior "
            "valid current-key verdict on clean `C` and its post-edit verdict depended on discarded "
            "edits (`APPROVE`, or `REQUEST_CHANGES` whose only blockers were discarded).",
            modified,
        )
        self.assertNotIn(
            "For `APPROVE` or for `REQUEST_CHANGES` whose only blockers were discarded, `S` lacks a verdict",
            modified,
        )

    # R5-3 / R9-1: a standalone objector that drops unreplaced keeps its objection in every recovery
    # phase; an Actuating panel limits that stop to rebuttal and otherwise halts on lost quorum.
    def test_unavailable_objector_preserves_objection_through_inspection_recovery(self) -> None:
        skill = read(SKILL_MD)
        availability = section(skill, "## Availability and degraded quorum")
        rule = normalize(bullet(availability, "Unavailable objector:"))
        for clause in (
            "only a slot left unavailable after fallback with an unwithdrawn `REQUEST_CHANGES` on the same frozen premise",
            "Use the phase of that slot's loss, even on resume or another seat's rebuttal.",
            "Without quorum report `HALTED (insufficient quorum)` unless any applicable row requires "
            "`STOPPED (oscillation / policy-split)`",
        ):
            self.assertIn(clause, rule, f"unavailable-objector rule lost: {clause}")

        rows = table_rows(availability)
        self.assertEqual(rows[0], ["Objector's loss", "Panel with quorum", "Standalone without quorum", "Panel without quorum"])
        active, unresolved = "Use active votes", "unresolved after rebuttal"
        self.assertCountEqual(rows[2:], [
            ["Before rebuttal outside recovery", active, "HALTED", "HALTED"],
            ["Pre-rebuttal inspection recovery", active, "STOPPED", "HALTED"],
            ["Rebuttal or its inspection recovery", unresolved, "STOPPED", "STOPPED"],
            ["After completed rebuttal", unresolved, "HALTED", "HALTED"],
        ])

        seats = normalize(section(skill, "## Seats, state, and convergence"))
        self.assertIn(
            "means `HALTED (insufficient quorum)`, except where the "
            "[unavailable-objector rule](#availability-and-degraded-quorum) applies.",
            seats,
        )
        self.assertIn(
            "no verified `BLOCKING` finding is open (including one from a seat that later dropped or "
            "an ineligible fallback), and the selected campaign's decision permits convergence.",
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
        rebut = parallel.split("5. **Rebut.**", 1)[1].split("6. **Write.**", 1)[0]
        self.assertIn("Never silently overrule an objecting seat.", rebut)
        self.assertIn(
            "Return to step 4, including for [unavailable objectors](#availability-and-degraded-quorum) "
            "during pre-rebuttal or rebuttal inspection recovery.",
            rebut,
        )
        self.assertIn(
            "apply availability and quorum rules. Use the first matching row",
            normalize(section(skill, "## Standalone convergence")),
        )
        panel_body = section(skill, "## Actuating panel")
        panel = normalize(panel_body)
        self.assertIn("All configured assessments remain required", panel)
        self.assertIn("Open liabilities of either severity take precedence", panel)
        self.assertIn(
            "Apply the [unavailable objector table](#availability-and-degraded-quorum) before active votes. "
            "Any unresolved result sets the review status to unresolved after rebuttal.",
            panel,
        )
        self.assertIn("A maintained or ambiguous reply is unresolved, including after later loss without substitution", panel)
        self.assertIn("Preserve held and complete objections for rejoin", rule)
        actions = table_rows(panel_body)[2:]
        for phase, effect, _, _ in rows[2:]:
            status = "all approved" if effect == active else effect
            for liability in ("yes", "no"):
                with self.subTest(phase=phase, liability=liability):
                    matches = [action for opened, capacity, review, action in actions
                               if opened == liability and capacity in ("any", "eligible writer")
                               and review in ("any", status)]
                    expected = "CONVERGED" if phase.startswith(("Before", "Pre-")) else "STOPPED (oscillation / policy-split)"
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
        self.assertIn("never report `STOPPED (oscillation / policy-split)`", review_only)
        self.assertIn("Without cross-family quorum, report `HALTED (insufficient quorum)`.", review_only)
        self.assertIn("Always disclose retained verdicts, findings, and unavailable seats.", review_only)
        self.assertIn(
            "Completion requires surviving cross-family quorum and unheld complete inspections for all active seats.",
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
            "In standalone **convergence** campaigns, initialize `approved_on_head` to `{author}` "
            "(author-implied) only when a current active seat authored initial `head_sha` in this task "
            "**and** already holds matching complete-inspection evidence covering the full frozen scope "
            "(`base_sha..C` or `whole-file`) and reports zero remaining blockers with no explicit "
            "`REQUEST_CHANGES`. Otherwise preserve any explicit objection and initialize `approved_on_head = {}` "
            "(always `{}` in [review-only runs](#review-only-run)—never skip a seat on author-implied "
            "credit alone—and `{}` for any pre-existing or partially inspected commit).",
            seats,
        )
        self.assertNotIn(
            "For standalone campaigns, initialize `approved_on_head` to `{author}`",
            seats,
        )
        review_only = normalize(section(skill, "## Review-only run"))
        self.assertIn("start with `approved_on_head = {}`", review_only)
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
        rebut = parallel.split("5. **Rebut.**", 1)[1].split("6. **Write.**", 1)[0]
        self.assertIn("at most one evidence-backed rebuttal query per verdict key", rebut)
        self.assertNotIn("on unchanged `C`", rebut)

    def test_parallel_rebuttal_reassesses_verified_blockers_before_policy_split_stop(self) -> None:
        parallel = normalize(section(read(SKILL_MD), "## Mode 1: `parallel` (default)"))
        rebut = parallel.split("5. **Rebut.**", 1)[1].split("6. **Write.**", 1)[0]
        inspect_reply = (
            "Check findings from every reply, including held replies and inspection follow-ups, "
            "against the actual code and contracts before recovery or a stop."
        )
        self.assertIn(
            inspect_reply + " Keep verified defects even if the original objection was withdrawn. "
            "Only an explicit, unheld `APPROVE` adds it to `approved_on_head`. On a spent key a "
            "maintained or ambiguous objection is unresolved after rebuttal. Return to step 4",
            rebut,
        )
        self.assertIn("Select writers in step 6.", parallel.split("5. **Rebut.**")[0])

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
            "bind the expected response to the assignment before dispatch; "
            "[non-verdict assignments](#freeze-kickoff-parameters) keep their own formats.",
            normalize(bullet(shared, "Assignment result:")),
        )
        self.assertIn(
            "every voting pass (including standalone review/edit) is a "
            "[whole-head voting pass](#freeze-kickoff-parameters) carrying the kickoff-bound review "
            "guidance: it targets `base_sha..C` with the commit log since `base_sha`",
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


if __name__ == "__main__":
    unittest.main()
