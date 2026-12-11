# Build State — semptify-site (public information-only website)

What's shipped, what's broken, which locks moved. Newest entry on top.
Rule: `C:\master-repo\.devin\rules\build-state-ledger.md`.

- Local static site repo — phase 1 has no remote/deploy.
- Build: `content/` + `templates/` → `dist/` via `python build.py`.
- Public-side rules apply to everything it emits: no PII, no ads,
  semptify-voice.

## Entry — 2026-12-11 — ledger created (devin)

**Changed:** `BUILD_STATE.md` created — lane had a ship-log gap.
**Lock impact:** none.
**Verified:** file exists; lane facts from `AGENTS.md` + workspace map,
not verified against a fresh build.
**Pending:** next shipping session owes the first real entry — record
what `build.py` last produced and what changed in `content/`/`templates/`.
