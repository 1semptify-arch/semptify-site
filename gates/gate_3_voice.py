"""Gate 3: public voice and banned framing."""
from __future__ import annotations

import re
from pathlib import Path

from common import load_manifest

COST_TERMS = [
    (r"\bfree\b", "free"),
    (r"\$0\b", "$0"),
    (r"\bno cost\b", "no cost"),
    (r"\bno subscription\b", "no subscription"),
    (r"\bpremium tier\b", "premium tier"),
    (r"\b100% free\b", "100% free"),
]
COST_ALLOWED = {"/support/", "/about/", "/privacy/", "/terms/"}
ADVERSARIAL = [
    (r"\bexpos(?:e|es|ed|ing)\b", "expose"),
    (r"\bserial evictors?\b", "serial evictor"),
    (r"\bfraud exposure\b", "fraud exposure"),
    (r"\bweapons?\b", "weapon"),
]
PROOF_TERMS = [(r"\bevidence\b", "evidence"), (r"\bproof\b", "proof")]
# Factual how-to pages may be allowlisted here later. Phase 1 copy avoids both terms entirely.
PROOF_ALLOWED: set[str] = set()
URGENCY = [
    (r"\bact now\b", "act now"),
    (r"\blimited time\b", "limited time"),
    (r"\bbefore it(?:'|’)s too late\b", "before it's too late"),
]


def _scan(patterns, text):
    return [label for pattern, label in patterns if re.search(pattern, text, re.IGNORECASE)]


def run(root: Path, dist: Path) -> dict:
    failures = []
    manifest = load_manifest(dist)
    scanned = 0
    for item in manifest:
        url = item["url"]
        text = (dist / item["output"]).read_text(encoding="utf-8")
        scanned += 1
        if url not in COST_ALLOWED:
            hits = _scan(COST_TERMS, text)
            if hits:
                failures.append(f"{url}: promotional cost framing: {', '.join(sorted(set(hits)))}")
        hits = _scan(ADVERSARIAL, text)
        if hits:
            failures.append(f"{url}: adversarial/banned terms: {', '.join(sorted(set(hits)))}")
        if url not in PROOF_ALLOWED:
            hits = _scan(PROOF_TERMS, text)
            if hits:
                failures.append(f"{url}: court-standard words outside factual how-to context: {', '.join(sorted(set(hits)))}")
        hits = _scan(URGENCY, text)
        if hits:
            failures.append(f"{url}: urgency/guilt wording: {', '.join(sorted(set(hits)))}")
    report = f"gate 3 voice: {scanned} pages scanned for banned framing"
    return {"ok": not failures, "failures": failures, "report": report}
