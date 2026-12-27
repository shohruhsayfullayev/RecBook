from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.i18n import set_language
from accounts import views as accounts
from books import views as books
from interactions import views as interactions

urlpatterns = [
    path("language/", set_language, name="set_language"),
    path("", books.home, name="home"),
    path("browse/", books.browse, name="browse"),
    path("book/<int:pk>/", books.detail, name="detail"),
    path("book/<int:pk>/update/", interactions.update, name="update"),
    path("library/", interactions.library, name="library"),
    path("register/", accounts.register, name="register"),
    path("login/", LoginView.as_view(template_name="auth.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("preferences/", accounts.onboarding, name="onboarding"),
    path("profile/", accounts.profile, name="profile"),
]
