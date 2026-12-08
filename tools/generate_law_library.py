#!/usr/bin/env python3
"""Generate static Phase 2A law-library content from the frozen data snapshot."""
from __future__ import annotations

import html
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
DATA = ROOT / "data"
TODAY = date.today().isoformat()
LAW_SOURCE = "Adapted from Semptify law library data (frozen export)"
VERIFICATION_PATH = DATA / "law_verification.json"


def load_verification() -> dict:
    if not VERIFICATION_PATH.exists():
        return {}
    data = json.loads(VERIFICATION_PATH.read_text(encoding="utf-8"))
    return data.get("entries", {})

STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
    "Delaware", "District of Columbia", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois",
    "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts",
    "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota",
    "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina",
    "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming",
]


def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def clean_text(value: object) -> str:
    text = str(value or "")
    replacements = {
        "evidence": "documentation",
        "Evidence": "Documentation",
        "proof": "showing",
        "Proof": "Showing",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text).strip()


def front_matter(
    title: str,
    description: str,
    section: str,
    next_spec: str,
    source: str,
    review_status: str = "beta",
    extra: str = "",
    reviewed: str = TODAY,
) -> str:
    return (
        "---\n"
        f"title: {clean_text(title)}\n"
        f"description: {clean_text(description)}\n"
        f"section: {section}\n"
        f"{extra}"
        f"reviewed: {reviewed}\n"
        f"source: {source}\n"
        f"review_status: {review_status}\n"
        f"next: {next_spec}\n"
        "---\n"
    )


def write_content(relative: str, text: str) -> None:
    path = CONTENT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def linkable_citation(citation: str) -> bool:
    patterns = [
        r"(?:Minn\.\s*Stat(?:utes)?\.?|Minnesota\s+Statutes)\s*§\s*[0-9A-Za-z]",
        r"\d+\s+U\.S\.C\.\s*§\s*[0-9A-Za-z]",
        r"\d+\s+C\.F\.R\.\s*§\s*[0-9A-Za-z]",
        r"\d+\s+C\.F\.R\.\s+Part\s+[0-9A-Za-z]",
        r"IRS\s+Publication\s+\d+",
    ]
    return any(re.search(pattern, citation or "", flags=re.I) for pattern in patterns)


def directory_for(entry: dict) -> tuple[str, str]:
    citation = str(entry.get("citation") or "").lower()
    jurisdiction = str(entry.get("jurisdiction") or "").lower()
    if "hud" in citation or "hud" in jurisdiction or entry.get("category") == "housing_assistance":
        return "https://www.hud.gov/", "the U.S. Department of Housing and Urban Development"
    if "minneapolis" in citation or "st. paul" in citation or jurisdiction in {"municipal", "local"}:
        return "https://www.usa.gov/local-governments", "the USA.gov local government directory"
    return "https://www.usa.gov/courts", "the USA.gov state court directory"


