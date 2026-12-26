import random
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup, Tag


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]

PROXIES_LIST: list[str] = []


def create_session() -> requests.Session:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    session = requests.Session()
    session.headers.update({
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "uk-UA,uk;q=0.9,en-US;q=0.8,en;q=0.7",
        "Connection": "keep-alive",
    })
    return session

def safe_text(element: Tag, selector: str, default: str = "") -> str:
    found = element.select_one(selector)
    return found.get_text(strip=True) if found else default

def safe_attr(element: Tag, selector: str, attr: str, default: str = "") -> str:
    found = element.select_one(selector)
    if not found:
        return default
    value = found.get(attr)
    if isinstance(value, list):
        return " ".join(str(item) for item in value).strip()
    return str(value).strip() if value is not None else default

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

def get_next_page_url(soup: BeautifulSoup, current_url: str) -> str | None:
    next_link = soup.select_one("li.next a")
    if not next_link:
        return None

    href = next_link.get("href")
    if not href or str(href).startswith(("#", "javascript:")):
        return None

    return urljoin(current_url, str(href).strip())

def fetch_page(
    session: requests.Session,
    url: str,
    proxies_list: list[str] | None = None,
    max_ban_retries: int = 3,
) -> str | None:
    for attempt in range(1, max_ban_retries + 1):
        session.headers["User-Agent"] = random.choice(USER_AGENTS)
        proxy_url = random.choice(proxies_list) if proxies_list else None
        proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

        try:
            response = session.get(url, timeout=15, verify=False, proxies=proxies)

            if response.status_code == 404:
                print("Page not found (404). Stopping.")
                return None

            if response.status_code in (403, 429):
                wait_time = random.uniform(30, 60) * attempt
                print(f"Blocked ({response.status_code}) on {url}. Waiting {wait_time:.1f}s (attempt {attempt}/{max_ban_retries})...")
                time.sleep(wait_time)
                continue
            
            if response.status_code in (500, 502, 503, 504):
                wait_time = random.uniform(5, 10) * attempt
                print(f"Server error ({response.status_code}) on {url}. Retrying in {wait_time:.1f}s (attempt {attempt}/{max_ban_retries})...")
                time.sleep(wait_time)
                continue

            response.raise_for_status()
            response.encoding = response.apparent_encoding or "utf-8"
            time.sleep(random.uniform(1.5, 3.5))
            return response.text

        except requests.RequestException as e:
            print(f"Request error on {url}: {e}")
            if attempt == max_ban_retries:
                return None
            time.sleep(random.uniform(3, 7))

    return None

def scrape_books(db_path: Path, start_url: str) -> int:
    session = create_session()
    current_url: str | None = get_resume_url(db_path, start_url)
    if current_url != start_url:
        print(f"Resuming from checkpoint: {current_url}")

    visited_urls: set[str] = set()
    page_count = 0
    max_pages = 1000
    total_scraped = 0

    while current_url and page_count < max_pages:
        if current_url in visited_urls:
            print(f"Loop detected at {current_url}. Stopping.")
            break
        visited_urls.add(current_url)

        page_count += 1
        print(f"Scraping page {page_count}: {current_url}")

        html = fetch_page(session, current_url, PROXIES_LIST)
        if not html:
            break

        soup = BeautifulSoup(html, "html.parser")
        books_html = soup.find_all("article", class_="product_pod")
        if not books_html:
            print("No items found on page. Stopping.")
            break

        page_items: list[dict] = []
        for book in books_html:
            item = parse_book_card(book, current_url)
            if item:
                page_items.append(item)

        next_url = get_next_page_url(soup, current_url)
        save_checkpoint(db_path, page_items, next_url)

        total_scraped += len(page_items)
        current_url = next_url

    return total_scraped

DB_PATH = Path("data") / "all_books.db"

def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                price_gbp REAL,
                availability TEXT,
                url TEXT UNIQUE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS state (
                key TEXT PRIMARY KEY,
                val TEXT
            )
        """)

def get_resume_url(db_path: Path, default_url: str) -> str:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT val FROM state WHERE key = 'next_url'"
        ).fetchone()
    return row[0] if row and row[0] else default_url


def save_checkpoint(db_path: Path, items: list[dict], next_url: str | None) -> None:
    with sqlite3.connect(db_path) as conn:
        if items:
            conn.executemany(
                """
                INSERT INTO items (title, price_gbp, availability, url)
                VALUES (:title, :price_gbp, :availability, :url)
                ON CONFLICT(url) DO UPDATE SET
                    title = excluded.title,
                    price_gbp = excluded.price_gbp,
                    availability = excluded.availability
                """,
                items,
            )
        if next_url:
            conn.execute(
                """
                INSERT INTO state (key, val) VALUES ('next_url', ?)
                ON CONFLICT(key) DO UPDATE SET val = excluded.val
                """,
                (next_url,),
            )
        else:
            conn.execute("DELETE FROM state WHERE key = 'next_url'")


def export_data(db_path: Path, scraped_in_session: int) -> None:
    output_dir = db_path.parent
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT title, price_gbp, availability, url FROM items",
            conn,
        )

    if df.empty:
        print("No data in database to export.")
        return

    df.to_csv(output_dir / "all_books.csv", index=False, encoding="utf-8-sig")
    df.to_excel(output_dir / "all_books.xlsx", index=False)

    print("\n--- Scraping Summary ---")
    print(f"Items processed in this run: {scraped_in_session}")
    print(f"Total unique records in DB: {len(df)}")
    print(f"Files exported to '{output_dir}/' (CSV, Excel, SQLite).")


if __name__ == "__main__":
    START_URL = "https://books.toscrape.com/"
    init_db(DB_PATH)
    scraped_count = scrape_books(DB_PATH, START_URL)
    export_data(DB_PATH, scraped_count)

