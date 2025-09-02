from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Optional

from PIL import Image

try:
    from mistralai import Mistral
except Exception:  # pragma: no cover
    Mistral = None  # type: ignore


VISION_PROMPT = (
    "Tu es un moteur OCR. Lis précisément le texte de l'image (facture) et renvoie uniquement le texte brut."
)


def encode_image_to_base64(image_path: str | Path) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def mistral_available() -> bool:
    return bool(os.environ.get("MISTRAL_API_KEY")) and Mistral is not None


def ocr_with_mistral(image_path: str | Path, model: Optional[str] = None) -> str:
    if not mistral_available():
        raise RuntimeError("Mistral OCR not available: missing API key or package")

    api_key = os.environ.get("MISTRAL_API_KEY")
    model_name = model or os.environ.get("MISTRAL_VISION_MODEL", "pixtral-large-latest")

    client = Mistral(api_key=api_key)

    # Convert image to base64 and send as image input
    b64 = encode_image_to_base64(image_path)

    try:
        resp = client.chat.complete(
            model=model_name,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_PROMPT},
                        {"type": "image", "image": {"data": b64, "mime_type": "image/png"}},
                    ],
                }
            ],
            temperature=0.0,
        )
        # Extract text from response
        content = resp.choices[0].message.content  # type: ignore[attr-defined]
        if isinstance(content, list):
            # Some SDKs return list of content blocks
            combined = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    combined.append(block.get("text", ""))
                elif isinstance(block, str):
                    combined.append(block)
            return "\n".join([c for c in combined if c])
        return str(content)
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Mistral OCR failed: {exc}")
