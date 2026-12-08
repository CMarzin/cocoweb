# Cocoweb.fr

This repository contain the code for [cocoweb.fr](https://cocoweb.fr/).

## RSS reader

The RSS reader lives at `/reader/` (English) and `/fr/reader/` (French).
It displays links and short plain-text excerpts from the trusted list in
`src/data/reader-sources.json`. The larger catalogue from the Tips audit is
available on the reader page as an OPML download; it is not fetched by the site.

Refresh the checked-in snapshot with Python 3, then rebuild and deploy as usual:

```sh
python3 scripts/refresh-reader.py
pnpm build
```

A feed that fails to refresh keeps its previous articles. If every request fails,
the script exits non-zero without changing the existing snapshot. The Astro build
does not fetch feeds and the deployed reader needs no backend. Feed updates are
not scheduled by this change; the refresh command can be run manually or wired
into an existing build job. Read flags are stored only in the current browser.

Run the fixture tests with `python3 scripts/test-reader.py`.
