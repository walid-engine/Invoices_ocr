"""Export Excel Propre - Sans Redondance"""
from io import BytesIO
import pandas as pd
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils.dataframe import dataframe_to_rows
from ..models import Invoice


def create_clean_excel(invoices, filename: str) -> HttpResponse:
    """Créer un Excel propre sans redondance"""
    
    data_rows = []
    
    for invoice in invoices:
        # Récupérer les lignes de produits
        lines = invoice.lines.all()
        
        # Créer une seule ligne par facture avec les produits combinés
        products = []
        quantities = []
        unit_prices = []
        amounts = []
        
        if lines.exists():
            for line in lines:
                products.append(line.description or 'Service non défini')
                quantities.append(f"{line.quantity:.1f}" if line.quantity else "1.0")
                unit_prices.append(f"{line.unit_price:.0f}" if line.unit_price else "0")
                amounts.append(f"{line.line_total:.0f}" if line.line_total else "0")
        
        # Combiner les produits avec séparateur
        combined_products = " | ".join(products) if products else "Détails non disponibles"
        combined_quantities = " | ".join(quantities) if quantities else "1"
        combined_prices = " | ".join(unit_prices) if unit_prices else "0"
        combined_amounts = " | ".join(amounts) if amounts else "0"
        
        row = {
            # === FACTURE ===
            'N° Facture': invoice.invoice_number or f"INV-{invoice.id}",
            'Date Facture': invoice.invoice_date.strftime('%d/%m/%Y') if invoice.invoice_date else '',
            'Devise': invoice.currency or 'MAD',
            
            # === FOURNISSEUR ===
            'Fournisseur': invoice.vendor_name or 'Non renseigné',
            'Email Fournisseur': invoice.vendor_email or '',
            'Tél Fournisseur': invoice.vendor_phone or '',
            'Adresse Fournisseur': invoice.vendor_address or '',
            'ID Fiscal': invoice.vendor_tax_id or '',
            
            # === CLIENT ===
            'Client': invoice.client_name or '',
            'Adresse Client': invoice.client_address or '',
            
            # === MONTANTS ===
            'Montant HT': float(invoice.subtotal_ht) if invoice.subtotal_ht else 0,
            'TVA': float(invoice.tax_amount) if invoice.tax_amount else 0,
            'Total TTC': float(invoice.total_amount) if invoice.total_amount else 0,
            'Remise': float(invoice.discount_amount) if invoice.discount_amount else 0,
            
            # === PAIEMENT ===
            'Mode Paiement': invoice.payment_method or '',
            'Conditions': invoice.payment_terms or '',
            'RIB/IBAN': invoice.bank_rib or '',
            'Échéance': invoice.due_date.strftime('%d/%m/%Y') if invoice.due_date else '',
            
            # === PRODUITS/SERVICES COMBINÉS ===
            'Produits/Services': combined_products,
            'Quantités': combined_quantities,
            'Prix Unitaires': combined_prices,
            'Montants Net': combined_amounts,
        }
        data_rows.append(row)
    
    # Ordre des colonnes optimisé
    columns_order = [
        'N° Facture', 'Date Facture', 'Devise',
        'Fournisseur', 'Email Fournisseur', 'Tél Fournisseur', 'Adresse Fournisseur', 'ID Fiscal',
        'Client', 'Adresse Client',
        'Montant HT', 'TVA', 'Total TTC', 'Remise',
        'Mode Paiement', 'Conditions', 'RIB/IBAN', 'Échéance',
        'Produits/Services', 'Quantités', 'Prix Unitaires', 'Montants Net'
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
    header_fill = PatternFill(start_color="2E86AB", end_color="2E86AB", fill_type="solid")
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
        'H': 20,  # ID Fiscal
        'I': 20,  # Client
        'J': 35,  # Adresse Client
        'K': 12,  # Montant HT
        'L': 10,  # TVA
        'M': 12,  # Total TTC
        'N': 10,  # Remise
        'O': 15,  # Mode Paiement
        'P': 20,  # Conditions
        'Q': 25,  # RIB/IBAN
        'R': 12,  # Échéance
        'S': 50,  # Produits/Services
        'T': 15,  # Quantités
        'U': 15,  # Prix Unitaires
        'V': 15,  # Montants Net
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


def export_invoice_clean(invoice) -> HttpResponse:
    """Export Excel d'une seule facture - propre"""
    filename = f"facture_{invoice.invoice_number or invoice.id}_propre.xlsx"
    return create_clean_excel([invoice], filename)


def export_all_invoices_clean(invoices) -> HttpResponse:
    """Export Excel de toutes les factures - propre"""
    try:
        if hasattr(invoices, 'count') and callable(getattr(invoices, 'count')):
            count = invoices.count()
        else:
            count = len(invoices)
    except:
        count = 1
    filename = f"factures_propres_{count}_factures.xlsx"
    return create_clean_excel(invoices, filename)