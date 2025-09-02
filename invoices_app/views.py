from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import InvoiceUploadForm
from .models import Invoice, InvoiceLine
from .services.ocr import ocr_file_to_text
from .services.parser import parse_text, lines_to_dataframe
from .services.summarizer import summarize_invoice
from .services.exporter import dataframe_to_xlsx_response, invoice_to_dataframe, all_invoices_to_dataframe


def upload_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = InvoiceUploadForm(request.POST, request.FILES)
        if form.is_valid():
            file = form.cleaned_data["file"]
            invoice = Invoice.objects.create(original_file=file)

            text, first_image_path = ocr_file_to_text(invoice.original_file.path)
            invoice.ocr_text = text

            fields, lines_raw = parse_text(text)

            invoice.vendor_name = fields.get("vendor_name", "")
            invoice.invoice_number = fields.get("invoice_number", "")
            if date_str := fields.get("invoice_date"):
                try:
                    invoice.invoice_date = date.fromisoformat(date_str)
                except Exception:
                    pass
            try:
                amount = fields.get("total_amount")
                invoice.total_amount = float(amount) if amount else None
            except Exception:
                pass
            invoice.currency = fields.get("currency", "")

            invoice.summary = summarize_invoice(fields, text, len(lines_raw))

            if first_image_path and Path(first_image_path).exists():
                try:
                    from django.core.files import File
                    with open(first_image_path, "rb") as f:
                        invoice.image_file.save(Path(first_image_path).name, File(f), save=False)
                except Exception:
                    pass

            invoice.save()

            for lr in lines_raw:
                InvoiceLine.objects.create(
                    invoice=invoice,
                    description=lr.get("description", ""),
                    quantity=float(lr["quantity"]) if lr.get("quantity") else None,
                    unit_price=float(lr["unit_price"]) if lr.get("unit_price") else None,
                    line_total=float(lr.get("line_total")) if lr.get("line_total") else None,
                )

            messages.success(request, "Facture téléchargée et analysée.")
            return redirect(reverse("invoices_app:invoice_detail", args=[invoice.id]))
    else:
        form = InvoiceUploadForm()

    return render(request, "invoices_app/upload.html", {"form": form})


def invoice_list_view(request: HttpRequest) -> HttpResponse:
    invoices = Invoice.objects.order_by("-created_at")
    return render(request, "invoices_app/invoice_list.html", {"invoices": invoices})


def invoice_detail_view(request: HttpRequest, invoice_id: int) -> HttpResponse:
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    lines = invoice.lines.all()
    return render(request, "invoices_app/invoice_detail.html", {"invoice": invoice, "lines": lines})


def export_invoice_xlsx(request: HttpRequest, invoice_id: int) -> HttpResponse:
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    df = invoice_to_dataframe(invoice)
    return dataframe_to_xlsx_response(df, filename=f"invoice_{invoice_id}.xlsx")


def export_all_invoices_xlsx(request: HttpRequest) -> HttpResponse:
    invoices = Invoice.objects.all()
    df = all_invoices_to_dataframe(invoices)
    return dataframe_to_xlsx_response(df, filename="invoices_all.xlsx")
