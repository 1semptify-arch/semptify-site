"""Gate 5: basic document quality and accessibility."""
from __future__ import annotations

from pathlib import Path

from common import html_files, parse_html


def run(root: Path, dist: Path) -> dict:
    failures = []
    checked = 0
    for path in html_files(dist):
        rel = "/" + path.relative_to(dist).as_posix()
        info = parse_html(path)
        checked += 1
        if info.html_attrs.get("lang") != "en":
            failures.append(f"{rel}: html lang is not en")
        h1_count = sum(1 for tag, _ in info.headings if tag == "h1")
        if h1_count != 1:
            failures.append(f"{rel}: exactly one h1 required, found {h1_count}")
        if not info.title.strip():
            failures.append(f"{rel}: missing title")
        if not any(item.strip() for item in info.meta_descriptions):
            failures.append(f"{rel}: missing meta description")
        for img in info.images:
            if "alt" not in img:
                failures.append(f"{rel}: img missing alt: {img.get('src', '')}")
        has_skip = any(tag == "a" and attrs.get("href") == "#main" for tag, attrs in info.tags)
        if not has_skip:
            failures.append(f"{rel}: skip link to #main missing")
        previous = 0
        for tag, _attrs in info.headings:
            level = int(tag[1])
            if previous and level > previous + 1:
                failures.append(f"{rel}: heading level skips from h{previous} to h{level}")
                break
            previous = level
    report = f"gate 5 basics: {checked} HTML pages checked"
    return {"ok": not failures, "failures": failures, "report": report}
