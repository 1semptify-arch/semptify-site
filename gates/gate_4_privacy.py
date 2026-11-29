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
    for path in html_files(dist):
        rel = "/" + path.relative_to(dist).as_posix()
        info = parse_html(path)
        for tag, attrs in info.tags:
            if tag in RESOURCE_TAGS:
                for value in attrs_href_src(tag, attrs):
                    scanned_resources += 1
                    if _external(value):
                        failures.append(f"{rel}: external resource in <{tag}> {value!r}; only plain anchors may be external")
            if tag == "form" and attrs.get("action"):
                failures.append(f"{rel}: <form> has action {attrs.get('action')!r}")
    for path in sorted(list(dist.rglob("*.html")) + list(dist.rglob("*.js")) + list(dist.rglob("*.css"))):
        rel = "/" + path.relative_to(dist).as_posix()
        text = path.read_text(encoding="utf-8").lower()
        for term in BANNED_REFERENCES:
            if term in text:
                failures.append(f"{rel}: banned client-side reference {term!r} appears in output")
        for match in re.finditer(r"url\((['\"]?)(https?://[^)'\"]+)\1\)", text, re.IGNORECASE):
            failures.append(f"{rel}: external CSS url() {match.group(2)!r}")
    report = f"gate 4 privacy: {scanned_resources} resource references checked, output scanned for client-side tracking references"
    return {"ok": not failures, "failures": failures, "report": report}
