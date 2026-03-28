# lead_hunter

`lead_hunter` is a local-first Python CLI that scrapes public sources, normalizes lead records, scores them, and exports qualified leads to Excel.

## Install

```bash
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
python -m playwright install chromium
```

## Lightpanda

Default runtime is Lightpanda over CDP, with Chromium fallback through Playwright.

Environment variables:

```bash
LIGHTPANDA_MODE=local
LIGHTPANDA_HOST=127.0.0.1
LIGHTPANDA_PORT=9222
LIGHTPANDA_WS=
LIGHTPANDA_TOKEN=
LIGHTPANDA_BIN=lightpanda
```

Local mode:

```bash
lightpanda --host 127.0.0.1 --port 9222
python -m lead_hunter test-browsers
```

Remote mode:

```bash
set LIGHTPANDA_MODE=remote
set LIGHTPANDA_WS=wss://your-lightpanda-endpoint
set LIGHTPANDA_TOKEN=your-token
python -m lead_hunter test-browsers
```

## Run

```bash
python -m lead_hunter run --sources reddit,x,google_community --keywords "google business profile suspended,business listing scam,fake google support call,ownership conflict,fake reviews" --limit 100 --output ./exports/clients.xlsx
```

Config-based run:

```bash
python -m lead_hunter run --config config.yaml.example
```

Sample export:

```bash
python -m lead_hunter sample-export
```

Seed keywords:

```bash
python -m lead_hunter keywords seed
```

## Output

Workbook sheets:

- `Leads`
- `Summary`
- `Job Metadata`

## Notes

- Lightpanda is the default runtime. If a page open fails, `lead_hunter` retries with Playwright Chromium.
- Source adapters are included for Reddit, X, and Google Business Community.
- The export schema includes scoring, incident classification, owner intent, urgency, evidence, and contact enrichment fields.
