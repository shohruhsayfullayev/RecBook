# RecBook

**A personalized book discovery app built with Django, PostgreSQL and scikit-learn.** Pick a few books you love, explore a ranked shelf, and see which authors and genres connect each suggestion to your reading history.

![RecBook's featured artwork for Dune, showing a traveler on a desert ridge at sunset](static/desert.jpg)

[Quick start](#quick-start-on-macos) · [Recommendation engine](#how-recommendations-work) · [Import books](#import-and-provenance) · [Tests](#run-the-tests) · [Roadmap](ROADMAP.md)

## What you can do

- **Personalize your home page.** Choose at least one genre and three books when you sign up. Adjust your favorite genres from your profile.
- **Explore 52 starter books.** Search by title or author, filter by language, genre and year, and open a book to see a synopsis and similar titles.
- **Build a private library.** Move books between Want to Read, Currently Reading and Already Read. Mark favorites independently of reading progress.
- **Shape future suggestions.** Like, dislike or rate a book from one to five stars. The next page request uses your latest feedback.

## Read in three languages

Use the globe in the header to choose **English**, **O‘zbekcha** or **Русский**. The choice is stored in a browser cookie for a year, including for guests. It preserves the current URL and submitted search filters. Changing the interface language reloads the page, so save any form edits first. The book language filter in Explore works independently.

Navigation, forms, genres, feedback, recommendation explanations and all 52 starter summaries follow the interface language. Titles and author names retain their original spelling.

| Collection | Titles | Try searching for |
| --- | ---: | --- |
| English | 32 | Dune |
| O‘zbekcha | 10 | O‘tkan kunlar, Cho‘lpon |
| Русский | 10 | Мастер и Маргарита, Пушкин |

The two new shelves on Home follow your ranking and exclude disliked and finished books. In Explore, choose a language to browse its entire collection. Try `otkan`, `o'tkan` or `Oʻtkan` for the same title. Russian title and author search ignores case and treats е and ё as equivalent.

Already running the original version? With your environment active, upgrade using these commands.

```sh
python manage.py migrate
python manage.py import_books data/collections.csv
```

A fresh install loads both CSV files automatically. The new editions use native-language summaries and share English keywords and genres with the original catalog. The ranking engine uses those shared features across languages without translating text.

### Maintaining translations

Django's LocaleMiddleware reads the language cookie. The switcher in `templates/base.html` posts to Django's set_language view. Keep stable English genre names and shelf codes in queries. Translate their display labels when rendering.

For interface changes, update both `locale/{uz,ru}/LC_MESSAGES/django.po` files, including dynamically translated genre and shelf names. With GNU gettext installed, run `python manage.py compilemessages -l uz -l ru -i .venv -i .pgdata` and commit the updated .mo files so fresh checkouts work immediately. Restart the server after editing translations.

Add translated summaries by ISBN in `data/synopses.json`. When a translation is missing the book page shows the original summary. The recommender continues to use the original database text so switching the interface leaves scores unchanged.

## A recommendation you can trace

Imagine a reader whose only signal is a like for *Dune*. With the starter catalog, *Dune Messiah* ranks first among new recommendations. Both books share Frank Herbert, science fiction and terms such as “desert” and “empire”. Mark *Dune Messiah* as read and it disappears from discovery while remaining in the library and search results.

You can reproduce the ranking in [the recommendation tests](tests/test_recbook.py). The example isolates one signal. A real reader's other preferences can change the order.

## Quick start on macOS

Tested with Python 3.14 and PostgreSQL 18. No external ML service or API key is required. The following commands assume Git and Homebrew are installed. If you already run PostgreSQL, skip its installation and service startup and use an administrator role for database creation.

```sh
git clone https://github.com/shohruhsayfullayev/RecBook.git
cd RecBook
```

### 1. Install dependencies and create the database

```sh
brew install python@3.14 postgresql@18
export PATH="$(brew --prefix postgresql@18)/bin:$PATH"
brew services start postgresql@18
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
createuser --createdb --pwprompt recbook
createdb --owner=recbook recbook
cp .env.example .env
chmod 600 .env
python -c 'import secrets; print(secrets.token_hex(48))'
```

### 2. Configure your environment

Edit `.env` locally. Set SECRET_KEY to the generated value and PGPASSWORD to the password you selected. Use single quotes for values containing spaces. Adjust the host and port if needed. Django management commands read this file with python-dotenv. Arbitrary shell commands and variable substitutions are not evaluated. The development role needs CREATEDB for Django's disposable test database. Use a separate less privileged role for deployment.

### 3. Load the catalog and start Django

```sh
python manage.py migrate
python manage.py import_books
python manage.py check
python manage.py test
python manage.py runserver
```

Open [RecBook](http://127.0.0.1:8000/) and select **Sign in → Create account**. Press Control-C to stop Django.

### Daily startup

Run these commands from the repository root in a new terminal. If your terminal already activates the virtual environment, only the last line is needed.

```sh
source .venv/bin/activate
python manage.py runserver
```

Existing checkouts should first run `python -m pip install -r requirements.txt` once in their virtual environment to install python-dotenv. The shortcut `./run-local.sh` uses the same startup code. If port 8000 is occupied, stop the previous development server or run `python manage.py runserver 8001`.

- `manage.py` reads the project’s .env without requiring `source .env`. For runserver, the file wins over conflicting shell settings. For other management commands, existing environment variables take precedence. WSGI and ASGI deployment settings are unchanged.
- Set `DEBUG=1` for local development so Django serves CSS, JavaScript and images. Keep debug disabled in production.
- For an existing private cluster in .pgdata, set `PGHOST=.pgdata` and `PGPORT=55439`. The original `PGHOST="$PWD/.pgdata"` also works. With debug enabled, runserver checks this cluster with `pg_ctl` and starts it on a private Unix socket if stopped. PostgreSQL tools must be on PATH. The database stays running after Django stops.
- For a separately managed PostgreSQL server, keep its configured host and port and start it independently. No database is created, migrated or seeded by runserver.

## Project architecture

The [Django views](books/views.py) assemble the shelves. The [catalog service](recommendations/service.py) loads reading preferences, applies exclusions and explains results. The [ranking engine](recommendations/engine.py) receives plain text and numbers, so you can experiment with the math without starting Django.

```mermaid
flowchart LR
    CSV[Book CSV] --> Import[Pandas importer] --> DB[(PostgreSQL)]
    DB --> Catalog[Book features] --> Index[TF-IDF vectors]
    DB --> Preferences[Reader feedback and genres]
    Index --> Profile[Reader vector]
    Preferences --> Profile
    Profile --> Rank[Cosine ranking]
    Index --> Rank
    Rank --> Filter[Remove read and disliked books] --> Home[Personalized shelves]
```


| Directory | Responsibility |
| --- | --- |
| config | Settings, middleware, routing, WSGI and ASGI |
| accounts | Registration, onboarding, profile and favorite genres |
| books | Search, detail, homepage composition and import command |
| interactions | Authenticated POST updates and private shelves |
| recommendations | Pure vector math in engine.py and ORM integration in service.py |
| templates, static | HTML fragments, responsive CSS, JavaScript and artwork |
| data, tests | Starter CSV and automated regression suite |

Django's User has one optional Profile linked to many Genre records. Book has a unique ISBN-13 and a many-to-many genre relation. Feedback has one row per reader and book. Database checks restrict ratings to 1–5 or null, opinions to −1/0/1 and shelves to the supported values. Favorites are independent, so a favorite can also be currently reading. Changing shelves preserves ratings. Displayed averages use only local star ratings. Writes require authentication and CSRF protection.

## Import and provenance

The 32 English-language starter titles were matched by ISBN through the [Open Library Search API](https://openlibrary.org/dev/docs/api/search). The CSV includes work paths for auditing, for example [Dune](https://openlibrary.org/works/OL893414W). Work-level rating counts are snapshots. To check one, request [the ISBN record](https://openlibrary.org/search.json?isbn=9780441172719&fields=key,title,author_name,first_publish_year,ratings_count). English titles, original publication years, short summaries, genres and keywords were curated separately. Years describe the work and may differ from the edition or Open Library's earliest recorded year. Meditations has no single reliable original publication year here.

[The collections CSV](data/collections.csv) links every Uzbek and Russian ISBN to its [Asaxiy](https://asaxiy.uz/product/otgan-kunlar) or [Eksmo](https://eksmo.ru/book/master-i-margarita-ITD1358349/) listing. Summaries and tags are editorial. No external rating counts are supplied for these editions. Some original publication years are left blank.

Local development has a disposable, Git-ignored cover cache obtained by ISBN using Open Library with an Amazon image fallback. Some scans include library stickers. Fresh checkouts and production use the [Open Library Covers API](https://openlibrary.org/dev/docs/api/covers) directly. Missing covers use a typographic jacket with the title and author. Use cover IDs when available and respect API limits. The desert scene is original generated artwork.

```sh
python manage.py import_books data/starter.csv
python manage.py import_books /path/to/more-books.csv
```

Use UTF-8 CSV with required isbn, title and author. Optional columns include language (`en`, `uz`, `ru`), source_url (HTTPS), year, genres (pipe-separated), keywords, description, ratings_count and cover_id. The work column is provenance only. Map Open Library exports into this schema before importing. New records default to English. Updates preserve language and source URL when omitted, but reset other unspecified optional fields. Pandas reads 500 rows per transaction. The first valid occurrence of each normalized ISBN wins. The importer checks ISBN-13 checksums, skips missing identities, collapses whitespace, merges common genre aliases and leaves unavailable years null. Upserts preserve feedback. Different ISBNs for one work remain distinct. For large sources prefer [Open Library data dumps](https://openlibrary.org/developers/dumps).

## How recommendations work

TF-IDF gives a term more weight when it appears frequently in one book but rarely across the catalog. Cosine similarity then measures how closely the book's features align with the reader's interests.

| Reader action | Contribution to the book's weight |
| --- | --- |
| Like | +1 |
| Favorite | +1 |
| Rate 1, 2, 3, 4 or 5 stars | −1, −0.5, 0, +0.5 or +1 |
| Dislike | Overrides other signals with −1 and excludes the book |
| Mark as read | Excludes the book while retaining its rating as evidence |

For example, a like and a four-star rating give a combined weight of **1.5**. A cosine score of **0.72** describes vector alignment. It does **not** mean a 72% chance of enjoying the book.

### Calculation


1. Build a document per book. Repeat the author token three times, each genre token four times and keywords twice. Include the description once. These are adjustable heuristics.
2. Compute sparse TF-IDF vectors. For term t in book i the raw value is count(t,i) × [1 + ln((1 + N)/(1 + df(t)))]. N counts books and df counts documents containing t. Normalize each row to unit length to obtain xᵢ. Transform preferred genre tokens using the same vocabulary to get g.
3. A dislike sets wᵢ = −1. Otherwise wᵢ = like + favorite + (stars − 3)/2. Like and favorite are binary and missing stars contribute zero. Thus a five-star book contributes +1 before other feedback.
4. Compute p = g + Σ(wᵢ xᵢ) / max(1, Σ|wᵢ|). Score each book by (p · xᵢ) / (‖p‖ ‖xᵢ‖). Scores range from −1 to 1 and measure directional similarity. They provide no calibrated probability of enjoyment. Similar books use pairwise cosine against the selected title.
5. With no usable profile, order by Open Library rating count plus the number of local ratings. This also breaks ties. Exclude read and disliked books from discovery. The main personalized shelf also skips positive examples. The first featured slot is an editorial Dune selection when eligible. The other slots follow the ranking. Explanations highlight overlapping genres or authors.

Only the catalog index is cached, keyed by document content. Each new request recalculates the reader vector. Sparse matrix operations avoid building an N × N table. Home and detail still load all book features per request. Benchmark before scaling. Search is paginated and onboarding shows up to 100 books.

## Run the tests

With the virtual environment active and `.env` configured, run these checks before pushing changes.

```sh
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

The suite covers authentication, onboarding, search, shelf privacy, ratings, import cleanup, cold starts, cosine similarity and discovery exclusions. Django creates and removes a separate test database.

## Daily development

Start with a small change from the [roadmap](ROADMAP.md). Run the checks above, review the diff, then stage only the files you intend to share. For example, after changing the ranking engine and its tests:

```sh
git status
git diff
git add recommendations/engine.py tests/test_recbook.py
git diff --staged
git commit -m "feat: tune genre weights and test recommendation order"
git push
```

## Extending the app

For a new feedback signal, first write a test in tests/test_recbook.py. Add the field and constraint in interactions/models.py, run `python manage.py makemigrations interactions` and `python manage.py migrate`, then update the POST handler, template and service weight function. To experiment with another algorithm, preserve the service's ordered book IDs and replace the scoring call in recommendations/service.py. Compare against the existing tests before changing the UI.

### Deployment notes

Keep .env, .venv and .pgdata out of Git. For public deployment disable DEBUG, configure allowed hosts and HTTPS, collect and serve static files, use a production application server, review cover usage and run `python manage.py check --deploy`.
