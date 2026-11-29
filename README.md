# Semptify public information site — phase 1

A local, static, information-only semptify.org website. It directs people to
official help and to the separate Semptify web app. It has no accounts, no
forms that post anywhere, no tracking, no advertising, and no third-party
runtime requests.

## Commands

```bash
python build.py          # build dist/
python build.py --check  # run the five gates against dist/
python build.py --serve  # serve dist/ at http://127.0.0.1:8810
```

Python 3.11+ stdlib only. No pip, npm, webfonts, CDN, or external assets.

## Frozen data exports

`python tools/export_phase2.py` manually refreshes the law-library snapshot in
`data/laws.json` from the read-only app source files. Run it only when an
export refresh is intentional, then review `data/laws_export_report.txt` and
the git diff. The normal build never reads or imports the app.

## Layout

- `content/` — one HTML fragment per page, with front matter.
- `data/` — frozen snapshots owned by this site; never imported from the app at build time.
- `templates/` — base layout and partials.
- `static/` — one stylesheet and optional progressive enhancement.
- `gates/` — the five build gates.
- `dist/` — generated output, ignored.
