from django.utils.translation import gettext as _
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from books.models import Book
from .models import Feedback


@login_required
@require_POST
@transaction.atomic
def update(request, pk):
    book = get_object_or_404(Book, pk=pk)
    action = request.POST.get("action")
    value = request.POST.get("value")
    if action not in ("like", "dislike", "favorite", "save", "rating", "shelf"):
        return HttpResponseBadRequest(_("Invalid action"))
    if action == "rating" and value not in ("1", "2", "3", "4", "5", "clear"):
        return HttpResponseBadRequest(_("Choose 1–5 stars"))
    if action == "shelf" and value not in ["", *dict(Feedback.SHELVES)]:
        return HttpResponseBadRequest(_("Unknown shelf"))
    f, created = Feedback.objects.select_for_update().get_or_create(
        user=request.user, book=book
    )
    if action == "save":
        f.shelf = "" if f.shelf else "want"
    elif action == "shelf":
        f.shelf = value
    elif action == "rating":
        f.rating = None if value == "clear" else int(value)
    elif action == "favorite":
        f.favorite = not f.favorite
        if f.favorite and f.opinion == -1:
            f.opinion = 0
    else:
        opinion = 1 if action == "like" else -1
        f.opinion = 0 if f.opinion == opinion else opinion
        if f.opinion == -1:
            f.favorite = False
    f.save()
    messages.success(request, _("%(title)s updated") % {"title": book.title})
    if request.POST.get("origin") == "home":
        return redirect("home")
    return redirect("detail", pk=pk)


@login_required
def library(request):
    shelves = Feedback.SHELVES + [("favorite", "Favorites")]
    selected = request.GET.get("shelf", "want")
    if selected not in dict(shelves):
        selected = "want"
    entries = (
        Feedback.objects.filter(user=request.user)
        .select_related("book")
        .order_by("-updated")
    )
    entries = (
        entries.filter(favorite=True)
        if selected == "favorite"
        else entries.filter(shelf=selected)
    )
    return render(
        request,
        "library.html",
        dict(shelves=shelves, selected=selected, books=[f.book for f in entries]),
    )
