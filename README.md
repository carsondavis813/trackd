# Trackd — Flask starter

A Flask social music diary. Browse albums, songs, musicians, and genres; register and sign in; save half-star ratings and reviews to an account; and choose genres for personalized discovery. Existing catalog entries and community reviews are preserved during startup migrations. The SQLite database is `trackd.db` by default; set `TRACKD_DATABASE_PATH` to use another path.

**Windows (Command Prompt):**

1. Install Python 3.11+ from https://www.python.org/downloads/ and VS Code from https://code.visualstudio.com/.
2. Extract this zip, open Command Prompt in the extracted `trackd_starter` folder.
3. Run:

```bat
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m flask --app app run --debug
```

4. Open http://127.0.0.1:5000 in your browser.
5. Press `Ctrl+C` in Command Prompt to stop the server.

On subsequent runs, open Command Prompt in the project folder and run `.venv\Scripts\activate.bat` and `python -m flask --app app run --debug`.

**Run the account and review workflow tests:**

```bat
python -m unittest discover -s tests -v
```

Tests use isolated temporary databases and do not reset or modify `trackd.db`.
See [docs/database.md](docs/database.md) for the ERD, relationship notes, and
workflow coverage.

**Import albums, songs, and reusable artist photos (optional):**

With the virtual environment active and an internet connection, run:

```bat
set TRACKD_CONTACT_EMAIL=you@example.com
python catalog_sync.py
```

The importer checks exact artist-name matches, imports album, EP, and single release groups with their tracklists, and uses Wikimedia Commons photos only when a reuse-compatible license and attribution are available. It leaves a generated initials avatar when no suitable photo is found. The import is incremental and can take a long time because MusicBrainz limits request rates; it is safe to run again. To import one musician, pass their profile slug, for example `python catalog_sync.py --musician travis-scott`. Set `TRACKD_CONTACT_EMAIL` to a contact address so MusicBrainz can identify the client. A failed upstream request is reported and does not erase existing catalog data.

For a broader local catalog refresh, `python deezer_catalog_sync.py` matches each listed musician against Deezer, imports available album/EP/single releases, release artwork, tracklists, durations, artist images, and 30-second preview links. The import is additive and preserves reviews and existing records. External service availability and catalog completeness may vary.

The curated cross-genre catalog is bundled in `data/genre_catalog.json` and applied additively whenever the app initializes its database. This lets deployments receive the 12 artists, 19 releases, and 255 tracks without copying a local SQLite database or contacting Deezer during startup. The migration also tags existing Radiohead and Fleetwood Mac releases as Rock, and is safe to repeat.

To refresh a local database directly from Deezer, run `python add_genre_catalog.py`; use `python add_genre_catalog.py --dry-run` to verify selections without writing to SQLite. That optional importer is additive and safe to rerun.

The imported catalog is available at `/songs`; `/albums` provides a dedicated album browser, while `/search` searches albums, songs, musicians, and genres. Album pages show tracklists, and musician profiles show their imported albums, songs, photo credits, and genre tags.

**Files:**
- `app.py`: Flask routes, database setup, seeded catalog, review saving.
- `templates/base.html`: shared header/footer.
- `templates/index.html`: personalized homepage and discovery feed.
- `templates/albums.html` and `templates/search.html`: album catalog and cross-catalog search.
- `templates/album.html`: album detail/review form.
- `templates/genres.html` and `templates/genre.html`: genre directory and genre-filtered albums.
- `templates/musicians.html` and `templates/musician.html`: musician directory and profiles.
- `templates/songs.html` and `templates/song.html`: song browser and track pages.
- `catalog_sync.py`: optional MusicBrainz and Wikimedia Commons catalog importer.
- `add_genre_catalog.py`: targeted cross-genre artist, album, and track importer.
- `templates/coming_soon.html`: placeholder for sections not built yet.
- `static/style.css`, `static/genres.css`, `static/musicians.css`, `static/catalog.css`, and `static/catalog-pages.css`: visual design.
- `requirements.txt`: Python dependencies.

**Important:** This is still a development MVP, not a fully hardened public social network. It supports accounts, CSRF-protected forms, and account-linked reviews, but it does not yet include email verification, password recovery, account moderation, or abuse reporting. Configure a strong `TRACKD_SECRET_KEY` in deployment and use HTTPS (`TRACKD_SECURE_COOKIE=true`). Do not enable Flask's debugger on a public server. Official release cover artwork is shown from the Cover Art Archive when available; unreleased or unverified catalog entries should not be added. The album cover graphics are CSS placeholders; song and album metadata comes from MusicBrainz when imported.
