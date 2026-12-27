# Books Catalogue Web Scraper

[![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![BeautifulSoup4](https://img.shields.io/badge/BeautifulSoup4-43B02A?style=for-the-badge)](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
[![Pandas](https://img.shields.io/badge/Pandas-%23150458.svg?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)


A production-ready Python web scraping template for extracting structured product data from static HTML websites with complex or irregular layouts and exporting it into business-ready formats.

## Key Features
* **Fault-Tolerant HTML Parsing:** Safely extracts text and attributes (`safe_text`, `safe_attr`), preventing crashes when tags, prices, or attributes are missing or mixed with ad blocks.
* **Universal Price Normalization:** Cleans whitespace, non-breaking spaces, currency symbols, and price ranges using regex (`clean_price`), converting values into standardized `float` numbers.
* **Smart & Safe Pagination:** Dynamically follows "Next" links via `urljoin` while protecting against infinite loops (`visited_urls`), page depth limits (`max_pages`), anchor links, and broken URLs.
* **Anti-Ban & Network Resilience:** Features automatic encoding detection (`apparent_encoding`), broken SSL handling, randomized request delays, `User-Agent` rotation, optional proxy rotation (`PROXIES_LIST`), and adaptive backoff retries on `403`/`429` bans and `5xx` server errors.
* **Incremental SQLite Checkpoints & Resume:** Saves scraped items (`ON CONFLICT DO UPDATE`) and pagination progress (`state` table) after every single page. If interrupted by network failure, the scraper automatically resumes from the last saved checkpoint.
* **Local HTML Disk Caching:** Includes a debug mode (`USE_CACHE`) that caches downloaded HTML pages locally via MD5 URL hashing to test selectors offline without hitting the server.
* **Commercial Excel Formatting:** Exports sorted data to **CSV**, **SQLite (.db)**, and styled **Excel (.xlsx)** via `openpyxl`—complete with a frozen dark-blue header, auto-filters, zebra striping, grid borders, currency formatting (`£#,##0.00`), clickable hyperlinks, and conditional status highlighting (`In stock` / `Out of stock`).

## Technologies
* **Python 3**
* **Requests & urllib3** — HTTP session management, header/proxy rotation, and retry logic
* **BeautifulSoup4** — resilient DOM parsing
* **SQLite3** — relational storage with atomic page checkpoints and upsert deduplication
* **Pandas** — SQL querying and structured data export
* **OpenPyXL** — automated commercial styling and formatting for Excel reports

## Project Structure

```text
books-catalogue-web-scraper/
├── assets/
│   └── excel_preview.png   # Preview screenshot of the exported Excel file
├── data/                   # Output directory for scraped data and cache
│   ├── html_cache/         # Cached raw HTML pages (ignored by Git)
│   ├── all_books.csv       # Exported dataset in CSV format (ignored by Git)
│   ├── all_books.db        # SQLite database with scraped records (ignored by Git)
│   └── all_books.xlsx      # Formatted Excel workbook (ignored by Git)
├── scraper.py              # Main script to scrape, parse, and export book data
├── requirements.txt        # Direct project dependencies
├── LICENSE                 # Project license
└── README.md               # Project documentation
```

## Console Output
```text
Scraping page 1: https://books.toscrape.com/
Scraping page 2: https://books.toscrape.com/catalogue/page-2.html
...
Scraping page 50: https://books.toscrape.com/catalogue/page-50.html

--- Scraping Summary ---
Items processed in this run: 1000
Total unique records in DB: 1000
Files exported to 'data/' (CSV, Excel, SQLite).
```

## Example Output

![Styled Excel Output](assets/excel_preview.png)

## How to Run
1. Clone the repository and navigate to the project folder:
   ```bash
   git clone https://github.com/Tvinny-sun/books-catalogue-web-scraper
   cd books-catalogue-web-scraper
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # For Windows:
   .venv\Scripts\activate
   # For macOS/Linux:
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the script (output files will be generated in the `data/` folder):
   ```bash
   python scraper.py
   ```
   
## Disclaimer

This project was created strictly for educational and portfolio demonstration purposes. Always respect target websites' Terms of Service, `robots.txt` directives, and reasonable rate limits when running automated data extraction scripts.
