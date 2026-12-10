import sqlite3
import time
from bs4 import BeautifulSoup
import pandas as pd
import requests

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    )
}

all_books = []

for page in range(1, 51):
  url = f"https://books.toscrape.com/catalogue/page-{page}.html"
  print(f"Парсимо сторінку {page} з 50...")

  response = requests.get(url, headers=headers)

  if response.status_code != 200:
    print("Сторінки закінчились.")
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

print(f"Готово! Всього зібрано книг: {len(all_books)}")


df = pd.DataFrame(all_books)
df.to_csv("all_books.csv", index=False, encoding="utf-8-sig")
df.to_excel("all_books.xlsx", index=False)


conn = sqlite3.connect("all_books.db")
cur = conn.cursor()
cur.execute("""
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT UNIQUE,
        price_gbp REAL,
        availability TEXT
    )
""")

for item in all_books:
  cur.execute(
      """
        INSERT OR IGNORE INTO books (title, price_gbp, availability)
        VALUES (?, ?, ?)
    """,
      (item["title"], item["price_gbp"], item["availability"]),
  )

conn.commit()
conn.close()
