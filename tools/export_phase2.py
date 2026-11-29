#!/usr/bin/env python3
"""Manual one-time export of law-library data into this site's frozen snapshots.

This script may read the Semptify app source files from disk, read-only. The
normal static build must never import or read the app. Run this only when the
law snapshot is intentionally being refreshed, then review the diff.
"""
from __future__ import annotations

import ast
import json
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT.parent / "modules" / "app-semptify-fastapi"
BASE_LAWS = APP_ROOT / "app" / "data" / "laws" / "laws.json"
EXPANDED_LAWS = APP_ROOT / "app" / "modules" / "law_library" / "expanded_laws.py"
SITUATION_GUIDES = APP_ROOT / "app" / "data" / "situation_guides.json"
HOWTO_GUIDES = APP_ROOT / "app" / "data" / "howto" / "guides.json"
OUT = ROOT / "data" / "laws.json"
SITUATIONS_OUT = ROOT / "data" / "situations.json"
HOWTO_OUT = ROOT / "data" / "howto_app.json"
REPORT = ROOT / "data" / "laws_export_report.txt"

CITATION_CORRECTIONS = {
    "hud_fair_housing_complaint_process": {
        "from": "24 C.F.R. § 103",
        "to": "24 C.F.R. Part 103",
        "reason": "eCFR has no title-24 section 103; HUD fair-housing complaint processing is Part 103",
    }
}

SCHEMA_KEYS = [
    "id",
    "title",
    "citation",
    "jurisdiction",
    "category",
    "summary",
    "key_points",
    "enforcement",
    "effective_date",
]


def load_expanded(path: Path) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "EXPANDED_LAWS" for target in node.targets
        ):
            value = ast.literal_eval(node.value)
            if not isinstance(value, dict):
                raise TypeError("EXPANDED_LAWS is not a dict")
            return value
    raise ValueError(f"EXPANDED_LAWS assignment not found in {path}")


def normalize(entry: dict, source: str, dropped: list[dict]) -> dict:
    row = {key: None for key in SCHEMA_KEYS}
    row["id"] = entry.get("id")
    row["title"] = entry.get("title")
    row["citation"] = entry.get("citation") or entry.get("statute_citation")
    correction = CITATION_CORRECTIONS.get(str(row["id"]))
    row["citation_corrected"] = False
    if correction and row["citation"] == correction["from"]:
        row["citation"] = correction["to"]
        row["citation_corrected"] = True
    row["jurisdiction"] = entry.get("jurisdiction")
    row["category"] = entry.get("category")
    row["summary"] = entry.get("summary")
    row["key_points"] = entry.get("key_points") or []
    row["enforcement"] = entry.get("enforcement")
    row["effective_date"] = entry.get("effective_date")
    for key in sorted(entry):
        if key not in SCHEMA_KEYS and key != "statute_citation":
            dropped.append({"id": row["id"], "source": source, "field": key})
    if not row["id"] or not row["title"]:
        raise ValueError(f"law entry missing id/title from {source}: {entry!r}")
    return row


SITUATION_SCHEMA_KEYS = [
    "id",
    "title",
    "subject",
    "intro",
    "now_steps",
    "tools",
    "primary_cta",
]

HOWTO_SCHEMA_KEYS = [
    "id",
    "title",
    "summary",
    "steps",
    "tips",
    "related_subjects",
    "source",
    "status",
]

HOWTO_GENERALIZATIONS = {
    "like 'Attorney Lee' or 'legal aid intake.'": "for example, 'attorney' or 'legal aid intake.'",
}


def generalize_howto_text(value: object) -> tuple[object, int]:
    if isinstance(value, str):
        count = 0
        for source, replacement in HOWTO_GENERALIZATIONS.items():
            occurrences = value.count(source)
            value = value.replace(source, replacement)
            count += occurrences
        return value, count
    if isinstance(value, list):
        total = 0
        items = []
        for item in value:
            changed, count = generalize_howto_text(item)
            items.append(changed)
            total += count
        return items, total
    if isinstance(value, dict):
        total = 0
        row = {}
        for key, item in value.items():
            changed, count = generalize_howto_text(item)
            row[key] = changed
            total += count
        return row, total
    return value, 0


def normalize_situation(entry_id: str, entry: dict, source: str, dropped: list[dict]) -> dict:
    row = {key: entry.get(key) for key in SITUATION_SCHEMA_KEYS}
    row["id"] = entry_id
    for key in sorted(entry):
        if key not in SITUATION_SCHEMA_KEYS:
            dropped.append({"id": entry_id, "source": source, "field": key})
    if not row["title"] or not row["intro"] or not row["now_steps"]:
        raise ValueError(f"situation entry missing required content: {entry_id}")
    return row


def export_situations() -> tuple[int, list[dict]]:
    raw = json.loads(SITUATION_GUIDES.read_text(encoding="utf-8"))
    dropped: list[dict] = []
    entries = [
        normalize_situation(entry_id, dict(entry), "app/data/situation_guides.json", dropped)
        for entry_id, entry in raw.items()
    ]
    payload = {
        "generated": date.today().isoformat(),
        "schema": SITUATION_SCHEMA_KEYS,
        "source_files": [str(SITUATION_GUIDES)],
        "entries": entries,
    }
    SITUATIONS_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(entries), dropped


