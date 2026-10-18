import base64
import httpx
import os
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")

def get_claude_client():
    if not anthropic_api_key:
        return None
    return Anthropic(api_key=anthropic_api_key)

async def describe_screenshot(image_url: str, nearby_context: str = "") -> str:
    client = get_claude_client()
    if not client:
        return ""
        
    try:
        async with httpx.AsyncClient(timeout=10.0) as http_client:
            res = await http_client.get(image_url)
            if res.status_code != 200:
                return ""
            image_bytes = res.content
            media_type = res.headers.get("content-type", "image/png").split(";")[0]
            if media_type not in ["image/png", "image/jpeg", "image/webp", "image/gif"]:
                media_type = "image/png"
            b64_image = base64.b64encode(image_bytes).decode("utf-8")

        prompt = f"""This is a screenshot from the Brilliant Directories knowledge base.
Nearby article text: {nearby_context[:300]}

Extract:
1. Exact UI tabs, menus, or dropdown names visible
2. Form field labels, checkboxes, and toggle states
3. Any warnings, tooltips, or instructions shown in the graphic

Be concise and direct. If the image is a decorative banner or illegible, respond with 'NO_UI_DETAILS'."""

        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=250,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": b64_image
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }]
        )
        result = response.content[0].text.strip()
        return "" if "NO_UI_DETAILS" in result else result
    except Exception:
        return ""