# GitGrit Docs Site

Landing page and documentation for [gitgrit.dev](https://gitgrit.dev), built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/).

## Setup

```sh
uv sync --project site
npm ci --prefix site   # @praktical/site-kit: the cookie banner and accessibility menu
```

The site kit is served from gitgrit.dev itself, never a CDN: `hooks/site_kit.py`
copies `node_modules/@praktical/site-kit/dist/site-kit.js` to `assets/site-kit.js`
at build time. Without `npm ci` it fetches the tarball `package-lock.json` pins and
checks its integrity. Dependabot raises the version.

## Development

```sh
uv run --project site mkdocs serve -f site/mkdocs.yml
```

Open http://127.0.0.1:8000

## Build

```sh
uv run --project site mkdocs build -f site/mkdocs.yml -d build
```

Output is written to `site/build/`.
