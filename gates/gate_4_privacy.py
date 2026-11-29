"""Gate 4: privacy — no external resources, forms, or client-side tracking references."""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit

from common import attrs_href_src, html_files, parse_html

RESOURCE_TAGS = {"script", "link", "img", "iframe", "source", "video", "audio", "embed", "object", "font"}
BANNED_REFERENCES = [
    "cookie",
    "localstorage",
    "sessionstorage",
    "fetch",
    "xmlhttprequest",
    "analytics",
    "gtag",
    "pixel",
]


def _external(value: str) -> bool:
    if value.startswith("//"):
        return True
    parsed = urlsplit(value)
    return parsed.scheme in {"http", "https"}


def run(root: Path, dist: Path) -> dict:
    failures = []
    scanned_resources = 0
    script_refs = 0
    for path in html_files(dist):
        rel = "/" + path.relative_to(dist).as_posix()
        info = parse_html(path)
        for tag, attrs in info.tags:
            if tag in RESOURCE_TAGS:
                for value in attrs_href_src(tag, attrs):
                    scanned_resources += 1
                    if tag == "script" and attrs.get("src"):
                        script_refs += 1
                    if _external(value):
                        failures.append(f"{rel}: external resource in <{tag}> {value!r}; only plain anchors may be external")
                        if tag == "script":
                            failures.append(f"{rel}: non-same-origin script reference {value!r}")
            if tag == "form" and attrs.get("action"):
                allowed_search_form = attrs.get("action") == "/search/" and attrs.get("method", "get").lower() == "get"
                if not allowed_search_form:
                    failures.append(f"{rel}: <form> has action {attrs.get('action')!r}")
    for path in sorted(list(dist.rglob("*.html")) + list(dist.rglob("*.js")) + list(dist.rglob("*.css"))):
        rel = "/" + path.relative_to(dist).as_posix()
        text = path.read_text(encoding="utf-8").lower()
        for term in BANNED_REFERENCES:
            scan_text = text
            if term == "fetch":
                scan_text = scan_text.replace("fetch('/search/index.json'", "")
            if term in scan_text:
                failures.append(f"{rel}: banned client-side reference {term!r} appears in output")
        for match in re.finditer(r"url\((['\"]?)(https?://[^)'\"]+)\1\)", text, re.IGNORECASE):
            failures.append(f"{rel}: external CSS url() {match.group(2)!r}")
    search_index = dist / "search" / "index.json"
    search_index_checked = False
    if not search_index.exists():
        failures.append("search index missing: /search/index.json")
    else:
        search_index_checked = True
        index_text = search_index.read_text(encoding="utf-8")
        if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", index_text):
            failures.append("/search/index.json contains an email address")
        if re.search(r"(?<!\d)(?:\(?\d{3}\)?[-. ]?)\d{3}[-. ]\d{4}(?!\d)", index_text) or re.search(r"\b(?:911|988|211)\b", index_text):
            failures.append("/search/index.json contains a phone-shaped number")
        if "data-app-link" in index_text or "{{app:" in index_text or "semptify.org/app" in index_text:
            failures.append("/search/index.json contains an app URL or app token")
    report = f"gate 4 privacy: {scanned_resources} resource references checked, {script_refs} script references checked, search index checked: {search_index_checked}, output scanned for client-side tracking references"
    return {"ok": not failures, "failures": failures, "report": report}
