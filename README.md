# Books Catalogue Web Scraper

An automated Python web scraper for extracting product data (title, price, availability) from a multi-page catalogue and exporting it into business-ready formats.

## Features
* Pagination handling (collects data across all catalogue pages).
* Data cleaning and type casting (prices are converted to numeric `float` format).
* Duplicate prevention when writing records to the database.
* Simultaneous export to three formats: **CSV**, **Excel (.xlsx)**, and **SQLite (.db)**.

## Technologies
* **Python 3**
* **Requests** — HTTP requests to the server
* **BeautifulSoup4** — HTML tree parsing
* **Pandas & OpenPyXL** — tabular data processing and exporting to CSV/Excel
* **SQLite3** — storing data in a relational database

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
4. Run the script:
   ```bash
   python scraper.py
   ```
