from django.contrib import admin
from .models import Book, LibraryEntry

# Register your models here.
@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "uploaded_by", "created_at", "mime")
    search_fields = ("title",)

@admin.register(LibraryEntry)
class LibraryEntryAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "status", "added_at")
    list_filter = ("status",)