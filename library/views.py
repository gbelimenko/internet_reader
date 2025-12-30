from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, HttpResponse, Http404
from .forms import BookUploadForm
from .models import Book, LibraryEntry, Note
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout
from ebooklib import epub, ITEM_DOCUMENT
from bs4 import BeautifulSoup
from urllib.parse import urldefrag
import os

# home is just home
def home(request):
    return render(request, "library/home.html")

# user library page
@login_required
def my_library(request):
    entries = LibraryEntry.objects.filter(user=request.user).select_related("book")
    form = BookUploadForm()  # default form

    if request.method == "POST":
        form = BookUploadForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save(commit=False)
            book.uploaded_by = request.user
            book.mime = request.FILES["file"].content_type
            book.save()

            # make sure user has this book in library
            LibraryEntry.objects.get_or_create(user=request.user, book=book)
            return redirect("library:my_library")

    return render(request, "library/my_library.html", {
        "entries": entries,
        "form": form,
    })

# just update status like reading/finished
@login_required
def update_status(request, entry_id):
    entry = get_object_or_404(LibraryEntry, id=entry_id, user=request.user)

    if request.method == "POST":
        status = request.POST.get("status")
        allowed = {c[0] for c in LibraryEntry.STATUS_CHOICES}
        if status in allowed:
            entry.status = status
            entry.save()
            return redirect("library:my_library")
        return HttpResponseForbidden("Bad status")

    return render(request, "library/update_status.html", {"entry": entry})

# register user
def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("library:my_library")
    else:
        form = UserCreationForm()
    return render(request, "library/register.html", {"form": form})

