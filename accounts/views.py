from django.utils.translation import gettext as _
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.shortcuts import redirect, render
from books.models import Book, Genre
from interactions.models import Feedback
from .models import Profile


def register(request):
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("onboarding")
    return render(request, "auth.html", {"form": form, "signup": True})


@login_required
@transaction.atomic
def onboarding(request):
    genres = Genre.objects.order_by("name")
    books = Book.objects.order_by("-openlibrary_count")[:100]
    profile = getattr(request.user, "profile", None)
    selected = list(profile.genres.values_list("id", flat=True)) if profile else []
    picks = []
    error = ""
    if request.method == "POST":
        selected = [g.id for g in genres if str(g.id) in request.POST.getlist("genres")]
        picks = [b.id for b in books if str(b.id) in request.POST.getlist("books")]
        if selected and (profile or len(picks) >= 3):
            profile, created = Profile.objects.get_or_create(user=request.user)
            profile.genres.set(selected)
            for pk in picks:
                Feedback.objects.update_or_create(
                    user=request.user, book_id=pk, defaults={"opinion": 1}
                )
            return redirect("home")
        error = (
            _("Choose at least one genre.")
            if profile
            else _("Choose at least one genre and three different books.")
        )
    return render(
        request,
        "preferences.html",
        dict(
            genres=genres,
            books=books,
            selected=selected,
            picks=picks,
            error=error,
            profile=profile,
        ),
    )


@login_required
def profile(request):
    return render(request, "profile.html")
