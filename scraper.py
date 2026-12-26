import sqlite3
import time
from bs4 import BeautifulSoup, Tag
import pandas as pd
import requests
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from urllib.parse import urljoin
import re


def create_session() -> requests.Session:
  session = requests.Session()
  session.headers.update({
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
      )
  })

  retry_strategy = Retry(
      total=3,
      backoff_factor=1,
      status_forcelist=[429, 500, 502, 503, 504],
      allowed_methods=["GET"],
  )

  adapter = HTTPAdapter(max_retries=retry_strategy)
  session.mount("https://", adapter)
  session.mount("http://", adapter)
  return session

def safe_text(element: Tag, selector: str, default: str = "") -> str:
    found = element.select_one(selector)
    return found.get_text(strip=True) if found else default

def safe_attr(element: Tag, selector: str, attr: str, default: str = "") -> str:
    found = element.select_one(selector)
    if not found:
        return default
    value = found.get(attr)
    return str(value).strip() if value else default

def clean_price(raw_price: str) -> float | None:
    if not raw_price:
        return None

    cleaned = re.sub(r"[\s\xa0\u202f]+", "", raw_price)
    match = re.search(r"\d+(?:[.,]\d+)?", cleaned)

    if not match:
        return None

    number_str = match.group(0).replace(",", ".")

    try:
        return float(number_str)
    except ValueError:
        return None


def parse_book_card(book: Tag, base_url: str) -> dict | None:
    title = safe_attr(book, "h3 a", "title") or safe_text(book, "h3 a")
    relative_url = safe_attr(book, "h3 a", "href")

    if not title or not relative_url:
        return None

    book_url = urljoin(base_url, relative_url)
    price_text = safe_text(book, "p.price_color")
    price = clean_price(price_text)
    availability = safe_text(book, "p.instock.availability", default="Unknown")

    return {
        "title": title,
        "price_gbp": price,
        "availability": availability,
        "url": book_url,
    }

def scrape_books():
  session = create_session()
  all_books = []

  for page in range(1, 51):
    url = f"https://books.toscrape.com/catalogue/page-{page}.html"
    print(f"Scraping page {page} of 50...")

    try:
      response = session.get(url, timeout=10)
      if response.status_code == 404:
        print("No more pages left.")
        break
      response.raise_for_status()
    except requests.RequestException as e:
      print(f"Connection error on page {page}: {e}")
      continue

    response.encoding = "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")
    books_html = soup.find_all("article", class_="product_pod")

    for book in books_html:
        item = parse_book_card(book, url)
        if item:
            all_books.append(item)

    time.sleep(1)

  return all_books


def save_data(books):
  if not books:
    print("No data to save.")
    return

  output_dir = Path("data")
  output_dir.mkdir(exist_ok=True)

  total_scraped = len(books)
  df = pd.DataFrame(books)
  df_unique = df.drop_duplicates(subset=["url"], keep="last")

  df_unique.to_csv(output_dir / "all_books.csv", index=False, encoding="utf-8-sig")
  df_unique.to_excel(output_dir / "all_books.xlsx", index=False)

  unique_count = len(df_unique)
  duplicates_count = total_scraped - unique_count

  unique_books = df_unique.to_dict(orient="records")

  with sqlite3.connect(output_dir / "all_books.db") as conn:
    cur = conn.cursor()
    cur.execute("""
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                price_gbp REAL,
                availability TEXT,
                url TEXT UNIQUE
            )
        """)
    cur.executemany(
        """
            INSERT INTO books (title, price_gbp, availability, url)
            VALUES (:title, :price_gbp, :availability, :url)
            ON CONFLICT(url) DO UPDATE SET
                title = excluded.title,
                price_gbp = excluded.price_gbp,
                availability = excluded.availability
        """,
        unique_books,
    )
    total_in_db = cur.execute("SELECT COUNT(*) FROM books").fetchone()[0]

  print("\n--- Scraping Summary ---")
  print(f"Total items scraped: {total_scraped}")
  print(f"Unique items saved:  {unique_count}")
  print(f"Duplicates removed:  {duplicates_count}")
  print(f"Total records in DB: {total_in_db}")
  print(f"Files updated in '{output_dir}/' (CSV, Excel, SQLite).")


if __name__ == "__main__":
  data = scrape_books()
  save_data(data)
