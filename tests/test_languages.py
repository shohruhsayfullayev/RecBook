from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils.translation import override

from books.models import Book
from interactions.models import Feedback
from recommendations.service import Catalog


class LanguageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_books")
        cls.reader = User.objects.create_user("reader")
        cls.dune = Book.objects.get(title="Dune")

    def switch(self, language, path="/"):
        response = self.client.post(
            reverse("set_language"), {"language": language, "next": path}
        )
        self.assertEqual(response.url, path)
        self.assertEqual(response.cookies["django_language"].value, language)

    def test_switch_preserves_filters_and_edition(self):
        path = "/browse/?language=uz&q=otkan"
        for code, heading in [
            ("uz", "Kitoblar katalogi"),
            ("ru", "Каталог книг"),
            ("en", "Explore books"),
        ]:
            self.switch(code, path)
            response = self.client.get(path)
            self.assertContains(response, heading)
            self.assertContains(response, '<html lang="' + code + '">')
            self.assertContains(response, "O‘tkan kunlar")
            self.assertContains(
                response, 'name="next" value="/browse/?language=uz&amp;q=otkan"'
            )
            self.assertContains(self.client.get("/"), 'lang="' + code + '"')

    def test_guest_and_auth_forms(self):
        self.switch("uz")
        self.assertContains(self.client.get("/"), "Mashhur kitoblar")
        self.assertContains(self.client.get("/register/"), "kamida 8 ta")
        self.assertContains(
            self.client.post("/login/", {"username": "x", "password": "bad"}),
            "Katta va kichik",
        )
        self.switch("ru")
        self.assertContains(self.client.get("/register/"), "Создать аккаунт")
        self.assertContains(self.client.get("/login/"), "Пароль")

    def test_reader_flows(self):
        self.client.force_login(self.reader)
        self.switch("uz")
        self.assertContains(self.client.post("/preferences/"), "Kamida bitta janr")
        self.assertContains(self.client.get("/profile/"), "Kitobxon profili")
        self.assertContains(self.client.get("/library/"), "O‘qimoqchiman")
        response = self.client.post(
            reverse("update", args=[self.dune.pk]), {"action": "like"}, follow=True
        )
        for phrase in [
            "«Dune» yangilandi",
            "Bahoyingiz",
            "O‘xshash kitoblar",
            "Arrakis cho‘l",
        ]:
            self.assertContains(response, phrase)
        self.switch("ru")
        self.assertContains(self.client.get("/"), "Вам понравилась книга «Dune»")
        self.assertContains(
            self.client.get(reverse("detail", args=[self.dune.pk])),
            "На пустынной планете",
        )
        self.assertContains(self.client.get("/browse/", {"q": "фантастика"}), "Dune")
        self.assertEqual(Feedback.objects.get().opinion, 1)

    def test_synopsis_coverage_and_stable_ranking(self):
        Feedback.objects.create(user=self.reader, book=self.dune, opinion=1)
        expected = [b.pk for b in Catalog(self.reader).ranked]
        for code in ("en", "ru", "uz"):
            with override(code):
                catalog = Catalog(self.reader)
                self.assertEqual([b.pk for b in catalog.ranked], expected)
                for book in catalog.books:
                    self.assertEqual(book.synopsis_language, code)
                    self.assertTrue(book.synopsis)
                extra = Book(isbn="new", description="Original")
                self.assertEqual(extra.synopsis, "Original")
