# developer.diamsystems.co.uk

Static documentation site for diamOS. Markdown sources live in
`static/public/`; `build.py` renders them to plain HTML/CSS in `docs/`.

## Build

```bash
python3 build.py          # incremental build into ./site
python3 build.py --clean  # wipe ./site and rebuild
```

Requires `markdown-it-py` (already in the main project's requirements).

## Preview locally

```bash
cd docs && python3 -m http.server 8000
# open http://localhost:8000
```

## Deploy

Upload the contents of `docs/` to whatever hosts
developer.diamsystems.co.uk (static host, S3+CDN, nginx, etc.). The site
is fully static — no server-side code.

## Adding / editing docs

- Add or edit `.md` files under `static/public/`.
- To change section names, ordering, or landing-page blurbs, edit
  `SECTIONS` in `build.py`.
- Relative links between docs use `.md` paths (e.g.
  `[DriverKit](driverkit/getting-started.md)`); the build rewrites them
  to `.html` automatically.
