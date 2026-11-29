"""Gate 2: promise coverage, slot coverage, reachability, next steps, sitemap."""
from __future__ import annotations

import json
import re
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit

from common import html_files, load_manifest, parse_html, url_output_path


def _internal_page_links(path: Path, dist: Path, page_urls: set[str]) -> set[str]:
    info = parse_html(path)
    result = set()
    for tag, attrs in info.tags:
        if tag != "a" or attrs.get("data-app-link") == "true":
            continue
        href = attrs.get("href", "")
        if not href.startswith("/") or href.startswith("//") or href.startswith("/bill"):
            continue
        clean = urlsplit(href).path
        if not clean.endswith(".html") and clean != "/" and not clean.endswith("/"):
            clean += "/"
        if clean in page_urls:
            result.add(clean)
    return result


def run(root: Path, dist: Path) -> dict:
    failures = []
    manifest = load_manifest(dist)
    page_urls = {item["url"] for item in manifest}
    by_url = {item["url"]: item for item in manifest}
    promises_data = json.loads((root / "data" / "promises.json").read_text(encoding="utf-8"))
    promises = promises_data.get("entries", promises_data if isinstance(promises_data, list) else [])
    pillars_data = json.loads((root / "data" / "pillars.json").read_text(encoding="utf-8"))
    pillars = pillars_data.get("pillars", pillars_data if isinstance(pillars_data, list) else [])

    for entry in promises:
        expected = f"/toolbox/{entry['id']}/"
        if expected not in page_urls:
            failures.append(f"promise {entry['id']} has no built page {expected}")

    for pillar in pillars:
        url = f"/path/{pillar['id']}/"
        item = by_url.get(url)
        if not item:
            failures.append(f"pillar page missing: {url}")
            continue
        text = (dist / item["output"]).read_text(encoding="utf-8")
        for space in pillar.get("spaces", []):
            slot = space.get("slot", "")
            if slot and slot not in text:
                failures.append(f"slot {slot} does not appear on {url}")

    graph = {"/": set()}
    files_by_url = {item["url"]: dist / item["output"] for item in manifest}
    for url, path in files_by_url.items():
        graph[url] = _internal_page_links(path, dist, page_urls)
    depth = {"/": 0}
    queue = deque(["/"])
    while queue:
        current = queue.popleft()
        if depth[current] >= 3:
            continue
        for nxt in graph.get(current, set()):
            if nxt not in depth:
                depth[nxt] = depth[current] + 1
                queue.append(nxt)
    unreachable = []
    for url in sorted(page_urls):
        if url == "/404.html":
            continue  # error pages are intentionally not linked as navigation destinations
        if url not in depth:
            unreachable.append(url)
    if unreachable:
        failures.append("pages not reachable from / within 3 clicks: " + ", ".join(unreachable))

    for item in manifest:
        text = (dist / item["output"]).read_text(encoding="utf-8")
        count = text.count('class="next-step"')
        if item["url"] == "/":
            if count != 0:
                failures.append("home page must not have a next-step nav")
        elif count != 1:
            failures.append(f"{item['url']} has {count} next-step navs; exactly one required")

    sitemap = (dist / "sitemap.xml").read_text(encoding="utf-8")
    missing_sitemap = []
    for item in manifest:
        if item["url"] not in sitemap:
            missing_sitemap.append(item["url"])
    if missing_sitemap:
        failures.append("sitemap missing pages: " + ", ".join(missing_sitemap))

    help_pages = sum(1 for url in page_urls if url == "/help/" or url.startswith("/help/"))
    report = f"gate 2 coverage: {len(promises)} promises covered, {len(pillars)} pillars checked, {len(page_urls)} pages reachable/sitemap-checked, {help_pages} help pages included"
    return {"ok": not failures, "failures": failures, "report": report}
