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

INVOICE_ANALYSIS_PROMPT = """
Tu es un expert en analyse de factures. Analyse PRÉCISÉMENT ce texte OCR et extrais UNIQUEMENT les informations visibles.

{
  "numero_facture": "numéro exact",
  "date_facture": "YYYY-MM-DD",
  "nom_client": "nom exact du client",
  "adresse_client": "adresse complète",
  "nom_fournisseur": "nom exact entreprise",
  "adresse_fournisseur": "adresse fournisseur",
  "telephone_fournisseur": "téléphone",
  "email_fournisseur": "email",
  "identifiant_fiscal": "SIRET/ICE/RC",
  "montant_ht": 1234.56,
  "montant_tva": 123.45,
  "montant_total": 1358.01,
  "devise": "EUR",
  "mode_paiement": "mode paiement",
  "rib": "RIB/IBAN",
  "date_echeance": "YYYY-MM-DD",
  "lignes_facture": [
    {
      "description": "description exacte",
      "quantite": 1.0,
      "prix_unitaire": 100.00,
      "montant_ligne": 100.00
    }
  ]
}

RÈGLES:
1. UNIQUEMENT info VISIBLE dans le texte
2. Si absent: null
3. Montants: nombres décimaux EXACTS
4. Dates: YYYY-MM-DD strict
5. JSON SEULEMENT, pas de texte avant/après

Texte OCR:
"""


def encode_image_to_base64(image_path: str | Path) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def mistral_available() -> bool:
    return bool(os.environ.get("MISTRAL_API_KEY")) and Mistral is not None


def analyze_invoice_with_mistral(ocr_text: str, model: Optional[str] = None) -> dict:
    """Analyse le texte OCR avec l'IA Mistral pour extraire les données structurées"""
    if not mistral_available():
        raise RuntimeError("Mistral not available: missing API key or package")

    api_key = os.environ.get("MISTRAL_API_KEY")
    model_name = model or os.environ.get("MISTRAL_MODEL", "mistral-large-latest")

    client = Mistral(api_key=api_key)

    try:
        resp = client.chat.complete(
            model=model_name,
            messages=[
                {
                    "role": "user",
                    "content": INVOICE_ANALYSIS_PROMPT + ocr_text
                }
            ],
            temperature=0.0,
        )
        
        content = resp.choices[0].message.content
        if isinstance(content, list):
            combined = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    combined.append(block.get("text", ""))
                elif isinstance(block, str):
                    combined.append(block)
            content = "\n".join([c for c in combined if c])
        
        # Parse JSON response
        import json
        try:
            return json.loads(str(content))
        except json.JSONDecodeError as e:
            print(f"[ERREUR] Réponse IA non-JSON: {content}")
            return {}
            
    except Exception as exc:
        print(f"[ERREUR] Mistral analysis failed: {exc}")
        return {}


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
