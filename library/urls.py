from django.urls import path
from . import views

app_name = "library"

urlpatterns = [
    path("", views.home, name="home"),
    path("library/", views.my_library, name="my_library"),
    path("library/<int:entry_id>/status/", views.update_status, name="update_status"),
    path("library/<int:entry_id>/progress/", views.update_progress, name="update_progress"),
    path("library/<int:book_id>/note/", views.add_note, name="add_note"),
    path("library/<int:book_id>/cover/", views.book_cover, name="book_cover"),
    path("library/<int:book_id>/resource/<int:item_id>/", views.epub_resource, name="epub_resource"),
    path("library/<int:book_id>/read/", views.read_book, name="read_book"),
    path("library/<int:book_id>/read/<int:chapter>/", views.read_book, name="read_book_chapter"),
    path("register/", views.register, name="register"),
    path("login/", views.user_login, name="user_login"),
    path("logout/", views.user_logout, name="user_logout"),
]
