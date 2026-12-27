import random
import re
import sqlite3
import time
import hashlib
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
import urllib3
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import Cell
from bs4 import BeautifulSoup, Tag

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]

BASE_URL = "https://books.toscrape.com/"
MAX_PAGES = 1000
REQUEST_TIMEOUT = 15
MAX_BAN_RETRIES = 3
DELAY_RANGE = (1.5, 3.5)

USE_CACHE = True
DATA_DIR = Path("data")
CACHE_DIR = DATA_DIR / "html_cache"
DB_PATH = DATA_DIR / "all_books.db"
CSV_FILENAME = "all_books.csv"
EXCEL_FILENAME = "all_books.xlsx"
MAX_EXCEL_COL_WIDTH = 50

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

def get_cache_path(url: str, cache_dir: Path = CACHE_DIR) -> Path:
    url_hash = hashlib.md5(url.encode("utf-8")).hexdigest()
    return cache_dir / f"{url_hash}.html"

def fetch_page(
    session: requests.Session,
    url: str,
    proxies_list: list[str] | None = None,
    max_ban_retries: int = MAX_BAN_RETRIES,
    use_cache: bool = False,
) -> str | None:
    cache_file = get_cache_path(url)
    if use_cache and cache_file.exists():
        print(f"  [CACHE] Loaded from {cache_file.name}")
        return cache_file.read_text(encoding="utf-8")

    for attempt in range(1, max_ban_retries + 1):
        session.headers["User-Agent"] = random.choice(USER_AGENTS)
        proxy_url = random.choice(proxies_list) if proxies_list else None
        proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT, verify=False, proxies=proxies)

            if response.status_code == 404:
                print("Page not found (404). Stopping.")
                return None

            if response.status_code in (403, 429):
                wait_time = random.uniform(30, 60) * attempt
                print(
                    f"Blocked ({response.status_code}) on {url}. "
                    f"Waiting {wait_time:.1f}s (attempt {attempt}/{max_ban_retries})..."
                )
                time.sleep(wait_time)
                continue

            if response.status_code in (500, 502, 503, 504):
                wait_time = random.uniform(5, 10) * attempt
                print(
                    f"Server error ({response.status_code}) on {url}. "
                    f"Retrying in {wait_time:.1f}s (attempt {attempt}/{max_ban_retries})..."
                )
                time.sleep(wait_time)
                continue

            response.raise_for_status()
            response.encoding = response.apparent_encoding or "utf-8"
            html = response.text

            if use_cache:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(html, encoding="utf-8")

            time.sleep(random.uniform(*DELAY_RANGE))
            return html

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
    max_pages = MAX_PAGES
    total_scraped = 0

    while current_url and page_count < max_pages:
        if current_url in visited_urls:
            print(f"Loop detected at {current_url}. Stopping.")
            break
        visited_urls.add(current_url)

        page_count += 1
        print(f"Scraping page {page_count}: {current_url}")

        html = fetch_page(session, current_url, PROXIES_LIST, use_cache=USE_CACHE)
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

def format_excel(file_path: Path, max_col_width: int = MAX_EXCEL_COL_WIDTH) -> None:
    wb = load_workbook(file_path)
    ws = wb.active
    if ws is None:
        return

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    zebra_fill = PatternFill(start_color="EDF2F8", end_color="EDF2F8", fill_type="solid")
    thin_side = Side(style="thin", color="D9D9D9")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    in_stock_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    in_stock_font = Font(color="375623", bold=True)
    out_stock_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    out_stock_font = Font(color="9C0006", bold=True)
    link_font = Font(color="0563C1", underline="single")

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = cell_border

    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    headers = {str(cell.value): idx for idx, cell in enumerate(ws[1], start=1)}

    for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        is_even = row_idx % 2 == 0
        for cell in row:
            cell.border = cell_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if is_even:
                cell.fill = zebra_fill

        for col_name, col_idx in headers.items():
            if "price" in col_name.lower():
                price_cell = ws.cell(row=row_idx, column=col_idx)
                if isinstance(price_cell.value, (int, float)):
                    price_cell.number_format = "£#,##0.00"
                    price_cell.alignment = Alignment(horizontal="right", vertical="center")

        if "availability" in headers:
            avail_cell = ws.cell(row=row_idx, column=headers["availability"])
            val = str(avail_cell.value or "").lower()
            avail_cell.alignment = Alignment(horizontal="center", vertical="center")
            if "out of stock" in val or "немає" in val:
                avail_cell.fill = out_stock_fill
                avail_cell.font = out_stock_font
            elif "in stock" in val or "наявності" in val:
                avail_cell.fill = in_stock_fill
                avail_cell.font = in_stock_font

        if "url" in headers:
            url_cell = ws.cell(row=row_idx, column=headers["url"])
            url_val = str(url_cell.value or "")
            if url_val.startswith("http") and isinstance(url_cell, Cell):
                url_cell.hyperlink = url_val
                url_cell.font = link_font

    for col in ws.columns:
        col_idx = col[0].column
        if col_idx is None:
            continue
        col_letter = get_column_letter(col_idx)
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws.column_dimensions[col_letter].width = min(max_len + 4, max_col_width)

    wb.save(file_path)

def export_data(db_path: Path, scraped_in_session: int) -> None:
    output_dir = db_path.parent
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            """
            SELECT title, price_gbp, availability, url
            FROM items
            ORDER BY availability ASC, price_gbp ASC
            """,
            conn,
        )

    if df.empty:
        print("No data in database to export.")
        return

    df.to_csv(output_dir / CSV_FILENAME, index=False, encoding="utf-8-sig")

    excel_path = output_dir / EXCEL_FILENAME
    df.to_excel(excel_path, index=False)
    format_excel(excel_path)

    print("\n--- Scraping Summary ---")
    print(f"Items processed in this run: {scraped_in_session}")
    print(f"Total unique records in DB: {len(df)}")
    print(f"Files exported to '{output_dir}/' (CSV, Excel, SQLite).")

if __name__ == "__main__":
    init_db(DB_PATH)
    scraped_count = scrape_books(DB_PATH, BASE_URL)
    export_data(DB_PATH, scraped_count)