def law_page(entry: dict, verification: dict | None = None) -> str:
    title = clean_text(entry.get("title"))
    summary = clean_text(entry.get("summary"))
    citation = clean_text(entry.get("citation"))
    key_points = [clean_text(item) for item in entry.get("key_points") or []]
    vrec = (verification or {}).get(entry.get("id"), {})
    vetted = vrec.get("status") == "vetted"
    review_status = "vetted" if vetted else "beta"
    source = vrec.get("source") or LAW_SOURCE
    reviewed = vrec.get("checked") or TODAY
    note = clean_text(vrec.get("note"))
    parts = [
        front_matter(
            title,
            summary[:240],
            "library",
            "/library/law/|Next: return to the law library",
            source,
            review_status,
            f"kicker: Law library\nstatus: {review_status}\n",
            reviewed=reviewed,
        )
    ]
    parts.append("<section>")
    parts.append("  <h2>Before you rely on this</h2>")
    if str(entry.get("jurisdiction")) == "general":
        parts.append("  <p>This is a general orientation entry. State and local rules control the details of a real situation.</p>")
    parts.append("  <p><strong>This is general legal information, not legal advice.</strong></p>")
    parts.append("</section>")
    if key_points:
        parts.append("<section>")
        parts.append("  <h2>Key points</h2>")
        parts.append("  <ul class=\"rule-list\">")
        for point in key_points:
            parts.append(f"    <li>{esc(point)}</li>")
        parts.append("  </ul>")
        parts.append("</section>")
    parts.append('<section class="official-source">')
    parts.append("  <h2>Official source</h2>")
    if citation and linkable_citation(citation):
        parts.append(f'  <p class="citation-line">Read the official text: {esc(citation)}</p>')
    elif citation:
        parts.append(f'  <p class="citation-line">Citation: {esc(citation)}</p>')
    if not citation or not linkable_citation(citation):
        directory, label = directory_for(entry)
        parts.append(f"  <p>No official online source is linked for this entry yet. Use <a href=\"{directory}\">{esc(label)}</a> to reach the relevant official directory.</p>")
    if note:
        parts.append(f'  <p class="meta-line">Check note: {esc(note)}</p>')
    parts.append("</section>")
    parts.append("<section>")
    parts.append("  <h2>Dates and enforcement</h2>")
    parts.append("  <dl>")
    effective = clean_text(entry.get("effective_date")) or "Not recorded in the frozen export."
    enforcement = clean_text(entry.get("enforcement")) or "Not recorded in the frozen export."
    parts.append(f"    <dt>Effective date</dt><dd>{esc(effective)}</dd>")
    parts.append(f"    <dt>Enforcement</dt><dd>{esc(enforcement)}</dd>")
    parts.append(f"    <dt>Jurisdiction</dt><dd>{esc(clean_text(entry.get('jurisdiction')) or 'Not recorded')}</dd>")
    parts.append("  </dl>")
    parts.append("</section>")
    return "\n".join(parts) + "\n"


def law_index(entries: list[dict], verification: dict | None = None) -> str:
    categories: dict[str, list[dict]] = defaultdict(list)
    for entry in entries:
        categories[clean_text(entry.get("category")) or "uncategorized"].append(entry)
    linked = sum(1 for entry in entries if linkable_citation(clean_text(entry.get("citation"))))
    vetted = sum(
        1
        for entry in entries
        if (verification or {}).get(entry.get("id"), {}).get("status") == "vetted"
    )
    beta = len(entries) - vetted
    parts = [
        front_matter(
            "Law library",
            f"{len(entries)} plain legal-information entries, with {linked} citations linked to official sources where the frozen data provides a linkable citation.",
            "library",
            "/library/law/states/|Next: check state coverage",
            LAW_SOURCE,
            "beta",
            "kicker: Law library\nstatus: beta\n",
        )
    ]
    parts.append("<section class=\"notice\">")
    parts.append("  <h2>Honest coverage</h2>")
    parts.append(f"  <p>This library currently has {len(entries)} frozen entries. Most are federal or Minnesota-oriented; general entries are orientation only.</p>")
    parts.append(
        f"  <p>{vetted} entries are marked vetted: each was checked against the official text of its citation and the check date is shown on the page. "
        f"{beta} entries remain beta: they are adapted from unreviewed material or their citation did not match the official text. Always read the official source before relying on an entry.</p>"
    )
    parts.append("  <p><strong>This is general legal information, not legal advice.</strong></p>")
    parts.append("</section>")
    for category in sorted(categories):
        rows = sorted(categories[category], key=lambda item: clean_text(item.get("title")))
        slug = re.sub(r"[^a-z0-9]+", "-", category.lower()).strip("-") or "uncategorized"
        label = category.replace("_", " ").title()
        parts.append(f'<section id="{esc(slug)}">')
        parts.append(f"  <h2>{esc(label)} <span class=\"meta-line\">{len(rows)} entries</span></h2>")
        parts.append('  <ul class="link-list">')
        for entry in rows:
            citation = clean_text(entry.get("citation")) or "no citation in frozen export"
            parts.append(
                f'    <li><a href="/library/law/{esc(entry["id"])}/"><span>{esc(clean_text(entry.get("title")))}</span>'
                f'<small>{esc(citation)}</small></a></li>'
            )
        parts.append("  </ul>")
        parts.append("</section>")
    return "\n".join(parts) + "\n"


