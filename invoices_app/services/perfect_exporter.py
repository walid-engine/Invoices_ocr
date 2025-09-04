"""Export Excel Parfait - Colonnes Remplies et Organisées"""
from io import BytesIO
import pandas as pd
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils.dataframe import dataframe_to_rows
from ..models import Invoice


def create_perfect_excel(invoices, filename: str) -> HttpResponse:
    """Créer un Excel parfait avec toutes les données"""
    
    # Préparation des données
    data_rows = []
    
    for invoice in invoices:
        # Récupérer toutes les lignes de produits
        lines = invoice.lines.all()
        
        if lines.exists():
            # Une ligne Excel par ligne de produit
            for line in lines:
                row = {
                    # === INFORMATIONS FACTURE ===
                    'N° Facture': invoice.invoice_number or f"INV-{invoice.id}",
                    'Date Facture': invoice.invoice_date.strftime('%d/%m/%Y') if invoice.invoice_date else '',
                    'Devise': invoice.currency or 'EUR',
                    
                    # === FOURNISSEUR ===
                    'Fournisseur': invoice.vendor_name or 'Non renseigné',
                    'Email Fournisseur': invoice.vendor_email or '',
                    'Tél Fournisseur': invoice.vendor_phone or '',
                    'Adresse Fournisseur': invoice.vendor_address or '',
                    'ID Fiscal': invoice.vendor_tax_id or '',
                    
                    # === CLIENT ===
                    'Client': invoice.client_name or '',
                    'Adresse Client': invoice.client_address or '',
                    
                    # === MONTANTS FACTURE ===
                    'Montant HT': float(invoice.subtotal_ht) if invoice.subtotal_ht else 0,
                    'TVA': float(invoice.tax_amount) if invoice.tax_amount else 0,
                    'Total TTC': float(invoice.total_amount) if invoice.total_amount else 0,
                    'Remise': float(invoice.discount_amount) if invoice.discount_amount else 0,
                    
                    # === PAIEMENT ===
                    'Mode Paiement': invoice.payment_method or '',
                    'Conditions': invoice.payment_terms or '',
                    'RIB/IBAN': invoice.bank_rib or '',
                    'Échéance': invoice.due_date.strftime('%d/%m/%Y') if invoice.due_date else '',
                    
                    # === LIGNE PRODUIT ===
                    'Produit/Service': line.description or 'Article non défini',
                    'Quantité': float(line.quantity) if line.quantity else 1,
                    'Prix Unitaire': float(line.unit_price) if line.unit_price else 0,
                    'Montant Net': float(line.line_total) if line.line_total else 0,
                }
                data_rows.append(row)
        else:
            # Facture sans lignes détaillées - créer une ligne avec les infos principales
            row = {
                # === INFORMATIONS FACTURE ===
                'N° Facture': invoice.invoice_number or f"INV-{invoice.id}",
                'Date Facture': invoice.invoice_date.strftime('%d/%m/%Y') if invoice.invoice_date else '',
                'Devise': invoice.currency or 'EUR',
                
                # === FOURNISSEUR ===
                'Fournisseur': invoice.vendor_name or 'Non renseigné',
                'Email Fournisseur': invoice.vendor_email or '',
                'Tél Fournisseur': invoice.vendor_phone or '',
                'Adresse Fournisseur': invoice.vendor_address or '',
                'ID Fiscal': invoice.vendor_tax_id or '',
                
                # === CLIENT ===
                'Client': invoice.client_name or '',
                'Adresse Client': invoice.client_address or '',
                
                # === MONTANTS FACTURE ===
                'Montant HT': float(invoice.subtotal_ht) if invoice.subtotal_ht else 0,
                'TVA': float(invoice.tax_amount) if invoice.tax_amount else 0,
                'Total TTC': float(invoice.total_amount) if invoice.total_amount else 0,
                'Remise': float(invoice.discount_amount) if invoice.discount_amount else 0,
                
                # === PAIEMENT ===
                'Mode Paiement': invoice.payment_method or '',
                'Conditions': invoice.payment_terms or '',
                'RIB/IBAN': invoice.bank_rib or '',
                'Échéance': invoice.due_date.strftime('%d/%m/%Y') if invoice.due_date else '',
                
                # === LIGNE PRODUIT (vide) ===
                'Produit/Service': 'Détails non disponibles',
                'Quantité': 1,
                'Prix Unitaire': float(invoice.total_amount) if invoice.total_amount else 0,
                'Montant Net': float(invoice.total_amount) if invoice.total_amount else 0,
            }
            data_rows.append(row)
    
    # Créer DataFrame avec colonnes ordonnées
    columns_order = [
        'N° Facture', 'Date Facture', 'Devise',
        'Fournisseur', 'Email Fournisseur', 'Tél Fournisseur', 'Adresse Fournisseur', 'ID Fiscal',
        'Client', 'Adresse Client',
        'Montant HT', 'TVA', 'Total TTC', 'Remise',
        'Mode Paiement', 'Conditions', 'RIB/IBAN', 'Échéance',
        'Produit/Service', 'Quantité', 'Prix Unitaire', 'Montant Net'
    ]
    
    df = pd.DataFrame(data_rows, columns=columns_order)
    
    # Créer le fichier Excel avec formatage
    wb = Workbook()
    ws = wb.active
    ws.title = "Factures"
    
    # Ajouter les données
    for r in dataframe_to_rows(df, index=False, header=True):
        ws.append(r)
    
    # === FORMATAGE PROFESSIONNEL ===
    
    # Couleurs
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    
    # Bordures
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    
    # Formatage en-têtes
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border
    
    # Largeurs de colonnes optimisées
    column_widths = {
        'A': 15,  # N° Facture
        'B': 12,  # Date Facture
        'C': 8,   # Devise
        'D': 25,  # Fournisseur
        'E': 30,  # Email Fournisseur
        'F': 15,  # Tél Fournisseur
        'G': 35,  # Adresse Fournisseur
        'H': 15,  # ID Fiscal
        'I': 20,  # Client
        'J': 30,  # Adresse Client
        'K': 12,  # Montant HT
        'L': 10,  # TVA
        'M': 12,  # Total TTC
        'N': 10,  # Remise
        'O': 15,  # Mode Paiement
        'P': 20,  # Conditions
        'Q': 25,  # RIB/IBAN
        'R': 12,  # Échéance
        'S': 40,  # Produit/Service
        'T': 10,  # Quantité
        'U': 12,  # Prix Unitaire
        'V': 12,  # Montant Net
    }
    
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width
    
    # Bordures pour toutes les cellules
    for row in ws.iter_rows():
        for cell in row:
            cell.border = thin_border
    
    # Alignement des montants à droite
    money_columns = ['K', 'L', 'M', 'N', 'T', 'U', 'V']
    for row in ws.iter_rows(min_row=2):
        for i, cell in enumerate(row):
            if chr(65 + i) in money_columns:
                cell.alignment = Alignment(horizontal='right')
    
    # Figer la première ligne
    ws.freeze_panes = "A2"
    
    # Ajouter un filtre automatique
    ws.auto_filter.ref = f"A1:V{len(df) + 1}"
    
    # Sauvegarder dans BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    # Créer la réponse HTTP
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    return response


def export_invoice_perfect(invoice) -> HttpResponse:
    """Export Excel d'une seule facture"""
    filename = f"facture_{invoice.invoice_number or invoice.id}.xlsx"
    return create_perfect_excel([invoice], filename)


def export_all_invoices_perfect(invoices) -> HttpResponse:
    """Export Excel de toutes les factures"""
    try:
        # Pour QuerySet Django
        if hasattr(invoices, 'count') and callable(getattr(invoices, 'count')):
            count = invoices.count()
        else:
            # Pour listes Python
            count = len(invoices)
    except:
        count = 1
    filename = f"factures_completes_{count}_factures.xlsx"
    return create_perfect_excel(invoices, filename)