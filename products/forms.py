from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from .models import Product, Category


class ProductForm(forms.ModelForm):
    # keep text input
    category = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Product
        fields = ['name', 'category', 'price',
                  'quantity', 'description', 'image']

        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'price': forms.NumberInput(attrs={'class': 'form-control'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control'}),
        }

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if not image:
            return image
        if not isinstance(image, UploadedFile):
            return image
        if getattr(image, 'size', 0) > 5 * 1024 * 1024:
            raise ValidationError('Image files must be 5 MB or smaller.')
        content_type = getattr(image, 'content_type', '')
        if content_type and content_type not in (
            'image/jpeg',
            'image/png',
            'image/webp',
        ):
            raise ValidationError(
                'Upload a valid JPEG, PNG, or WebP image.'
            )
        return image

    # ✅ FIX 1: convert BEFORE saving (important)
    def clean_category(self):
        category_name = self.cleaned_data['category']

        category, created = Category.objects.get_or_create(name=category_name)

        return category  # ✅ return object, not string

    # ✅ FIX 2: ensure correct assignment
    def save(self, commit=True):
        product = super().save(commit=False)

        product.category = self.cleaned_data['category']  # now it's object

        if commit:
            product.save()

        return product
