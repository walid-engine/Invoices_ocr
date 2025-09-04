from django import forms


class InvoiceUploadForm(forms.Form):
    file = forms.FileField(
        label="Fichier facture (PDF/JPG/PNG)",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg"}),
    )
