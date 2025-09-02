from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import List, Tuple

import pytesseract
from PIL import Image
from pdf2image import convert_from_path

from .mistral_ocr import mistral_available, ocr_with_mistral


def extract_images_from_pdf(pdf_path: str | Path) -> List[Image.Image]:
    images = convert_from_path(str(pdf_path), dpi=300)
    return images


def image_from_file(file_path: str | Path) -> Image.Image:
    return Image.open(file_path)


def preprocess_image(image: Image.Image) -> Image.Image:
    return image.convert("L")


def ocr_image_local(image: Image.Image, lang: str = "eng+fra") -> str:
    processed = preprocess_image(image)
    text = pytesseract.image_to_string(processed, lang=lang)
    return text


def ocr_file_to_text(input_path: str | Path) -> Tuple[str, Path | None]:
    input_path = Path(input_path)
    if input_path.suffix.lower() == ".pdf":
        pages = extract_images_from_pdf(input_path)
        all_text: List[str] = []
        last_image_path: Path | None = None
        for i, page in enumerate(pages):
            if mistral_available():
                # Save page to temp PNG and send to Mistral
                tmpdir = Path(tempfile.gettempdir())
                tmp_img = tmpdir / f"invoice_page_{os.getpid()}_{i}.png"
                page.save(tmp_img)
                text = ocr_with_mistral(tmp_img)
                if i == 0:
                    last_image_path = tmp_img
            else:
                text = ocr_image_local(page)
                if i == 0:
                    tmpdir = Path(tempfile.gettempdir())
                    last_image_path = tmpdir / f"invoice_page_{os.getpid()}_{i}.png"
                    page.save(last_image_path)
            all_text.append(text)
        return "\n".join(all_text), last_image_path
    else:
        image = image_from_file(input_path)
        if mistral_available():
            # Ensure PNG path for API
            tmpdir = Path(tempfile.gettempdir())
            tmp_img = tmpdir / f"invoice_{os.getpid()}.png"
            image.save(tmp_img)
            text = ocr_with_mistral(tmp_img)
            return text, tmp_img
        else:
            text = ocr_image_local(image)
            return text, Path(input_path)
