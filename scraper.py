import sqlite3
import time
from bs4 import BeautifulSoup
import pandas as pd
import requests
from pathlib import Path


def scrape_books():
  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
      )
  }
  all_books = []

  for page in range(1, 51):
    url = f"https://books.toscrape.com/catalogue/page-{page}.html"
    print(f"Scraping page {page} of 50...")

    try:
      response = requests.get(url, headers=headers, timeout=10)
      if response.status_code != 200:
        print("No more pages left.")
        break
    except requests.RequestException as e:
      print(f"Connection error on page {page}: {e}")
      break

    response.encoding = "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")
    books_html = soup.find_all("article", class_="product_pod")

    for book in books_html:
      title = book.h3.a["title"]
      price_text = book.find("p", class_="price_color").text
      price = float(price_text.replace("£", "").strip())
      availability = book.find("p", class_="instock availability").text.strip()

      all_books.append(
          {"title": title, "price_gbp": price, "availability": availability}
      )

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
  df_unique = df.drop_duplicates(subset=["title"], keep="last")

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
                title TEXT UNIQUE,
                price_gbp REAL,
                availability TEXT
            )
        """)
    cur.executemany(
        """
            INSERT INTO books (title, price_gbp, availability)
            VALUES (:title, :price_gbp, :availability)
            ON CONFLICT(title) DO UPDATE SET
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
