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
        self.assertIn(
            "only when the author reports zero remaining blockers, no inspection hold applies, "
            "and Commit step 1 left the author's tree unchanged",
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
        shared = normalize(section(skill, "## Shared loop rules"))
        self.assertIn(
            "only if the author reports zero remaining blockers, no inspection hold applies, "
            "and step 1 left the author's tree unchanged",
            shared,
        )
        self.assertIn(
            "Keep a held author—or an author whose tree step 1 modified—pending for review on `C+1`",
            shared,
        )
        self.assertIn("Review assignments are read-only.", normalize(section(skill, "## Actuating panel")))
        self.assertIn("in parallel read-only", normalize(section(skill, "## Review-only run")))

    # F3 / R3-1: standalone runs hold incomplete inspection on active seats with caller-neutral recovery.
    def test_standalone_runs_hold_incomplete_inspection(self) -> None:
        skill = read(SKILL_MD)
        shared = section(skill, "## Shared loop rules")
        hold = normalize(bullet(shared, "Complete inspection:"))
        for clause in (
            "in standalone runs, review-only included",
            "hold any `APPROVE` or `REQUEST_CHANGES` whose `overall_explanation` or session evidence "
            "shows incomplete inspection of the required scope, and preserve its findings",
            "Never add a held vote to `approved_on_head`, and while any active seat's (`active_seats`) "
            "vote is held, never report `REVIEWED (read-only)` or `CONVERGED`.",
            "If a held seat becomes `unavailable` or is substituted under "
            "[availability rules](#availability-and-degraded-quorum), retain its partial findings and "
            "hold on its original reviewer key for possible rejoin, and evaluate completion and "
            "convergence against the remaining `active_seats` (preserving degraded-quorum and fallback "
            "convergence when no verified blocker is open, subject to the unavailable-objector rule "
            "during rebuttal—an objector that drops during rebuttal inspection recovery before an "
            "explicit, unheld `APPROVE` is credited still stops as `STOPPED (oscillation / policy-split)`; "
            "incomplete inspection alone never removes a seat from quorum).",
            "Unless the commit path moved the head or a verified blocker on `C` advances an "
            "edit-authorized run to repair for `C+1`, give that active seat a caller-neutral same-key "
            "read-only follow-up (no Actuating `review-credit-admission` dependency)",
            "deliver the frozen premise unchanged, name the omission separately, resume its isolated "
            "session when read-only context and prior observations survive or pass its own prior result "
            "to a fresh isolated session within the original read boundary",
            "cover the omission and reassess its whole verdict before finishing review-only, "
            "tallying approval, or sending a `parallel` rebuttal or crediting its reply",
            "If an active seat's required inspection remains incomplete after recovery, stop as `HALTED (blocked)`",
        ):
            self.assertIn(clause, hold, f"standalone inspection hold lost: {clause}")
        self.assertNotIn("(#actuating-panel)", hold)
        self.assertIn(
            "or by the shared inspection, validation, breach, and transport recovery rules",
            normalize(bullet(shared, "One review verdict per seat per verdict key.")),
        )
        parallel = normalize(section(skill, "## Mode 1: `parallel` (default)"))
        self.assertIn("Add each `APPROVE` not held for inspection to `approved_on_head`", parallel)
        self.assertNotIn("Add each `APPROVE` to `approved_on_head`", parallel)
        rebut = parallel.split("5. **Rebut.**", 1)[1].split("6. **Write.**", 1)[0]
        self.assertIn("An explicit, unheld `APPROVE` adds it to `approved_on_head`", rebut)
        serial = normalize(section(skill, "## Mode 2: `serial` (opt-in)"))
        self.assertIn("**Clean + unheld `APPROVE`:** add `S` to `approved_on_head`", serial)
        self.assertNotIn("**Clean + `APPROVE`:**", serial)

    def test_review_mode_and_rubric_support_the_inspection_hold(self) -> None:
        review_mode = read(REVIEW_MODE)
        body = section(review_mode, "## Complete inspection")
        inspection = normalize(body)
        self.assertIn("This applies to every mode, not only to caller-governed panels", inspection)
        standalone = normalize(bullet(body, "Standalone runs (review-only, `parallel`, and `serial`):"))
        for clause in (
            "(../SKILL.md#shared-loop-rules)",
            "Hold either `APPROVE` or `REQUEST_CHANGES` on incomplete inspection",
            "block `REVIEWED (read-only)` and `CONVERGED` while any seat in `active_seats` is held",
            "caller-neutral same-key read-only follow-up (no Actuating `review-credit-admission` dependency)",
            "if a held seat becomes `unavailable` or is substituted via "
            "[availability rules](../SKILL.md#availability-and-degraded-quorum), keep its findings "
            "and hold on its original reviewer key for rejoin and evaluate completion/convergence "
            "against `active_seats`—**subject to the unavailable-objector rule during rebuttal**",
            "still stops as `STOPPED (oscillation / policy-split)`",
        ):
            self.assertIn(clause, standalone, f"review-mode standalone inspection hold lost: {clause}")
        panel = normalize(bullet(body, "Actuating panel:"))
        self.assertIn("(../SKILL.md#actuating-panel)", panel)
        self.assertIn("holds any vote while required inspection evidence is missing", panel)
        self.assertIn(
            "an active seat whose required inspection remains incomplete after recovery stops as `HALTED (blocked)`",
            inspection,
        )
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

    def test_standalone_commit_skips_inspection_recovery_on_superseded_head(self) -> None:
        inspection = normalize(section(read(REVIEW_MODE), "## Complete inspection"))
        self.assertIn(
            "If a standalone edit pass commits `C+1`, skip the follow-up on superseded `C` "
            "and review a held author as a normal pending seat on `C+1` without author-implied approval.",
            inspection,
        )
        commit = normalize(bullet(section(read(SKILL_MD), "## Shared loop rules"), "Commit path"))
        self.assertIn("Keep a held author—or an author whose tree step 1 modified—pending for review on `C+1`", commit)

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

    # F5 / R3-2: only whole-head voting pass prompts carry the rubric, frozen verdict inputs, and whole-head schema.
    def test_only_whole_head_voting_passes_carry_rubric_and_verdict_inputs(self) -> None:
        skill = read(SKILL_MD)
        kickoff = normalize(section(skill, "## Freeze kickoff parameters"))
        self.assertIn(
            "inline the exact UTF-8 bytes of Consilium's amalgamated "
            "[review rubric](references/review-rubric.md) into every whole-head voting pass prompt "
            "(initial reviews, inspection follow-ups, rebuttals, and standalone edit-capable voting passes",
            kickoff,
        )
        self.assertIn("Every whole-head voting pass prompt states `base_sha`", kickoff)
        self.assertIn("Send every whole-head voting pass the same frozen inputs", kickoff)
        self.assertIn(
            "Non-verdict assignments sent to voting seats—such as "
            "[finding cross-review](#actuating-finding-cross-review) ballots and "
            "[Actuating panel](#actuating-panel) writer passes—use their own assignment-specific "
            "instructions and response formats instead of the whole-head rubric.",
            kickoff,
        )
        for overly_broad in (
            "into every voting seat's prompt",
            "Every voting seat prompt states",
            "Every seat prompt states",
        ):
            self.assertNotIn(overly_broad, kickoff)
        panel = normalize(section(skill, "## Actuating panel"))
        self.assertIn("Decode whole-head voting responses only under the output convention bound at kickoff", panel)
        shared = normalize(section(skill, "## Shared loop rules"))
        self.assertIn(
            "Non-verdict assignments sent to voting seats (such as finding cross-review ballots and "
            "Actuating panel writer passes) use their own assignment-specific instructions and "
            "response formats instead of the whole-head rubric.",
            shared,
        )
        self.assertIn(
            "for whole-head voting (initial reviews, inspection follow-ups, rebuttals, and "
            "standalone edit-capable voting passes), every voting pass (including standalone review/edit)",
            shared,
        )

        review_mode = read(REVIEW_MODE)
        normalized_mode = normalize(review_mode)
        self.assertIn(
            "Every Consilium whole-head voting pass (initial reviews, inspection follow-ups, "
            "rebuttals, and standalone edit-capable voting passes) uses Consilium's amalgamated "
            "[review rubric](review-rubric.md) by default",
            normalized_mode,
        )
        guidance = normalize(section(review_mode, "## Review guidance and overrides"))
        self.assertIn("into every whole-head voting pass prompt", guidance)
        self.assertIn("Decode whole-head voting responses against the rubric's native JSON schema", guidance)
        self.assertIn(
            "Non-verdict assignments sent to voting seats—such as finding cross-review ballots and "
            "Actuating panel writer passes—use their own assignment-specific instructions and "
            "response formats instead of the whole-head rubric",
            guidance,
        )
        freezing = normalize(section(review_mode, "## Freezing the common premise"))
        self.assertIn(
            "Deliver the identical common bytes on every whole-head voting pass (initial reviews, "
            "inspection follow-ups, rebuttals, and standalone edit-capable voting passes)",
            freezing,
        )
        self.assertIn(
            "non-verdict dispatches to voting seats (finding cross-review ballots and Actuating "
            "panel writer passes) use their own assignment inputs and response formats instead.",
            freezing,
        )
        for overly_broad in (
            "into every voting seat's prompt",
            "Every Consilium voting seat uses Consilium's amalgamated",
            "Deliver the identical common bytes to every voting seat",
        ):
            self.assertNotIn(overly_broad, normalized_mode)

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

    def test_no_fixed_edit_round_cap(self) -> None:
        skill = read(SKILL_MD)
        review_mode = read(REVIEW_MODE)
        for forbidden in ("STOPPED (round-cap)", "Edit-round cap", "edit-round cap", "below the edit cap", "cap reached"):
            self.assertNotIn(forbidden, skill, f"removed cap wording remained in SKILL.md: {forbidden}")
        for forbidden in ("STOPPED (round-cap)", "edit-round-cap", "below the edit cap", "capped campaign"):
            self.assertNotIn(forbidden, review_mode, f"removed cap wording remained in review-mode.md: {forbidden}")
        self.assertIn(
            "Convergence has no fixed edit-round cap; it runs until there are no open findings "
            "(`CONVERGED`), no agreement on findings (`STOPPED (oscillation / policy-split)`), "
            "or a concrete blocker (`HALTED`).",
            normalize(review_mode),
        )


if __name__ == "__main__":
    unittest.main()
