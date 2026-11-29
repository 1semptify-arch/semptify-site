#!/usr/bin/env python3
"""Generate Phase 2B situation, how-to, and glossary content from frozen snapshots."""
from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

from library_editorial import GROUP_A_GUIDES, GLOSSARY_TERMS

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
DATA = ROOT / "data"
TODAY = date.today().isoformat()

SITUATION_SOURCE = "Adapted from Semptify situation guide data (frozen export)"
HOWTO_SOURCE = "Adapted from Semptify app how-to guide data (frozen export)"

RELATED_LAWS = {
    "eviction": ["eviction_notice_general", "minnesota_lockouts_self_help", "minnesota_constructive_eviction"],
    "repairs": ["habitability_general", "minnesota_warranty_of_habitability", "minnesota_condemnation_unfit_housing"],
    "deposit": ["security_deposit_general", "landlord_tenant_security_minnesota"],
    "retaliation": ["retaliation_general", "retaliation_protections_accountability"],
    "entry": ["entry_access_general", "landlord_tenant_security_minnesota"],
    "harassment": [],
    "rent": ["rent_increase_general", "minnesota_rent_receipt", "minneapolis_rent_control_and_just_cause"],
}

INTRO_OVERRIDES = {
    "eviction": "An eviction notice is a document with dates and deadlines. It does not decide the outcome by itself. The first tasks are to keep the notice, understand the deadline, and ask an official help channel to look at it.",
    "repairs": "A repair problem is easier to explain when the record shows what was broken, when it was reported, and what happened next. Start that record while the details are fresh.",
    "deposit": "A deposit dispute usually depends on records: the condition of the home, the move-out dates, and whether the landlord sent a required statement. Gather the records while they are easy to find.",
    "retaliation": "A retaliation concern often depends on sequence: what the tenant did, what the landlord did afterward, and when each thing happened. A careful dated record helps explain that sequence.",
    "entry": "Landlord entry rules can come from the lease and from state or local law. Each unannounced or disputed entry is a fact worth recording the same day.",
    "harassment": "Safety comes first. After immediate safety is handled, a dated record of each incident can help a tenant advocate, lawyer, or official office understand what has been happening.",
    "rent": "A rent increase notice can involve lease terms, notice timing, and sometimes local rules. Check the notice against the rules that apply before deciding what it means.",
}

WRITE_STARTS = (
    "keep ", "write ", "photograph ", "scan ", "find your ", "find the ", "keep every ",
)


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


