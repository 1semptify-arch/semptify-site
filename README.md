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

## Layout

- `content/` — one HTML fragment per page, with front matter.
- `data/` — frozen snapshots owned by this site; never imported from the app at build time.
- `templates/` — base layout and partials.
- `static/` — one stylesheet and optional progressive enhancement.
- `gates/` — the five build gates.
- `dist/` — generated output, ignored.
