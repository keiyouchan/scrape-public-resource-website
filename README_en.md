# Public Resource Transaction Scraper

A scraper for the [China Public Resource Trading Platform](https://www.ggzy.gov.cn/his/information/pubTradingInfo) that downloads procurement announcement lists and full-text details by keyword, date range, and province/city filters. Exports to CSV, Excel, or Parquet.

Supports **full-year scraping in one run**: automatically loops month by month, saves each month to its own output file, and skips months that exceed the platform's 50-page limit with a clear summary at the end.

---

## File Structure

```
.
├── config.py   # Query parameters and API settings (edit only this file before each run)
├── main.py     # Core scraper logic (PublicResource class + entry point)
├── output/     # Output directory (auto-created, one file per month)
├── logs/       # Progress log directory (auto-created)
└── README_en.md
```

---

## Requirements

Python 3.10+

```bash
pip install requests pandas beautifulsoup4 openpyxl
```

---

## Quick Start

**Step 1 — edit `config.py`**

```python
YEAR     = 2022           # Year to scrape
MONTHS   = None           # None = all 12 months; or a list like [1, 3, 6]
KEYWORDS = "分布式光伏"    # Keyword filter; None = no filter
```

**Step 2 — run**

```bash
python main.py
```

The script loops through each month, saves listing data to `output/`, and saves detail text to the corresponding `_details_` file. Progress is recorded in `logs/progress.json`; interrupted runs resume from where they left off.

---

## Configuration

### Query parameters (top of `config.py` — the only section you normally touch)

| Variable | Type | Description |
|----------|------|-------------|
| `YEAR` | `int` | Year to scrape |
| `MONTHS` | `list \| None` | `None` = full year; or specify months, e.g. `[1, 3, 6]` |
| `KEYWORDS` | `str \| None` | Keyword filter; `None` = no filter |
| `DEAL_PROVINCE` | `str \| None` | Province filter, e.g. `"广东"`; `None` = no filter |
| `DEAL_CITY` | `str \| None` | City filter, e.g. `"广州"`; `None` = no filter |
| `MAX_PAGES` | `int \| None` | Max pages to scrape per month; `None` = all (platform cap: 50) |

### Output directory settings

| Variable | Default | Description |
|----------|---------|-------------|
| `OUTPUT_DIR` | `"output"` | Directory for listing and detail CSV files |
| `LOG_DIR` | `"logs"` | Directory for progress logs |
| `FILE_PREFIX` | `"rooftop_solar"` | Prefix for all output filenames |
| `JSON_FILE` | `"logs/progress.json"` | Shared resume-progress file (all months) |

Output filenames are generated automatically by `get_file_paths()`:

```
output/{prefix}_{start_date}_{end_date}_{keywords}.csv          # listing data
output/{prefix}_{start_date}_{end_date}_{keywords}_details.csv  # detail text
```

### Output format

Default output is `.csv` (UTF-8 BOM, opens directly in Excel). To change the format, update the file extension in `get_file_paths()`:

| Extension | Format | Notes |
|-----------|--------|-------|
| `.csv` | CSV | UTF-8 BOM; opens in Excel without import wizard |
| `.xlsx` | Excel | Best compatibility |
| `.parquet` | Parquet | Recommended for large datasets; fast read/write |

### Request behavior (rarely needs changing)

| Variable | Default | Description |
|----------|---------|-------------|
| `REQUEST_INTERVAL` | `5` | Delay between listing page requests (seconds) |
| `DETAIL_INTERVAL` | `(5, 10)` | Random delay range for detail page requests (seconds) |
| `MAX_RETRIES` | `3` | Automatic retries on network errors |
| `TIMEOUT` | `15` | Per-request timeout (seconds) |

---

## Output Fields

| Column | File | Description |
|--------|------|-------------|
| `id` | listing + details | Unique record identifier, used for deduplication |
| `projectName` | listing + details | Project name |
| `fullText` | details file | Full page text (plain text; newlines replaced with spaces) |

All other fields (e.g. `url`, `dealName`, `dealTime`) are returned as-is from the API; field names follow the actual API response.

---

## Resume Support

- **Listing scraping**: `logs/progress.json` records the last completed page for each month. Re-running after an interruption picks up from that page.
- **Detail scraping**: Deduplicates by `id`; already-saved records are skipped automatically.
- Each month's progress is stored under its own task key (containing the date range), so months never interfere with each other.

---

## 50-Page Limit

The platform returns at most 50 pages (~1,000 records) per query. When a month exceeds this limit, the script:

1. Logs a warning and skips that month
2. Prints a summary of all skipped months at the end of the run

**How to handle over-limit months:**

- **Split by week**: set `MONTHS` to the single affected month, then manually adjust the date range to a shorter window (e.g. one week at a time) and run in batches
- **Filter by province/city**: set `DEAL_PROVINCE` or `DEAL_CITY` to narrow the result set

---

## FAQ

**Q: The script returns "no data found" or `code:800`**

The platform has bot-detection on non-browser requests. Likely causes:
1. Your IP has been temporarily blocked — switch networks (VPN or mobile hotspot) and retry
2. The site requires a JavaScript-rendered cookie — switch to Playwright to simulate a real browser

**Q: How do I scrape only specific months instead of the full year?**

Set `MONTHS` to a list, e.g. `MONTHS = [3, 6, 9, 12]`.

**Q: How do I skip detail scraping and only download the listing?**

Comment out the `pubres.get_all_item_details(...)` call at the bottom of `main.py`.

**Q: How do I scrape across multiple years?**

Change `YEAR` and run once per year. Output filenames include the date range, so files never overwrite each other, and each year's resume progress is tracked independently.
