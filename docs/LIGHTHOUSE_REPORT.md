# Lighthouse report

Measured 2026-12-02 with Lighthouse 13.6.0, real headless Chromium, against
`manage.py runserver` on a clean seeded database. Raw JSON:
`artifacts/qa/lighthouse/*.json`, summary `artifacts/qa/lighthouse/summary.json`.

## 1. Scores

| Page | Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- | --- |
| `/en/` | 88 | 100 | 100 | 100 |
| `/bn/` | 86 | 100 | 100 | 100 |
| `/en/packages/` | 88 | 100 | 100 | 100 |
| `/en/packages/bangkok-ayutthaya-five-days/` | 89 | 100 | 100 | 100 |
| `/en/hotels/` | 90 | 100 | 100 | 100 |

## 2. Core metrics

| Page | Largest Contentful Paint | Cumulative Layout Shift | Total Blocking Time |
| --- | --- | --- | --- |
| `/en/` | 3.0 s | 0 | 0 ms |
| `/bn/` | 3.2 s | 0 | 0 ms |
| `/en/packages/` | 3.0 s | 0 | 0 ms |
| `/en/packages/bangkok-ayutthaya-five-days/` | 3.0 s | 0 | 0 ms |
| `/en/hotels/` | 2.9 s | 0 | 0 ms |

## 3. Remaining warnings

These are the only audits below full marks on the five pages. They are not
accessibility or SEO failures.

| Audit | Pages | Why |
| --- | --- | --- |
| First Contentful Paint | all five | development server, no compression, no CDN |
| Largest Contentful Paint | all five | the hero image is the LCP element and is served uncompressed |
| Speed Index | all five | follows from the same first-paint chain |
| Time to Interactive | all five | same chain |
| Reduce unused CSS | all five | Bootstrap ships components a given page does not use |
| Reduce unused JavaScript | all five | the Bootstrap bundle is loaded on every page |
| Use efficient cache lifetimes | all five | `runserver` sets no long-lived cache headers |
| Document request latency | all five | single-process development server |
| Network dependency tree | all five | Bootstrap, the Atlas stylesheet and the icon font are separate requests |
| Render-blocking requests | all five | the stylesheet chain blocks first paint |
| Total Blocking Time | `/bn/`, package detail | 90 ms and 180 ms; both under the 200 ms "good" threshold |
| Minimize main-thread work | `/bn/` | Bengali font fallback and Bootstrap initialisation |
| Max Potential First Input Delay | `/bn/`, package detail | follows the blocking time above |

The development server does not compress responses, does not serve HTTP/2 and
does not set long cache lifetimes, so performance scores here are a floor rather
than a production measurement. Accessibility and SEO audits are unaffected by
the serving stack and are fully green.

## 4. Reproduce

```
export CHROME_PATH=$HOME/.cache/ms-playwright/chromium-1194/chrome-linux/chrome
export LD_LIBRARY_PATH=$HOME/atlas-infra/browserlibs/usr/lib/x86_64-linux-gnu:$HOME/atlas-infra/browserlibs/lib/x86_64-linux-gnu
node ~/atlas-infra/a11y/node_modules/lighthouse/cli/index.js http://127.0.0.1:8000/en/ \
  --output=json --output-path=artifacts/qa/lighthouse/en-home.json \
  --chrome-flags="--headless=new --no-sandbox --disable-dev-shm-usage --disable-gpu"
```

The bundled libraries on `LD_LIBRARY_PATH` are required on this image: without
them Chrome cannot start and Lighthouse fails with "waiting for dynamic
debugging port".
