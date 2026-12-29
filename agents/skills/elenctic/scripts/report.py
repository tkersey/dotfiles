#!/usr/bin/env python3
"""Render a private, offline Elenctic findings tracker; no third-party dependencies."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any
from urllib.parse import urlsplit

SCHEMA = "elenctic-report/v1"
KINDS = {"merge-blocker", "risk", "concern"}
CAMPAIGN_IDENTITY_KEYS = {
    "schema", "mode", "repo", "pr", "campaign_id", "campaign_context_id",
    "campaign_seed_thread_id", "merge_policy", "execution_mode",
    "base", "candidate", "view", "coverage", "selected_scope_coverage",
    "whole_pr_coverage", "verdict",
}
OPTIONAL_CAMPAIGN_IDENTITY_KEYS = {"campaign_policy_id"}
ANALYSIS_IDENTITY_KEYS = {
    "schema", "mode", "repo", "pr", "analysis_id", "merge_policy",
    "base", "candidate", "view",
}


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def text(value: Any, name: str, *, empty: bool = False) -> str:
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise ValueError(f"{name} must be {'a' if empty else 'a nonempty'} string")
    return value


def merge_policy(source: dict[str, Any]) -> str:
    value = source.get("merge_policy")
    if not isinstance(value, str) or value not in ("pragmatic", "pedantic"):
        raise ValueError("merge_policy must be pragmatic or pedantic")
    return value


def execution_mode(source: dict[str, Any]) -> str:
    value = source.get("execution_mode")
    if not isinstance(value, str) or value not in ("fork", "subagents"):
        raise ValueError("execution_mode must be fork or subagents")
    return value


def link(value: Any, name: str) -> str:
    value = text(value, name)
    parsed = urlsplit(value)
    if (parsed.scheme not in {"https", "http"} or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or any(ord(c) < 32 for c in value)):
        raise ValueError(f"{name} must be an absolute HTTP(S) URL without credentials")
    return value


def number_map(value: Any) -> dict[str, int]:
    """Human references are supplied, never manufactured from list positions."""
    if not isinstance(value, dict):
        raise ValueError("finding_numbers must be an object")
    numbers = {}
    for key, number in value.items():
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", key):
            raise ValueError("invalid finding-number identity")
        if type(number) is not int or not 1 <= number <= 2**53 - 1:
            raise ValueError("finding numbers must be positive safe integers")
        if number in numbers.values():
            raise ValueError("a finding number cannot identify two findings")
        numbers[key] = number
    return numbers


def sorted_sources(sources: list[dict[str, str]]) -> list[dict[str, str]]:
    return sorted(sources, key=lambda s: (s["url"], s["label"]))


def migrate_source_order(report: dict[str, Any], previous: dict[str, Any]) -> None:
    """Prove equivalence to a v1 check made before source order was normalized."""
    current = {f["id"]: f for f in report["findings"]}
    prior = previous.get("findings", [])
    if not isinstance(prior, list):
        raise ValueError("previous findings must be an array")
    seen = set()
    for old in prior:
        if not isinstance(old, dict) or not isinstance(old.get("id"), str) or old["id"] in seen:
            raise ValueError("previous findings must have distinct string IDs")
        seen.add(old["id"])
        finding = current.get(old["id"])
        if not finding or old.get("sources") == finding["sources"]:
            continue
        body = {k: v for k, v in old.items() if k not in ("number", "fingerprint", "source_order_fingerprint")}
        sources = body.get("sources")
        if not isinstance(sources, list) or not all(
                isinstance(s, dict) and isinstance(s.get("url"), str) and isinstance(s.get("label"), str)
                for s in sources):
            continue
        if digest({**body, "sources": sorted_sources(sources)}) != finding["fingerprint"]:
            continue
        # Preserve the old display order to rederive the alias even after
        # several regenerations without an intervening browser visit.
        legacy = digest(body)
        if (old.get("fingerprint") == legacy or
                (old.get("fingerprint") == finding["fingerprint"] and old.get("source_order_fingerprint") == legacy)):
            finding["sources"] = sources
            finding["source_order_fingerprint"] = legacy


def bind_number_history(report: dict[str, Any], previous: dict[str, Any], recovered: Any) -> None:
    """Recover established references before checking genuinely new assignments."""
    history = number_map(previous.get("finding_numbers", {}))
    for source in previous.get("findings", []):
        if "number" in source:
            old = number_map({source["id"]: source["number"]})
            if source["id"] in history and history[source["id"]] != source["number"]:
                raise ValueError("previous finding-number history is inconsistent")
            history.update(old)
    # Supplied history is the coordinator's explicit recovery claim, not proof
    # that an association predates this report. It still cannot rebind any ID.
    for key, number in number_map(recovered).items():
        if key in history and history[key] != number:
            raise ValueError(f"cannot renumber finding {key}")
        history[key] = number
    history = number_map(history)
    highest = max(history.values(), default=0)
    for finding in report["findings"]:
        key = finding["id"]
        if key in history:
            if "number" in finding and finding["number"] != history[key]:
                raise ValueError(f"cannot renumber finding {key}")
            finding["number"] = history[key]
        elif "number" in finding:
            if finding["number"] <= highest:
                raise ValueError("new finding numbers must follow the highest historical number")
            history[key] = finding["number"]
    report["finding_numbers"] = number_map(history)


def prepare_proposal(source: Any, *, blocking: bool) -> dict[str, Any]:
    """A proposal describes future work; its shape cannot certify an elimination."""
    if not isinstance(source, dict):
        raise ValueError("each construction group needs a proposal")
    status = source.get("status")
    if status not in ("proposed", "preserve-incumbent", "unresolved", "obstructed"):
        raise ValueError("invalid proposal status")
    if status != "proposed":
        if source.get("changes"):
            raise ValueError("an unselected construction cannot advertise code changes")
        if status == "preserve-incumbent" and blocking:
            raise ValueError("preserving the incumbent cannot discharge a retained blocker")
        return {"status": status, "reason": text(source.get("reason"), "proposal.reason")}
    proposal = {key: text(source.get(key), f"proposal.{key}") for key in (
        "mechanism", "exclusion_argument", "preserve", "migration", "retirements",
        "verification", "limits")}
    changes = source.get("changes")
    if not isinstance(changes, list) or not changes:
        raise ValueError("a proposed construction needs concrete code changes")
    proposal["status"] = status
    proposal["changes"] = []
    for change in changes:
        if not isinstance(change, dict):
            raise ValueError("each code change must be an object")
        item = {key: text(change.get(key), f"change.{key}") for key in ("path", "symbol", "change")}
        path = item["path"]
        if (path.startswith("/") or re.match(r"^[A-Za-z]:", path) or "\\" in path or ".." in path.split("/")
                or any(ord(c) < 32 for c in path)):
            raise ValueError("change.path must be a repository-relative path")
        proposal["changes"].append(item)
    return proposal


def prepare_adjudications(source: Any, report: dict[str, Any], *, complete: bool) -> list[dict[str, Any]]:
    """Keep rejected/unknown feedback without laundering it into a code finding."""
    if not isinstance(source, list):
        raise ValueError("construction needs an adjudications array")
    known = {f["id"]: f for f in report["findings"]}
    seen, covered = set(), set()
    judgments = []
    for row in source:
        if not isinstance(row, dict):
            raise ValueError("each adjudication must be an object")
        item = {key: text(row.get(key), f"adjudication.{key}") for key in (
            "id", "source", "claim", "basis", "disposition", "law_authority")}
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", item["id"]) or item["id"] in seen:
            raise ValueError("adjudication IDs must be unique opaque references")
        seen.add(item["id"])
        disposition, law = item["disposition"], item["law_authority"]
        if disposition not in ("accepted", "rejected", "follow-up", "blocked"):
            raise ValueError("invalid adjudication disposition")
        if law not in ("entailed", "strengthening", "preference", "new-requirement", "underdetermined"):
            raise ValueError("invalid law authority")
        refs = row.get("finding_ids")
        if (not isinstance(refs, list) or any(not isinstance(k, str) for k in refs)
                or len(set(refs)) != len(refs) or not set(refs) <= known.keys()):
            raise ValueError("adjudication finding_ids must reference retained findings without duplicates")
        if disposition == "accepted" and (law != "entailed" or not refs):
            raise ValueError("accepted feedback needs an entailed law and a retained finding")
        if disposition == "rejected" and refs:
            raise ValueError("rejected feedback cannot create construction pressure")
        allowed_dispositions = {
            "entailed": ("accepted", "rejected", "blocked"),
            "strengthening": ("follow-up", "rejected"),
            "new-requirement": ("follow-up", "rejected"),
            "preference": ("rejected",),
            "underdetermined": ("blocked", "rejected"),
        }[law]
        if disposition not in allowed_dispositions:
            raise ValueError("adjudication disposition contradicts law authority")
        if (law != "entailed" or disposition in ("follow-up", "blocked")) and any(
                known[k]["disposition"] == "merge-blocker" for k in refs):
            raise ValueError("optional or unresolved feedback cannot become a merge blocker")
        item["finding_ids"] = refs[:]
        if "url" in row:
            item["url"] = link(row["url"], "adjudication.url")
        covered.update(refs)
        judgments.append(item)
    if complete and covered != known.keys():
        raise ValueError("construction adjudications must account for every retained finding")
    return judgments


def prepare_resolution(raw: dict[str, Any], report: dict[str, Any], previous: dict[str, Any] | None = None) -> None:
    """Validate grouping as a lossless presentation, never as review adjudication."""
    workflow = raw.get("workflow", "comments")
    if workflow not in ("comments", "resolution", "construction"):
        raise ValueError("workflow must be comments, resolution or construction")
    report["workflow"] = workflow
    originals = {f["id"]: f for f in raw["findings"]}
    for finding in report["findings"]:
        source = originals[finding["id"]]
        if "number" in source:
            # Numbering and grouping do not change the evidence fingerprint.
            finding["number"] = number_map({finding["id"]: source["number"]})[finding["id"]]
    bind_number_history(report, previous or {}, raw.get("finding_numbers", {}))
    for finding in report["findings"]:
        if "number" not in finding and workflow != "comments":
            raise ValueError(f"{workflow} requires the original number of every finding")
    for key in ("resolution", "construction"):
        if key != workflow and raw.get(key) is not None:
            raise ValueError(f"{key} data requires explicit {key} workflow")
    if workflow == "comments":
        return
    resolution = raw.get(workflow)
    if not isinstance(resolution, dict):
        raise ValueError(f"{workflow} workflow requires a synthesis result")
    extra = {}
    if workflow == "construction":
        extra["adjudications"] = prepare_adjudications(
            resolution.get("adjudications"), report, complete=resolution.get("status") == "complete")
    if resolution.get("status") == "unavailable":
        if resolution.get("groups"):
            raise ValueError("unavailable synthesis cannot advertise complete groups")
        report[workflow] = {"status": "unavailable", "reason": text(resolution.get("reason"), f"{workflow}.reason"), **extra}
        return
    if resolution.get("status") != "complete" or not isinstance(resolution.get("groups"), list):
        raise ValueError("resolution must be complete with groups, or unavailable with a reason")
    known = {f["id"] for f in report["findings"]}
    assigned: set[str] = set()
    groups: dict[str, dict[str, Any]] = {}
    for source in resolution["groups"]:
        if not isinstance(source, dict):
            raise ValueError("each resolution group must be an object")
        group = {key: text(source.get(key), f"group.{key}")
                 for key in ("id", "title", "rationale", "objective")}
        if not re.fullmatch(r"R[1-9][0-9]{0,7}", group["id"]) or group["id"] in groups:
            raise ValueError("group IDs must be unique R1-style references")
        members = source.get("finding_ids")
        if not isinstance(members, list) or not members or any(not isinstance(k, str) for k in members):
            raise ValueError("each group needs a nonempty finding_ids array")
        if len(set(members)) != len(members) or not set(members) <= known or set(members) & assigned:
            raise ValueError("groups must reference each retained finding exactly once")
        group["finding_ids"] = members[:]
        checks = source.get("completion_checks")
        if not isinstance(checks, list):
            raise ValueError("each group needs per-finding completion_checks")
        outcomes = {}
        for check in checks:
            if not isinstance(check, dict):
                raise ValueError("completion checks must be objects")
            key = text(check.get("finding_id"), "completion.finding_id")
            if key in outcomes:
                raise ValueError("duplicate completion check")
            outcomes[key] = text(check.get("evidence"), "completion.evidence")
        if set(outcomes) != set(members):
            raise ValueError("completion checks must cover exactly this group's members")
        group["completion_checks"] = [{"finding_id": k, "evidence": outcomes[k]} for k in members]
        dependencies = source.get("depends_on", [])
        if not isinstance(dependencies, list) or any(not isinstance(k, str) for k in dependencies):
            raise ValueError("depends_on must be an array of group IDs")
        if len(set(dependencies)) != len(dependencies):
            raise ValueError("duplicate group dependency")
        group["depends_on"] = dependencies[:]
        if workflow == "construction":
            blocking = any(f["id"] in members and f["disposition"] == "merge-blocker" for f in report["findings"])
            group["proposal"] = prepare_proposal(source.get("proposal"), blocking=blocking)
        assigned.update(members)
        groups[group["id"]] = group
    if assigned != known:
        raise ValueError("resolution groups must cover every retained finding")
    remaining = {key: set(g["depends_on"]) for key, g in groups.items()}
    if any(not dependencies <= groups.keys() for dependencies in remaining.values()):
        raise ValueError("unknown resolution-group dependency")
    while remaining:
        ready = {key for key, dependencies in remaining.items() if not dependencies}
        if not ready:
            raise ValueError("resolution-group dependencies must be acyclic")
        remaining = {key: dependencies - ready for key, dependencies in remaining.items() if key not in ready}
    if workflow == "construction":
        extra["compatibility"] = text(resolution.get("compatibility"), "construction.compatibility")
    report[workflow] = {"status": "complete", "groups": list(groups.values()), **extra}


def validate_identity(raw: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    identity = raw.get("identity")
    if not isinstance(identity, dict):
        raise ValueError("identity must be the actual campaign or analysis identity object")
    identity = dict(identity)
    analysis = identity.get("schema") == "elenctic-construction-identity/v1"
    if analysis:
        if identity.get("mode") != "analysis" or raw.get("workflow") != "construction":
            raise ValueError("construction analysis identities require construction workflow")
        if set(identity) != ANALYSIS_IDENTITY_KEYS:
            raise ValueError("analysis identity must contain only its exact v1 fields")
        text(identity.get("analysis_id"), "identity.analysis_id")
    else:
        if identity.get("schema") != "elenctic-review-identity/v1" or identity.get("mode") != "campaign":
            raise ValueError("identity must be an elenctic v1 campaign or construction analysis identity")
        missing = CAMPAIGN_IDENTITY_KEYS - set(identity)
        extra = set(identity) - (CAMPAIGN_IDENTITY_KEYS | OPTIONAL_CAMPAIGN_IDENTITY_KEYS)
        if missing or extra:
            raise ValueError("campaign identity has missing or unexpected fields")

    for field in ("repo", "base", "candidate", "view"):
        text(identity.get(field), f"identity.{field}")
    if type(identity.get("pr")) is not int or identity["pr"] <= 0:
        raise ValueError("identity.pr must be a positive integer")
    if identity["view"] != "pr-head":
        raise ValueError("identity.view must be pr-head")
    merge_policy(identity)

    if not analysis:
        text(identity.get("campaign_id"), "identity.campaign_id")
        execution = execution_mode(identity)
        if identity.get("verdict") not in {"BLOCKED", "APPROVE", "INCOMPLETE"}:
            raise ValueError("invalid identity.verdict")
        for field in ("coverage", "selected_scope_coverage"):
            if identity.get(field) not in {"complete", "partial"}:
                raise ValueError(f"invalid identity.{field}")
        if identity.get("whole_pr_coverage") not in {"complete", "partial", "not-established"}:
            raise ValueError("invalid identity.whole_pr_coverage")
        # Keep v1 `coverage` conservative (NEG-000021); complete file coverage may still
        # coexist with INCOMPLETE verdict when prior-thread inventory or integration is unresolved.
        expected = "complete" if identity["whole_pr_coverage"] == "complete" else "partial"
        if identity["coverage"] != expected:
            raise ValueError("coverage must conservatively represent whole-PR coverage")
        if identity["whole_pr_coverage"] == "complete" and identity["selected_scope_coverage"] != "complete":
            raise ValueError("complete whole-PR coverage requires complete selected-scope coverage")
        for field in ("campaign_context_id", "campaign_seed_thread_id"):
            if identity[field] is not None:
                text(identity[field], f"identity.{field}")
        if "campaign_policy_id" in identity and identity["campaign_policy_id"] is not None:
            text(identity["campaign_policy_id"], "identity.campaign_policy_id")
        if identity["campaign_seed_thread_id"] is not None and identity["campaign_context_id"] is None:
            raise ValueError("a seed requires prepared campaign_context_id")
        if execution == "subagents" and identity["campaign_seed_thread_id"] is not None:
            raise ValueError("subagents cannot claim a campaign seed thread")
    return identity, analysis


def prepare(raw: Any, *, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate the presentation boundary, not the truth/admission of a review."""
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA:
        raise ValueError(f"expected schema {SCHEMA}")
    identity, analysis = validate_identity(raw)

    result: dict[str, Any] = {"schema": SCHEMA, "identity": identity}
    for field in ("title", "generated_at", "summary", "coverage_note", "report_text"):
        result[field] = text(raw.get(field), field)
    result["pr_url"] = link(raw.get("pr_url"), "pr_url")
    findings = raw.get("findings")
    if not isinstance(findings, list):
        raise ValueError("findings must be an array (empty is allowed)")
    seen = set()
    result["findings"] = []
    for index, source in enumerate(findings):
        if not isinstance(source, dict):
            raise ValueError(f"findings[{index}] must be an object")
        finding = {}
        for field in ("id", "title", "location", "detail", "required_outcome"):
            finding[field] = text(source.get(field), f"findings[{index}].{field}")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", finding["id"]):
            raise ValueError("finding IDs must be opaque ASCII identifiers, not paths or array positions")
        if finding["id"] in seen:
            raise ValueError(f"duplicate finding id: {finding['id']}")
        seen.add(finding["id"])
        finding["disposition"] = source.get("disposition")
        if finding["disposition"] not in KINDS:
            raise ValueError(f"invalid disposition for {finding['id']}")
        finding["draft"] = text(source.get("draft", ""), "draft", empty=True)
        if finding["draft"] and finding["disposition"] != "merge-blocker":
            raise ValueError("only merge blockers may contain a draft comment")
        sources = source.get("sources", [])
        if not isinstance(sources, list):
            raise ValueError("sources must be an array")
        parsed_sources = [
            {"label": text(s.get("label"), "source.label"), "url": link(s.get("url"), "source.url")}
            for s in sources if isinstance(s, dict)
        ]
        if len(parsed_sources) != len(sources):
            raise ValueError("each source must be an object")
        # Sort sources canonically so reordering links never spuriously reopens checkboxes.
        finding["sources"] = sorted_sources(parsed_sources)
        finding["fingerprint"] = digest(finding)
        result["findings"].append(finding)

    blockers = any(f["disposition"] == "merge-blocker" for f in result["findings"])
    if not analysis and blockers != (identity["verdict"] == "BLOCKED"):
        raise ValueError("BLOCKED requires a retained blocker; blockers require BLOCKED")
    if not analysis and identity["verdict"] == "APPROVE" and identity["selected_scope_coverage"] != "complete":
        raise ValueError("APPROVE requires complete selected-scope coverage")
    if not analysis and identity["verdict"] == "APPROVE" and identity["whole_pr_coverage"] == "not-established":
        raise ValueError("APPROVE requires complete evidence for at least one changed file")
    result["findings"].sort(key=lambda f: ["merge-blocker", "risk", "concern"].index(f["disposition"]))

    instance = "analysis_id" if analysis else "campaign_id"
    key = {k: identity[k] for k in ("repo", "pr", instance, "base", "candidate", "view", "merge_policy")}
    if not analysis:
        key["execution_mode"] = identity["execution_mode"]
    result["report_key"] = ("elenctic-analysis:" if analysis else "elenctic:") + digest(key)
    if previous is not None:
        if not isinstance(previous, dict) or previous.get("report_key") != result["report_key"]:
            raise ValueError("cannot reuse finding numbers from another campaign")
        migrate_source_order(result, previous)
    prepare_resolution(raw, result, previous)
    return result


