"""Export Excel Simple et Propre"""
from io import BytesIO
import pandas as pd
from django.http import HttpResponse
from ..models import Invoice


def export_to_excel(invoices, filename: str) -> HttpResponse:
    """Export Excel simple sans redondance"""
    
    rows = []
    for inv in invoices:
        # Une seule ligne par facture avec toutes les infos
        row = {
            'Numéro Facture': inv.invoice_number or '',
            'Date': inv.invoice_date.strftime('%Y-%m-%d') if inv.invoice_date else '',
            'Fournisseur': inv.vendor_name or '',
            'Email': inv.vendor_email or '',
            'Téléphone': inv.vendor_phone or '',
            'Client': inv.client_name or '',
            'Montant Total': float(inv.total_amount) if inv.total_amount else 0,
            'Devise': inv.currency or 'EUR',
        }
        
        # Ajouter les lignes de produits dans des colonnes séparées
        lines = inv.lines.all()
        if lines:
            descriptions = []
            quantities = []
            prices = []
            
            for line in lines:
                descriptions.append(line.description or '')
                quantities.append(str(line.quantity) if line.quantity else '1')
                prices.append(str(line.unit_price) if line.unit_price else '0')
            
            row['Produits'] = ' | '.join(descriptions)
            row['Quantités'] = ' | '.join(quantities)
            row['Prix Unitaires'] = ' | '.join(prices)
        else:
            row['Produits'] = ''
            row['Quantités'] = ''
            row['Prix Unitaires'] = ''
        
        rows.append(row)
    
    # Créer DataFrame
    df = pd.DataFrame(rows)
    
    # Export Excel
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Factures', index=False)
        
        # Formatage simple
        worksheet = writer.sheets['Factures']
        
        # Ajuster les largeurs de colonnes
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    output.seek(0)
    
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename={filename}'
    return response


def export_single_invoice(invoice) -> HttpResponse:
    """Export d'une seule facture"""
    return export_to_excel([invoice], f'facture_{invoice.id}.xlsx')


def export_all_invoices(invoices) -> HttpResponse:
    """Export de toutes les factures"""
    return export_to_excel(invoices, 'toutes_factures.xlsx')