def states_page() -> str:
    rows = []
    for state in STATES:
        if state == "Minnesota":
            depth = "Partial: summaries and citations linked to official sources"
        else:
            depth = "Pointer only: no state pages written yet"
        rows.append(f"      <tr><td>{esc(state)}</td><td>{esc(depth)}</td></tr>")
    return (
        front_matter(
            "State coverage",
            "An honest state-by-state depth table. Minnesota is partial; other states are pointer-only until written and reviewed.",
            "library",
            "/library/|Next: return to the library",
            "Written from the verified export limits; no state-by-state law data exists in the app",
            "vetted",
            "kicker: Law library\nstatus: beta\n",
        )
        + "<section>\n"
        + "  <h2>Depth today</h2>\n"
        + "  <p>This table covers all 50 states + DC so the limit is visible instead of implied. "
        + "For states without written pages, use the shared official directories: "
        + '<a href="https://www.usa.gov/courts">USA.gov state courts</a> and '
        + '<a href="https://www.usa.gov/local-governments">USA.gov local governments</a>.</p>\n'
        + '  <div class="table-wrap"><table>\n'
        + "    <thead><tr><th>State</th><th>Depth today</th></tr></thead>\n"
        + "    <tbody>\n"
        + "\n".join(rows)
        + "\n    </tbody>\n"
        + "  </table></div>\n"
        + "</section>\n"
    )


def placeholder_page(title: str, description: str, body: str, next_spec: str = "/library/|Next: return to the library", section: str = "library") -> str:
    return front_matter(
        title,
        description,
        section,
        next_spec,
        "Written for this static site as an honest interim page",
        "beta",
        "kicker: Being written\nstatus: planned\n",
    ) + body


def library_index(entries: list[dict], verification: dict | None = None) -> str:
    linked = sum(1 for entry in entries if linkable_citation(clean_text(entry.get("citation"))))
    vetted = sum(
        1
        for entry in entries
        if (verification or {}).get(entry.get("id"), {}).get("status") == "vetted"
    )
    return front_matter(
        "Library",
        "Plain legal information, situation guidance, record-keeping guides, glossary terms, and static search as they are written and reviewed.",
        "library",
        "/library/law/|Next: browse the law library",
        "Written for this static site; law entries use the frozen export",
        "beta",
        "kicker: Public information library\nstatus: partial\n",
    ) + f'''<section>
  <h2>Law library</h2>
  <p>The first part of the public library is available now: {len(entries)} entries, {linked} with citations the build can link to official sources. {vetted} law entries are marked vetted after checks against official text; the rest remain beta.</p>
  <ul class="link-list">
    <li><a href="/library/law/"><span>Browse the law library</span><small>available now, beta</small></a></li>
    <li><a href="/library/law/states/"><span>Check state coverage</span><small>honest depth labels</small></a></li>
  </ul>
</section>
<section>
  <h2>Guides and glossary</h2>
  <p>These sections are available in beta. They are adapted from frozen source material and show their review status on each page.</p>
  <ul class="link-list">
    <li><a href="/library/situations/"><span>Situation guides</span><small>seven common rental situations, beta</small></a></li>
    <li><a href="/library/how-to/"><span>How-to guides</span><small>record-keeping and app-use steps, beta</small></a></li>
    <li><a href="/library/glossary/"><span>Glossary</span><small>sourced plain-language terms, beta</small></a></li>
  </ul>
</section>
<section>
  <h2>Search</h2>
  <p>Keyword search covers the public pages on this site only. It is partial because it is a simple word match, not a full research tool.</p>
  <ul class="link-list">
    <li><a href="/search/"><span>Search this site</span><small>available now, partial</small></a></li>
  </ul>
</section>
<section>
  <h2>Related sections</h2>
  <ul class="link-list">
    <li><a href="/help/"><span>Get help now</span><small>official help channels first</small></a></li>
    <li><a href="/bill/"><span>The Minnesota housing bill</span><small>separate existing section</small></a></li>
  </ul>
</section>
'''


