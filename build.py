#!/usr/bin/env python3
"""Build the static Semptify public information site.

Python 3.11 stdlib only. The build never imports the FastAPI app; data/ is a
frozen snapshot owned by this repository.
"""
from __future__ import annotations

import argparse
import html
import os
import importlib.util
import json
import re
import shutil
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from citations import link_citations

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
DATA = ROOT / "data"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
DIST = ROOT / "dist"

STATUS_LABELS = {
    "live": "Works today",
    "partial": "Partly ready",
    "planned": "Planned",
    "vision": "Long-term goal",
}
STATUS_PLAIN = {
    "live": "This works today in the separate Semptify web app.",
    "partial": "Some of this works today. The rest is still being built.",
    "planned": "This is designed or promised, but it is not built yet.",
    "vision": "This is a long-term goal. It needs funding or partners first.",
}
STATUS_RANK = {"vision": 0, "planned": 1, "partial": 2, "live": 3}
PRIMARY_NAV = [
    ("/path/", "The path", "path"),
    ("/for/", "Who it is for", "for"),
    ("/library/", "Library", "library"),
    ("/help/", "Help", "help"),
    ("/about/", "About", "about"),
    ("/support/", "Support", "support"),
]


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def parse_front_matter(text: str, source: Path) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{source}: missing front-matter opening ---")
    meta: dict[str, str] = {}
    end = None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            end = i
            break
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"{source}: bad front-matter line {i + 1}: {line!r}")
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    if end is None:
        raise ValueError(f"{source}: missing front-matter closing ---")
    body = "\n".join(lines[end + 1 :]).strip()
    return meta, body


def route_for(rel: Path) -> str:
    posix = rel.as_posix()
    if posix == "index.html":
        return "/"
    if posix == "404.html":
        return "/404.html"
    if rel.name == "index.html":
        return "/" + rel.parent.as_posix().strip("/") + "/"
    return "/" + posix[:-5].strip("/") + "/"


def output_path_for(url: str) -> Path:
    if url == "/":
        return DIST / "index.html"
    if url.endswith(".html"):
        return DIST / url.lstrip("/")
    return DIST / url.strip("/") / "index.html"


def read_pages() -> list[dict]:
    pages = []
    for path in sorted(CONTENT.rglob("*.html")):
        rel = path.relative_to(CONTENT)
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"), path)
        url = route_for(rel)
        for required in ("title", "description", "section"):
            if required not in meta or not meta[required]:
                raise ValueError(f"{path}: missing required front matter {required}")
        pages.append({
            "source": path,
            "rel": rel.as_posix(),
            "url": url,
            "output": output_path_for(url),
            "meta": meta,
            "body": body,
        })
    return pages


def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def wing_public_id(wing: str) -> str:
    return {"research": "researchers"}.get(wing or "shared", wing or "shared")


def status_badge(status: str) -> str:
    label = STATUS_LABELS.get(status, status.title())
    return f'<span class="status-badge status-{esc(status)}">{esc(label)}</span>'


