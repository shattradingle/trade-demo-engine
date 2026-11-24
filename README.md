# trade-demo-engine

Audit a local trade website, score the commercial gap it leaves, and compile a
tailored static preview bundle that can be deployed in seconds.

The engine is deterministic, dependency-free and network-read-only. It makes one
bounded redirect chain per site, parses the DOM, applies a fixed scoring model, and renders a
self-contained page from a vertical template. A batch audits several leads at once,
with one keep-alive HTTP client per worker thread. No model calls, no tracking
scripts, no client-side JavaScript.

```
Lead Intake -> HTTP/DOM/Lighthouse-style Gap Auditor -> Conversion & Mobile Score
            -> Deterministic Vertical Template Compiler -> Preview Bundle
```

## What it checks

The auditor looks for the failures that cost a local trade jobs:

- no website at all, or a homepage that does not load
- an untrusted or broken HTTPS certificate
- a missing or fixed-width mobile viewport
- no tap-to-call phone link
- no enquiry form, so after-hours interest is lost
- no `LocalBusiness` JSON-LD for local search
- a missing title, meta description or `h1`
- slow responses, heavy HTML and thin copy

Each failure carries a fixed weight. The opportunity score is the capped sum of
failed weights, so a worse site produces a clearer sales case. Mobile, conversion
and search scores report the same evidence from the buyer's side.

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
trade-demo --version
```

Python 3.10 or newer. The package has no runtime dependencies.

## CLI

```bash
# Audit a live URL and print the JSON report
trade-demo audit --url https://example.com --name "Northgate Plumbing" \
  --trade plumber --area "Leeds LS1" --json

# Audit a business that has no website
trade-demo audit --name "Northgate Plumbing" --trade plumber --area "Leeds LS1"

# Build one preview bundle
trade-demo build --name "Northgate Plumbing" --trade plumber \
  --area "Leeds LS1" --phone "0113 496 0000" \
  --email "hello@northgate.example" --out ./dist

# Batch build from JSON or JSON Lines (default 4 parallel audits)
trade-demo run --input leads.json --out ./dist --workers 8 --json

# List the vertical profiles
trade-demo verticals

# Review bundles on a read-only local server
trade-demo serve --dir ./dist --port 8787
```

`build` and `run` never send anything. `serve` rejects writes, directory listings
and paths outside its root.

### Lead input

`run` accepts a JSON array, an object with a `leads` array, or JSON Lines:

```json
[
  {
    "name": "Northgate Plumbing",
    "trade": "plumber",
    "area": "Leeds LS1",
    "phone": "0113 496 0000",
    "email": "hello@northgate.example",
    "website": "https://northgate.example",
    "address": "4 Northgate",
    "postcode": "LS1 4AB"
  }
]
```

Only `name` is required. `trade` defaults to `plumber`; an unknown trade falls
back to a neutral profile rather than failing the batch.

## Sample audit output

```json
{
  "business": {
    "area": "Leeds LS1",
    "name": "Northgate Plumbing",
    "trade": "plumber",
    "website": ""
  },
  "checks": [
    {
      "code": "no_site",
      "detail": "No website on the listing, so a search gives a phone number with nothing to click.",
      "label": "Own website",
      "passed": false,
      "points": 40,
      "severity": "high"
    }
  ],
  "scores": {
    "conversion": 0,
    "mobile": 0,
    "opportunity": 40,
    "priority": "warm",
    "seo": 0
  },
  "site": {
    "bytes": 0,
    "elapsed_ms": 0,
    "error": "",
    "final_url": "",
    "kind": "missing",
    "ok": false,
    "status": null,
    "url": ""
  }
}
```

Every check appears in the array, passed or failed. `severity` is derived from
weight: `high` at 20 or more, `medium` at 10 or more, `low` below that.
`priority` is `hot` at 60, `warm` at 35, otherwise `cold`.

## Output bundle

```
dist/
  northgate-plumbing/
    index.html      self-contained page, inline CSS and JSON-LD
    audit.json      scored report plus slug, preview URL and brand