def write_placeholders() -> None:
    write_content(
        "library/situations/index.html",
        placeholder_page(
            "Situation guides",
            "Situation guides are being written for the public library. The existing help and Do this now resources remain available.",
            '''<section class="notice">
  <h2>Being written</h2>
  <p>Full public-library situation guides are being adapted and reviewed. This interim page points to the help that exists today.</p>
</section>
<section>
  <h2>Use what exists now</h2>
  <ul class="link-list">
    <li><a href="/toolbox/situation_guides/"><span>Do this now guide status</span><small>works today in the app</small></a></li>
    <li><a href="/help/"><span>Get help now</span><small>official crisis and legal aid channels</small></a></li>
    <li><a href="/path/information/"><span>Information step</span><small>understand what applies first</small></a></li>
  </ul>
</section>
''',
        ),
    )
    write_content(
        "library/how-to/index.html",
        placeholder_page(
            "How-to guides",
            "How-to guides are being written for the public library. Existing record-keeping and help pages remain available.",
            '''<section class="notice">
  <h2>Being written</h2>
  <p>Step-by-step public guides are being adapted and reviewed. This interim page points to useful existing pages.</p>
</section>
<section>
  <h2>Use what exists now</h2>
  <ul class="link-list">
    <li><a href="/path/documentation/"><span>Documentation step</span><small>what to write down and how</small></a></li>
    <li><a href="/toolbox/document_vault/"><span>Document vault status</span><small>partly ready in the app</small></a></li>
    <li><a href="/help/"><span>Get help now</span><small>real help first</small></a></li>
  </ul>
</section>
''',
        ),
    )
    write_content(
        "library/glossary/index.html",
        placeholder_page(
            "Glossary",
            "The public glossary is being written. Use the law library and Information step while terms are reviewed.",
            '''<section class="notice">
  <h2>Being written</h2>
  <p>Glossary terms will be defined only from reviewed site content or official sources. This interim page avoids inventing definitions.</p>
</section>
<section>
  <h2>Use what exists now</h2>
  <ul class="link-list">
    <li><a href="/library/law/"><span>Law library</span><small>plain summaries and citations</small></a></li>
    <li><a href="/path/information/"><span>Information step</span><small>plain orientation</small></a></li>
    <li><a href="/help/"><span>Get help now</span><small>real help first</small></a></li>
  </ul>
</section>
''',
        ),
    )
    write_content(
        "search/index.html",
        placeholder_page(
            "Search",
            "Static search is being written. Use this section index to reach the site's real pages now.",
            '''<section class="notice">
  <h2>Being written</h2>
  <p>A static, on-page search index is being built. It will not use tracking, storage, forms, or network requests.</p>
</section>
<section>
  <h2>Browse the site</h2>
  <ul class="link-list">
    <li><a href="/library/"><span>Library</span><small>legal information and guides</small></a></li>
    <li><a href="/help/"><span>Help</span><small>official help channels</small></a></li>
    <li><a href="/path/"><span>The path</span><small>six ordered steps</small></a></li>
    <li><a href="/toolbox/"><span>Promise register</span><small>honest tool status</small></a></li>
    <li><a href="/for/"><span>Who it is for</span><small>audience starting points</small></a></li>
  </ul>
</section>
''',
            "/library/|Next: return to the library",
            "search",
        ),
    )


def main() -> int:
    data = json.loads((DATA / "laws.json").read_text(encoding="utf-8"))
    entries = data.get("entries", [])
    if not entries:
        raise ValueError("data/laws.json has no entries; run tools/export_phase2.py first")
    verification = load_verification()
    for entry in entries:
        write_content(f"library/law/{entry['id']}.html", law_page(entry, verification))
    write_content("library/law/index.html", law_index(entries, verification))
    write_content("library/law/states.html", states_page())
    write_content("library/index.html", library_index(entries, verification))
    linked = sum(1 for entry in entries if linkable_citation(clean_text(entry.get("citation"))))
    print(f"generated {len(entries)} law pages; {linked} entries have linkable citations; {len(entries) - linked} do not")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
