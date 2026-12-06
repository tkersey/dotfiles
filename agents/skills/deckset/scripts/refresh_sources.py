#!/usr/bin/env -S uv run --no-project python
"""Refresh Deckset docs and gist examples with cache fallback.

Also generates a small Deckset markdown cheatsheet (`references/deckset-cheatsheet.md`)
intended for LLM consumption.

Features:
- GitHub auth (avoids rate limits): set `GH_TOKEN` or `GITHUB_TOKEN`
- Conditional requests: uses ETag/Last-Modified from ignored local
  `references/refresh-metadata.json`
- Optional TTL: `--max-age-sec N` skips network refresh when the last refresh is recent
- Avoids leaving `__pycache__` artifacts in skill directories
"""

from __future__ import annotations

import sys

# Avoid leaving __pycache__ artifacts in skill directories.
sys.dont_write_bytecode = True

import argparse
import html
import json
import os
import re
import shutil
import tempfile
import uuid
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DOCS_URL = "https://docs.deckset.com/markdownDocumentation.html"
DEFAULT_GIST_ID = "69c36bcf40e23f7ef5c82a9c63983a13"

DOCS_CACHE_FILENAME = "deckset-markdownDocumentation.html"
CHEATSHEET_FILENAME = "deckset-cheatsheet.md"
METADATA_FILENAME = "refresh-metadata.json"

USER_AGENT = "deckset-skill-refresh/1.1"
GITHUB_ACCEPT = "application/vnd.github+json"
GITHUB_TOKEN_ENV_VARS = ("GH_TOKEN", "GITHUB_TOKEN")
GITHUB_API_HOST = "api.github.com"
ALLOWED_GIST_RAW_HOSTS = frozenset({"gist.githubusercontent.com"})


