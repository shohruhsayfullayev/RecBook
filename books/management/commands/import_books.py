import re
import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from books.models import Book, Genre

ALIASES = {
    "Sci Fi": "Science Fiction",
    "Scifi": "Science Fiction",
    "Classic": "Classics",
    "Detective Fiction": "Detective",
}


def number(value):
    return int(value) if value.isdecimal() and len(value) < 10 else None


class Command(BaseCommand):
    help = "Load a BookMatch CSV by ISBN-13, in batches"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default=None)

    def handle(self, path, **options):
        paths = (
            [path]
            if path
            else [
                settings.BASE_DIR / "data" / name
                for name in ("starter.csv", "collections.csv")
            ]
        )
        seen = set()
        genres = {}
        for source in paths:
            self.load_csv(source, seen, genres)
        self.stdout.write(f"Imported {len(seen)} books")

    def load_csv(self, path, seen, genres):
        validate_url = URLValidator(schemes=["https"])
        for frame in pd.read_csv(path, dtype=str, keep_default_na=False, chunksize=500):
            with transaction.atomic():
                for row in frame.to_dict("records"):
                    r = {k: " ".join(v.split()) for k, v in row.items()}
                    isbn = re.sub(r"[- ]", "", r["isbn"])
                    if (
                        not re.fullmatch(r"97[89][0-9]{10}", isbn)
                        or isbn in seen
                        or not r["title"]
                        or not r["author"]
                    ):
                        continue
                    if (
                        sum(
                            int(c) * (1 if i % 2 == 0 else 3)
                            for i, c in enumerate(isbn)
                        )
                        % 10
                    ):
                        self.stderr.write(f"Invalid checksum: {isbn}")
                        continue
                    metadata = {}
                    language = r.get("language", "").lower()
                    if language:
                        if language not in Book.Language.values:
                            raise CommandError(
                                f"Unsupported language for {isbn}: {language}"
                            )
                        metadata["language"] = language
                    if r.get("source_url"):
                        try:
                            validate_url(r["source_url"])
                        except ValidationError as exc:
                            raise CommandError(
                                f"Invalid HTTPS source for {isbn}"
                            ) from exc
                        metadata["source_url"] = r["source_url"]
                    seen.add(isbn)
                    year = number(r.get("year", ""))
                    book, _ = Book.objects.update_or_create(
                        isbn=isbn,
                        defaults={
                            **metadata,
                            "title": r["title"],
                            "author": r["author"],
                            "year": year if year and year < 10000 else None,
                            "description": r.get("description", ""),
                            "keywords": r.get("keywords", ""),
                            "cover_id": number(r.get("cover_id", "")),
                            "openlibrary_count": number(r.get("ratings_count", ""))
                            or 0,
                        },
                    )
                    labels = []
                    for raw in r.get("genres", "").split("|"):
                        name = " ".join(raw.replace("-", " ").split()).title()
                        name = ALIASES.get(name, name)
                        if name:
                            if name not in genres:
                                genres[name] = Genre.objects.get_or_create(name=name)[0]
                            labels.append(genres[name])
                    book.genres.set(labels)