def app_href(app_base: str, path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    return app_base.rstrip("/") + path


def public_route(path: str) -> str:
    if path == "/":
        return "/"
    return "/" + path.strip("/") + "/"


def today_href(app_base: str, path: str, public_routes: set[str]) -> tuple[str, bool]:
    route = public_route(path)
    if route in public_routes:
        return route, False
    return app_href(app_base, path), True


def replace_app_tokens(text: str, app_base: str) -> str:
    def href_repl(match: re.Match[str]) -> str:
        path = match.group(1)
        return f'href="{esc(app_href(app_base, path))}" data-app-link="true"'

    text = re.sub(r'href="\{\{app:([^}]+)\}\}"', href_repl, text)
    return re.sub(r"\{\{app:([^}]+)\}\}", lambda m: esc(app_href(app_base, m.group(1))), text)


def primary_nav_html(page: dict) -> str:
    section = page["meta"].get("section", "")
    url = page["url"]
    parts = []
    for href, label, key in PRIMARY_NAV:
        current = ""
        if section == key or section.startswith(key + "/") or (key == "about" and section in {"about", "policy", "contact"}) or (key == "support" and section == "support"):
            current = ' aria-current="page"'
        elif key == "help" and section == "help":
            current = ' aria-current="page"'
        elif url == href:
            current = ' aria-current="page"'
        parts.append(f'<a href="{href}"{current}>{esc(label)}</a>')
    return "\n      ".join(parts)


def breadcrumb_html(page: dict) -> str:
    url = page["url"]
    title = page["meta"]["title"]
    if url == "/":
        return '<nav class="breadcrumb" aria-label="Breadcrumb"><span aria-current="page">Home</span></nav>'
    pieces = ['<nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a>']
    parts = [p for p in url.strip("/").split("/") if p]
    if len(parts) > 1:
        parent_label = {"path": "The path", "for": "Who it is for", "toolbox": "Toolbox", "library": "Library", "help": "Help", "search": "Search"}.get(parts[0])
        if parent_label:
            pieces.append(f'<a href="/{parts[0]}/">{esc(parent_label)}</a>')
    if parts and parts[0] == "library" and len(parts) > 2:
        section_labels = {"law": "Law library", "situations": "Situation guides", "how-to": "How-to guides", "glossary": "Glossary"}
        section_label = section_labels.get(parts[1])
        if section_label:
            pieces.append(f'<a href="/library/{parts[1]}/">{esc(section_label)}</a>')
    pieces.append(f'<span aria-current="page">{esc(title)}</span></nav>')
    return "".join(pieces)


def details_nav(label: str, items: list[tuple[str, str, bool]]) -> str:
    rows = []
    for href, text, current in items:
        attr = ' aria-current="page"' if current else ""
        rows.append(f'<a href="{href}"{attr}>{esc(text)}</a>')
    return f'<details><summary>{esc(label)}</summary><nav>{"".join(rows)}</nav></details>'


def contextbar_html(page: dict, site: dict, pillars: list[dict], promises: list[dict]) -> str:
    if page["url"] == "/":
        return ""
    section = page["meta"].get("section", "")
    crumbs = breadcrumb_html(page)
    inline: list[str] = []
    overflow = ""
    if section == "path":
        ordered = sorted(pillars, key=lambda p: int(p.get("number", 0)))
        items = [(f"/path/{p['id']}/", f"{p['number']}. {p['label']}", page["meta"].get("pillar") == p["id"]) for p in ordered]
        current_id = page["meta"].get("pillar", "")
        current = next((p for p in ordered if p["id"] == current_id), None)
        if current:
            inline.append(f'<span class="step-current">Step {esc(current["number"])} of 6</span>')
            idx = ordered.index(current)
            if idx > 0:
                p = ordered[idx - 1]
                inline.append(f'<a href="/path/{p["id"]}/">Previous: {esc(p["label"])}</a>')
            if idx + 1 < len(ordered):
                p = ordered[idx + 1]
                inline.append(f'<a href="/path/{p["id"]}/">Next: {esc(p["label"])}</a>')
        else:
            inline.extend(f'<a href="{href}">{esc(label)}</a>' for href, label, _ in items[:3])
        overflow = details_nav("All six steps", items)
    elif section == "for":
        wing_id = page["meta"].get("wing", "")
        wing = next((w for w in site.get("wings", []) if w["id"] == wing_id), None)
        if wing:
            labels = {p["id"]: p["label"] for p in pillars}
            for pid in wing.get("key_pillars", [])[:3]:
                inline.append(f'<a href="/path/{pid}/">{esc(labels.get(pid, pid.title()))}</a>')
        overflow = details_nav("All audiences", [(f'/for/{w["id"]}/', w["label"], w["id"] == wing_id) for w in site.get("wings", [])])
    elif section == "toolbox":
        inline.append('<a href="/toolbox/">All promises</a>')
        slot = page["meta"].get("slot", "")
        pillar_id = ""
        if slot.startswith("p") and len(slot) >= 3:
            num = slot[1:3].lstrip("0")
            pillar_id = next((p["id"] for p in pillars if p.get("number") == num), "")
        if pillar_id:
            inline.append(f'<a href="/path/{pillar_id}/">Pillar</a>')
        wing = wing_public_id(page["meta"].get("wing", ""))
        if wing in {w["id"] for w in site.get("wings", [])}:
            inline.append(f'<a href="/for/{wing}/">Audience</a>')
        overflow = details_nav("Statuses", [(f"/toolbox/#status-{s}", STATUS_LABELS[s], False) for s in ("live", "partial", "planned", "vision")])
    elif section in {"policy", "about", "contact"}:
        inline.extend(['<a href="/promises/">Promises</a>', '<a href="/privacy/">Privacy</a>', '<a href="/contact/">Contact</a>'])
    elif section == "help" or section.startswith("help/"):
        inline.extend(['<a href="/help/emergency/">Emergency</a>', '<a href="/help/legal-help/">Legal help</a>', '<a href="/help/records/">Records</a>'])
        overflow = details_nav("Help topics", [
            ("/help/", "Help home", page["url"] == "/help/"),
            ("/help/emergency/", "Emergency", page["url"] == "/help/emergency/"),
            ("/help/legal-help/", "Legal help", page["url"] == "/help/legal-help/"),
            ("/help/court/", "Court", page["url"] == "/help/court/"),
            ("/help/records/", "Records", page["url"] == "/help/records/"),
            ("/help/talking-to-your-landlord/", "Talking to your landlord", page["url"] == "/help/talking-to-your-landlord/"),
            ("/help/faq/", "FAQ", page["url"] == "/help/faq/"),
            ("/help/contact/", "Contact", page["url"] == "/help/contact/"),
        ])
    elif section == "library" or section.startswith("library/"):
        inline.extend(['<a href="/library/law/">Law library</a>', '<a href="/library/situations/">Situations</a>', '<a href="/library/how-to/">How-to guides</a>'])
        overflow = details_nav("Library sections", [
            ("/library/law/", "Law library", page["url"] == "/library/law/"),
            ("/library/law/states/", "State coverage", page["url"] == "/library/law/states/"),
            ("/library/situations/", "Situation guides", page["url"] == "/library/situations/"),
            ("/library/how-to/", "How-to guides", page["url"] == "/library/how-to/"),
            ("/library/glossary/", "Glossary", page["url"] == "/library/glossary/"),
            ("/search/", "Search", page["url"] == "/search/"),
        ])
    elif section == "support":
        inline.extend(['<a href="/about/">About</a>', '<a href="/volunteer/">Volunteer</a>', '<a href="/contact/">Contact</a>'])
    inline = inline[:3]
    actions = "".join(inline) + overflow
    return f'<div class="contextbar"><div class="contextbar-inner">{crumbs}<div class="context-actions">{actions}</div></div></div>'


def next_step_html(page: dict) -> str:
    raw = page["meta"].get("next", "")
    if not raw:
        return ""
    if "|" in raw:
        href, label = raw.split("|", 1)
    else:
        href, label = raw, "Next step"
    return f'<nav class="next-step" aria-label="Next step"><a href="{esc(href.strip())}"><span>{esc(label.strip())}</span><span aria-hidden="true">→</span></a></nav>'


def entries_by_slot(promises: list[dict]) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for entry in promises:
        result.setdefault(entry.get("slot", ""), []).append(entry)
    return result


def render_pillar_generated(page: dict, pillars: list[dict], promises: list[dict], app_base: str, public_routes: set[str]) -> str:
    pid = page["meta"].get("pillar", "")
    pillar = next((p for p in pillars if p.get("id") == pid), None)
    if not pillar:
        return ""
    by_slot = entries_by_slot(promises)
    parts = ['<section><h2>The spaces inside this step</h2>']
    for space in pillar.get("spaces", []):
        entries = by_slot.get(space.get("slot", ""), [])
        if entries:
            status = min((e.get("status", "planned") for e in entries), key=lambda s: STATUS_RANK.get(s, 1))
        else:
            status = "planned"
        parts.append('<section class="space-item">')
        parts.append(f'<h3>{esc(space.get("name"))}</h3>')
        parts.append(f'<p>{esc(space.get("purpose"))}</p>')
        parts.append(f'<p class="meta-line">{status_badge(status)} <span class="slot-id">{esc(space.get("slot"))}</span></p>')
        if entries:
            parts.append('<ul class="rule-list">')
            for entry in entries:
                app_link = ""
                today_path = entry.get("today_path", "")
                if entry.get("status") == "live" and today_path.startswith("/"):
                    href, is_app = today_href(app_base, today_path, public_routes)
                    label = "Open in the app" if is_app else "Open on this site"
                    app_attr = ' data-app-link="true"' if is_app else ""
                    app_link = f' <a href="{esc(href)}"{app_attr}>{label}</a>'
                parts.append(
                    f'<li><a href="/toolbox/{esc(entry["id"])}/"><strong>{esc(entry["name"])}</strong></a> '
                    f'{status_badge(entry.get("status", "planned"))}<br><span class="meta-line">{esc(entry.get("purpose"))}</span><br>{app_link}</li>'
                )
            parts.append('</ul>')
        else:
            parts.append('<p class="notice">Nothing is built in this space yet. This page stays linked so the promise is visible and cannot become a dead end.</p>')
        parts.append('</section>')
    parts.append('</section>')
    return "\n".join(parts)


def render_toolbox_index(promises: list[dict]) -> str:
    parts = []
    for status in ("live", "partial", "planned", "vision"):
        entries = [e for e in promises if e.get("status") == status]
        parts.append(f'<section id="status-{status}"><h2>{esc(STATUS_LABELS[status])}</h2>')
        parts.append(f'<p class="meta-line">{esc(STATUS_PLAIN[status])}</p>')
        parts.append('<ul class="link-list">')
        for entry in sorted(entries, key=lambda e: e.get("name", "")):
            parts.append(f'<li><a href="/toolbox/{esc(entry["id"])}/"><span>{esc(entry["name"])}</span><small>{esc(entry.get("wing", "shared"))}</small></a></li>')
        parts.append('</ul></section>')
    return "\n".join(parts)


def render_toolbox_entry(page: dict, promises: list[dict], pillars: list[dict], app_base: str, public_routes: set[str]) -> str:
    entry_id = page["meta"].get("entry", "")
    entry = next((e for e in promises if e.get("id") == entry_id), None)
    if not entry:
        return ""
    status = entry.get("status", "planned")
    slot = entry.get("slot", "")
    wing = wing_public_id(entry.get("wing", ""))
    pillar_link = ""
    pillar = None
    if slot.startswith("p") and len(slot) >= 3:
        number = slot[1:3].lstrip("0")
        pillar = next((p for p in pillars if p.get("number") == number), None)
        if pillar:
            pillar_link = f'<a href="/path/{pillar["id"]}/">{esc(pillar["label"])}</a>'
    today_path = entry.get("today_path", "")
    onward_href = ""
    if today_path.startswith("/"):
        href, is_app = today_href(app_base, today_path, public_routes)
        onward_href = href
        label = "Open in the app" if is_app else "Open on this site"
        app_attr = ' data-app-link="true"' if is_app else ""
        onward = f'<p><a class="app-link" href="{esc(href)}"{app_attr}>{label}</a></p>'
    elif today_path.startswith("http"):
        onward = f'<p><a class="app-link" href="{esc(today_path)}">Open the official source</a></p>'
    elif pillar:
        onward = f'<p><a class="app-link" href="/path/{pillar["id"]}/">Go to {esc(pillar["label"])}</a></p>'
    else:
        onward = '<p><a class="app-link" href="/help/">Go to help</a></p>'
    note = f'<p><strong>Honesty note:</strong> {esc(entry["note"])}</p>' if entry.get("note") else ""
    site_read_links = {
        "glossary": ("/library/glossary/", "Read it here"),
        "situation_guides": ("/library/situations/", "Read it on this site"),
        "site_search": ("/search/", "Read it here"),
    }
    site_read = ""
    if entry_id in site_read_links:
        href, label = site_read_links[entry_id]
        if public_route(href) != public_route(onward_href):
            site_read = f'<p><a class="secondary-link" href="{esc(href)}">{esc(label)}</a></p>'
    valid_wings = {"renters", "providers", "advocates", "legal", "researchers", "classroom", "developers", "supporters"}
    if wing in valid_wings:
        audience = f'<a href="/for/{esc(wing)}/">{esc(wing.replace("-", " ").title())}</a>'
    elif entry.get("wing") == "bill":
        audience = '<a href="/bill/">The Minnesota housing bill</a>'
    else:
        audience = "Shared across audiences"
    return f'''
<section>
  <h2>Status in plain words</h2>
  <p>{status_badge(status)} {esc(STATUS_PLAIN.get(status, ""))}</p>
  <dl>
    <dt>Promise</dt><dd>{esc(entry.get("purpose"))}</dd>
    <dt>What exists today</dt><dd>{esc(entry.get("today"))}</dd>
    <dt>Pillar</dt><dd>{pillar_link or "Shared across the path"}</dd>
    <dt>Audience</dt><dd>{audience}</dd>
    <dt>Slot</dt><dd><span class="slot-id">{esc(slot or "not assigned")}</span></dd>
    <dt>Data level</dt><dd>{esc(entry.get("level"))}</dd>
  </dl>
  {note}
</section>
<section>
  <h2>What is promised</h2>
  <p>Semptify promises to build or maintain this capability within the limits shown above. This register page is the standing public record of that promise.</p>
  {onward}
  {site_read}
</section>
'''


def render_wing_generated(page: dict, site: dict, pillars: list[dict], promises: list[dict], app_base: str) -> str:
    wing_id = page["meta"].get("wing", "")
    wing = next((w for w in site.get("wings", []) if w["id"] == wing_id), None)
    if not wing:
        return ""
    entries = [e for e in promises if wing_public_id(e.get("wing", "")) == wing_id]
    labels = {p["id"]: p for p in pillars}
    portal_cfg = site.get("portal_paths", {}).get(wing_id, {})
    portal_path = portal_cfg.get("path", "/toolbox")
    portal_label = portal_cfg.get("label") or f"Open the {wing['label']} portal"
    if portal_cfg.get("todo_confirm"):
        portal_note = "Portal path is a placeholder pending confirmation in the app."
    else:
        portal_note = "Opens the separate Semptify web app."
    parts = [f'''<section class="portal-panel">
<h2>Portal</h2>
<p>The working tools for this audience live in the separate Semptify web app. This site only points the way.</p>
<p><a class="app-link" href="{esc(app_href(app_base, portal_path))}" data-app-link="true">{esc(portal_label)}</a></p>
<p class="meta-line">{esc(portal_note)}</p>
</section>''']
    parts.append('<section><h2>The steps that matter most here</h2><ul class="link-list">')
    for pid in wing.get("key_pillars", []):
        p = labels.get(pid)
        if p:
            parts.append(f'<li><a href="/path/{pid}/"><span>{esc(p["label"])}</span><small>{esc(p.get("question", ""))}</small></a></li>')
    parts.append('</ul></section>')
    parts.append('<section><h2>Promises tagged to this audience</h2>')
    if entries:
        parts.append('<ul class="link-list">')
        for entry in sorted(entries, key=lambda e: e.get("name", "")):
            parts.append(f'<li><a href="/toolbox/{esc(entry["id"])}/"><span>{esc(entry["name"])}</span><small>{esc(STATUS_LABELS.get(entry.get("status"), ""))}</small></a></li>')
        parts.append('</ul>')
    else:
        parts.append('<p class="notice">No tool is tagged only for this audience yet. The shared path and toolbox still apply.</p>')
    parts.append('</section>')
    return "\n".join(parts)


def render_path_index(pillars: list[dict]) -> str:
    parts = ['<section><h2>The six steps</h2>']
    for p in sorted(pillars, key=lambda item: int(item.get("number", 0))):
        parts.append(f'<a class="pillar-door" href="/path/{esc(p["id"])}/"><strong><span class="pillar-number">{esc(p["number"])}</span>{esc(p["label"])}</strong><small>{esc(p.get("question", ""))} — {esc(p.get("blurb", ""))}</small></a>')
    parts.append('</section>')
    return "\n".join(parts)


def render_for_index(site: dict) -> str:
    parts = ['<section><h2>Choose the closest fit</h2>']
    for w in site.get("wings", []):
        parts.append(f'<a class="wing-door" href="/for/{esc(w["id"])}/"><strong>{esc(w["label"])}</strong><small>What this audience gets, which steps matter most, and where the portal is.</small></a>')
    parts.append('</section>')
    return "\n".join(parts)


def augment_content(page: dict, site: dict, pillars: list[dict], promises: list[dict], app_base: str, public_routes: set[str]) -> str:
    body = page["body"]
    section = page["meta"].get("section", "")
    generated = ""
    if section == "path" and page["meta"].get("pillar"):
        generated = render_pillar_generated(page, pillars, promises, app_base, public_routes)
    elif page["url"] == "/path/":
        generated = render_path_index(pillars)
    elif page["url"] == "/for/":
        generated = render_for_index(site)
    elif section == "for" and page["meta"].get("wing"):
        generated = render_wing_generated(page, site, pillars, promises, app_base)
    elif page["url"] == "/toolbox/":
        generated = render_toolbox_index(promises)
    elif section == "toolbox" and page["meta"].get("entry"):
        generated = render_toolbox_entry(page, promises, pillars, app_base, public_routes)
    if generated:
        return body + "\n" + generated
    return body


def render_search_directory(pages: list[dict]) -> str:
    by_url = {page["url"]: page for page in pages}

    def direct_children(prefix: str) -> list[str]:
        return sorted(
            url for url in by_url
            if url.startswith(prefix) and url != prefix and len(url.strip("/").split("/")) == 2
        )

    groups = [
        ("Library", ["/library/", "/library/law/", "/library/law/states/", "/library/situations/", "/library/how-to/", "/library/glossary/"]),
        ("Help", ["/help/"] + direct_children("/help/")),
        ("The path", ["/path/"] + direct_children("/path/")),
        ("Who it is for", ["/for/"] + direct_children("/for/")),
        ("Promise register", ["/toolbox/"]),
    ]
    parts = ['<section class="search-directory"><h2>Directory</h2><p>Use these section links when you do not want to search.</p>']
    for label, urls in groups:
        rows = []
        for url in urls:
            page = by_url.get(url)
            if not page:
                continue
            rows.append(
                f'<li><a href="{esc(url)}"><span>{esc(page["meta"]["title"])}</span>'
                f'<small>{esc(page["meta"]["description"][:90])}</small></a></li>'
            )
        if rows:
            parts.append(f'<h3>{esc(label)}</h3>')
            parts.append('<ul class="link-list">' + "".join(rows) + "</ul>")
    parts.append('</section>')
    return "\n".join(parts)


def rendered_plain_text(html_text: str) -> str:
    match = re.search(r"<main\b.*?</main>", html_text, flags=re.S | re.I)
    text = match.group(0) if match else html_text
    text = re.sub(r"<script\b.*?</script>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<style\b.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def search_safe_text(text: str) -> str:
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", " ", text)
    text = re.sub(r"(?<!\d)(?:\(?\d{3}\)?[-. ]?)\d{3}[-. ]\d{4}(?!\d)", " ", text)
    text = re.sub(r"\b(?:911|988|211)\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def review_block_html(page: dict) -> str:
    meta = page["meta"]
    section = meta.get("section", "")
    if not (section.startswith("library") or section.startswith("help") or section == "search"):
        return ""
    status = meta.get("review_status", "beta")
    if status == "vetted":
        status_line = "Review status: vetted - checked against the source listed below."
    else:
        status_line = "Review status: beta - adapted from unreviewed source material; not yet checked against the official text."
    reviewed = meta.get("reviewed", "not recorded")
    source = meta.get("source", "not recorded")
    return (
        '<aside class="review-block" aria-label="Review status">'
        f'<p><strong>{esc(status_line)}</strong></p>'
        f'<p>Last checked: {esc(reviewed)}</p>'
        f'<p>Source: {esc(source)}</p>'
        '</aside>'
    )


def render_page(page: dict, site: dict, pillars: list[dict], promises: list[dict], template: str, search_directory: str = "", public_routes: set[str] | None = None) -> str:
    meta = page["meta"]
    app_base = site.get("app_base", "https://semptify.org/app")
    content = augment_content(page, site, pillars, promises, app_base, public_routes or set())
    content = content.replace("{{search_directory}}", search_directory)
    content = replace_app_tokens(content, app_base)
    section = meta.get("section", "")
    if section.startswith("library") or section.startswith("help"):
        content, _, _ = link_citations(content)
    wing = meta.get("wing", "")
    body_class = f"section-{section}" + (f" wing-{wing}" if wing else "")
    kicker = meta.get("kicker", section.replace("-", " ").title())
    rendered = template
    replacements = {
        "title": esc(meta.get("title")),
        "description": esc(meta.get("description")),
        "body_class": esc(body_class),
        "kicker": esc(kicker),
        "primary_nav": primary_nav_html(page),
        "contextbar": contextbar_html(page, site, pillars, promises),
        "content": content,
        "review_block": review_block_html(page),
        "next_step": next_step_html(page),
    }
    for key, value in replacements.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def build() -> list[dict]:
    site = load_json(ROOT / "site.json", {})
    pillars_data = load_json(DATA / "pillars.json", {"pillars": []})
    pillars = pillars_data.get("pillars", pillars_data if isinstance(pillars_data, list) else [])
    promises_data = load_json(DATA / "promises.json", {"entries": []})
    promises = promises_data.get("entries", promises_data if isinstance(promises_data, list) else [])
    template = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    pages = read_pages()
    public_routes = {page["url"] for page in pages}
    search_directory = render_search_directory(pages)
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    if STATIC.exists():
        shutil.copytree(STATIC, DIST / "assets")
    manifest = []
    search_entries = []
    for page in pages:
        html_text = render_page(page, site, pillars, promises, template, search_directory, public_routes)
        page["output"].parent.mkdir(parents=True, exist_ok=True)
        page["output"].write_text(html_text, encoding="utf-8")
        noindex = page["meta"].get("noindex", "").lower() in {"1", "true", "yes"}
        if page["url"] not in {"/404.html", "/search/"} and not noindex:
            search_entries.append({
                "title": page["meta"]["title"],
                "url": page["url"],
                "section": page["meta"]["section"],
                "description": search_safe_text(page["meta"]["description"])[:160],
                "text": search_safe_text(rendered_plain_text(html_text))[:600],
            })
        manifest.append({
            "url": page["url"],
            "source": page["rel"],
            "output": str(page["output"].relative_to(DIST)),
            "title": page["meta"]["title"],
            "description": page["meta"]["description"],
            "section": page["meta"]["section"],
            "pillar": page["meta"].get("pillar", ""),
            "wing": page["meta"].get("wing", ""),
            "slot": page["meta"].get("slot", ""),
            "entry": page["meta"].get("entry", ""),
            "status": page["meta"].get("status", ""),
        })
    (DIST / "build-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (DIST / "search").mkdir(parents=True, exist_ok=True)
    search_payload = {
        "generated": "build",
        "entries": sorted(search_entries, key=lambda item: (item["section"], item["title"])),
    }
    (DIST / "search" / "index.json").write_text(json.dumps(search_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    base_url = site.get("site_url", "https://semptify.org").rstrip("/")
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for item in sorted(manifest, key=lambda x: x["url"]):
        sitemap.append(f'  <url><loc>{esc(base_url + item["url"])}</loc></url>')
    sitemap.append('</urlset>')
    (DIST / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: https://semptify.org/sitemap.xml\n", encoding="utf-8")
    return manifest


def run_check() -> int:
    if not DIST.exists():
        print("dist/ does not exist. Run python build.py first.")
        return 2
    failures: list[str] = []
    reports: list[str] = []
    gates_dir = str(ROOT / "gates")
    if gates_dir not in sys.path:
        sys.path.insert(0, gates_dir)
    for gate_path in sorted((ROOT / "gates").glob("gate_*.py")):
        spec = importlib.util.spec_from_file_location(gate_path.stem, gate_path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        try:
            result = module.run(ROOT, DIST)
        except Exception as exc:
            result = {"ok": False, "failures": [f"gate crashed: {exc}"], "report": f"{gate_path.name} crashed"}
        reports.append(str(result.get("report", gate_path.name)))
        if not result.get("ok"):
            failures.extend(f"{gate_path.name}: {item}" for item in result.get("failures", ["failed"]))
    for line in reports:
        print(line)
    if failures:
        print("\nFAILURES")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("\nALL GATES PASS")
    return 0


def serve() -> int:
    if not DIST.exists():
        build()
    handler = partial(SimpleHTTPRequestHandler, directory=str(DIST))
    server = ThreadingHTTPServer(("127.0.0.1", 8810), handler)
    print("Serving dist/ at http://127.0.0.1:8810")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Semptify static information site")
    parser.add_argument("--check", action="store_true", help="run gates against dist/")
    parser.add_argument("--serve", action="store_true", help="serve dist/ on 127.0.0.1:8810")
    parser.add_argument("--external", action="store_true", help="with --check, GET/HEAD-check allowlisted official links")
    args = parser.parse_args()
    if args.check:
        if args.external:
            os.environ["SEMPTIFY_EXTERNAL_CHECK"] = "1"
        else:
            os.environ.pop("SEMPTIFY_EXTERNAL_CHECK", None)
        return run_check()
    if args.serve:
        return serve()
    manifest = build()
    print(f"Built {len(manifest)} pages into dist/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
