from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, SimpleTestCase, override_settings
from django.urls import reverse
from accounts.models import Profile
from books.models import Book, Genre
from interactions.models import Feedback
from recommendations.engine import profile_scores, similar_scores
from recommendations.service import Catalog


class MathTests(SimpleTestCase):
    docs = ("genre_space rocket", "genre_space mars", "genre_horror ghost")

    def test_cosine(self):
        scores = similar_scores(self.docs, 0)
        self.assertAlmostEqual(scores[0], 1)
        self.assertGreater(scores[1], scores[2])
        self.assertEqual(scores[2], 0)

    def test_ratings_change_direction(self):
        positive = profile_scores(self.docs, [], [1, 0, 0])
        negative = profile_scores(self.docs, [], [-1, 0, 0])
        self.assertGreater(positive[1], 0)
        self.assertAlmostEqual(negative[1], -positive[1])
        self.assertIsNone(profile_scores(self.docs, [], [0, 0, 0]))


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ReaderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_books")
        cls.user = User.objects.create_user("reader", password="temporary-test-pass")
        cls.dune = Book.objects.get(title="Dune")
        cls.genre = Genre.objects.get(name="Science Fiction")
        cls.url = reverse("update", args=[cls.dune.pk])

    def setUp(self):
        self.client.force_login(self.user)

    def update(self, action, value=""):
        return self.client.post(self.url, dict(action=action, value=value))

    def test_registration_login_logout(self):
        self.client.logout()
        pw = "example-different-pass-2349"
        response = self.client.post(
            "/register/", dict(username="newreader", password1=pw, password2=pw)
        )
        self.assertRedirects(response, "/preferences/")
        self.assertRedirects(self.client.post("/logout/"), "/")
        self.assertRedirects(
            self.client.get("/library/"),
            "/login/?next=/library/",
            fetch_redirect_response=False,
        )
        self.assertRedirects(
            self.client.post("/login/", dict(username="newreader", password=pw)), "/"
        )
        self.assertContains(self.client.get("/profile/"), "newreader")

    def test_onboarding(self):
        picks = list(Book.objects.values_list("id", flat=True)[:3])
        url = "/preferences/"
        self.assertContains(
            self.client.post(url, dict(genres=self.genre.pk, books=picks[:2])),
            "three different books",
        )
        self.assertFalse(Profile.objects.exists())
        self.assertRedirects(
            self.client.post(url, dict(genres=self.genre.pk, books=picks)), "/"
        )
        self.assertEqual(Feedback.objects.filter(opinion=1).count(), 3)
        self.assertContains(self.client.get("/"), "Recommended for You")
        self.assertContains(
            self.client.get(reverse("detail", args=[self.dune.pk])), "cosine similarity"
        )

    def test_search(self):
        response = self.client.get(
            "/browse/", dict(q="HERBERT", year=1965, genre="Science Fiction")
        )
        self.assertEqual(list(response.context["books"]), [self.dune])
        self.assertContains(self.client.get("/browse/?q=messiah"), "Dune Messiah")
        self.assertContains(self.client.get("/browse/?year=no"), "No matches")

    def test_ratings(self):
        self.assertEqual(self.update("rating", "6").status_code, 400)
        self.update("rating", "1")
        self.assertLess(
            next(b for b in Catalog(self.user).books if b == self.dune).score, 0
        )
        self.update("rating", "5")
        self.assertEqual(Feedback.objects.get().rating, 5)
        self.assertEqual(Catalog(self.user).ranked[0].average, 5)
        self.update("rating", "clear")
        self.assertIsNone(Feedback.objects.get().rating)

    def test_shelves(self):
        self.update("save")
        self.assertContains(self.client.get("/library/"), "Dune")
        self.update("shelf", "reading")
        self.assertEqual(self.client.get("/library/").context["books"], [])
        self.assertContains(self.client.get("/library/?shelf=reading"), "Dune")
        self.update("favorite")
        self.assertContains(self.client.get("/library/?shelf=favorite"), "Dune")
        self.assertEqual(self.update("shelf", "bogus").status_code, 400)
        self.client.force_login(User.objects.create_user("other"))
        self.assertNotContains(self.client.get("/library/?shelf=favorite"), "Dune")

    def test_cold_start(self):
        c = Catalog(self.user)
        self.assertIsNone(c.ranked[0].score)
        self.assertEqual(
            c.ranked[0].openlibrary_count, max(b.openlibrary_count for b in c.books)
        )
        Profile.objects.create(user=self.user).genres.add(self.genre)
        self.assertIn(self.genre.name, Catalog(self.user).ranked[0].tags)

    def test_exclusions(self):
        self.update("dislike")
        other = Book.objects.get(title="Dune Messiah")
        Feedback.objects.create(user=self.user, book=other, shelf="read", opinion=1)
        c = Catalog(self.user)
        for b in (self.dune, other):
            self.assertNotIn(b, c.ranked)
            self.assertNotIn(b, c.similar(c.ranked[0]))
        self.assertContains(self.client.get("/browse/"), "Dune")

    def test_import_idempotent(self):
        self.update("like")
        call_command("import_books")
        self.assertEqual(Book.objects.count(), 52)
        self.assertEqual(Feedback.objects.get().book, self.dune)

    def test_guest_pages_and_protected_writes(self):
        self.client.logout()
        self.assertContains(self.client.get("/"), "Popular Books")
        self.assertContains(
            self.client.get(reverse("detail", args=[self.dune.pk])), "Similar Books"
        )
        self.assertEqual(self.update("like").status_code, 302)
        self.assertFalse(Feedback.objects.exists())

    def test_liked_books_drive_discovery(self):
        self.update("like")
        home = self.client.get("/")
        rows = dict(home.context["rows"])
        self.assertEqual(rows["Because You Liked Dune"][0].title, "Dune Messiah")
        self.assertNotIn(self.dune, rows["Recommended for You"])
        self.assertEqual(rows["Recommended for You"][0].title, "Dune Messiah")

    def test_import_cleanup(self):
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(mode="w", suffix=".csv") as csv:
            csv.write(
                "isbn,title,author,genres,year\n978-0441172719, Dune , Frank Herbert ,sci-fi,\n9780441172719,duplicate,duplicate,,\ninvalid,invalid,invalid,,\n"
            )
            csv.flush()
            call_command("import_books", csv.name)
        self.dune.refresh_from_db()
        self.assertEqual(self.dune.title, "Dune")
        self.assertEqual(list(self.dune.genres.all()), [self.genre])
        self.assertIsNone(self.dune.year)
        self.assertEqual(Book.objects.count(), 52)

    def test_collections_and_sources(self):
        for language, size in [("en", 32), ("uz", 10), ("ru", 10)]:
            response = self.client.get("/browse/", {"language": language})
            books = list(response.context["books"])
            self.assertEqual(len(books), size)
            self.assertTrue(all(b.language == language for b in books))
            if language != "en":
                for b in books:
                    self.assertTrue(b.source_url.startswith("https://"))
                detail = self.client.get(reverse("detail", args=[books[0].pk]))
                self.assertContains(detail, books[0].source_url)
                self.assertContains(detail, books[0].get_language_display())

    def test_multilingual_queries(self):
        for q, title, language in [
            ("пушкин", "Евгений Онегин", "ru"),
            ("МЕРТВЫЕ", "Мёртвые души", "ru"),
            ("O'tkan", "O‘tkan kunlar", "uz"),
            ("otkan", "O‘tkan kunlar", "uz"),
            ("oʻtkir", "Dunyoning ishlari", "uz"),
            ("G’afur", "Shum bola", "uz"),
        ]:
            with self.subTest(query=q):
                response = self.client.get("/browse/", {"q": q, "language": language})
                self.assertIn(title, [b.title for b in response.context["books"]])
        response = self.client.get(
            "/browse/",
            {
                "language": "ru",
                "q": "ПУШКИН",
                "genre": "Historical Fiction",
                "year": 1836,
            },
        )
        self.assertEqual(
            [b.title for b in response.context["books"]], ["Капитанская дочка"]
        )

    def test_language_shelves_respect_exclusions(self):
        for code, label in [
            ("uz", "O‘zbekcha · Uzbek books"),
            ("ru", "Русский · Russian books"),
        ]:
            first, second = Book.objects.filter(language=code)[:2]
            Feedback.objects.create(user=self.user, book=first, opinion=-1)
            Feedback.objects.create(user=self.user, book=second, shelf="read")
            row = dict(self.client.get("/").context["rows"])[label]
            self.assertEqual(len(row), 8)
            self.assertTrue(all(b.language == code for b in row))
            self.assertNotIn(first, row)
            self.assertNotIn(second, row)

    def test_collection_only_import(self):
        from django.conf import settings

        call_command("import_books", settings.BASE_DIR / "data/collections.csv")
        self.assertEqual(Book.objects.count(), 52)
        self.assertEqual(Book.objects.filter(language="en").count(), 32)
