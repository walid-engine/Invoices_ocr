from django.urls import path
from . import views

app_name = "invoices_app"

urlpatterns = [
    path("", views.upload_view, name="upload"),
    path("invoices/", views.invoice_list_view, name="invoice_list"),
    path("invoices/<int:invoice_id>/", views.invoice_detail_view, name="invoice_detail"),
    path("invoices/<int:invoice_id>/export/xlsx/", views.export_invoice_xlsx, name="export_invoice_xlsx"),
    path("invoices/<int:invoice_id>/delete/", views.delete_invoice_view, name="delete_invoice"),
    path("invoices/export/all.xlsx", views.export_all_invoices_xlsx, name="export_all_invoices_xlsx"),
    path("invoices/delete/all/", views.delete_all_invoices_view, name="delete_all_invoices"),
]
