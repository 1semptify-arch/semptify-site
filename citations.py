"""Build-time legal citation linker. Python stdlib only."""
from __future__ import annotations

import html
import re
from urllib.parse import quote


def uscode_url(title: str, section: str) -> str:
    section = section.replace("–", "-").replace("—", "-")
    return f"https://uscode.house.gov/us/usc/t{quote(title, safe='')}/s{quote(section, safe='')}/"


def revisor_url(section: str) -> str:
    section = section.replace("–", "-").replace("—", "-")
    return f"https://www.revisor.mn.gov/statutes/cite/{quote(section, safe='')}"


def ecfr_section_url(title: str, section: str) -> str:
    section = section.replace("–", "-").replace("—", "-")
    return f"https://www.ecfr.gov/current/title-{quote(title, safe='')}/section-{quote(section, safe='')}"


def ecfr_part_url(title: str, part: str) -> str:
    part = part.replace("–", "-").replace("—", "-")
    return f"https://www.ecfr.gov/current/title-{quote(title, safe='')}/part-{quote(part, safe='')}"


def irs_pub_url(number: str) -> str:
    return f"https://www.irs.gov/publications/p{quote(number.lower(), safe='')}"


def _anchor(url: str, label: str) -> str:
    return f'<a class="cite" href="{html.escape(url, quote=True)}" rel="noopener">{html.escape(label)}</a>'


def link_text_fragment(text: str, counts: dict[str, int], examples: dict[str, list[str]]) -> str:
    """Link official citations in one plain-text fragment."""

    def linked(pattern: str, repl, segment: str, flags: int = 0) -> str:
        def wrap(match: re.Match[str]) -> str:
            counts["linked"] += 1
            if len(examples["linked"]) < 20:
                examples["linked"].append(match.group(1))
            return repl(match)

        return re.sub(pattern, wrap, segment, flags=flags)

    def minn(match: re.Match[str]) -> str:
        return _anchor(revisor_url(match.group(2)), match.group(1))

    def usc(match: re.Match[str]) -> str:
        return _anchor(uscode_url(match.group(2), match.group(3)), match.group(1))

    def cfr_section(match: re.Match[str]) -> str:
        return _anchor(ecfr_section_url(match.group(2), match.group(3)), match.group(1))

    def cfr_part(match: re.Match[str]) -> str:
        return _anchor(ecfr_part_url(match.group(2), match.group(3)), match.group(1))

    def irs(match: re.Match[str]) -> str:
        return _anchor(irs_pub_url(match.group(2)), match.group(1))

    text = linked(
        r"((?:Minn\.\s*Stat(?:utes)?\.?|Minnesota\s+Statutes)\s*§\s*([0-9A-Za-z]+(?:[.\-][0-9A-Za-z]+)*))",
        minn,
        text,
    )
    text = linked(r"((\d+)\s+U\.S\.C\.\s*§\s*([0-9A-Za-z]+(?:[.\-][0-9A-Za-z]+)*))", usc, text)
    text = linked(r"((\d+)\s+C\.F\.R\.\s*§\s*([0-9A-Za-z]+(?:[.\-][0-9A-Za-z]+)*))", cfr_section, text)
    text = linked(r"((\d+)\s+C\.F\.R\.\s+Part\s+([0-9A-Za-z]+(?:[.\-][0-9A-Za-z]+)*))", cfr_part, text)
    text = linked(r"(IRS\s+Publication\s+(\d+))", irs, text, flags=re.I)

    unlinked_patterns = [
        r"\b\d+\s+(?:F\.2d|F\.3d|F\.4th|N\.W\.2d|U\.S\.)\s+\d+\b",
        r"\bHUD\s+(?:FHEO\s+)?Notice\s+[A-Z0-9.\-]+\b",
        r"\b(?:Minneapolis|St\.\s+Paul)\s+(?:Legislative\s+)?(?:Code|Ordinance)\s+[0-9A-Za-z.\-]+\b",
    ]
    for pattern in unlinked_patterns:
        for match in re.finditer(pattern, text, flags=re.I):
            counts["unlinked"] += 1
            if len(examples["unlinked"]) < 20:
                examples["unlinked"].append(match.group(0))
    return text


def link_citations(document: str) -> tuple[str, dict[str, int], dict[str, list[str]]]:
    """Link citations in HTML text nodes while leaving tags and skipped elements untouched."""
    counts = {"linked": 0, "unlinked": 0}
    examples: dict[str, list[str]] = {"linked": [], "unlinked": []}
    tokens = re.split(r"(<!--.*?-->|<[^>]+>)", document, flags=re.S)
    out: list[str] = []
    skip_depth = 0
    skip_tag = ""
    for token in tokens:
        if not token:
            continue
        if token.startswith("<"):
            tag_match = re.match(r"</?\s*([a-zA-Z0-9]+)", token)
            tag = tag_match.group(1).lower() if tag_match else ""
            closing = token.startswith("</")
            self_closing = token.rstrip().endswith("/>") or tag in {"br", "hr", "img", "input", "meta", "link"}
            if skip_depth:
                if tag == skip_tag:
                    if closing:
                        skip_depth -= 1
                    elif not self_closing:
                        skip_depth += 1
            elif tag in {"a", "script", "style"} and not closing and not self_closing:
                skip_depth = 1
                skip_tag = tag
            out.append(token)
        elif skip_depth:
            out.append(token)
        else:
            out.append(link_text_fragment(token, counts, examples))
    return "".join(out), counts, examples
