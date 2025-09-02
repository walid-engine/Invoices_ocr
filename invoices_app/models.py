from django.db import models


class Invoice(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    original_file = models.FileField(upload_to="invoices/originals/")
    image_file = models.ImageField(upload_to="invoices/images/", blank=True, null=True)

    vendor_name = models.CharField(max_length=255, blank=True)
    invoice_number = models.CharField(max_length=128, blank=True)
    invoice_date = models.DateField(blank=True, null=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    currency = models.CharField(max_length=8, blank=True)

    ocr_text = models.TextField(blank=True)
    summary = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"Invoice {self.invoice_number or self.id} - {self.vendor_name}"


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, related_name="lines", on_delete=models.CASCADE)
    description = models.CharField(max_length=512, blank=True)
    quantity = models.FloatField(blank=True, null=True)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    line_total = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)

    def __str__(self) -> str:
        return f"Line {self.id} for Invoice {self.invoice_id}"
