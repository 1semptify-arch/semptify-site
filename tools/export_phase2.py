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
OUT = ROOT / "data" / "laws.json"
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


def main() -> int:
    if not BASE_LAWS.exists() or not EXPANDED_LAWS.exists():
        missing = [str(p) for p in (BASE_LAWS, EXPANDED_LAWS) if not p.exists()]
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
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"exported {len(entries)} law entries; dropped {len(dropped)} non-schema fields; report: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
