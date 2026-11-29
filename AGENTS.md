# semptify-site agent rules

This is the public, information-only, directional Semptify website.

- Python 3.11 stdlib only. No pip, npm, JavaScript package, webfont, CDN, or third-party asset.
- The site sells nothing, logs nothing, and has no alternative motive. It does not endorse third-party products or services.
- Working tools live in the separate web app. Link outward through `{{app:/path}}`; never rebuild app function here.
- Status must stay honest: live, partial, planned, vision. No dead ends.
- Public voice: calm, plain, sourced. No urgency, guilt, dark patterns, adversarial framing, or business-model language applied to Semptify.
- Data in `data/` is a frozen snapshot owned by this site after export. `build.py` must never import the app.
- Verify with `python build.py`, then `python build.py --check`. Fix gate failures instead of weakening gates.
