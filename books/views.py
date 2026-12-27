from django.utils.translation import gettext as _
from django.core.paginator import Paginator
from django.db.models import Func, Q, Value
from django.http import Http404
from django.shortcuts import render
from recommendations.service import Catalog
from interactions.models import Feedback
from .models import Book, Genre


def home(request):
    catalog = Catalog(request.user)
    spotlight = sorted(catalog.available, key=lambda b: b.isbn != "9780441172719")[:1]
    spotlight += [b for b in catalog.ranked if b not in spotlight][:3]
    rows = []
    # Keep books already used as positive examples out of personalized suggestions.
    seeds = {book.pk for book in catalog.positive}
    suggestions = [b for b in catalog.ranked if b.pk not in seeds]
    if catalog.ranked and catalog.ranked[0].score is not None:
        rows.append((_("Recommended for You"), suggestions))
    if catalog.positive:
        liked = catalog.positive[0]
        rows.append(
            (
                _("Because You Liked %(title)s") % {"title": liked.title},
                catalog.similar(liked),
            )
        )
    rows.extend(
        [
            (
                _("Based on Your Favorite Genres"),
                [b for b in suggestions if b.common],
            ),
            (
                _("Popular Books"),
                [b for b in catalog.popular if b.openlibrary_count + b.votes],
            ),
            (
                _("O‘zbekcha · Uzbek books"),
                [b for b in catalog.ranked if b.language == Book.Language.UZBEK],
            ),
            (
                _("Русский · Russian books"),
                [b for b in catalog.ranked if b.language == Book.Language.RUSSIAN],
            ),
            (
                _("Discover Something New"),
                [
                    b
                    for b in reversed(catalog.popular)
                    if not b.common and not b.feedback
                ],
            ),
            (
                _("Your Reading List"),
                [
                    b
                    for b in catalog.books
                    if b.feedback and b.feedback.shelf in ("want", "reading")
                ],
            ),
        ]
    )
    return render(
        request,
        "home.html",
        dict(
            spotlight=spotlight,
            rows=[(title, items[:18]) for title, items in rows if items],
        ),
    )


# PostgreSQL's C locale only changes ASCII case. Map Cyrillic explicitly
# and treat ё/е and common Uzbek apostrophe variants as equivalent.
SEARCH_FROM = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯё'‘’ʻʼ`"
SEARCH_TO = "абвгдеежзийклмнопрстуфхцчшщъыьэюяе"


def search_key(field):
    return Func(field, Value(SEARCH_FROM), Value(SEARCH_TO), function="TRANSLATE")


def browse(request):
    params = request.GET.copy()
    page = params.pop("page", ["1"])[0]
    q = params.get("q", "").strip()
    results = Book.objects.order_by("title")
    if params.get("language"):
        results = results.filter(language=params["language"])
    if q:
        normalized_query = search_key(Value(q))
        matching_genres = [
            name
            for name in Genre.objects.values_list("name", flat=True)
            if q.casefold() in _(name).casefold()
        ]
        results = (
            results.alias(
                title_key=search_key("title"),
                author_key=search_key("author"),
            )
            .filter(
                Q(title_key__icontains=normalized_query)
                | Q(author_key__icontains=normalized_query)
                | Q(genres__name__icontains=q)
                | Q(genres__name__in=matching_genres)
            )
            .distinct()
        )
    if params.get("genre"):
        results = results.filter(genres__name=params["genre"])
    if params.get("year"):
        year = params["year"]
        results = (
            results.filter(year=int(year))
            if year.isdecimal() and len(year) <= 4
            else results.none()
        )
    return render(
        request,
        "browse.html",
        dict(
            books=Paginator(results, 36).get_page(page),
            genres=Genre.objects.order_by("name"),
            params=params,
            languages=Book.Language.choices,
        ),
    )


def detail(request, pk):
    catalog = Catalog(request.user)
    book = next((b for b in catalog.books if b.pk == pk), None)
    if not book:
        raise Http404
    return render(
        request,
        "detail.html",
        dict(
            book=book,
            f=book.feedback,
            shelves=Feedback.SHELVES,
            stars=range(1, 6),
            reason=catalog.reason(book),
            rows=[(_("Similar Books"), catalog.similar(book)[:18])],
        ),
    )
