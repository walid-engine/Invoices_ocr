from __future__ import annotations

from typing import Dict, List


def summarize_invoice(fields: Dict[str, str], ocr_text: str, line_count: int) -> str:
    vendor = fields.get("vendor_name", "Fournisseur inconnu")
    number = fields.get("invoice_number", "N/A")
    date = fields.get("invoice_date", "N/A")
    amount = fields.get("total_amount", "N/A")
    currency = fields.get("currency", "")

    parts: List[str] = []
    parts.append(f"Facture {number} de {vendor} le {date}.")
    if amount != "N/A":
        if currency:
            parts.append(f"Montant total: {amount} {currency}.")
        else:
            parts.append(f"Montant total: {amount}.")
    if line_count:
        parts.append(f"Lignes détectées: {line_count}.")

    if not parts:
        return "Résumé indisponible."
    return " ".join(parts)