def script_data(value: Any) -> str:
    return (canonical(value).replace("&", "\\u0026").replace("<", "\\u003c")
            .replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def render(raw: Any, *, previous: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    report = prepare(raw, previous=previous)
    template = (Path(__file__).resolve().parents[1] / "assets" / "report.html").read_text(encoding="utf-8")
    replacements = {
        "__REPORT_DATA__": script_data(report),
        "__REPORT_TEXT__": html.escape(report["report_text"]),
        "__REPORT_TITLE__": html.escape(report["title"]),
    }
    output = re.sub(r"__REPORT_(?:DATA|TEXT|TITLE)__", lambda m: replacements[m[0]], template)
    return output, report


def write_report(raw: Any, output: Path | None = None) -> Path:
    document = None
    if output is None:
        document, _ = render(raw)
        folder = Path(tempfile.mkdtemp(prefix="elenctic-"))
        folder.chmod(0o700)
        output = folder / "report.html"
    output = output.absolute()
    if output.suffix.lower() != ".html" or not output.parent.is_dir() or output.parent.is_symlink():
        raise ValueError("output must be an .html file in an existing private scratch directory")
    if os.name == "posix" and output.parent.stat().st_mode & 0o077:
        raise ValueError("output directory must be private (owner-only permissions)")
    if output.is_symlink():
        raise ValueError("refusing to overwrite a symlink")
    if output.exists():
        old = output.read_text(encoding="utf-8")
        match = re.search(r'<script id="report-data" type="application/json">(.*?)</script>', old, re.S)
        if not match:
            raise ValueError("output belongs to another report; choose a new private directory")
        try:
            previous = json.loads(match[1])
        except json.JSONDecodeError as error:
            raise ValueError("existing output contains unreadable report data") from error
        if not isinstance(previous, dict):
            raise ValueError("existing output report data must be a JSON object")
        document, _ = render(raw, previous=previous)
    elif document is None:
        document, _ = render(raw)
    fd, temporary = tempfile.mkstemp(prefix=".elenctic-", dir=output.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(document)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="sanitized report JSON")
    parser.add_argument("--output", type=Path, help="reuse the same campaign's report path on regeneration")
    args = parser.parse_args()
    try:
        path = write_report(json.loads(args.input.read_text(encoding="utf-8")), args.output)
    except (ValueError, OSError, TypeError) as error:
        parser.exit(2, f"elenctic report: {error}\n")
    print(canonical({"path": str(path), "url": path.as_uri(), "bytes": path.stat().st_size}))


if __name__ == "__main__":
    main()
