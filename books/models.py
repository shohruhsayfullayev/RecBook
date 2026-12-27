from django.db import models
from django.conf import settings


class Genre(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Book(models.Model):
    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        UZBEK = "uz", "O‘zbekcha"
        RUSSIAN = "ru", "Русский"

    language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.ENGLISH
    )
    source_url = models.URLField(blank=True)
    isbn = models.CharField(max_length=13, unique=True)
    title = models.CharField(max_length=350)
    author = models.CharField(max_length=250)
    genres = models.ManyToManyField(Genre)
    year = models.SmallIntegerField(null=True)
    description = models.TextField(blank=True)
    keywords = models.TextField(blank=True)
    cover_id = models.PositiveIntegerField(null=True)
    openlibrary_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.title

    @property
    def cover(self):
        path = f"covers/{self.isbn}.jpg"
        if settings.DEBUG and (settings.BASE_DIR / "static" / path).exists():
            return f"/static/{path}"
        key = f"id/{self.cover_id}" if self.cover_id else f"isbn/{self.isbn}"
        return f"https://covers.openlibrary.org/b/{key}-L.jpg?default=false"
