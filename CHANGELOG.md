# Changelog

## Unreleased

- Made `python manage.py runserver` load the project’s .env and start a stopped private development database. Existing installations need to install the updated requirements once.

## 1.2.0

- Added an English, Uzbek and Russian language menu with browser persistence and filter preservation.
- Localized reader pages, recommendation explanations, genre search and all 52 starter summaries.
- Added coverage for switching languages, authentication, feedback and stable rankings.

## 1.1.0

- Added 10 Uzbek and 10 Russian books with native titles, summaries and edition links.
- Added language shelves, an Explore filter and search normalization for Cyrillic and Uzbek apostrophes.
- Added typographic jackets for missing cover art and integration tests for multilingual discovery.
- Existing installations should migrate and run `python manage.py import_books data/collections.csv`.

## 1.0.0

- Added Django accounts, onboarding, editable genre preferences and private reading shelves.
- Added searchable PostgreSQL catalog, 32 starter titles, CSV upserts and cover fallback.
- Added responsive discovery rows, book details, star ratings, favorites and likes.
- Added TF-IDF profile ranking, cosine explanations, item similarity and popularity fallback.
- Added migrations, test suite, local startup script and developer guide.