# login
def user_login(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect("library:my_library")
    else:
        form = AuthenticationForm()
    return render(request, "library/login.html", {"form": form})

# logout
def user_logout(request):
    logout(request)
    return redirect("library:home")

# helper to load epub
def load_epub(book):
    return epub.read_epub(book.file.path)

# main reader
@login_required
def read_book(request, book_id, chapter=0):
    book = get_object_or_404(Book, id=book_id)
    entry = get_object_or_404(LibraryEntry, user=request.user, book=book)

    mime = book.mime or ""

    # EPUB stuff
    if mime == "application/epub+zip":
        epub_book = load_epub(book)

        documents = [
            epub_book.get_item_with_id(item_id)
            for item_id, _ in epub_book.spine
            if epub_book.get_item_with_id(item_id).get_type() == ITEM_DOCUMENT
        ]

        total = len(documents)
        chapter = max(0, min(chapter, total - 1))
        entry.current_chapter = chapter
        entry.save()

        content = documents[chapter].get_content().decode("utf-8", errors="ignore")
        soup = BeautifulSoup(content, "html.parser")

        # fix links between chapters
        for tag in soup.find_all("a"):
            href = tag.get("href")
            if not href:
                continue
            href_no_anchor, _ = urldefrag(href)
            href_clean = os.path.basename(href_no_anchor)
            item = next((doc for doc in documents if doc.get_name().endswith(href_clean)), None)
            if item:
                idx = documents.index(item)
                tag["href"] = f"/library/{book.id}/read/{idx}/"

        # fix resources like img/css/js
        for tag in soup.find_all(["img", "link", "script"]):
            for attr in ("src", "href"):
                val = tag.get(attr)
                if not val:
                    continue
                val_no_anchor, _ = urldefrag(val)
                val_clean = os.path.basename(val_no_anchor)
                item = epub_book.get_item_with_href(val_clean)
                if item:
                    tag[attr] = f"/library/{book.id}/resource/{item.id}/"

        # get notes
        notes = Note.objects.filter(user=request.user, book=book, chapter=chapter)

        return render(request, "library/read_epub.html", {
            "book": book,
            "entry": entry,
            "chapter": chapter,
            "total": total,
            "content": str(soup),
            "notes": notes,
        })

    # TXT stuff
    if mime.startswith("text/"):
        try:
            with open(book.file.path, encoding="utf-8") as f:
                content = f.read()
        except UnicodeDecodeError:
            with open(book.file.path, encoding="cp1251") as f:
                content = f.read()
        return render(request, "library/read_txt.html", {"book": book, "content": content})

    # PDF stuff
    if mime == "application/pdf":
        return render(request, "library/read_book.html", {"book": book})

    # fallback just show something
    return render(request, "library/read_book.html", {"book": book})

# get single epub resource like image/css
@login_required
def epub_resource(request, book_id, item_id):
    book = get_object_or_404(Book, id=book_id)
    epub_book = load_epub(book)
    try:
        item = epub_book.get_item_with_id(item_id)
    except KeyError:
        raise Http404("Resource not found")
    return HttpResponse(item.get_content(), content_type=item.media_type)

# get cover for epub
def get_epub_cover(book):
    epub_book = load_epub(book)
    for item in epub_book.items:
        if item.get_type() == epub.ITEM_COVER:
            return item.get_content()
    # fallback search for name
    for item in epub_book.items:
        if "cover" in item.get_name().lower() and item.media_type.startswith("image/"):
            return item.get_content()
    return None

# cover view
@login_required
def book_cover(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    cover = get_epub_cover(book)
    if cover:
        return HttpResponse(cover, content_type="image/jpeg")
    raise Http404("Cover not found")

# update reading progress
@login_required
def update_progress(request, entry_id):
    entry = get_object_or_404(LibraryEntry, id=entry_id, user=request.user)
    if request.method == "POST":
        chapter = int(request.POST.get("chapter", 0))
        epub_book = load_epub(entry.book)
        documents = [
            epub_book.get_item_with_id(item_id)
            for item_id, _ in epub_book.spine
            if epub_book.get_item_with_id(item_id).get_type() == ITEM_DOCUMENT
        ]
        total = max(len(documents), 1)
        entry.current_chapter = min(chapter, total - 1)
        entry.progress = entry.current_chapter / total * 100
        entry.save()
        return redirect("library:read_book_chapter", book_id=entry.book.id, chapter=entry.current_chapter)

# add note
@login_required
def add_note(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        chapter = int(request.POST.get("chapter", 0))
        if text:
            Note.objects.create(user=request.user, book=book, chapter=chapter, text=text)
        return redirect("library:read_book_chapter", book_id=book.id, chapter=chapter)


"""
def home(request):
    return render(request, "library/home.html")

@login_required
def my_library(request):
    entries = LibraryEntry.objects.filter(user=request.user).select_related("book")
    form = BookUploadForm()

    if request.method == "POST":
        form = BookUploadForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save(commit=False)
            book.uploaded_by = request.user
            book.mime = request.FILES["file"].content_type
            book.save()

            # добавляем книгу в библиотеку пользователя (без дублей)
            LibraryEntry.objects.get_or_create(user=request.user, book=book)

            return redirect("library:my_library")

    return render(request, "library/my_library.html", {
        "entries": entries,
        "form": form,
    })


@login_required
def update_status(request, entry_id):
    entry = get_object_or_404(LibraryEntry, id=entry_id, user=request.user)
    if request.method == "POST":
        status = request.POST.get("status")
        allowed = {c[0] for c in LibraryEntry.STATUS_CHOICES}
        if status in allowed:
            entry.status = status
            entry.save()
            return redirect("library:my_library")
        return HttpResponseForbidden("Недопустимый статус")
    return render(request, "library/update_status.html", {"entry": entry})

def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("library:my_library")
    else:
        form = UserCreationForm()
    return render(request, "library/register.html", {"form": form})

def user_login(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("library:my_library")
    else:
        form = AuthenticationForm()
    return render(request, "library/login.html", {"form": form})

def user_logout(request):
    logout(request)
    return redirect("library:home")


def load_epub(book):
    #Кэшируем EPUB, чтобы не читать файл каждый раз
    return epub.read_epub(book.file.path)



@login_required
def read_book(request, book_id, chapter=0):
    book = get_object_or_404(Book, id=book_id)
    entry = get_object_or_404(LibraryEntry, user=request.user, book=book)

    if book.mime != "application/epub+zip":
        return render(request, "library/read_book.html", {"book": book})

    epub_book = load_epub(book)

    # Документы по spine (порядок чтения)
    documents = [
        epub_book.get_item_with_id(item_id)
        for item_id, _ in epub_book.spine
        if epub_book.get_item_with_id(item_id).get_type() == ITEM_DOCUMENT
    ]

    total = len(documents)
    chapter = max(0, min(chapter, total - 1))
    entry.current_chapter = chapter
    entry.save()

    # HTML текущей главы
    content = documents[chapter].get_content().decode("utf-8", errors="ignore")
    soup = BeautifulSoup(content, "html.parser")

    # Переписываем ссылки на другие главы
    for tag in soup.find_all("a"):
        href = tag.get("href")
        if not href:
            continue
        href_no_anchor, _ = urldefrag(href)
        href_clean = os.path.basename(href_no_anchor)

        item = next(
            (doc for doc in documents if doc.get_name().endswith(href_clean)),
            None
        )
        if item:
            idx = documents.index(item)
            tag["href"] = f"/library/{book.id}/read/{idx}/"

    # Переписываем ресурсы (img, css, js)
    for tag in soup.find_all(["img", "link", "script"]):
        for attr in ("src", "href"):
            val = tag.get(attr)
            if not val:
                continue
            val_no_anchor, _ = urldefrag(val)
            val_clean = os.path.basename(val_no_anchor)

            item = epub_book.get_item_with_href(val_clean)
            if item:
                tag[attr] = f"/library/{book.id}/resource/{item.id}/"

    content = str(soup)

    notes = Note.objects.filter(
        user=request.user,
        book=book,
        chapter=chapter
    )

    return render(request, "library/read_epub.html", {
        "book": book,
        "entry": entry,
        "chapter": chapter,
        "total": total,
        "content": content,
        "notes": notes,
    })




@login_required
def epub_resource(request, book_id, item_id):
    book = get_object_or_404(Book, id=book_id)
    epub_book = load_epub(book)

    try:
        item = epub_book.get_item_with_id(item_id)
    except KeyError:
        raise Http404("Resource not found")

    return HttpResponse(item.get_content(), content_type=item.media_type)



def get_epub_cover(book):
    epub_book = load_epub(book)

    for item in epub_book.items:
        if item.get_type() == epub.ITEM_COVER:
            return item.get_content()

    # fallback: ищем файл с именем cover.*
    for item in epub_book.items:
        if "cover" in item.get_name().lower() and item.media_type.startswith("image/"):
            return item.get_content()

    return None


@login_required
def book_cover(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    cover_bytes = get_epub_cover(book)
    if cover_bytes:
        return HttpResponse(cover_bytes, content_type="image/jpeg")
    raise Http404("Cover not found")




    
@login_required
def update_progress(request, entry_id):
    entry = get_object_or_404(LibraryEntry, id=entry_id, user=request.user)
    if request.method == "POST":
        chapter = int(request.POST.get("chapter", 0))
        epub_book = load_epub(entry.book)
        documents = [
            epub_book.get_item_with_id(item_id)
            for item_id, _ in epub_book.spine
            if epub_book.get_item_with_id(item_id).get_type() == ITEM_DOCUMENT
        ]
        total = max(len(documents), 1)
        entry.current_chapter = min(chapter, total - 1)
        entry.progress = entry.current_chapter / total * 100
        entry.save()

        return redirect("library:read_book_chapter", book_id=entry.book.id, chapter=entry.current_chapter)


@login_required
def add_note(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        chapter = int(request.POST.get("chapter", 0))
        if text:
            Note.objects.create(
                user=request.user,
                book=book,
                chapter=chapter,
                text=text
            )
        return redirect("library:read_book_chapter", book_id=book.id, chapter=chapter)
"""