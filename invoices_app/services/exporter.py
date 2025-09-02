from __future__ import annotations

from io import BytesIO
from typing import Iterable

import pandas as pd
from django.http import HttpResponse

from ..models import Invoice


def dataframe_to_xlsx_response(df: pd.DataFrame, filename: str) -> HttpResponse:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f"attachment; filename={filename}"
    return response


def invoice_to_dataframe(invoice: Invoice) -> pd.DataFrame:
    data = {
        "vendor_name": [invoice.vendor_name],
        "invoice_number": [invoice.invoice_number],
        "invoice_date": [invoice.invoice_date.isoformat() if invoice.invoice_date else ""],
        "total_amount": [invoice.total_amount],
        "currency": [invoice.currency],
        "summary": [invoice.summary],
    }
    return pd.DataFrame(data)


def all_invoices_to_dataframe(invoices: Iterable[Invoice]) -> pd.DataFrame:
    rows = []
    for inv in invoices:
        rows.append({
            "vendor_name": inv.vendor_name,
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else "",
            "total_amount": inv.total_amount,
            "currency": inv.currency,
            "summary": inv.summary,
        })
    return pd.DataFrame(rows, columns=[
        "vendor_name", "invoice_number", "invoice_date", "total_amount", "currency", "summary"
    ])
