from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Tuple

from pandas import DataFrame


INVOICE_NUMBER_PATTERNS = [
    r"invoice\s*#?\s*([A-Z0-9-]{3,})",
    r"facture\s*#?\s*([A-Z0-9-]{3,})",
    r"n[o°]\s*facture\s*([A-Z0-9-]{3,})",
]

DATE_PATTERNS = [
    r"(\d{2}/\d{2}/\d{4})",
    r"(\d{4}-\d{2}-\d{2})",
]

TOTAL_PATTERNS = [
    r"total\s*(ttc)?\s*[:\-]?\s*([0-9]+[\.,][0-9]{2})",
    r"montant\s*total\s*[:\-]?\s*([0-9]+[\.,][0-9]{2})",
]

CURRENCY_PATTERNS = [r"(EUR|€|USD|\$|MAD)"]


def normalize_amount(value: str) -> str:
    return value.replace(" ", "").replace(",", ".")


def parse_text(text: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    lower = text.lower()
    header: Dict[str, str] = {}

    for pat in INVOICE_NUMBER_PATTERNS:
        m = re.search(pat, lower)
        if m:
            header["invoice_number"] = m.group(1).upper()
            break

    for pat in DATE_PATTERNS:
        m = re.search(pat, lower)
        if m:
            raw = m.group(1)
            try:
                if "/" in raw:
                    dt = datetime.strptime(raw, "%d/%m/%Y").date()
                else:
                    dt = datetime.strptime(raw, "%Y-%m-%d").date()
                header["invoice_date"] = dt.isoformat()
            except Exception:
                pass
            break

    for pat in TOTAL_PATTERNS:
        m = re.search(pat, lower)
        if m:
            raw = m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(1)
            header["total_amount"] = normalize_amount(raw)
            break

    for pat in CURRENCY_PATTERNS:
        m = re.search(pat, text)
        if m:
            cur = m.group(1)
            if cur == "€":
                cur = "EUR"
            if cur == "$":
                cur = "USD"
            header["currency"] = cur
            break

    vendor_match = re.search(r"(from|de)\s*:\s*([\w\s\-\.]+)", lower)
    if vendor_match:
        header["vendor_name"] = vendor_match.group(2).strip().title()

    lines: List[Dict[str, str]] = []
    for line in text.splitlines():
        m = re.search(r"(\d+(?:[\.,]\d+)?)\s*x\s*(.+?)\s+(\d+[\.,]\d{2})\s*$", line)
        if m:
            qty, desc, price = m.group(1), m.group(2), m.group(3)
            lines.append({
                "quantity": normalize_amount(qty),
                "description": desc.strip(),
                "unit_price": normalize_amount(price),
            })

    return header, lines


def lines_to_dataframe(lines: List[Dict[str, str]]) -> DataFrame:
    import pandas as pd
    if not lines:
        return pd.DataFrame(columns=["description", "quantity", "unit_price", "line_total"])
    df = pd.DataFrame(lines)
    for col in ["quantity", "unit_price"]:
        if col in df:
            df[col] = df[col].astype(float)
    if "line_total" not in df:
        df["line_total"] = df["quantity"] * df["unit_price"]
    return df[["description", "quantity", "unit_price", "line_total"]]
