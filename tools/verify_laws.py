#!/usr/bin/env python3
"""Verify law-library entries against official sources. Python stdlib only.

Fetches the official text for each citation in data/laws.json, then scores
how many of the entry's own claim words appear on the official page. Output
is a raw verification report for human review - it does not mark anything
vetted by itself.

Run:  python tools/verify_laws.py            # fetch + score, write raw JSON
      python tools/verify_laws.py --report   # print summary only
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW_OUT = DATA / "law_verification_raw.json"
UA = {"User-Agent": "SemptifyLawVerify/1.0 (public legal-information site check)"}
TIMEOUT = 25
DELAY = 0.6

STOPWORDS = {
    "about", "after", "against", "also", "any", "are", "been", "being", "between",
    "both", "can", "could", "does", "each", "entry", "from", "have", "into",
    "legal", "may", "must", "only", "other", "over", "such", "than", "that",
    "their", "them", "then", "there", "these", "they", "this", "those", "under",
    "when", "where", "which", "while", "will", "with", "within", "would", "your",
}


def uscode_url(title: str, section: str) -> str:
    section = section.replace("§", "-").replace("–", "-")
    return f"https://uscode.house.gov/us/usc/t{title}/s{section}/"


def revisor_url(section: str) -> str:
    section = section.replace("§", "-").replace("–", "-")
    return f"https://www.revisor.mn.gov/statutes/cite/{section}"


def ecfr_url(title: str, part_or_section: str) -> str:
    part_or_section = part_or_section.replace("§", "-").replace("–", "-")
    return f"https://www.ecfr.gov/current/title-{title}/section-{part_or_section}"


def fetch(url: str) -> dict:
    """Return {status, final_url, text, title} for one official page."""
    result = {"url": url, "status": 0, "final_url": url, "text": "", "title": "", "error": ""}
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            result["status"] = resp.status
            result["final_url"] = resp.geturl()
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        result["status"] = exc.code
        result["error"] = f"HTTP {exc.code}"
        return result
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
    result["title"] = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", body, flags=re.S | re.I)
    if m:
        result["title"] = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
    body = re.sub(r"<script\b.*?</script>", " ", body, flags=re.S | re.I)
    body = re.sub(r"<style\b.*?</style>", " ", body, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    result["text"] = re.sub(r"\s+", " ", html.unescape(body)).strip()
    return result


def claim_terms(entry: dict) -> list[str]:
    """Distinctive lowercase words from the entry's own claims."""
    blob = " ".join(
        [str(entry.get("title") or ""), str(entry.get("summary") or "")]
        + [str(p) for p in entry.get("key_points") or []]
    )
    words = re.findall(r"[a-z][a-z\-]{4,}", blob.lower())
    seen: dict[str, int] = {}
    for w in words:
        w = w.strip("-")
        if w in STOPWORDS or len(w) < 5:
            continue
        seen[w] = seen.get(w, 0) + 1
    # Prefer words that appear more than once, then longer/rarer ones.
    ranked = sorted(seen, key=lambda w: (-seen[w], -len(w)))
    return ranked[:18]