@dataclass
class FetchResult:
    source: str
    message: str
    ok: bool


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_json_dict(path: Path) -> dict[str, Any]:
    try:
        if not path.exists():
            return {}
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def parse_iso_datetime(value: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:  # noqa: BLE001
        return None


def within_max_age(prior: dict[str, Any], max_age_sec: int) -> bool:
    if max_age_sec <= 0:
        return False
    refreshed_at = prior.get("refreshed_at")
    if not isinstance(refreshed_at, str):
        return False
    prior_dt = parse_iso_datetime(refreshed_at)
    if prior_dt is None:
        return False
    age = (
        datetime.now(timezone.utc) - prior_dt.astimezone(timezone.utc)
    ).total_seconds()
    return 0 <= age <= max_age_sec


def header_get(headers: dict[str, str], name: str) -> str | None:
    needle = name.lower()
    for k, v in headers.items():
        if k.lower() == needle:
            return v
    return None


def url_origin(url: str) -> tuple[str, str, int]:
    parsed = urllib.parse.urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise ValueError(f"unsupported URL scheme: {parsed.scheme!r}")
    if not parsed.hostname:
        raise ValueError(f"URL missing host: {url!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URL credentials in userinfo are not allowed")
    port = parsed.port if parsed.port is not None else (443 if scheme == "https" else 80)
    return scheme, parsed.hostname.lower(), port


def validate_gist_raw_url(raw_url: str) -> str:
    scheme, host, port = url_origin(raw_url)
    if scheme != "https" or host not in ALLOWED_GIST_RAW_HOSTS or port != 443:
        raise ValueError(f"disallowed gist raw_url origin: {raw_url!r}")
    return raw_url


def _strip_auth_headers(req: urllib.request.Request) -> None:
    for mapping in (req.headers, req.unredirected_hdrs):
        for key in [k for k in mapping if k.lower() == "authorization"]:
            del mapping[key]


class _OriginScopedRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old_origin = url_origin(req.full_url)
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        new_origin = url_origin(resolved)
        if old_origin[0] == "https" and new_origin[0] != "https":
            raise ValueError(f"refused HTTPS downgrade redirect to {resolved!r}")
        redirected = super().redirect_request(req, fp, code, msg, headers, resolved)
        if redirected is not None and new_origin != old_origin:
            _strip_auth_headers(redirected)
        return redirected


def http_get(
    url: str, timeout_sec: int, headers: dict[str, str]
) -> tuple[int, bytes, dict[str, str]]:
    scheme, host, port = url_origin(url)
    if any(k.lower() == "authorization" for k in headers):
        if scheme != "https" or host != GITHUB_API_HOST or port != 443:
            raise ValueError(f"refused to send Authorization header to {url!r}")
    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(_OriginScopedRedirectHandler())
    try:
        with opener.open(req, timeout=timeout_sec) as resp:  # nosec B310
            status = int(getattr(resp, "status", 200))
            body = resp.read()
            resp_headers = {k: v for k, v in resp.headers.items()}
            return status, body, resp_headers
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            resp_headers = {k: v for k, v in exc.headers.items()}
            return 304, b"", resp_headers
        raise


def sanitize_filename(name: str) -> str:
    base = name.strip().replace("\\", "/").split("/")[-1]
    base = re.sub(r"[^A-Za-z0-9._-]", "-", base)
    return base or "example.md"


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{uuid.uuid4().hex}")
    try:
        tmp_path.write_bytes(data)
        os.replace(tmp_path, path)
    finally:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:  # noqa: BLE001
            pass


def atomic_write_if_changed(path: Path, data: bytes) -> bool:
    if path.exists() and path.read_bytes() == data:
        return False
    atomic_write(path, data)
    return True


def nonempty_file(path: Path) -> bool:
    return path.exists() and path.is_file() and path.stat().st_size > 0


def has_examples_cache(examples_dir: Path, gist_id: str) -> bool:
    if examples_dir.is_symlink() or not examples_dir.is_dir():
        return False
    index = load_json_dict(examples_dir / "_gist-index.json")
    names = index.get("files")
    if index.get("gist_id") != gist_id or not isinstance(names, list) or not names:
        return False
    if not all(isinstance(name, str) and safe_example_name(name) for name in names):
        return False
    # A legacy manifest may name two aliases of one file, or alias itself.
    # Require the recorded spellings to exist as actual directory entries.
    try:
        entries = {path.name for path in examples_dir.iterdir()}
    except OSError:
        return False
    return (
        len(names) == len(set(names))
        and (set(names) | {"_gist-index.json"}).issubset(entries)
        and all((examples_dir / name).is_file() and not (examples_dir / name).is_symlink()
                for name in names)
    )


def safe_example_name(name: str) -> bool:
    return name not in {"", ".", "..", "_gist-index.json"} and sanitize_filename(name) == name


def _owned_example_names(examples_dir: Path) -> set[str]:
    prior_index = load_json_dict(examples_dir / "_gist-index.json")
    prior_files = prior_index.get("files")
    if isinstance(prior_files, list) and all(
        isinstance(name, str) and safe_example_name(name) for name in prior_files
    ):
        return set(prior_files) | {"_gist-index.json"}
    return set()


def publish_examples(
    examples_dir: Path, files: dict[str, bytes], index: dict[str, Any], errors: list[str]
) -> None:
    """Publish a complete fetched bundle; roll back a failed directory install.

    The two renames are not crash-atomic. Never delete an unowned entry
    (directory, symlink, or regular file outside the prior manifest).
    """
    if examples_dir.is_symlink() or (examples_dir.exists() and (
        not examples_dir.is_dir()
        or any(not p.is_file() or p.is_symlink() for p in examples_dir.iterdir())
    )):
        raise RuntimeError("examples cache contains unmanaged entries")
    if examples_dir.is_dir():
        existing_names = {p.name for p in examples_dir.iterdir()}
        unmanaged = existing_names - _owned_example_names(examples_dir)
        if unmanaged:
            raise RuntimeError(
                f"examples cache contains unmanaged entries: {', '.join(sorted(unmanaged))}"
            )
    index_data = json.dumps(index, indent=2).encode("utf-8")
    index_path = examples_dir / "_gist-index.json"
    if (examples_dir.is_dir()
        and {p.name for p in examples_dir.iterdir()} == set(files) | {"_gist-index.json"}
        and same_json_ignoring_keys(index_path, index_data, {"refreshed_at"})
        and all((examples_dir / name).read_bytes() == data for name, data in files.items())):
        return

    examples_dir.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=f".{examples_dir.name}.stage-", dir=examples_dir.parent))
    backup = examples_dir.with_name(f".{examples_dir.name}.backup-{uuid.uuid4().hex}")
    moved_old = False
    try:
        # Reserve the manifest first; the filesystem, not string normalization,
        # decides whether two names alias. Fail before touching the live cache.
        with (staged / "_gist-index.json").open("xb") as handle:
            handle.write(index_data)
        for name, data in files.items():
            with (staged / name).open("xb") as handle:
                handle.write(data)
        if examples_dir.exists():
            os.replace(examples_dir, backup)
            moved_old = True
        try:
            os.replace(staged, examples_dir)
        except OSError:
            if moved_old:
                os.replace(backup, examples_dir)
            raise
    finally:
        if staged.exists():
            try:
                shutil.rmtree(staged)
            except OSError as exc:
                errors.append(f"unused examples staging cleanup failed at {staged}: {exc}")
    if moved_old:
        try:
            shutil.rmtree(backup)
        except OSError as exc:
            errors.append(f"published examples; old backup cleanup failed at {backup}: {exc}")


