from __future__ import annotations

from io import BytesIO
from typing import Iterable

import pandas as pd
from django.http import HttpResponse

from ..models import Invoice


def dataframe_to_xlsx_response(df: pd.DataFrame, filename: str) -> HttpResponse:
    """Export Excel avec formatage professionnel et colonnes organisées"""
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Factures", index=False)
        
        # Récupérer le workbook et worksheet pour formatage
        workbook = writer.book
        worksheet = writer.sheets["Factures"]
        
        # === FORMATAGE PROFESSIONNEL ===
        from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
        from openpyxl.utils import get_column_letter
        
        # Style pour l'en-tête
        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        
        # Style pour les bordures
        thin_border = Border(
            left=Side(style='thin'), right=Side(style='thin'),
            top=Side(style='thin'), bottom=Side(style='thin')
        )
        
        # Appliquer le style à l'en-tête
        for col_num in range(1, len(df.columns) + 1):
            cell = worksheet.cell(row=1, column=col_num)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border
        
        # === AJUSTEMENT AUTOMATIQUE DES LARGEURS DE COLONNES ===
        column_widths = {
            "Numéro Facture": 15,
            "Date Facture": 12,
            "Devise": 8,
            "Nom Fournisseur": 20,
            "Email Fournisseur": 25,
            "Téléphone Fournisseur": 15,
            "Adresse Fournisseur": 30,
            "Identifiant Fiscal": 25,
            "Nom Client": 20,
            "Adresse Client": 35,
            "Montant HT": 12,
            "Montant TVA": 12,
            "Montant Total": 12,
            "Remise": 10,
            "Mode Paiement": 15,
            "Conditions Paiement": 20,
            "RIB": 30,
            "Date Échéance": 12,
            "Description Article": 40,
            "Quantité": 10,
            "Prix Unitaire": 12,
            "Montant Ligne": 12,
            "Résumé": 35
        }
        
        for col_num, column_name in enumerate(df.columns, 1):
            column_letter = get_column_letter(col_num)
            width = column_widths.get(column_name, 15)  # Largeur par défaut
            worksheet.column_dimensions[column_letter].width = width
        
        # Appliquer les bordures à toutes les cellules
        for row in range(1, len(df) + 2):
            for col in range(1, len(df.columns) + 1):
                worksheet.cell(row=row, column=col).border = thin_border
        
        # Figer la première ligne (en-têtes)
        worksheet.freeze_panes = "A2"
        
        # Ajouter un filtre automatique
        worksheet.auto_filter.ref = f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}"
    
    output.seek(0)
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f"attachment; filename={filename}"
    return response


def invoice_to_dataframe(invoice: Invoice) -> pd.DataFrame:
    """Export Excel complet avec colonnes en français et bien organisées"""
    lines = invoice.lines.all()
    
    if lines:
        # Export détaillé avec toutes les informations en français
        rows = []
        for line in lines:
            rows.append({
                # === INFORMATIONS FACTURE ===
                "Numéro Facture": invoice.invoice_number,
                "Date Facture": invoice.invoice_date.isoformat() if invoice.invoice_date else "",
                "Devise": invoice.currency,
                
                # === INFORMATIONS FOURNISSEUR ===
                "Nom Fournisseur": invoice.vendor_name,
                "Email Fournisseur": invoice.vendor_email,
                "Téléphone Fournisseur": invoice.vendor_phone,
                "Adresse Fournisseur": invoice.vendor_address,
                "Identifiant Fiscal": invoice.vendor_tax_id,
                
                # === INFORMATIONS CLIENT ===
                "Nom Client": invoice.client_name,
                "Adresse Client": invoice.client_address,
                
                # === MONTANTS ===
                "Montant HT": invoice.subtotal_ht,
                "Montant TVA": invoice.tax_amount,
                "Montant Total": invoice.total_amount,
                "Remise": invoice.discount_amount,
                
                # === PAIEMENT ===
                "Mode Paiement": invoice.payment_method,
                "Conditions Paiement": invoice.payment_terms,
                "RIB": invoice.bank_rib,
                "Date Échéance": invoice.due_date.isoformat() if invoice.due_date else "",
                
                # === DÉTAILS LIGNE ===
                "Description Article": line.description,
                "Quantité": line.quantity,
                "Prix Unitaire": line.unit_price,
                "Montant Ligne": line.line_total,
                
                # === RÉSUMÉ ===
                "Résumé": invoice.summary,
            })
        return pd.DataFrame(rows)
    else:
        # Fallback avec informations complètes même sans lignes - en français
        data = {
            # === INFORMATIONS FACTURE ===
            "Numéro Facture": [invoice.invoice_number],
            "Date Facture": [invoice.invoice_date.isoformat() if invoice.invoice_date else ""],
            "Devise": [invoice.currency],
            
            # === INFORMATIONS FOURNISSEUR ===
            "Nom Fournisseur": [invoice.vendor_name],
            "Email Fournisseur": [invoice.vendor_email],
            "Téléphone Fournisseur": [invoice.vendor_phone],
            "Adresse Fournisseur": [invoice.vendor_address],
            "Identifiant Fiscal": [invoice.vendor_tax_id],
            
            # === INFORMATIONS CLIENT ===
            "Nom Client": [invoice.client_name],
            "Adresse Client": [invoice.client_address],
            
            # === MONTANTS ===
            "Montant HT": [invoice.subtotal_ht],
            "Montant TVA": [invoice.tax_amount],
            "Montant Total": [invoice.total_amount],
            "Remise": [invoice.discount_amount],
            
            # === PAIEMENT ===
            "Mode Paiement": [invoice.payment_method],
            "Conditions Paiement": [invoice.payment_terms],
            "RIB": [invoice.bank_rib],
            "Date Échéance": [invoice.due_date.isoformat() if invoice.due_date else ""],
            
            # === RÉSUMÉ ===
            "Résumé": [invoice.summary],
        }
        return pd.DataFrame(data)


