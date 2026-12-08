# Enterprise explorer

A React/Plotly interface to the dated, source-linked U.S. corporate records in
`studies/enterprises`. Chart data are generated at build time from the study's
observations; no GIF, image, raw market archive or registry database is served
in place of an interactive view.

From the repository root, using a checkout with the Enterprise study data:

```sh
python3 web/scripts/export.py --study studies/enterprises --revision "$(git rev-parse HEAD)"
python3 web/scripts/export_gallery.py --study studies/enterprises --revision "$(git rev-parse HEAD)"
cd web
npm ci
npm test
npm run build
npm run preview
```

For the registry browser, run the registry package’s `gvmt_registry.site_export site`
command before building. Its output directory is `web/public/data/registry`;
supply the documented registry snapshot date and keep local checkpoint databases
and raw records out of `web/public`.

Source data are read without backfilling. Missing coverage remains visible. The
site uses the research release's cutoff rather than assuming today's data are
complete. Enterprise's archive, registry evidence and market references are
distinct and are not interchangeable counts of active businesses.

Direct routes are emitted as HTML by the Pages build: network and issuer
exploration under `/enterprises/`, state coverage at `/enterprises/registries/`,
native business studies under `/studies/`,
and evidence notes under `/sources/`. Dates, playback and figure controls can
be shared in the URL. The former enterprise hash links remain readable. The build emits unique page metadata, useful text and links without JavaScript,
and a canonical `/sitemap.xml`. Aliases and parameter variations resolve to the
same canonical landing page. Ordinary search crawling is allowed for landing
pages; `robots.txt` excludes data paths and requests no AI training or input.
These voluntary rules are not access controls for a public Pages site.
