from django.core.exceptions import ValidationError

def validate_book_file(f):
    allowed_types = ["text/plain", "application/pdf", "application/epub+zip"]
    if f.content_type not in allowed_types:
        raise ValidationError("Поддерживаются только .txt, .pdf и .epub")