def all_invoices_to_dataframe(invoices: Iterable[Invoice]) -> pd.DataFrame:
    """Export Excel pour toutes les factures avec colonnes françaises organisées"""
    rows = []
    for inv in invoices:
        lines = inv.lines.all()
        if lines:
            # Ajouter une ligne pour chaque ligne de facture avec tous les détails en français
            for line in lines:
                rows.append({
                    # === INFORMATIONS FACTURE ===
                    "Numéro Facture": inv.invoice_number,
                    "Date Facture": inv.invoice_date.isoformat() if inv.invoice_date else "",
                    "Devise": inv.currency,
                    
                    # === INFORMATIONS FOURNISSEUR ===
                    "Nom Fournisseur": inv.vendor_name,
                    "Email Fournisseur": inv.vendor_email,
                    "Téléphone Fournisseur": inv.vendor_phone,
                    "Adresse Fournisseur": inv.vendor_address,
                    "Identifiant Fiscal": inv.vendor_tax_id,
                    
                    # === INFORMATIONS CLIENT ===
                    "Nom Client": inv.client_name,
                    "Adresse Client": inv.client_address,
                    
                    # === MONTANTS ===
                    "Montant HT": inv.subtotal_ht,
                    "Montant TVA": inv.tax_amount,
                    "Montant Total": inv.total_amount,
                    "Remise": inv.discount_amount,
                    
                    # === PAIEMENT ===
                    "Mode Paiement": inv.payment_method,
                    "Conditions Paiement": inv.payment_terms,
                    "RIB": inv.bank_rib,
                    "Date Échéance": inv.due_date.isoformat() if inv.due_date else "",
                    
                    # === DÉTAILS LIGNE ===
                    "Description Article": line.description,
                    "Quantité": line.quantity,
                    "Prix Unitaire": line.unit_price,
                    "Montant Ligne": line.line_total,
                    
                    # === RÉSUMÉ ===
                    "Résumé": inv.summary,
                })
        else:
            # Fallback pour les factures sans lignes détaillées
            rows.append({
                # === INFORMATIONS FACTURE ===
                "Numéro Facture": inv.invoice_number,
                "Date Facture": inv.invoice_date.isoformat() if inv.invoice_date else "",
                "Devise": inv.currency,
                
                # === INFORMATIONS FOURNISSEUR ===
                "Nom Fournisseur": inv.vendor_name,
                "Email Fournisseur": inv.vendor_email,
                "Téléphone Fournisseur": inv.vendor_phone,
                "Adresse Fournisseur": inv.vendor_address,
                "Identifiant Fiscal": inv.vendor_tax_id,
                
                # === INFORMATIONS CLIENT ===
                "Nom Client": inv.client_name,
                "Adresse Client": inv.client_address,
                
                # === MONTANTS ===
                "Montant HT": inv.subtotal_ht,
                "Montant TVA": inv.tax_amount,
                "Montant Total": inv.total_amount,
                "Remise": inv.discount_amount,
                
                # === PAIEMENT ===
                "Mode Paiement": inv.payment_method,
                "Conditions Paiement": inv.payment_terms,
                "RIB": inv.bank_rib,
                "Date Échéance": inv.due_date.isoformat() if inv.due_date else "",
                
                # === DÉTAILS LIGNE ===
                "Description Article": "",
                "Quantité": None,
                "Prix Unitaire": None,
                "Montant Ligne": None,
                
                # === RÉSUMÉ ===
                "Résumé": inv.summary,
            })
    
    # Colonnes organisées logiquement en français
    return pd.DataFrame(rows, columns=[
        # Facture
        "Numéro Facture", "Date Facture", "Devise",
        # Fournisseur
        "Nom Fournisseur", "Email Fournisseur", "Téléphone Fournisseur", 
        "Adresse Fournisseur", "Identifiant Fiscal",
        # Client
        "Nom Client", "Adresse Client",
        # Montants
        "Montant HT", "Montant TVA", "Montant Total", "Remise",
        # Paiement
        "Mode Paiement", "Conditions Paiement", "RIB", "Date Échéance",
        # Ligne
        "Description Article", "Quantité", "Prix Unitaire", "Montant Ligne",
        # Résumé
        "Résumé"
    ])
