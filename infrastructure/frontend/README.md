# Frontend

The two pages of the Case File Analyzer stack, built with React, Tailwind CSS and Vite:

- **`index.html` (Pipeline):** Parse and Vectorize buttons. Each one starts a background run and follows it until it finishes.
- **`analytics.html` (Analytics):** a Visualize button that charts the latest Vectorize run with Plotly. Every chart has a table view.

The build is static files: `deploy.ps1` uploads `dist/` to the website bucket.

## Requirements

Node 22.22.2 or newer, or 24.15 or newer (`.node-version` says 24). If your system Node is older, install a newer one with fnm:

```powershell
fnm install 24
fnm use          # inside this folder; reads .node-version
```

## Local development

```powershell
cd infrastructure/frontend
npm ci
npm run dev      # http://127.0.0.1:5173/ (Pipeline) and /analytics.html
```

The dev server needs no AWS and no Python. It answers `/config.json` itself, and `/api` goes to a mock of the pipeline API (`mock/mockApi.js`):

- Runs go queued → running → succeeded over about 7 seconds, and a second click while a run is going gets a 409.
- `/api/visualize` returns the sample payload in `src/test/fixtures/visualize-payload.json`.

To try the other states, set these variables before `npm run dev` (PowerShell: `$env:MOCK_FAIL = "parse"`):

| Variable | Effect |
|---|---|
| `MOCK_FAIL=parse,vectorize` | runs of those routes fail |
| `MOCK_NO_DATA=1` | `/api/visualize` returns 404, like a stack with nothing vectorized |
| `MOCK_PAYLOAD=path\to\payload.json` | serve another payload |
| `API_PROXY_TARGET=https://….execute-api.….amazonaws.com` | proxy `/api` to a deployed stack instead of the mock (same origin, so no CORS setup is needed) |

The sample payload comes from `build_visualization_payload` on the parsed samples. To regenerate it, run the "Chart data for the analytics page" section of `examples/json_parser/vectorize_json.ipynb` and save its output over the fixture.

## Commands

| Command | What it does |
|---|---|
| `npm run dev` | dev server with hot reload, plus the mock API |
| `npm test` | Vitest: chart and format helpers, the mock API, and both pages (jsdom, with Plotly stubbed) |
| `npm run lint` | ESLint, including the React hooks and React Compiler rules |
| `npm run build` | production build into `dist/` |
| `npm run preview` | serve `dist/` with the same mock API |
| `npm run check` | lint, test and build |

## Runtime config

The pages read `config.json` from their own folder at startup: `{"apiEndpoint": "https://…"}` (see `config.example.json`). The API endpoint isn't compiled into the build, so one build works for any stack. `deploy.ps1` writes `config.json` into `dist/` from the stack's `ApiEndpoint` output. Without it, both pages show a banner and disable their buttons.

## Layout

```
src/
  pipeline.jsx, analytics.jsx   entry points (one per page)
  styles.css                    Tailwind, plus light/dark color roles as CSS variables
  lib/                          config, API client (polling), formatting, run summaries
  charts/                       pure Plotly figure builders: (data, theme) -> {traces, layout}
  theme/                        chart colors read from the CSS variables; redraws on theme change
  components/                   Layout, Button, Card, Banner, DataTable, StatusBadge, PlotlyChart
  pipeline/                     PipelinePage, RunPanel, useRun (start/follow a background run)
  analytics/                    AnalyticsPage and its chart cards
mock/mockApi.js                 the dev/preview mock API
```

Plotly is bundled from npm (`plotly.js-dist-min`) as its own chunk, loaded only when a chart draws, so the pipeline page never downloads it.
