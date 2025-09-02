from django.contrib import admin
from .models import Invoice, InvoiceLine


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("id", "vendor_name", "invoice_number", "invoice_date", "total_amount", "created_at")
    search_fields = ("vendor_name", "invoice_number", "ocr_text")
    inlines = [InvoiceLineInline]
