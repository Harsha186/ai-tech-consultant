import asyncio
import httpx
import os
import sys

# Ensure parent directory is on sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingestion.crawler import init_manifest_db, fetch_sitemap_urls, crawl_article
from retrieval.store import add_article_to_store, collection
from multimodal.vision_parser import describe_screenshot

async def run_batch_ingest(max_articles: int = 25):
    print("Initializing Manifest Database...")
    init_manifest_db()

    print("Fetching sitemap from Brilliant Directories...")
    urls = await fetch_sitemap_urls()
    print(f"Total URLs discovered in sitemap: {len(urls)}")

    # Filter for article pages (avoid generic directories / tags)
    article_urls = [u for u in urls if "/support/solutions/articles/" in u][:max_articles]
    print(f"Selected first {len(article_urls)} articles for ingestion.")

    semaphore = asyncio.Semaphore(2)  # Polite crawling
    async with httpx.AsyncClient(timeout=25.0) as client:
        indexed_count = 0
        for i, url in enumerate(article_urls, start=1):
            print(f"[{i}/{len(article_urls)}] Crawling: {url}")
            result = await crawl_article(client, url, semaphore)

            if not result:
                print(f"   -> Skipped or Failed: {url}")
                continue

            if result["status"] == "UNCHANGED":
                print(f"   -> Unchanged: {result['title']}")
                continue

            # Process screenshots if any
            image_descriptions = []
            for img_url in result.get("images", [])[:2]:  # Limit to 2 screenshots per article
                print(f"   -> Inspecting Screenshot: {img_url}")
                desc = await describe_screenshot(img_url, result["text"][:300])
                if desc:
                    image_descriptions.append(desc)

            add_article_to_store(
                url=result["url"],
                title=result["title"],
                text=result["text"],
                image_descriptions=image_descriptions
            )
            indexed_count += 1
            print(f"   -> Successfully indexed: {result['title']}")

    print(f"\nIngestion Complete! Total articles newly indexed: {indexed_count}")
    print(f"Total vector chunks currently in ChromaDB: {collection.count()}")

if __name__ == "__main__":
    asyncio.run(run_batch_ingest(max_articles=25))