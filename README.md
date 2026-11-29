# Semptify public information site

A local, static, information-only semptify.org website. It directs people to
official help and to the separate Semptify web app. It has no accounts, no
forms that post anywhere, no tracking, no advertising, and no third-party
runtime requests.

Phase 2 added the public law library, situation guides, how-to guides,
glossary, static site search, and the expanded help center.

## Commands

```bash
python build.py                   # build dist/
python build.py --check           # run all gates against dist/
python build.py --check --external # also check allowlisted official links; use sparingly
python build.py --serve           # serve dist/ at http://127.0.0.1:8810
python tests/test_citations.py    # run citation-linker tests
```

The project targets Python 3.11 and uses only the standard library. On Windows,
the equivalent verification commands are:

```bash
py -3.11 build.py
py -3.11 build.py --check
```

No pip, npm, JavaScript packages, webfonts, CDN, or external assets are used.
`static/search.js` is same-origin progressive enhancement only; the `/search/`
page still shows its section directory with JavaScript off.

## Frozen data exports and ownership

`data/` is a frozen snapshot owned by this site after export. The normal build
must never read, import, or depend on the FastAPI app.

`python tools/export_phase2.py` manually refreshes the frozen snapshots from
read-only app source files. It writes:

- `data/laws.json`
- `data/situations.json`
- `data/howto_app.json`
- `data/laws_export_report.txt`

Run the export only when an export refresh is intentional. Review the export
report and the git diff afterward. Dropped fields and safety generalizations
must remain visible in the report; do not silently drop source fields.

## Layout

- `content/` — one HTML fragment per page, with front matter.
- `data/` — frozen snapshots owned by this site; never imported from the app at build time.
- `templates/` — base layout and partials.
- `static/` — stylesheet, navigation enhancement, and search enhancement.
- `gates/` — build gates for links, coverage, voice, privacy, document basics, and sources.
- `tests/` — stdlib test scripts.
- `tools/` — manual export and content-generation scripts.
- `dist/` — generated output, ignored.
