GitHub Pages serves the toolkit UI at `index.html`. Preview the same files
under a project prefix locally with `python3 -m http.server --bind 127.0.0.1`
from the repository root, then open `/docs/`.

The browser SDK in `sdk/` is generated. From `packages/sdk/`, run `npm ci`
then `npm run sync:site`. To check for drift, run `npm run sync:site -- --check`.
No CDN, server secret, or wallet is needed for the read-only example.

`proof.html` is the separate historical report. After collecting fresh reads
per the evaluator instructions, run `python3 eval/site.py` from the repo root
and copy `site/index.html` to `docs/proof.html`, not to `docs/index.html`.