```

`index.html` contains no external assets, no cookies and no analytics. It carries
`noindex, nofollow`, a visible concept-preview ribbon, a working `tel:` link when
a number is supplied, and a footer that states the page is not affiliated with the
business. Rendering is byte-deterministic: the same lead and settings produce the
same file.

## Built-in verticals

| Key | Profile |
| --- | --- |
| `plumber` | Plumber and heating engineer |
| `electrician` | Electrician |
| `roofer` | Roofer |
| `locksmith` | Locksmith |
| `hvac` | Heating and cooling engineer |

Aliases such as `plumbing`, `electrical`, `roofing` and `air conditioning` resolve
to the matching profile. Unknown trades receive a generated neutral profile.

## Configuration

All deployment values come from the environment. Templates contain no hostnames.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BRAND_NAME` | `Preview Studio` | Name in the preview footer and audit payload |
| `DEMO_BASE_DOMAIN` | empty | Enables `https://<slug>.<domain>` preview URLs |
| `TRADE_DEMO_DATA_DIR` | `$XDG_DATA_HOME/trade-demo-engine` | Default bundle root and data directory |
| `TRADE_DEMO_TIMEOUT_S` | `5` | Per-request timeout in seconds |
| `TRADE_DEMO_WORKERS` | `4` | Parallel audit workers for `run` (capped at 32) |
| `TRADE_DEMO_LOG` | empty | Set to log preview-server requests |

Without `TRADE_DEMO_DATA_DIR`, bundles go under
`~/.local/share/trade-demo-engine/bundles/` on Linux.

## Customisation

**Add a vertical.** Append a `Vertical` entry to `src/trade_demo/verticals.py`.
Each profile supplies a title, service phrase, tagline, four services, three proof
points, three FAQs and two accent colours. The renderer does not need changes.

**Change the visual system.** Edit `CSS` in `src/trade_demo/templates.py`. Keep the
`__ACCENT__` and `__ACCENT_DARK__` slots; the renderer fills them per vertical.

**Change scoring.** Weights live in two places by design: `Check.points` in
`auditor.py` controls the opportunity score, and the weight maps in `scoring.py`
control the mobile, conversion and search dimensions. Both are plain integers.

**Change the layout.** `layout.py` holds the head, header, main and footer
fragments plus the contact-link builder. `renderer.py` only assembles them and
validates the result; there is no template engine to learn.

## Architecture

```
src/trade_demo/
  models.py      typed leads, checks, scores, reports, slug and phone helpers
  normalize.py   shared URL, host and e-mail validation rules
  config.py      environment-backed Settings and preview URL rules
  fetcher.py     HTTP client, per-origin reuse and the per-thread client pool
  auditor.py     DOM fact extraction and the table-driven check catalogue
  scoring.py     opportunity, mobile, conversion and search scores
  verticals.py   declarative trade profiles, aliases and the neutral fallback
  templates.py   conversion copy and the inline stylesheet
  layout.py      HTML fragments and the contact-link builder
  renderer.py    deterministic assembly and structural validation
  pipeline.py    intake parsing, concurrent audit orchestration and bundle writing
  preview.py     read-only local static server
  cli.py         argparse commands and output modes
```

The HTTP client keeps one connection per origin per worker thread, reads at most
400 KB per page, follows a bounded number of redirects and returns failures as
values. `pipeline.py` reserves every slug before work starts, so a concurrent batch
still produces the same folder names and result order as a serial one.
The renderer escapes every business field and serialises JSON-LD with `<` and `>`
escaped so a hostile business name cannot break out of the script element.

## Quality gates

```bash
python3 -m pytest -q              # hermetic unit and integration suite
ruff check .                      # lint
ruff format --check .             # formatting
trade-demo --version              # console entry point
```

The suite covers DOM auditing, every score dimension, all five verticals, slug
collisions, HTML escaping, bundle writing, batch intake, connection reuse,
concurrent audits, CLI exits and the preview server. `tests/test_quality.py` enforces the 350-line file cap, the 80-line
function cap and a public-data token scan across tracked files.

## Deploying

The output is static. Upload a bundle directory to any static host, or point a
wildcard preview domain at it and set `DEMO_BASE_DOMAIN`. Each bundle is
independent, so one bad lead cannot affect another. `audit.json` is safe to keep
next to the page: it contains no fetched HTML and no credentials.

## Licence

MIT. See `LICENSE`.
