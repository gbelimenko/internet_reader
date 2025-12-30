from django.db import models
from django.conf import settings
from django.contrib.auth.models import User



# Create your models here.
class Book(models.Model):
    CATEGORY_CHOICES = [
        ("education", "Образование"),
        ("fiction", "Художественная литература"),
        ("science", "Наука"),
        ("other", "Другое"),
    ]
        
    title = models.CharField(max_length=255)#book name
    file=models.FileField(upload_to="books/")#сами файлы тхт пдф и тд
    mime = models.CharField(max_length=100, blank=True)#file type
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default="other")#выбор категории
    
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.title
    

class LibraryEntry(models.Model):
    STATUS_CHOICES = [
        ("planned", "В планах"),
        ("reading", "Читается"),
        ("done", "Прочитано"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="planned")
    progress = models.PositiveIntegerField(default=0)  # процент или номер страницы
    added_at = models.DateTimeField(auto_now_add=True)

    #для епаб формата
    current_chapter = models.IntegerField(default=0)
    progress = models.FloatField(default=0.0)


    class Meta:
        unique_together = ("user", "book")

    def __str__(self):
        return f"{self.user} — {self.book} ({self.get_status_display()})"
    
class Note(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    text = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Заметка {self.user} к {self.book}"
    
class Note(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    chapter = models.IntegerField(default=0)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


