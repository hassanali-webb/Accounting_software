from django import forms
from .models import User

class BrandingForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['logo', 'business_details']
        widgets = {
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
            'business_details': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 5, 
                'placeholder': 'Enter your Business Address, Phone Number, GST/VAT Number, and any other details to be shown on invoices.'
            }),
        }
