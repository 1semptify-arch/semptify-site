"""Gate 1: every internal href/src/anchor resolves."""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from common import attrs_href_src, html_files, is_internal_url, parse_html, split_anchor, url_output_path


def _check_external_head(url: str) -> str | None:
    try:
        req = Request(url, method="HEAD", headers={"User-Agent": "semptify-site-check/1"})
        with urlopen(req, timeout=8) as response:
            if response.status >= 400:
                return f"HTTP {response.status}"
    except Exception as exc:
        return str(exc)
    return None


def run(root: Path, dist: Path) -> dict:
    pages = html_files(dist)
    parsed = {path: parse_html(path) for path in pages}
    id_cache = {path: info.ids for path, info in parsed.items()}
    failures = []
    internal_checked = 0
    app_links = 0
    legacy_bill_links = 0
    external_anchors = 0
    external_failures = []
    do_external = "--external" in sys.argv

    for path, info in parsed.items():
        page_name = "/" if path == dist / "index.html" else "/" + path.relative_to(dist).as_posix()
        for tag, attrs in info.tags:
            values = attrs_href_src(tag, attrs)
            if not values:
                continue
            for value in values:
                if value.startswith("data:") or value.startswith("mailto:") or value.startswith("tel:"):
                    continue
                if attrs.get("data-app-link") == "true":
                    app_links += 1
                    continue
                if value.startswith("/bill"):
                    legacy_bill_links += 1
                    continue
                if is_internal_url(value):
                    internal_checked += 1
                    target_url, frag = split_anchor(value)
                    target = url_output_path(dist, target_url)
                    if not target.exists():
                        failures.append(f"{page_name}: internal {tag} link {value!r} has no built file {target.relative_to(dist)}")
                        continue
                    if frag:
                        target_info = parsed.get(target)
                        if target_info is None:
                            target_info = parse_html(target)
                            parsed[target] = target_info
                            id_cache[target] = target_info.ids
                        if frag not in id_cache[target]:
                            failures.append(f"{page_name}: anchor #{frag} in {value!r} missing from {target_url}")
                elif value.startswith("http://") or value.startswith("https://"):
                    if tag == "a":
                        external_anchors += 1
                        if do_external:
                            problem = _check_external_head(value)
                            if problem:
                                external_failures.append(f"{page_name}: external anchor {value} failed HEAD: {problem}")
                    # non-anchor external resources are gate 4's job
                elif value and not value.startswith("#"):
                    # Relative links are not used by this build; flag them because they are easy to break.
                    target = (path.parent / value.split("#", 1)[0]).resolve()
                    if not target.exists():
                        failures.append(f"{page_name}: relative link {value!r} does not resolve")

    failures.extend(external_failures)
    report = f"gate 1 links: {internal_checked} internal links checked, {app_links} app links token-counted, {legacy_bill_links} legacy /bill links, {external_anchors} external anchors skipped"
    return {"ok": not failures, "failures": failures, "report": report}
