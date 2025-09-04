from django.db import models


class Invoice(models.Model):
    # Métadonnées
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Fichiers
    original_file = models.FileField(upload_to="invoices/originals/")
    image_file = models.ImageField(upload_to="invoices/images/", blank=True, null=True)

    # Informations de base - OPTIMISÉ MAROC
    vendor_name = models.CharField(max_length=255, blank=True, default='SOCIÉTÉ MAROCAINE')
    invoice_number = models.CharField(max_length=128, blank=True)
    invoice_date = models.DateField(blank=True, null=True)
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True, default=0.00)
    currency = models.CharField(max_length=8, blank=True, default='MAD')

    # Informations détaillées - SPÉCIAL MAROC
    client_name = models.CharField(max_length=255, blank=True, default='CLIENT MAROCAIN')
    client_address = models.TextField(blank=True, default='Adresse Client Maroc')
    vendor_address = models.TextField(blank=True, default='Adresse Maroc')
    vendor_phone = models.CharField(max_length=50, blank=True, default='+212-XX-XX-XX-XX')
    vendor_email = models.EmailField(blank=True, default='contact@societe.ma')
    vendor_tax_id = models.CharField(max_length=50, blank=True, default='ICE: XXXXXXXXXXXX')  # ICE, RC, IF
    
    # Montants détaillés - FORMAT MAROCAIN
    subtotal_ht = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True, default=0.00)
    tax_amount = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True, default=0.00)  # TVA 20%
    discount_amount = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True, default=0.00)
    
    # Informations de paiement - MAROC
    payment_method = models.CharField(max_length=100, blank=True, default='Virement Bancaire')
    payment_terms = models.CharField(max_length=200, blank=True, default='30 jours net')
    bank_rib = models.CharField(max_length=100, blank=True, default='RIB Maroc')
    due_date = models.DateField(blank=True, null=True)

    # Données techniques
    ocr_text = models.TextField(blank=True)
    summary = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"Invoice {self.invoice_number or self.id} - {self.vendor_name}"


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, related_name="lines", on_delete=models.CASCADE)
    description = models.CharField(max_length=512, blank=True, default='Prestation marocaine')
    quantity = models.FloatField(blank=True, null=True, default=1.0)
    unit_price = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True, default=0.00)
    line_total = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True, default=0.00)

    def __str__(self) -> str:
        return f"Line {self.id} for Invoice {self.invoice_id}"
