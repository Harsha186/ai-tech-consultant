import asyncio
import hashlib
import sqlite3
import httpx
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "manifest.sqlite")

def init_manifest_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS manifest (
            url TEXT PRIMARY KEY,
            content_hash TEXT,
            status TEXT,
            last_crawled TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def get_crawled_record(url: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT content_hash, status FROM manifest WHERE url = ?", (url,))
    row = cur.fetchone()
    conn.close()
    return row

def update_manifest(url: str, content_hash: str, status: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO manifest (url, content_hash, status, last_crawled)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(url) DO UPDATE SET
            content_hash = excluded.content_hash,
            status = excluded.status,
            last_crawled = CURRENT_TIMESTAMP
    """, (url, content_hash, status))
    conn.commit()
    conn.close()

async def fetch_sitemap_urls(sitemap_url: str = "https://support.brilliantdirectories.com/support/sitemap.xml") -> list:
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        resp = await client.get(sitemap_url)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        urls = [elem.text.strip() for elem in root.iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc') if elem.text]
        return urls

def compute_hash(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()

async def crawl_article(client: httpx.AsyncClient, url: str, semaphore: asyncio.Semaphore) -> dict | None:
    async with semaphore:
        await asyncio.sleep(0.3)  # Polite crawling delay
        try:
            resp = await client.get(url, timeout=20.0, follow_redirects=True)
            if resp.status_code != 200:
                update_manifest(url, "", f"HTTP_{resp.status_code}")
                return None

            soup = BeautifulSoup(resp.text, "lxml")
            
            # Find the core article container
            article_body = soup.find("article") or soup.find("div", class_="content") or soup.find("main")
            if not article_body:
                update_manifest(url, "", "NO_CONTENT")
                return None

            title_elem = soup.find("h1")
            title = title_elem.get_text(strip=True) if title_elem else "Untitled Article"
            text_content = article_body.get_text(separator="\n", strip=True)
            
            if len(text_content) < 50:
                update_manifest(url, "", "TOO_SHORT")
                return None

            content_hash = compute_hash(text_content)
            
            # Extract screenshots/images from the article
            images = []
            for img in article_body.find_all("img"):
                src = img.get("src")
                if src and any(ext in src.lower() for ext in [".png", ".jpg", ".jpeg", ".webp"]):
                    if not src.startswith("http"):
                        src = "https://support.brilliantdirectories.com" + src
                    images.append(src)

            # Check if unchanged
            prev = get_crawled_record(url)
            if prev and prev[0] == content_hash:
                return {"url": url, "title": title, "status": "UNCHANGED"}

            update_manifest(url, content_hash, "INDEXED")
            return {
                "url": url,
                "title": title,
                "text": text_content,
                "content_hash": content_hash,
                "images": images,
                "status": "NEW_OR_UPDATED"
            }
        except Exception as e:
            update_manifest(url, "", f"ERROR: {str(e)[:50]}")
            return None