def get_github_token() -> str | None:
    for key in GITHUB_TOKEN_ENV_VARS:
        value = os.environ.get(key)
        if value:
            return value
    return None


def same_json_ignoring_keys(path: Path, data: bytes, keys: set[str]) -> bool:
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
        generated = json.loads(data.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return False
    if not isinstance(existing, dict) or not isinstance(generated, dict):
        return False
    for key in keys:
        existing.pop(key, None)
        generated.pop(key, None)
    return existing == generated


def make_headers(
    *,
    accept: str | None = None,
    token: str | None = None,
    conditional: dict[str, str] | None = None,
) -> dict[str, str]:
    headers: dict[str, str] = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if conditional:
        headers.update(conditional)
    return headers


def fetch_docs(
    docs_url: str,
    docs_path: Path,
    timeout_sec: int,
    errors: list[str],
    prior: dict[str, Any],
    max_age_sec: int,
) -> tuple[FetchResult, dict[str, Any]]:
    meta: dict[str, Any] = {
        "http_status": None,
        "etag": prior.get("docs_etag")
        if isinstance(prior.get("docs_etag"), str)
        else None,
        "last_modified": (
            prior.get("docs_last_modified")
            if isinstance(prior.get("docs_last_modified"), str)
            else None
        ),
    }

    if within_max_age(prior, max_age_sec) and nonempty_file(docs_path):
        return (
            FetchResult(
                source="cache_ttl",
                message=f"skipped docs fetch (max_age_sec={max_age_sec})",
                ok=True,
            ),
            meta,
        )

    conditional: dict[str, str] = {}
    if nonempty_file(docs_path) and isinstance(meta["etag"], str):
        conditional["If-None-Match"] = meta["etag"]
    if nonempty_file(docs_path) and isinstance(meta["last_modified"], str):
        conditional["If-Modified-Since"] = meta["last_modified"]

    try:
        status, body, hdrs = http_get(
            docs_url, timeout_sec, make_headers(conditional=conditional)
        )
        meta["http_status"] = status
        validators = {
            "etag": header_get(hdrs, "ETag"),
            "last_modified": header_get(hdrs, "Last-Modified"),
        }

        if status == 304:
            if nonempty_file(docs_path):
                meta.update({key: value or meta[key] for key, value in validators.items()})
                return (
                    FetchResult(
                        source="cache_not_modified",
                        message="docs not modified (304)",
                        ok=True,
                    ),
                    meta,
                )
            errors.append("docs returned 304 but cache is missing")
            return FetchResult(
                source="none", message="docs unavailable", ok=False
            ), meta

        if status < 200 or status >= 300:
            raise RuntimeError(f"unexpected status {status} for {docs_url}")
        if not body:
            raise RuntimeError(f"empty response body for {docs_url}")

        atomic_write_if_changed(docs_path, body)
        meta.update(validators)
        return FetchResult(
            source="network", message=f"fetched {docs_url}", ok=True
        ), meta
    except Exception as exc:  # noqa: BLE001
        meta["http_status"] = None
        if nonempty_file(docs_path):
            errors.append(f"docs network fetch failed, used cache: {exc}")
            return FetchResult(
                source="cache_fallback", message="used cached docs", ok=True
            ), meta
        errors.append(f"docs fetch failed with no cache: {exc}")
        return FetchResult(source="none", message="docs unavailable", ok=False), meta


def fetch_gist_examples(
    gist_id: str,
    examples_dir: Path,
    timeout_sec: int,
    errors: list[str],
    prior: dict[str, Any],
    max_age_sec: int,
    github_token: str | None,
) -> tuple[FetchResult, dict[str, Any]]:
    api_url = f"https://api.github.com/gists/{gist_id}"
    meta: dict[str, Any] = {
        "http_status": None,
        "etag": prior.get("gist_etag")
        if isinstance(prior.get("gist_etag"), str)
        else None,
        "last_modified": (
            prior.get("gist_last_modified")
            if isinstance(prior.get("gist_last_modified"), str)
            else None
        ),
    }

    cache_valid = has_examples_cache(examples_dir, gist_id)
    if not cache_valid:
        meta["etag"] = meta["last_modified"] = None
    if within_max_age(prior, max_age_sec) and cache_valid:
        return (
            FetchResult(
                source="cache_ttl",
                message=f"skipped gist fetch (max_age_sec={max_age_sec})",
                ok=True,
            ),
            meta,
        )

    conditional: dict[str, str] = {}
    if isinstance(meta["etag"], str):
        conditional["If-None-Match"] = meta["etag"]
    if isinstance(meta["last_modified"], str):
        conditional["If-Modified-Since"] = meta["last_modified"]

    try:
        status, body, hdrs = http_get(
            api_url,
            timeout_sec,
            make_headers(
                accept=GITHUB_ACCEPT, token=github_token, conditional=conditional
            ),
        )
        meta["http_status"] = status
        validators = {
            "etag": header_get(hdrs, "ETag"),
            "last_modified": header_get(hdrs, "Last-Modified"),
        }

        if status == 304:
            if has_examples_cache(examples_dir, gist_id):
                meta.update({key: value or meta[key] for key, value in validators.items()})
                return (
                    FetchResult(
                        source="cache_not_modified",
                        message="gist not modified (304)",
                        ok=True,
                    ),
                    meta,
                )
            errors.append("gist returned 304 but examples cache is missing")
            return (
                FetchResult(
                    source="none", message="gist examples unavailable", ok=False
                ),
                meta,
            )

        if status < 200 or status >= 300:
            raise RuntimeError(f"unexpected status {status} for {api_url}")
        if not body:
            raise RuntimeError(f"empty response body for {api_url}")

        payload = json.loads(body.decode("utf-8"))
        files = payload.get("files", {})
        if not isinstance(files, dict) or not files:
            raise RuntimeError("gist files list missing or empty")

        pending: dict[str, bytes] = {}
        raw_headers = make_headers()

        for file_info in files.values():
            if not isinstance(file_info, dict):
                raise RuntimeError("invalid gist file entry")
            original_name = file_info.get("filename")
            if not isinstance(original_name, str) or not original_name.strip():
                raise RuntimeError("invalid gist filename")
            filename = sanitize_filename(original_name)
            if not safe_example_name(filename) or filename in pending:
                raise RuntimeError(f"invalid or duplicate gist filename: {filename}")

            truncated = file_info.get("truncated") is True
            content = file_info.get("content")
            if isinstance(content, str) and not truncated:
                data = content.encode("utf-8")
            else:
                raw_url = file_info.get("raw_url")
                if not isinstance(raw_url, str) or not raw_url:
                    raise RuntimeError(f"gist file has no content or raw URL: {filename}")
                validate_gist_raw_url(raw_url)
                raw_status, raw_body, _ = http_get(raw_url, timeout_sec, raw_headers)
                if raw_status < 200 or raw_status >= 300:
                    raise RuntimeError(f"unexpected status {raw_status} for {raw_url}")
                if not raw_body:
                    raise RuntimeError(f"empty response body for {raw_url}")
                data = raw_body

            pending[filename] = data

        index_payload = {
            "gist_id": gist_id,
            "refreshed_at": now_utc(),
            "files": sorted(pending),
            "source": api_url,
        }
        publish_examples(examples_dir, pending, index_payload, errors)
        meta.update(validators)
        return FetchResult(
            source="network", message=f"fetched gist {gist_id}", ok=True
        ), meta
    except Exception as exc:  # noqa: BLE001
        meta["http_status"] = None
        if has_examples_cache(examples_dir, gist_id):
            errors.append(f"gist network fetch failed, used cache: {exc}")
            return (
                FetchResult(
                    source="cache_fallback",
                    message="used cached gist examples",
                    ok=True,
                ),
                meta,
            )
        errors.append(f"gist fetch failed with no cache: {exc}")
        return (
            FetchResult(source="none", message="gist examples unavailable", ok=False),
            meta,
        )


def extract_code_lines_from_html(html_text: str) -> list[str]:
    code_tag_re = re.compile(r"<code[^>]*>(.*?)</code>", re.IGNORECASE | re.DOTALL)
    strip_tags_re = re.compile(r"<[^>]+>")
    candidates: list[str] = []

    for raw in code_tag_re.findall(html_text):
        text = html.unescape(raw)
        text = strip_tags_re.sub("", text)
        text = text.replace("\r\n", "\n")
        for line in text.split("\n"):
            line = line.strip()
            if line:
                candidates.append(line)

    seen: set[str] = set()
    out: list[str] = []
    for line in candidates:
        if line not in seen:
            seen.add(line)
            out.append(line)
    return out


def build_cheatsheet(docs_url: str, generated_at: str, docs_path: Path | None) -> str:
    docs_lines: list[str] = []
    if docs_path and nonempty_file(docs_path):
        try:
            docs_text = docs_path.read_text(encoding="utf-8", errors="replace")
            docs_lines = extract_code_lines_from_html(docs_text)
        except Exception:  # noqa: BLE001
            docs_lines = []

    def pick(prefix: str, fallback: str) -> str:
        for line in docs_lines:
            if line.startswith(prefix):
                return line
        return fallback

    theme_line = pick("theme:", "theme: Fira")
    footer_line = pick("footer:", "footer: Your footer goes here")
    slidenumbers_line = pick("slidenumbers:", "slidenumbers: true")
    autoscale_line = pick("autoscale:", "autoscale: true")
    background_image_line = pick("background-image:", "background-image: image.jpg")
    build_lists_line = pick("build-lists:", "build-lists: notFirst")
    fit_header_line = pick("fit-header:", "fit-header: #, ##")
    paragraphs_notes_line = pick(
        "paragraphs-as-presenter-notes:", "paragraphs-as-presenter-notes: true"
    )
    slide_transition_line = pick("slide-transition:", "slide-transition: fade(0.3)")

    per_text = pick("[.text:", "[.text: alignment(center)]")
    per_bg = pick("[.background-color:", "[.background-color: #FF0000]")
    per_build = pick("[.build-lists:", "[.build-lists: true]")
    per_footer = pick("[.footer:", "[.footer: A different footer]")
    per_presenter_notes = pick(
        "[.presenter-notes:",
        "[.presenter-notes: #333333, alignment(left), text-scale(0.9), Helvetica]",
    )
    per_slide_transition = pick("[.slide-transition:", "[.slide-transition: false]")
    code_highlight = pick("[.code-highlight:", "[.code-highlight: 2, 6-8]")

    lines: list[str] = [
        f"<!-- Generated by scripts/refresh_sources.py; generated_at={generated_at}; docs_url={docs_url} -->",
        "# Deckset Cheatsheet (for LLMs)",
        "",
        "Prefer this file over the HTML docs cache when authoring Deckset markdown.",
        "",
        "## Core",
        "- Slide separator: `---`",
        "- Presenter notes: prefix paragraphs with `^`",
        "",
        "## Global metadata (top of file, no blank lines between commands)",
        "```md",
        theme_line,
        footer_line,
        slidenumbers_line,
        autoscale_line,
        "```",
        "",
        "## Common global commands",
        "```md",
        background_image_line,
        build_lists_line,
        fit_header_line,
        paragraphs_notes_line,
        slide_transition_line,
        "```",
        "",
        "## Per-slide commands",
        "```md",
        per_text,
        per_bg,
        per_build,
        per_footer,
        per_presenter_notes,
        per_slide_transition,
        code_highlight,
        "```",
        "",
        "## Columns",
        "```md",
        "[.column]",
        "Left",
        "[.column]",
        "Right",
        "[.end-columns]",
        "```",
        "",
        "## [fit] titles",
        "```md",
        "# [fit] Title that must fit",
        "```",
        "",
        "## Gotchas",
        "- Global commands must be the first lines; no blank lines between them.",
        "- If you enable `paragraphs-as-presenter-notes: true`, normal paragraphs disappear from slides.",
        "- Always close columns with `[.end-columns]`.",
        "",
    ]
    return "\n".join(lines)


def same_cheatsheet_ignoring_generated_at(existing: str, generated: str) -> bool:
    pattern = re.compile(r"generated_at=[^;]+;")
    return pattern.sub("generated_at=<ignored>;", existing, count=1) == pattern.sub(
        "generated_at=<ignored>;", generated, count=1
    )


def write_cheatsheet(
    cheatsheet_path: Path, docs_url: str, docs_path: Path, errors: list[str]
) -> FetchResult:
    try:
        content = build_cheatsheet(
            docs_url=docs_url,
            generated_at=now_utc(),
            docs_path=docs_path if nonempty_file(docs_path) else None,
        )
        if nonempty_file(cheatsheet_path):
            existing = cheatsheet_path.read_text(encoding="utf-8", errors="replace")
            if same_cheatsheet_ignoring_generated_at(existing, content):
                return FetchResult(
                    source="cache_not_modified",
                    message="cheatsheet not modified",
                    ok=True,
                )
        atomic_write_if_changed(cheatsheet_path, content.encode("utf-8"))
        return FetchResult(source="generated", message="generated cheatsheet", ok=True)
    except Exception as exc:  # noqa: BLE001
        if nonempty_file(cheatsheet_path):
            errors.append(f"cheatsheet generation failed, used cache: {exc}")
            return FetchResult(
                source="cache_fallback", message="used cached cheatsheet", ok=True
            )
        errors.append(f"cheatsheet generation failed with no cache: {exc}")
        return FetchResult(source="none", message="cheatsheet unavailable", ok=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Refresh Deckset docs and gist examples used by the deckset skill."
    )
    parser.add_argument("--docs-url", default=DEFAULT_DOCS_URL)
    parser.add_argument("--gist-id", default=DEFAULT_GIST_ID)
    parser.add_argument("--timeout-sec", type=int, default=20)
    parser.add_argument(
        "--max-age-sec",
        type=int,
        default=0,
        help="Skip network refresh if refreshed_at is within this many seconds.",
    )
    parser.add_argument("--refs-dir", default=None)
    return parser.parse_args()


def metadata_changed(prior: dict[str, Any], summary: dict[str, Any]) -> bool:
    transient_keys = {
        "refreshed_at",
        "docs_source",
        "gist_source",
        "cheatsheet_source",
        "used_cache_fallback",
        "docs_http_status",
        "gist_http_status",
        "errors",
    }
    prior_material = dict(prior)
    summary_material = dict(summary)
    for key in transient_keys:
        prior_material.pop(key, None)
        summary_material.pop(key, None)
    return prior_material != summary_material


def main() -> int:
    args = parse_args()
    skill_dir = Path(__file__).resolve().parents[1]
    refs_dir = (
        Path(args.refs_dir).resolve() if args.refs_dir else skill_dir / "references"
    )

    docs_path = refs_dir / DOCS_CACHE_FILENAME
    cheatsheet_path = refs_dir / CHEATSHEET_FILENAME
    examples_dir = refs_dir / "examples"
    metadata_path = refs_dir / METADATA_FILENAME

    prior = load_json_dict(metadata_path)
    errors: list[str] = []
    github_token = get_github_token()

    docs_result, docs_meta = fetch_docs(
        args.docs_url, docs_path, args.timeout_sec, errors, prior, args.max_age_sec
    )
    gist_result, gist_meta = fetch_gist_examples(
        args.gist_id,
        examples_dir,
        args.timeout_sec,
        errors,
        prior,
        args.max_age_sec,
        github_token,
    )
    cheatsheet_result = write_cheatsheet(
        cheatsheet_path, args.docs_url, docs_path, errors
    )

    used_cache_fallback = (
        docs_result.source == "cache_fallback" or gist_result.source == "cache_fallback"
    )

    summary: dict[str, Any] = {
        "refreshed_at": now_utc(),
        "docs_url": args.docs_url,
        "gist_id": args.gist_id,
        "docs_source": docs_result.source,
        "gist_source": gist_result.source,
        "cheatsheet_source": cheatsheet_result.source,
        "used_cache_fallback": used_cache_fallback,
        "max_age_sec": args.max_age_sec,
        "docs_http_status": docs_meta.get("http_status"),
        "gist_http_status": gist_meta.get("http_status"),
        "docs_etag": docs_meta.get("etag"),
        "docs_last_modified": docs_meta.get("last_modified"),
        "gist_etag": gist_meta.get("etag"),
        "gist_last_modified": gist_meta.get("last_modified"),
        "errors": errors,
    }

    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    if metadata_changed(prior, summary):
        atomic_write(metadata_path, json.dumps(summary, indent=2).encode("utf-8"))

    print(
        json.dumps(
            {
                "docs_source": docs_result.source,
                "gist_source": gist_result.source,
                "cheatsheet_source": cheatsheet_result.source,
                "used_cache_fallback": used_cache_fallback,
                "metadata": str(metadata_path),
                "cheatsheet": str(cheatsheet_path),
            }
        )
    )

    ok = docs_result.ok and gist_result.ok and cheatsheet_result.ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
