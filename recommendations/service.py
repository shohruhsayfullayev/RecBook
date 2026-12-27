from django.utils.translation import gettext as _
from django.db.models import Avg, Count
from books.models import Book
from interactions.models import Feedback
from .engine import document, profile_scores, similar_scores


def weight(f):
    if not f:
        return 0
    if f.opinion == -1:
        return -1
    return f.opinion + int(f.favorite) + ((f.rating or 3) - 3) / 2


class Catalog:
    def __init__(self, user):
        feedback = {}
        self.genres = set()
        if user.is_authenticated:
            feedback = {f.book_id: f for f in Feedback.objects.filter(user=user)}
            if hasattr(user, "profile"):
                self.genres = set(user.profile.genres.values_list("name", flat=True))
        self.books = list(
            Book.objects.prefetch_related("genres")
            .annotate(average=Avg("feedback__rating"), votes=Count("feedback__rating"))
            .order_by("id")
        )
        docs = []
        for b in self.books:
            b.tags = sorted(g.name for g in b.genres.all())
            b.feedback = feedback.get(b.pk)
            b.common = self.genres.intersection(b.tags)
            docs.append(document(b.author, b.tags, b.keywords, b.description))
        self.docs = tuple(docs)
        scores = (
            profile_scores(
                self.docs, self.genres, [weight(b.feedback) for b in self.books]
            )
            if docs
            else None
        )
        for i, b in enumerate(self.books):
            b.score = None if scores is None else scores[i]
        self.available = [
            b
            for b in self.books
            if not b.feedback
            or (b.feedback.opinion != -1 and b.feedback.shelf != "read")
        ]
        self.popular = sorted(
            self.available, key=lambda b: b.openlibrary_count + b.votes, reverse=True
        )
        self.ranked = (
            self.popular
            if scores is None
            else sorted(self.popular, key=lambda b: b.score, reverse=True)
        )
        self.positive = sorted(
            [b for b in self.books if weight(b.feedback) > 0],
            key=lambda b: b.feedback.updated,
            reverse=True,
        )

    def similar(self, book):
        scores = similar_scores(self.docs, self.books.index(book))
        by_id = {b.pk: score for b, score in zip(self.books, scores)}
        return sorted(
            [b for b in self.available if b != book and by_id[b.pk] > 0],
            key=lambda b: by_id[b.pk],
            reverse=True,
        )

    def reason(self, book):
        if book.score is None:
            return _(
                "Explore the catalog by rating count. Choose your preferences to see a personal similarity score."
            )
        if book.common:
            return _("Matches your preferred genres: %(genres)s.") % {
                "genres": ", ".join(_(g) for g in sorted(book.common))
            }
        for liked in self.positive:
            if liked != book:
                if liked.author == book.author:
                    return _("By the same author as %(title)s.") % {
                        "title": liked.title
                    }
                shared = set(liked.tags).intersection(book.tags)
                if shared:
                    return _("Shares %(genre)s with %(title)s.") % {
                        "genre": _(sorted(shared)[0]),
                        "title": liked.title,
                    }
        return _(
            "Compared with your preferences using genre, author, keywords and description. Low or negative scores indicate little overlap or similarity to books you disliked."
        )
