from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import InvoiceUploadForm
from .models import Invoice, InvoiceLine
from .services.precision_extractor import process_invoice_precision
from pdf2image import convert_from_path
from PIL import Image
from .services.morocco_excel import export_single_morocco, export_all_morocco


def upload_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = InvoiceUploadForm(request.POST, request.FILES)
        if form.is_valid():
            file = form.cleaned_data["file"]
            invoice = Invoice.objects.create(original_file=file)

            # Traitement PRÉCISION - Extraction exacte des vraies données
            data, lines_data, ocr_text = process_invoice_precision(invoice.original_file.path)
            
            # === INFORMATIONS DE BASE ===
            invoice.invoice_number = data.get('invoice_number', f'INV-{invoice.id}')
            invoice.vendor_name = data.get('vendor_name', 'Fournisseur non identifié')
            invoice.vendor_email = data.get('vendor_email', '')
            invoice.vendor_phone = data.get('vendor_phone', '')
            invoice.vendor_address = data.get('vendor_address', '')
            invoice.vendor_tax_id = data.get('vendor_tax_id', '')
            invoice.currency = data.get('currency', 'MAD')
            invoice.client_name = data.get('client_name', 'Client non identifié')
            invoice.client_address = data.get('client_address', '')
            invoice.payment_method = data.get('payment_method', 'Non spécifié')
            invoice.payment_terms = data.get('payment_terms', '')
            invoice.bank_rib = data.get('bank_rib', '')
            
            print(f"[SAVE] Données sauvées - Fournisseur: {invoice.vendor_name}, Client: {invoice.client_name}")
            
            # === DATES MAROC ===
            if data.get('invoice_date'):
                try:
                    invoice.invoice_date = date.fromisoformat(data['invoice_date'])
                    print(f"[MAROC SAVE] Date facture: {invoice.invoice_date}")
                except Exception as e:
                    print(f"[MAROC ERROR] Date facture: {e} - utilisation date actuelle")
                    invoice.invoice_date = date.today()
            else:
                invoice.invoice_date = date.today()  # Date actuelle par défaut
            
            if data.get('due_date'):
                try:
                    invoice.due_date = date.fromisoformat(data['due_date'])
                    print(f"[MAROC SAVE] Date échéance: {invoice.due_date}")
                except Exception as e:
                    print(f"[MAROC ERROR] Date échéance: {e}")
                    pass
            
            # === MONTANTS ===
            if data.get('total_amount'):
                try:
                    # Clean and validate the amount string
                    amount_str = str(data['total_amount']).strip().replace(',', '.').replace(' ', '')
                    # Remove any non-numeric characters except dots
                    amount_str = re.sub(r'[^\d.]', '', amount_str)
                    if amount_str and amount_str != '.':
                        invoice.total_amount = Decimal(amount_str)
                        print(f"[SAVE] Total amount saved: {invoice.total_amount}")
                except (InvalidOperation, ValueError, TypeError) as e:
                    print(f"[ERROR] Failed to save total_amount: {e}")
                    invoice.total_amount = Decimal('0.00')
            
            if data.get('subtotal_ht'):
                try:
                    # Clean and validate the amount string
                    amount_str = str(data['subtotal_ht']).strip().replace(',', '.').replace(' ', '')
                    # Remove any non-numeric characters except dots
                    amount_str = re.sub(r'[^\d.]', '', amount_str)
                    if amount_str and amount_str != '.':
                        invoice.subtotal_ht = Decimal(amount_str)
                        print(f"[SAVE] Subtotal HT saved: {invoice.subtotal_ht}")
                except (InvalidOperation, ValueError, TypeError) as e:
                    print(f"[ERROR] Failed to save subtotal_ht: {e}")
                    invoice.subtotal_ht = Decimal('0.00')
                    
            if data.get('tax_amount'):
                try:
                    # Clean and validate the amount string
                    amount_str = str(data['tax_amount']).strip().replace(',', '.').replace(' ', '')
                    # Remove any non-numeric characters except dots
                    amount_str = re.sub(r'[^\d.]', '', amount_str)
                    if amount_str and amount_str != '.':
                        invoice.tax_amount = Decimal(amount_str)
                        print(f"[SAVE] Tax amount saved: {invoice.tax_amount}")
                except (InvalidOperation, ValueError, TypeError) as e:
                    print(f"[ERROR] Failed to save tax_amount: {e}")
                    invoice.tax_amount = Decimal('0.00')
            
            # === RÉSUMÉ INTELLIGENT ===
            parts = []
            if invoice.invoice_number:
                parts.append(f"N°{invoice.invoice_number}")
            if invoice.vendor_name:
                parts.append(invoice.vendor_name)
            if invoice.total_amount:
                parts.append(f"{invoice.total_amount} {invoice.currency}")
            if invoice.invoice_date:
                parts.append(f"du {invoice.invoice_date.strftime('%d/%m/%Y')}")
            
            invoice.summary = " - ".join(parts) if parts else "Facture analysée"
            # Sauvegarder d'abord la facture
            # Générer une image d'aperçu (première page) si possible
            try:
                pages = convert_from_path(invoice.original_file.path, dpi=200, first_page=1, last_page=1)
                if pages:
                    preview: Image.Image = pages[0]
                    # Sauvegarder en PNG dans MEDIA
                    preview_name = f"invoices/images/{Path(invoice.original_file.name).stem}_preview.png"
                    preview_path = Path(invoice.original_file.storage.location) / preview_name
                    preview_path.parent.mkdir(parents=True, exist_ok=True)
                    preview.save(preview_path, format="PNG")
                    invoice.image_file.name = str(preview_name)
            except Exception as e:
                print(f"[PREVIEW] Impossible de générer l'aperçu: {e}")

            # OCR brut
            try:
                invoice.ocr_text = ocr_text or ""
            except Exception:
                invoice.ocr_text = ""

            invoice.save()
            
            # === CRÉER LES LIGNES DE PRODUITS ===
            for i, line_data in enumerate(lines_data, 1):
                try:
                    # Validation et nettoyage des données
                    description = line_data.get('description', '').strip()
                    if not description:
                        continue
                    
                    # Traitement des quantités avec valeurs par défaut
                    try:
                        qty_str = str(line_data.get('quantity', '1')).strip().replace(',', '.').replace(' ', '')
                        qty_str = re.sub(r'[^\d.]', '', qty_str)
                        if qty_str and qty_str != '.':
                            quantity = Decimal(qty_str)
                            if quantity <= 0:
                                quantity = Decimal('1')
                        else:
                            quantity = Decimal('1')
                    except (InvalidOperation, ValueError, TypeError):
                        quantity = Decimal('1')
                    
                    try:
                        price_str = str(line_data.get('unit_price', '0')).strip().replace(',', '.').replace(' ', '')
                        price_str = re.sub(r'[^\d.]', '', price_str)
                        if price_str and price_str != '.':
                            unit_price = Decimal(price_str)
                        else:
                            # Try line_total as fallback
                            total_str = str(line_data.get('line_total', '0')).strip().replace(',', '.').replace(' ', '')
                            total_str = re.sub(r'[^\d.]', '', total_str)
                            if total_str and total_str != '.':
                                unit_price = Decimal(total_str)
                            else:
                                unit_price = Decimal('0')
                    except (InvalidOperation, ValueError, TypeError):
                        unit_price = Decimal('0')
                    
                    try:
                        total_str = str(line_data.get('line_total', '0')).strip().replace(',', '.').replace(' ', '')
                        total_str = re.sub(r'[^\d.]', '', total_str)
                        if total_str and total_str != '.':
                            line_total = Decimal(total_str)
                            # Si pas de total valide, calculer à partir de qty * prix
                            if line_total <= 0 and unit_price > 0:
                                line_total = quantity * unit_price
                        else:
                            line_total = quantity * unit_price if unit_price > 0 else Decimal('0')
                    except (InvalidOperation, ValueError, TypeError):
                        line_total = Decimal('0')
                    
                    # Créer la ligne
                    line = InvoiceLine.objects.create(
                        invoice=invoice,
                        description=description,
                        quantity=quantity,
                        unit_price=unit_price,
                        line_total=line_total,
                    )
                    
                    print(f"[LIGNE {i}] Créée: {description[:40]}... - Qty: {quantity}, Prix: {unit_price}, Total: {line_total}")
                    
                except Exception as e:
                    print(f"[LIGNE {i}] Erreur création: {e}")
                    continue
            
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
    return export_single_morocco(invoice)


def export_all_invoices_xlsx(request: HttpRequest) -> HttpResponse:
    invoices = Invoice.objects.all()
    return export_all_morocco(invoices)


def delete_invoice_view(request: HttpRequest, invoice_id: int) -> HttpResponse:
    """Vue pour supprimer une facture spécifique"""
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    
    if request.method == "POST":
        invoice.delete()
        messages.success(request, f"Facture {invoice.invoice_number or invoice_id} supprimée avec succès.")
        return redirect(reverse("invoices_app:invoice_list"))
    
    return redirect(reverse("invoices_app:invoice_detail", args=[invoice_id]))


def delete_all_invoices_view(request: HttpRequest) -> HttpResponse:
    """Vue pour supprimer toutes les anciennes factures"""
    if request.method == "POST":
        count = Invoice.objects.count()
        Invoice.objects.all().delete()
        messages.success(request, f"{count} facture(s) supprimée(s) avec succès.")
        return redirect(reverse("invoices_app:invoice_list"))
    
    return redirect(reverse("invoices_app:invoice_list"))
