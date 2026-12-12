import asyncio
import xml.etree.ElementTree as ET
import httpx
from app.database import get_connection, utc_now
from ingestion.parser import parse_article_html
from multimodal.vision import process_article_images

SITEMAP_URL = "https://support.brilliantdirectories.com/support/sitemap.xml"
HEADERS = {"User-Agent": "AITechConsultant-CapstoneBot/1.0 (Educational RAG Indexer)"}


def parse_sitemap_xml(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    entries = []
    for url_el in root.findall(".//sm:url", ns):
        loc_el = url_el.find("sm:loc", ns)
        lastmod_el = url_el.find("sm:lastmod", ns)
        if loc_el is not None and loc_el.text:
            loc = loc_el.text.strip()
            # Focus on support articles
            if "/support/solutions/articles/" in loc:
                entries.append({
                    "url": loc,
                    "lastmod": lastmod_el.text.strip() if lastmod_el is not None and lastmod_el.text else "",
                })
    return entries


async def fetch_with_retry(client: httpx.AsyncClient, url: str, max_retries: int = 3) -> str:
    delay = 1.0
    for attempt in range(1, max_retries + 1):
        try:
            resp = await client.get(url, timeout=20.0)
            if resp.status_code == 200:
                return resp.text
            if resp.status_code in (404, 410):
                raise ValueError(f"Permanent HTTP {resp.status_code}")
            resp.raise_for_status()
        except ValueError:
            raise
        except Exception:
            if attempt == max_retries:
                raise
            await asyncio.sleep(delay)
            delay *= 2
    raise RuntimeError("Unreachable")


async def run_ingestion_job(limit: int | None = None, on_article_indexed=None) -> dict:
    conn = get_connection()
    cur = conn.cursor()

    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True) as client:
        sitemap_xml = await fetch_with_retry(client, SITEMAP_URL)
        sitemap_entries = parse_sitemap_xml(sitemap_xml)

        live_urls = {e["url"] for e in sitemap_entries}
        existing_rows = {
            row["url"]: dict(row)
            for row in cur.execute("SELECT * FROM crawl_manifest").fetchall()
        }

        # Mark removed URLs inactive so they stop appearing in RAG answers
        removed_count = 0
        for old_url, old_row in existing_rows.items():
            if old_url not in live_urls and old_row["is_active"] == 1:
                cur.execute(
                    "UPDATE crawl_manifest SET status='removed', is_active=0, updated_at=? WHERE url=?",
                    (utc_now(), old_url),
                )
                removed_count += 1

        # Queue new, changed, or previously failed pages
        to_process = []
        for entry in sitemap_entries:
            u = entry["url"]
            lm = entry["lastmod"]
            prev = existing_rows.get(u)
            if prev is None:
                cur.execute(
                    "INSERT INTO crawl_manifest (url, lastmod, status, is_active, updated_at) VALUES (?, ?, 'pending', 1, ?)",
                    (u, lm, utc_now()),
                )
                to_process.append(entry)
            elif prev["status"] != "completed" or (lm and lm != prev["lastmod"]):
                to_process.append(entry)

        conn.commit()

        if limit is not None:
            to_process = to_process[:limit]

        semaphore = asyncio.Semaphore(3)
        stats = {"queued": len(to_process), "completed": 0, "failed": 0, "removed": removed_count}

        async def worker(entry: dict) -> None:
            url = entry["url"]
            async with semaphore:
                await asyncio.sleep(0.5)  # Polite rate limit
                w_conn = get_connection()
                w_cur = w_conn.cursor()
                try:
                    html = await fetch_with_retry(client, url)
                    parsed = parse_article_html(url, html)
                    parsed.images = await process_article_images(client, parsed.images, parsed.title)

                    if on_article_indexed:
                        on_article_indexed(parsed)

                    w_cur.execute(
                        """UPDATE crawl_manifest
                           SET lastmod=?, content_hash=?, title=?, status='completed',
                               error_message=NULL, is_active=1, updated_at=?
                           WHERE url=?""",
                        (entry["lastmod"], parsed.content_hash, parsed.title, utc_now(), url),
                    )
                    w_conn.commit()
                    stats["completed"] += 1
                except Exception as exc:
                    w_cur.execute(
                        """UPDATE crawl_manifest
                           SET status='failed', retry_count=retry_count+1,
                               error_message=?, updated_at=?
                           WHERE url=?""",
                        (str(exc)[:300], utc_now(), url),
                    )
                    w_conn.commit()
                    stats["failed"] += 1
                finally:
                    w_conn.close()

        await asyncio.gather(*(worker(e) for e in to_process))

    conn.close()
    return stats