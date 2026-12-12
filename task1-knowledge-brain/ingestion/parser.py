import hashlib
from dataclasses import dataclass, field
from urllib.parse import urljoin
from bs4 import BeautifulSoup, Tag


@dataclass
class ExtractedImage:
    url: str
    alt_text: str
    surrounding_text: str
    section_heading: str
    local_path: str | None = None
    vision_description: str | None = None


@dataclass
class ParsedArticle:
    url: str
    title: str
    content_hash: str
    sections: list[dict] = field(default_factory=list)
    images: list[ExtractedImage] = field(default_factory=list)


def parse_article_html(url: str, html: str) -> ParsedArticle:
    soup = BeautifulSoup(html, "lxml")

    # Remove boilerplate noise
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
        tag.decompose()

    title_tag = soup.find("h1")
    title = title_tag.get_text(" ", strip=True) if title_tag else url.split("/")[-1]

    # Locate main article container (Freshdesk / Brilliant Directories support layout)
    main_body = (
        soup.find("article")
        or soup.find("div", class_="article-body")
        or soup.find("div", id="article-body")
        or soup.body
        or soup
    )

    sections: list[dict] = []
    images: list[ExtractedImage] = []
    current_heading = title
    current_blocks: list[str] = []

    def flush_section() -> None:
        if current_blocks:
            sections.append({
                "heading": current_heading,
                "content": "\n".join(current_blocks).strip(),
                "image_urls": [
                    img.url for img in images if img.section_heading == current_heading
                ],
            })

    elements = main_body.find_all(["h1", "h2", "h3", "p", "li", "table", "img"])
    for idx, el in enumerate(elements):
        if not isinstance(el, Tag):
            continue

        if el.name in ("h1", "h2", "h3"):
            flush_section()
            current_heading = el.get_text(" ", strip=True) or current_heading
            current_blocks = []

        elif el.name == "img":
            src = el.get("src") or el.get("data-src")
            if not src or src.startswith("data:"):
                continue
            full_img_url = urljoin(url, src)
            prev_text = current_blocks[-1] if current_blocks else ""
            next_text = ""
            if idx + 1 < len(elements):
                next_text = elements[idx + 1].get_text(" ", strip=True)[:250]

            images.append(
                ExtractedImage(
                    url=full_img_url,
                    alt_text=(el.get("alt") or "").strip(),
                    surrounding_text=f"Before: {prev_text} | After: {next_text}".strip(),
                    section_heading=current_heading,
                )
            )

        elif el.name == "table":
            rows = []
            for tr in el.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                current_blocks.append("\n".join(rows))

        else:
            text = el.get_text(" ", strip=True)
            if text and (not current_blocks or text != current_blocks[-1]):
                current_blocks.append(text)

    flush_section()

    normalized_text = "\n\n".join(f"## {s['heading']}\n{s['content']}" for s in sections)
    content_hash = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()

    return ParsedArticle(
        url=url,
        title=title,
        content_hash=content_hash,
        sections=sections,
        images=images,
    )