def score_terms(terms: list[str], text: str) -> tuple[int, list[str]]:
    hay = " " + text.lower() + " "
    hits = [t for t in terms if re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", hay)]
    return len(hits), [t for t in terms if t not in hits]


# Citations that do not follow the plain "N U.S.C. § X" / "Minn. Stat. § X"
# shapes get explicit official URLs here. Everything else is derived.
MANUAL_SOURCES: dict[str, list[tuple[str, str]]] = {
    # entry_id: [(official_url, what_it_is)]
    "hud_fair_housing_complaint_process": [
        ("https://www.ecfr.gov/current/title-24/part-100", "24 CFR Part 100 (HUD discriminatory-conduct regs; complaint process)"),
        ("https://www.ecfr.gov/current/title-24/part-103", "24 CFR Part 103 (as cited)"),
    ],
    "emotional_support_animals_hud": [
        ("https://www.hud.gov/sites/dfiles/FHEO/documents/FHEO-Notice-2020-01.pdf", "HUD FHEO Notice 2020-01 (service animals / assistance animals)"),
        ("https://www.hud.gov/program_offices/fair_housing_equal_opp/online-complaint", "HUD FHEO online complaint portal"),
    ],
    "reasonable_accommodation_hud": [
        ("https://www.ecfr.gov/current/title-24/section-100.204", "24 CFR 100.204 (reasonable accommodations)"),
    ],
    "ada_service_animals_public_accommodations": [
        ("https://www.ecfr.gov/current/title-28/section-36.104", "28 CFR 36.104 (ADA service animals)"),
    ],
    "minneapolis_violations_bureau": [
        ("https://www.minneapolismn.gov/resident-services/public-safety/violations-bureau/", "Minneapolis Violations Bureau"),
    ],
    "minneapolis_rent_control_and_just_cause": [
        ("https://www.minneapolismn.gov/resident-services/property-housing/rental-licenses/rent-stabilization/", "Minneapolis rent stabilization (if present)"),
    ],
    "st_paul_rental_housing_registry": [
        ("https://www.stpaul.gov/departments/safety-inspections/rental-licenses", "St. Paul rental license registry"),
    ],
    "st_paul_rent_stabilization": [
        ("https://www.stpaul.gov/departments/safety-inspections/rent-stabilization", "St. Paul rent stabilization"),
    ],
    "minnesota_warranty_of_habitability": [
        ("https://www.revisor.mn.gov/statutes/cite/504B.161", "Minn. Stat. 504B.161 (covenant of habitability)"),
        ("https://mncourts.gov/mncourtsgov/media/Appellate/Supreme%20Court/Published%20Opinions/2020/OPAP19-0748.pdf", "Fritz v. Warthen (MN Sup. Ct.) - placeholder, verify manually"),
    ],
    "family_unification_program": [
        ("https://uscode.house.gov/us/usc/t42/s1437f/", "42 U.S.C. 1437f (incl. Family Unification statutory note)"),
    ],
    "usda_section_515_rural_rental": [
        ("https://uscode.house.gov/us/usc/t42/s1485/", "42 U.S.C. 1485 (rural housing authorizations)"),
        ("https://www.rd.usda.gov/programs-services/multifamily-housing-loans-grants/multifamily-housing-direct-loans", "USDA MFH direct loans (Section 515)"),
    ],
    "vawa_protections_expanded": [
        ("https://uscode.house.gov/us/usc/t34/s12491/", "34 U.S.C. 12491 (as cited)"),
        ("https://uscode.house.gov/us/usc/t34/s12291/", "34 U.S.C. 12291 (VAWA housing/penalty provisions)"),
    ],
    "hud_public_housing": [
        ("https://uscode.house.gov/us/usc/t42/s1437/", "42 U.S.C. 1437 et seq. (public housing subchapter)"),
    ],
    "lihtc": [
        ("https://uscode.house.gov/us/usc/t26/s42/", "26 U.S.C. 42 (low-income housing credit)"),
    ],
    "continuum_of_care": [
        ("https://uscode.house.gov/us/usc/t42/s11302/", "42 U.S.C. 11302 (McKinney-Vento definitions)"),
        ("https://uscode.house.gov/us/usc/t42/s11381/", "42 U.S.C. 11381 (continuum-of-care programs)"),
    ],
}


def sources_for(entry: dict) -> list[tuple[str, str]]:
    """Official URLs to check for one entry, derived from its citation."""
    if entry["id"] in MANUAL_SOURCES:
        return MANUAL_SOURCES[entry["id"]]
    citation = str(entry.get("citation") or "")
    if not citation or citation.strip().lower() in {"none", "n/a"}:
        return []
    out: list[tuple[str, str]] = []

    usc = re.search(r"(\d+)\s+U\.S\.C\.\s*§\s*([0-9A-Za-z][0-9A-Za-z.\-]*)", citation)
    cfr = re.search(r"(\d+)\s+C\.F\.R\.\s*§\s*([0-9A-Za-z][0-9A-Za-z.\-]*)", citation)
    cfr_part = re.search(r"(\d+)\s+C\.F\.R\.\s+Part\s+([0-9A-Za-z][0-9A-Za-z.\-]*)", citation)
    minns = re.findall(r"Minn\.\s*Stat(?:utes)?\.?\s*§+\s*([0-9A-Za-z][0-9A-Za-z.\-]*)", citation)

    if usc:
        title, section = usc.group(1), usc.group(2)
        out.append((uscode_url(title, section), f"{title} U.S.C. {section}"))
    elif cfr_part:
        out.append((f"https://www.ecfr.gov/current/title-{cfr_part.group(1)}/part-{cfr_part.group(2)}", f"{cfr_part.group(1)} C.F.R. Part {cfr_part.group(2)}"))
    elif cfr:
        out.append((ecfr_url(cfr.group(1), cfr.group(2)), f"{cfr.group(1)} C.F.R. {cfr.group(2)}"))
    for section in minns:
        out.append((revisor_url(section), f"Minn. Stat. {section}"))
    return out


def main() -> int:
    entries = json.loads((DATA / "laws.json").read_text(encoding="utf-8"))["entries"]
    report_only = "--report" in sys.argv
    results = []
    if RAW_OUT.exists() and "--fresh" not in sys.argv:
        cached = json.loads(RAW_OUT.read_text(encoding="utf-8"))
        by_id = {r["id"]: r for r in cached.get("entries", [])}
    else:
        by_id = {}
    for entry in entries:
        eid = entry["id"]
        if not report_only and eid in by_id and by_id[eid].get("checks"):
            results.append(by_id[eid])
            continue
        checks = []
        for url, label in sources_for(entry):
            fetched = fetch(url)
            checks.append({**fetched, "label": label})
            time.sleep(DELAY)
        terms = claim_terms(entry)
        for check in checks:
            if check.get("text"):
                hits, missing = score_terms(terms, check["text"])
                check["term_hits"], check["term_total"] = hits, len(terms)
                check["term_score"] = round(hits / max(len(terms), 1), 3)
                check["missing_terms"] = missing[:12]
            else:
                check["term_hits"], check["term_total"] = 0, len(terms)
                check["term_score"] = 0.0
                check["missing_terms"] = terms[:12]
        ok_fetches = [c for c in checks if c["status"] == 200 and c.get("text")]
        best = max((c.get("term_score", 0) for c in ok_fetches), default=0.0)
        if not checks:
            verdict = "no_citation"
        elif not ok_fetches:
            verdict = "fetch_failed"
        elif best >= 0.30:
            verdict = "candidate"
        else:
            verdict = "low_match"
        rec = {
            "id": eid,
            "title": entry.get("title"),
            "citation": entry.get("citation"),
            "jurisdiction": entry.get("jurisdiction"),
            "verdict": verdict,
            "checks": checks,
        }
        results.append(rec)
        by_id[eid] = rec
        if not report_only:
            print(f"{verdict:13} {eid:45} score={best:.2f} checks={len(checks)}")
        time.sleep(DELAY)
    if not report_only:
        RAW_OUT.write_text(json.dumps({"entries": results}, indent=1), encoding="utf-8")
        print(f"\nwrote {RAW_OUT}")
    from collections import Counter
    print(Counter(r["verdict"] for r in results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