def export_howto_app() -> tuple[int, list[dict], list[str], int]:
    raw = json.loads(HOWTO_GUIDES.read_text(encoding="utf-8"))
    dropped: list[dict] = []
    skipped: list[str] = []
    entries: list[dict] = []
    generalized = 0
    for guide in raw.get("guides", []):
        guide_id = str(guide.get("id") or "")
        if not guide_id.startswith("app_") or guide.get("status") != "published":
            skipped.append(guide_id or "(missing id)")
            continue
        row = {key: guide.get(key) for key in HOWTO_SCHEMA_KEYS}
        row, count = generalize_howto_text(row)
        generalized += count
        for key in sorted(guide):
            if key not in HOWTO_SCHEMA_KEYS:
                dropped.append({"id": guide_id, "source": "app/data/howto/guides.json", "field": key})
        entries.append(row)
    payload = {
        "generated": date.today().isoformat(),
        "source_updated": raw.get("updated"),
        "schema": HOWTO_SCHEMA_KEYS,
        "source_files": [str(HOWTO_GUIDES)],
        "entries": entries,
    }
    HOWTO_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(entries), dropped, skipped, generalized


def dropped_lines(title: str, entries_exported: int, dropped: list[dict], skipped: list[str] | None = None) -> list[str]:
    counts = Counter(item["field"] for item in dropped)
    lines = ["", title, f"entries exported: {entries_exported}", f"fields dropped total: {len(dropped)}"]
    if skipped:
        lines.append("source entries intentionally skipped: " + ", ".join(skipped))
    lines.append("dropped field counts:")
    lines.extend(f"- {field}: {count}" for field, count in sorted(counts.items()))
    lines.append("dropped fields by entry:")
    lines.extend(f"- {item['id']} ({item['source']}): {item['field']}" for item in dropped)
    return lines


def main() -> int:
    required_sources = (BASE_LAWS, EXPANDED_LAWS, SITUATION_GUIDES, HOWTO_GUIDES)
    if not all(path.exists() for path in required_sources):
        missing = [str(p) for p in required_sources if not p.exists()]
        raise FileNotFoundError("missing app source file(s): " + ", ".join(missing))

    base = json.loads(BASE_LAWS.read_text(encoding="utf-8"))
    expanded = load_expanded(EXPANDED_LAWS)
    entries: list[dict] = []
    dropped: list[dict] = []
    corrections: list[dict] = []
    seen: set[str] = set()

    for key, entry in base.items():
        row = normalize(dict(entry), "app/data/laws/laws.json", dropped)
        if row["id"] in seen:
            raise ValueError(f"duplicate law id {row['id']}")
        seen.add(row["id"])
        if row.pop("citation_corrected"):
            corrections.append(row)
        entries.append(row)
    for key, entry in expanded.items():
        row = normalize(dict(entry), "app/modules/law_library/expanded_laws.py", dropped)
        if row["id"] in seen:
            raise ValueError(f"duplicate law id {row['id']}")
        seen.add(row["id"])
        if row.pop("citation_corrected"):
            corrections.append(row)
        entries.append(row)

    entries.sort(key=lambda item: (str(item.get("category") or ""), str(item.get("title") or "")))
    payload = {
        "generated": date.today().isoformat(),
        "schema": SCHEMA_KEYS,
        "source_files": [str(BASE_LAWS), str(EXPANDED_LAWS)],
        "entries": entries,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    situation_count, situation_dropped = export_situations()
    howto_count, howto_dropped, howto_skipped, howto_generalized = export_howto_app()

    counts = Counter(item["field"] for item in dropped)
    lines = [
        "Law export report",
        f"generated: {payload['generated']}",
        f"entries exported: {len(entries)}",
        f"base entries: {len(base)}",
        f"expanded entries: {len(expanded)}",
        f"fields dropped total: {len(dropped)}",
        "",
        "Citation corrections:",
    ]
    if corrections:
        lines.extend(
            f"- {item['id']}: {CITATION_CORRECTIONS[item['id']]['from']} -> {item['citation']} "
            f"({CITATION_CORRECTIONS[item['id']]['reason']})"
            for item in corrections
        )
    else:
        lines.append("- none")
    lines.extend(["", "Dropped field counts:"])
    lines.extend(f"- {field}: {count}" for field, count in sorted(counts.items()))
    lines.extend(["", "Dropped fields by entry:"])
    for item in dropped:
        lines.append(f"- {item['id']} ({item['source']}): {item['field']}")
    lines.extend(dropped_lines("Situation export", situation_count, situation_dropped))
    lines.extend(dropped_lines("App how-to export", howto_count, howto_dropped, howto_skipped))
    lines.append(f"safety generalizations applied: {howto_generalized}")
    if howto_generalized:
        lines.append("- app_share_for_review: sample reviewer name generalized to attorney/legal aid intake")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"exported {len(entries)} law entries, {situation_count} situations, {howto_count} app how-to guides; "
        f"report: {REPORT}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
