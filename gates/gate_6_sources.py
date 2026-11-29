"""Gate 6: review metadata, official sources, and state-coverage honesty."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from common import html_files

HONEST_NO_SOURCE = "No official online source is linked for this entry yet."
STATES_SENTENCE = "This table covers all 50 states + DC so the limit is visible instead of implied."


def front_matter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    meta: dict[str, str] = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta


def dist_url(dist: Path, path: Path) -> str:
    rel = path.relative_to(dist).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def external_anchors(text: str) -> list[str]:
    return re.findall(r"<a\b[^>]*\bhref=\"(https?://[^\"]+)\"", text, flags=re.I)


def check_external(urls: list[str], root: Path) -> tuple[list[str], list[str], int]:
    results: list[str] = []
    dead: list[str] = []
    for url in urls:
        status = 0
        final_url = url
        error = ""
        for method in ("HEAD", "GET"):
            try:
                request = urllib.request.Request(
                    url,
                    method=method,
                    headers={"User-Agent": "SemptifyStaticCheck/1.0"},
                )
                with urllib.request.urlopen(request, timeout=10) as response:
                    status = response.status
                    final_url = response.geturl()
                break
            except urllib.error.HTTPError as exc:
                status = exc.code
                final_url = exc.geturl()
                error = f"HTTP {exc.code}"
                if method == "HEAD" and exc.code in {403, 404, 405, 501}:
                    continue
                break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                error = type(exc).__name__
                if method == "HEAD":
                    continue
        line = f"{status or 'ERR'} {url} -> {final_url}" + (f" ({error})" if error and not status else "")
        results.append(line)
        if status in {404, 410}:
            dead.append(line)
        time.sleep(1)
    report_dir = root / "_verify" / "external"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "external-check.txt").write_text("\n".join(results) + "\n", encoding="utf-8")
    return results, dead, len(urls)


def run(root: Path, dist: Path) -> dict:
    failures: list[str] = []
    site = json.loads((root / "site.json").read_text(encoding="utf-8"))
    allowed = {host.lower() for host in site.get("official_host_allowlist", [])}

    metadata_checked = 0
    for path in sorted((root / "content").rglob("*.html")):
        meta = front_matter(path)
        section = meta.get("section", "")
        if section.startswith("library") or section.startswith("help") or section == "search":
            metadata_checked += 1
            for key in ("reviewed", "source", "review_status"):
                if not meta.get(key):
                    failures.append(f"{path.relative_to(root)} missing required front matter {key}")

    external_count = 0
    citation_hosts: set[str] = set()
    external_urls: set[str] = set()
    law_pages = 0
    glossary_terms = 0
    for path in html_files(dist):
        url = dist_url(dist, path)
        if not (url.startswith("/library/") or url == "/library/" or url.startswith("/help/") or url == "/help/" or url == "/search/"):
            continue
        text = path.read_text(encoding="utf-8")
        if "Review status: beta - adapted from unreviewed source material; not yet checked against the official text." not in text and "Review status: vetted" not in text:
            failures.append(f"{url}: rendered page is missing the review-status line")
        if not re.search(r"Last checked: \d{4}-\d{2}-\d{2}", text):
            failures.append(f"{url}: rendered page is missing the last-checked date")
        if "Source:" not in text:
            failures.append(f"{url}: rendered page is missing the source line")
        for match in re.finditer(r"<a\b[^>]*\bhref=\"(https?://[^\"]+)\"[^>]*>", text, flags=re.I):
            if 'data-app-link="true"' in match.group(0):
                continue
            href = match.group(1)
            external_count += 1
            host = urlsplit(href).netloc.lower()
            if host not in allowed:
                failures.append(f"{url}: external link host is not allowlisted: {host}")
            else:
                external_urls.add(href)
        for href in re.findall(r"<a\b[^>]*class=\"cite\"[^>]*\bhref=\"([^\"]+)\"", text, flags=re.I):
            citation_hosts.add(urlsplit(href).netloc.lower())
        if url.startswith("/library/law/") and url not in {"/library/law/", "/library/law/states/"}:
            law_pages += 1
            if 'class="cite"' not in text and HONEST_NO_SOURCE not in text:
                failures.append(f"{url}: law page has neither a linked official citation nor the honest no-source line")
        if url == "/library/glossary/":
            blocks = re.findall(r'<article class="glossary-term".*?</article>', text, flags=re.S)
            glossary_terms = len(blocks)
            if not blocks:
                failures.append(f"{url}: glossary has no term entries")
            for block in blocks:
                term_match = re.search(r"<h3>(.*?)</h3>", block, flags=re.S)
                term = re.sub(r"<[^>]+>", "", term_match.group(1)).strip() if term_match else "(unknown term)"
                if not re.search(r'<p class="term-source">Source:\s*defined from\s*<a\b', block):
                    failures.append(f"{url}: glossary term has no source: {term}")
        without_allowed_sentence = text.replace(STATES_SENTENCE, "", 1) if url == "/library/law/states/" else text
        if re.search(r"\b(?:50\s+states|all\s+states)\b", without_allowed_sentence, flags=re.I):
            failures.append(f"{url}: unsupported numeric state-coverage claim")

    external_note = "external not run"
    if os.environ.get("SEMPTIFY_EXTERNAL_CHECK") == "1":
        results, dead, checked = check_external(sorted(external_urls), root)
        non200 = sum(1 for line in results if not line.startswith("200 "))
        external_note = f"external checked {checked}, non-200/error {non200}, dead {len(dead)}"
        failures.extend(f"external official link failed: {line}" for line in dead)

    report = (
        f"gate 6 sources: {metadata_checked} library/help/search content pages checked, "
        f"{external_count} external anchors checked against allowlist, "
        f"{law_pages} law pages checked, {glossary_terms} glossary terms checked, {len(citation_hosts)} citation hosts, {external_note}"
    )
    return {"ok": not failures, "failures": failures, "report": report}