def load_payload(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def front_matter(
    title: str,
    description: str,
    section: str,
    next_spec: str,
    source: str,
    review_status: str = "beta",
    extra: str = "",
) -> str:
    return (
        "---\n"
        f"title: {clean_text(title)}\n"
        f"description: {clean_text(description)}\n"
        f"section: {section}\n"
        f"{extra}"
        f"reviewed: {TODAY}\n"
        f"source: {source}\n"
        f"review_status: {review_status}\n"
        f"next: {next_spec}\n"
        "---\n"
    )


def write_content(relative: str, text: str) -> None:
    path = CONTENT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def split_steps(steps: list[str]) -> tuple[list[str], list[str]]:
    write_down: list[str] = []
    common: list[str] = []
    for step in steps:
        cleaned = clean_text(step)
        if cleaned.lower().startswith(WRITE_STARTS):
            write_down.append(cleaned)
        else:
            common.append(cleaned)
    return common, write_down


def is_app_tool(href: str) -> bool:
    return href.startswith("/gui/") or href.startswith("/tenant/") or href.startswith("/dc")


def situation_page(entry: dict, laws_by_id: dict[str, dict]) -> str:
    situation_id = entry["id"]
    title = clean_text(entry.get("title"))
    intro = INTRO_OVERRIDES.get(situation_id, clean_text(entry.get("intro")))
    related = [laws_by_id[law_id] for law_id in RELATED_LAWS.get(situation_id, []) if law_id in laws_by_id]
    if related:
        next_spec = f"/library/law/{related[0]['id']}/|Next: read the related law entry"
    else:
        next_spec = "/help/|Next: find official help"
    parts = [
        front_matter(
            title,
            intro[:240],
            "library/situations",
            next_spec,
            SITUATION_SOURCE,
            "beta",
            "kicker: Situation guide\nstatus: beta\n",
        )
    ]
    parts.append("<section>")
    parts.append("  <h2>What this is</h2>")
    parts.append(f"  <p>{esc(intro)}</p>")
    parts.append("  <p><strong>This is general information, not legal advice.</strong></p>")
    parts.append("</section>")
    common, write_down = split_steps(entry.get("now_steps") or [])
    if common:
        parts.append("<section>")
        parts.append("  <h2>What people commonly do</h2>")
        parts.append("  <ol class=\"rule-list\">")
        for step in common:
            parts.append(f"    <li>{esc(step)}</li>")
        parts.append("  </ol>")
        parts.append("</section>")
    if write_down:
        parts.append("<section>")
        parts.append("  <h2>What to write down</h2>")
        parts.append("  <ul class=\"rule-list\">")
        for step in write_down:
            parts.append(f"    <li>{esc(step)}</li>")
        parts.append("  </ul>")
        parts.append("</section>")
    parts.append("<section>")
    parts.append("  <h2>Who to ask</h2>")
    parts.append('  <p>Use official help channels first. The <a href="/help/">help page</a> points to legal aid, crisis support, court self-help, and government directories. A legal-aid office or court self-help center can help you understand which rule applies.</p>')
    parts.append("</section>")
    if related:
        parts.append("<section>")
        parts.append("  <h2>Related law entries</h2>")
        parts.append('  <ul class="link-list">')
        for law in related:
            parts.append(
                f'    <li><a href="/library/law/{esc(law["id"])}/"><span>{esc(clean_text(law.get("title")))}</span>'
                f'<small>{esc(clean_text(law.get("citation")) or "no citation in frozen export")}</small></a></li>'
            )
        parts.append("  </ul>")
        parts.append("</section>")
    app_tools = [tool for tool in entry.get("tools") or [] if is_app_tool(str(tool.get("href") or ""))]
    if app_tools:
        parts.append("<section>")
        parts.append("  <h2>Open in the app</h2>")
        parts.append("  <p>The separate Semptify app has optional record-keeping tools for this situation.</p>")
        parts.append('  <ul class="link-list">')
        for tool in app_tools:
            label = clean_text(tool.get("label"))
            why = clean_text(tool.get("why"))
            href = str(tool.get("href") or "")
            parts.append(f'    <li><a href="{{{{app:{href}}}}}"><span>{esc(label)}</span><small>{esc(why)}</small></a></li>')
        parts.append("  </ul>")
        parts.append("</section>")
    return "\n".join(parts) + "\n"


def situations_index(entries: list[dict]) -> str:
    rows = []
    for entry in entries:
        intro = INTRO_OVERRIDES.get(entry["id"], clean_text(entry.get("intro")))
        rows.append(
            f'    <li><a href="/library/situations/{esc(entry["id"])}/"><span>{esc(clean_text(entry.get("title")))}</span>'
            f'<small>{esc(intro[:150])}</small></a></li>'
        )
    return front_matter(
        "Situation guides",
        "Plain information about seven common rental situations: eviction notices, repairs, deposits, retaliation, entry, harassment, and rent increases.",
        "library/situations",
        "/library/situations/deposit/|Next: read the deposit guide",
        SITUATION_SOURCE,
        "beta",
        "kicker: Situation guides\nstatus: beta\n",
    ) + "<section>\n  <h2>Choose the situation</h2>\n  <p>These guides explain what the situation is, what people commonly do, what to write down, and who to ask. They are general information, not legal advice.</p>\n  <ul class=\"link-list\">\n" + "\n".join(rows) + "\n  </ul>\n</section>\n"


def generate_situations() -> None:
    situations = load_payload("situations.json")["entries"]
    laws = load_payload("laws.json")["entries"]
    laws_by_id = {entry["id"]: entry for entry in laws}
    write_content("library/situations/index.html", situations_index(situations))
    for entry in situations:
        write_content(f"library/situations/{entry['id']}.html", situation_page(entry, laws_by_id))


def guide_text(value: object) -> str:
    text = clean_text(value)
    text = text.replace("'Attorney Lee' or 'legal aid intake'", "the attorney or legal-aid intake")
    return text


def howto_group_a_page(guide: dict) -> str:
    parts = [
        front_matter(
            guide["title"],
            guide["description"],
            "library/how-to",
            guide["next"],
            guide["source"],
            "beta",
            "kicker: How-to guide\nstatus: beta\n",
        )
    ]
    parts.append("<section>")
    parts.append("  <h2>Before you start</h2>")
    parts.append(f"  <p>{esc(guide['intro'])}</p>")
    parts.append("</section>")
    parts.append("<section>")
    parts.append("  <h2>Steps</h2>")
    parts.append('  <ol class="rule-list">')
    for title, body in guide["steps"]:
        parts.append(f'    <li><strong>{esc(title)}.</strong> {esc(body)}</li>')
    parts.append("  </ol>")
    parts.append("</section>")
    if guide.get("links"):
        parts.append("<section>")
        parts.append("  <h2>Official sources and channels</h2>")
        parts.append('  <ul class="link-list">')
        for label, href, note in guide["links"]:
            parts.append(f'    <li><a href="{esc(href)}"><span>{esc(label)}</span><small>{esc(note)}</small></a></li>')
        parts.append("  </ul>")
        parts.append("</section>")
    parts.append("<section>")
    parts.append("  <p><strong>This is general information, not legal advice.</strong></p>")
    parts.append("</section>")
    return "\n".join(parts) + "\n"


def howto_app_page(guide: dict, source_updated: str) -> str:
    title = guide_text(guide.get("title"))
    summary = guide_text(guide.get("summary"))
    parts = [
        front_matter(
            title,
            summary[:240],
            "library/how-to",
            "/library/how-to/|Next: return to the how-to guides",
            HOWTO_SOURCE,
            "beta",
            "kicker: Using the Semptify app\nstatus: beta\n",
        )
    ]
    parts.append("<section>")
    parts.append(f'  <p class="meta-line">App screens and wording as of {esc(source_updated)}.</p>')
    parts.append(f"  <p>{esc(summary)}</p>")
    parts.append("</section>")
    parts.append("<section>")
    parts.append("  <h2>Steps</h2>")
    parts.append('  <ol class="rule-list">')
    for step in guide.get("steps") or []:
        parts.append(f'    <li><strong>{esc(guide_text(step.get("title")))}.</strong> {esc(guide_text(step.get("body")))}</li>')
    parts.append("  </ol>")
    parts.append("</section>")
    tips = [guide_text(tip) for tip in guide.get("tips") or []]
    if tips:
        parts.append("<section>")
        parts.append("  <h2>Things to watch for</h2>")
        parts.append('  <ul class="rule-list">')
        for tip in tips:
            parts.append(f"    <li>{esc(tip)}</li>")
        parts.append("  </ul>")
        parts.append("</section>")
    parts.append("<section>")
    parts.append("  <h2>Open in the app</h2>")
    parts.append('  <p><a class="app-link" href="{{app:/}}">Open the Semptify app</a></p>')
    parts.append("</section>")
    return "\n".join(parts) + "\n"


def howto_index(group_a: list[dict], app_guides: list[dict]) -> str:
    rows_a = []
    for guide in group_a:
        rows_a.append(
            f'    <li><a href="/library/how-to/{esc(guide["slug"])}/"><span>{esc(guide["title"])}</span>'
            f'<small>{esc(guide["description"])}</small></a></li>'
        )
    rows_app = []
    for guide in app_guides:
        rows_app.append(
            f'    <li><a href="/library/how-to/{esc(guide["id"])}/"><span>{esc(guide_text(guide["title"]))}</span>'
            f'<small>{esc(guide_text(guide["summary"])[:150])}</small></a></li>'
        )
    return front_matter(
        "How-to guides",
        "Step-by-step guides for keeping a housing record and for using the Semptify app.",
        "library/how-to",
        "/library/how-to/document-everything/|Next: start with documenting",
        "Written for this static site from the frozen how-to export and adapted public page copy",
        "beta",
        "kicker: How-to guides\nstatus: beta\n",
    ) + (
        "<section>\n  <h2>Keep your record</h2>\n  <ul class=\"link-list\">\n"
        + "\n".join(rows_a)
        + "\n  </ul>\n</section>\n<section>\n  <h2>Using the Semptify app</h2>\n  <p>These guides describe app screens as of the frozen export date. They are instructions for a separate tool, not legal advice.</p>\n  <ul class=\"link-list\">\n"
        + "\n".join(rows_app)
        + "\n  </ul>\n</section>\n<section>\n  <h2>Using the bill site</h2>\n  <p>Guides for the separate Minnesota housing bill site are kept with that section rather than duplicated here. <a href=\"/bill/\">Open the bill section</a>.</p>\n</section>\n"
    )


def generate_howto() -> None:
    payload = load_payload("howto_app.json")
    app_guides = payload["entries"]
    source_updated = str(payload.get("source_updated") or "the export date")
    write_content("library/how-to/index.html", howto_index(GROUP_A_GUIDES, app_guides))
    for guide in GROUP_A_GUIDES:
        write_content(f"library/how-to/{guide['slug']}.html", howto_group_a_page(guide))
    for guide in app_guides:
        write_content(f"library/how-to/{guide['id']}.html", howto_app_page(guide, source_updated))


def glossary_anchor(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


def glossary_page() -> str:
    terms = sorted(GLOSSARY_TERMS, key=lambda item: item[0].lower())
    letters = sorted({term[0][0].upper() for term, *_ in terms})
    nav = " ".join(f'<a href="#letter-{esc(letter.lower())}">{esc(letter)}</a>' for letter in letters)
    parts = [
        front_matter(
            "Glossary",
            f"{len(terms)} plain-language housing and record-keeping terms, each with its source.",
            "library/glossary",
            "/library/how-to/|Next: read the how-to guides",
            "Written from this site's law, situation, and how-to pages; no unsourced terms added",
            "beta",
            "kicker: Glossary\nstatus: beta\n",
        )
    ]
    parts.append("<section>")
    parts.append("  <h2>A to Z</h2>")
    parts.append(f'  <p class="glossary-alpha">{nav}</p>')
    parts.append("</section>")
    current_letter = ""
    for term, definition, href, label in terms:
        letter = term[0].upper()
        if letter != current_letter:
            if current_letter:
                parts.append("</section>")
            current_letter = letter
            parts.append(f'<section class="glossary-letter" id="letter-{esc(letter.lower())}">')
            parts.append(f"  <h2>{esc(letter)}</h2>")
        anchor = glossary_anchor(term)
        parts.append(f'  <article class="glossary-term" id="{esc(anchor)}">')
        parts.append(f"    <h3>{esc(term)}</h3>")
        parts.append(f"    <p>{esc(definition)}</p>")
        parts.append(f'    <p class="term-source">Source: defined from <a href="{esc(href)}">{esc(label)}</a>.</p>')
        parts.append("  </article>")
    if terms:
        parts.append("</section>")
    return "\n".join(parts) + "\n"


def generate_glossary() -> None:
    write_content("library/glossary/index.html", glossary_page())


def main() -> int:
    generate_situations()
    generate_howto()
    generate_glossary()
    print("generated situation, how-to, and glossary pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
