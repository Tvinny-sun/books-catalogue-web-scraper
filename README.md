# Books Catalogue Web Scraper

[![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![BeautifulSoup4](https://img.shields.io/badge/BeautifulSoup4-43B02A?style=for-the-badge)](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
[![Pandas](https://img.shields.io/badge/Pandas-%23150458.svg?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)


An automated Python web scraper for extracting product data (title, price, availability) from a multi-page catalogue and exporting it into business-ready formats.

## Features
* **Resilient HTTP Requests:** Uses `requests.Session` with automatic retries and exponential backoff (`urllib3.util.retry.Retry`) to handle transient network and server errors gracefully.
* **Smart Pagination:** Iterates across all catalogue pages and stops cleanly upon reaching a `404` response.
* **Data Cleaning & Deduplication:** Converts prices to numeric `float` format and removes duplicate entries via `pandas` before saving, ensuring consistent records across all outputs.
* **Database Upsert:** Uses SQLite `ON CONFLICT DO UPDATE` to insert new books and automatically refresh prices and stock status on subsequent runs.
* **Multi-Format Export:** Saves cleaned results simultaneously to **CSV**, **Excel (.xlsx)**, and **SQLite (.db)** inside a local `data/` directory (ignored in Git) and prints a detailed scraping summary.

## Technologies
* **Python 3**
* **Requests & urllib3** — HTTP session pooling and automatic retry handling
* **BeautifulSoup4** — HTML tree parsing
* **Pandas & OpenPyXL** — data deduplication, processing, and exporting to CSV/Excel
* **SQLite3** — relational storage with upsert conflict resolution

## Console Output
```text
Scraping page 1 of 50...
...
Scraping page 50 of 50...

--- Scraping Summary ---
Total items scraped: 1000
Unique items saved:  999
Duplicates removed:  1
Total records in DB: 999
Files updated in 'data/' (CSV, Excel, SQLite).
```

## Example Output

| Title | Price (£) | Availability |
| :--- | :---: | :--- |
| A Light in the Attic | 51.77 | In stock |
| Tipping the Velvet | 53.74 | In stock |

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
