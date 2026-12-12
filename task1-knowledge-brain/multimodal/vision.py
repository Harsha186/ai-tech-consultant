import base64
import hashlib
import os
from io import BytesIO
from pathlib import Path
import httpx
from PIL import Image
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI
from ingestion.parser import ExtractedImage

IMAGES_DIR = Path(__file__).resolve().parent.parent / "data" / "images"


async def process_article_images(
    client: httpx.AsyncClient,
    images: list[ExtractedImage],
    article_title: str,
) -> list[ExtractedImage]:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")

    for img in images:
        try:
            resp = await client.get(img.url, timeout=15.0)
            if resp.status_code != 200:
                continue

            raw_bytes = resp.content
            pil_img = Image.open(BytesIO(raw_bytes))
            width, height = pil_img.size

            if width < 120 or height < 80:
                continue

            img_hash = hashlib.md5(img.url.encode("utf-8")).hexdigest()
            ext = (pil_img.format or "PNG").lower()
            if ext == "jpeg":
                ext = "jpg"
            local_file = IMAGES_DIR / f"{img_hash}.{ext}"
            local_file.write_bytes(raw_bytes)
            img.local_path = f"/images/{img_hash}.{ext}"

            buf = BytesIO()
            pil_img.convert("RGB").save(buf, format="JPEG", quality=85)
            b64_data = base64.b64encode(buf.getvalue()).decode("utf-8")

            prompt = (
                f"You are indexing a help-center screenshot for '{article_title}' "
                f"(Section: '{img.section_heading}'). Surrounding article text: {img.surrounding_text}.\n"
                "Extract the exact UI menu paths, field labels, button names, settings toggles, and visible steps "
                "in 2-4 concise bullet points. If any label is blurry or unreadable, state that explicitly—do not guess."
            )

            if anthropic_key:
                a_client = AsyncAnthropic(api_key=anthropic_key)
                msg = await a_client.messages.create(
                    model="claude-haiku-4-5-20251001",
                    max_tokens=220,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64_data}},
                            {"type": "text", "text": prompt},
                        ],
                    }],
                )
                img.vision_description = msg.content[0].text.strip()
            elif gemini_key:
                g_client = AsyncOpenAI(
                    api_key=gemini_key,
                    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                )
                msg = await g_client.chat.completions.create(
                    model="gemini-2.5-flash",
                    max_tokens=220,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_data}"}},
                        ],
                    }],
                )
                img.vision_description = (msg.choices[0].message.content or "").strip()
            else:
                img.vision_description = f"[Image saved: {img.alt_text or 'screenshot'}]"
        except Exception as exc:
            img.vision_description = f"[Screenshot unreadable: {type(exc).__name__}]"

    return images