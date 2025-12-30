# library/forms.py
from django import forms
from .models import Book
from .validators import validate_book_file

class BookUploadForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ["title", "file"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget.attrs.update({
            "class": "form-control", "placeholder": "Введите название"
        })
        self.fields["file"].widget.attrs.update({
            "class": "form-control"
        })

    def clean_file(self):
        f = self.cleaned_data["file"]
        validate_book_file(f)
        return f