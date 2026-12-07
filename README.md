# Lavenvale Enterprise

[Enterprise atlas](https://enterprise.lavenvale.com/) · [Lavenvale Government](https://government.lavenvale.com/)

An interactive atlas of U.S. corporate formation and dissolution, ownership and antitrust, market history, and state business registries. The timeline starts in 1776; gaps indicate where the evidence is missing, not where businesses did not exist.

| Study | Research and outputs |
| --- | --- |
| Corporate network | [Study and methodology](studies/enterprises/README.md) · [annual/event animation](studies/enterprises/enterprises.gif) · [monthly animation](studies/enterprises/enterprises-monthly.gif) |
| Market and financial evidence | [Price histories](studies/enterprises/price-history/) · [SEC filing counts](studies/enterprises/sec-filings/) · [issuer websites](studies/enterprises/issuer-web/) |
| State business registries | [Python package and state-by-state coverage](studies/enterprises/state-registry/python/) |
| Ownership and antitrust | [Corporate lineages](studies/enterprises/lineage/) · [documented antitrust outcomes](studies/enterprises/transactions/antitrust-coverage.md) |

## Build

From the repository root, with Python 3.12, Poetry 2.3.4, and Node 24:

```sh
registry_project=studies/enterprises/state-registry/python
poetry --project "$registry_project" sync --extras public-report
poetry --project "$registry_project" run python -m unittest discover -s "$registry_project/tests" -q
python web/scripts/export.py --study studies/enterprises --revision "$(git rev-parse HEAD)"
python web/scripts/export_gallery.py --study studies/enterprises --revision "$(git rev-parse HEAD)"
poetry --project "$registry_project" run python -m gvmt_registry.site_export site --study studies/enterprises/state-registry/python \
  --output web/public/data/registry --snapshot-date "$(date -u +%F)"
mkdir -p web/public/fonts
cp studies/enterprises/fonts/{EBGaramond.ttf,OFL.txt} web/public/fonts/
cd web
npm ci
npm test
npm run build
```

The [Pages workflow](.github/workflows/enterprise-pages.yml) tests the registry package, reconstructs the public evidence, runs frontend and browser checks, and deploys only the verified default-branch build. Public-site crawl directives request no indexing or AI use; they are not access controls.

[Migration and source receipts](docs/migration.md)
