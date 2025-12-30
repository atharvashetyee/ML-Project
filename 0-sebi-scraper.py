from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import requests
import os
import re
import time
from urllib.parse import urljoin

BASE_URL = "https://www.sebi.gov.in"
START_URL = (
    "https://www.sebi.gov.in/sebiweb/home/HomeAction.do"
    "?doListing=yes&sid=3&ssid=15&smid=11"
)

SAVE_DIR = "sebi_rhp_pdfs"
os.makedirs(SAVE_DIR, exist_ok=True)


def clean(text):
    text = re.sub(r'[<>:"/\\|?*]', '', text)
    return re.sub(r'\s+', '_', text)[:200]


def extract_pdf_links(detail_url):
    r = requests.get(detail_url, timeout=30)
    soup = BeautifulSoup(r.text, "html.parser")

    pdfs = set()
    for a in soup.find_all("a", href=True):
        if ".pdf" in a["href"].lower():
            pdfs.add(urljoin(BASE_URL, a["href"]))

    matches = re.findall(r"/sebi_data/attachdocs/[^\s\"']+\.pdf", r.text, re.I)
    for m in matches:
        pdfs.add(urljoin(BASE_URL, m))

    return list(pdfs)


def download_pdf(url, filename, retries=3):
    path = os.path.join(SAVE_DIR, filename)

    if os.path.exists(path):
        print("  ⏩ Exists:", filename)
        return

    for attempt in range(1, retries + 1):
        try:
            print(f"  📥 Downloading (attempt {attempt})")

            with requests.get(
                url,
                stream=True,
                timeout=120,
                headers={"User-Agent": "Mozilla/5.0"}
            ) as r:

                r.raise_for_status()

                with open(path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)

            # Validate PDF header
            with open(path, "rb") as f:
                if f.read(4) != b"%PDF":
                    raise ValueError("Invalid PDF header")

            print("  ✅ Downloaded:", filename)
            return

        except Exception as e:
            print(f"  ⚠️ Download failed: {e}")

            if os.path.exists(path):
                os.remove(path)

            if attempt == retries:
                print("  ❌ Giving up after retries")
                return

            time.sleep(3)



def scrape_pages(max_pages=10):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        page.goto(START_URL, timeout=60000)
        time.sleep(3)

        for page_no in range(1, max_pages + 1):
            print(f"\n📄 PAGE {page_no}")
            print("=" * 70)

            if page_no > 1:
                page.evaluate(f"searchFormNewsList('n','{page_no}')")
                time.sleep(3)

            soup = BeautifulSoup(page.content(), "html.parser")
            table = soup.find("table")
            rows = table.find_all("tr")[1:]

            for row in rows:
                tds = row.find_all("td")
                if len(tds) < 2:
                    continue

                date = tds[0].get_text(strip=True)
                a = tds[1].find("a")
                title = a.get_text(strip=True)
                detail_url = urljoin(BASE_URL, a["href"])

                if "RHP" not in title.upper():
                    continue

                print("➡", title)

                pdfs = extract_pdf_links(detail_url)
                for i, pdf in enumerate(pdfs, 1):
                    fname = f"{clean(date)}_{clean(title)}"
                    if len(pdfs) > 1:
                        fname += f"_part{i}"
                    fname += ".pdf"

                    download_pdf(pdf, fname)

        browser.close()


if __name__ == "__main__":
    scrape_pages(max_pages=10)
